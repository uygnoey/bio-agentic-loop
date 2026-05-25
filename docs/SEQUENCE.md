# Sequence Diagrams

> Language: **English** · [한국어](./SEQUENCE.ko.md) · [Back to index](./INDEX.md)

Flows are derived from `frontend/components/*`, `frontend/lib/api.ts`,
`backend/app/api/*`, and `backend/app/loop/engine.py`.

## 1. Create an objective

```mermaid
sequenceDiagram
    actor User
    participant FE as Frontend (ObjectiveForm)
    participant API as POST /api/objectives
    participant DB as Database

    User->>FE: Fill question, success_criteria, falsification (+ optional exclusion_scope)
    FE->>FE: Client-side check (non-empty required fields)
    FE->>API: POST /api/objectives {question, success_criteria, exclusion_scope, falsification}
    API->>API: Pydantic validation (empty falsification/success_criteria ⇒ 400)
    API->>DB: INSERT objectives (status=draft)
    DB-->>API: row
    API-->>FE: 201 Objective (with empty rounds[])
    FE-->>User: Objective added to picker and selected
```

## 2. Run one loop round (end to end) — the main feature

```mermaid
sequenceDiagram
    actor User
    participant FE as Frontend (RoundControls)
    participant API as POST /api/objectives/{id}/rounds
    participant Eng as LoopEngine
    participant Prov as StubAgentProvider
    participant Fix as fixtures (corpus / assay_results)
    participant DB as Database

    User->>FE: Click "Run next round"
    FE->>API: POST /api/objectives/{id}/rounds  (body {})
    API->>Eng: run_new_round(session, objective)
    Eng->>DB: INSERT round (status=running); objective.status=running; commit
    Eng->>DB: read prior round's next_round_rule + refuted hypotheses (prior_failures)

    Note over Eng,DB: Stage 1 — Objective
    Eng->>DB: INSERT evidence_entries (step=objective ×2); commit

    Note over Eng,Prov: Stage 2 — Evidence
    Eng->>Prov: gather_evidence(objective, ledger)
    Prov->>Fix: select profile by match_terms
    Prov-->>Eng: EvidenceDraft[]
    Eng->>DB: INSERT evidence_entries (step=evidence); commit

    Note over Eng,Prov: Stage 3 — Hypothesis
    Eng->>Prov: generate_hypotheses(objective, evidence, prior_failures)
    Prov-->>Eng: HypothesisDraft[] (≥5, each with falsifier)
    Eng->>DB: INSERT hypotheses + evidence_entries (step=hypothesis); commit

    Note over Eng,Prov: Stage 4 — Critic / Rank
    Eng->>Prov: critique_and_rank(hypotheses, evidence)
    Prov-->>Eng: RankedHypothesis[] (top 3 ranked, rest rejected)
    Eng->>DB: UPDATE hypotheses (rank_score, rank, reject_reason) + ledger (critic_rank); commit

    Note over Eng,Prov: Stage 5 — Validation Plan
    Eng->>Prov: plan_validation(top_ranked)
    Prov-->>Eng: ValidationPlanDraft[] (one per top hypothesis)
    Eng->>DB: INSERT validation_plans + ledger (validation); commit

    Note over Eng,Prov: Stage 6 — Analysis / Update
    Eng->>Prov: analyze(plans)
    Prov->>Fix: look up verdict + next_round_rule by hypothesis key
    Prov-->>Eng: AnalysisDraft[]
    Eng->>DB: INSERT analysis_results + ledger (analysis); commit

    Eng->>DB: round.status=completed; objective.status=done; commit
    Eng-->>API: completed Round
    API->>DB: reload round detail (evidence, hypotheses, plans, analysis)
    API-->>FE: 201 RoundDetail
    FE->>FE: refresh objective (rounds summary); select new round
    FE-->>User: Render 6-stage rail with this round's outputs
```

### Failure path

If any stage raises, `LoopEngine` rolls back uncommitted work, sets `round.status=failed` and
`objective.status=failed`, commits, and re-raises as `LoopStageError` → the API returns
**500** `{"error": "..."}`. Already-committed partial outputs are preserved and the failed round
stays queryable via `GET /api/rounds/{id}`.

## 3. Read flows — render a round

```mermaid
sequenceDiagram
    actor User
    participant FE as Frontend (LoopConsole / StageRail)
    participant API as Backend REST
    participant DB as Database

    User->>FE: Open app
    FE->>API: GET /api/objectives
    API->>DB: SELECT objectives (+ rounds summary)
    API-->>FE: 200 Objective[]

    User->>FE: Select an objective + round
    FE->>API: GET /api/rounds/{id}
    API->>DB: SELECT round + evidence + hypotheses + plans + analysis
    API-->>FE: 200 RoundDetail
    FE-->>User: 6-stage rail (Objective..Analysis)

    Note over FE,API: Optional ledger / hypotheses reads
    FE->>API: GET /api/rounds/{id}/ledger?step=evidence
    API-->>FE: 200 EvidenceEntry[]
    FE->>API: GET /api/rounds/{id}/hypotheses
    API-->>FE: 200 {top[], rejected[]}
```

## 4. Closed-loop comparison (round N → N+1)

```mermaid
sequenceDiagram
    actor User
    participant FE as Frontend (RoundControls)
    participant API as Backend
    participant Eng as LoopEngine

    User->>FE: Run round 1 (no prior failures)
    FE->>API: POST /api/objectives/{id}/rounds
    API->>Eng: run round 1 → analysis_results.next_round_rule

    User->>FE: Run round 2
    FE->>API: POST /api/objectives/{id}/rounds
    API->>Eng: read round 1 next_round_rule + refuted → prior_failures
    Eng->>Eng: generate_hypotheses filters prior failures, adds recovery candidates
    API-->>FE: RoundDetail (round 2, different candidate set)
    FE->>API: GET /api/rounds/{round1Id} (prior, for comparison)
    FE-->>User: "Candidate set changed" + next-round rule carried forward
```
