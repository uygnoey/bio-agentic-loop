# Architecture

> Language: **English** · [한국어](./ARCHITECTURE.ko.md) · [Back to index](./INDEX.md)

## 1. Purpose and interpretation boundary

A web app that runs and observes a **closed 6-stage agentic loop** for biology research:

```
Objective → Evidence → Hypothesis → Critic/Rank → Validation Plan → Analysis/Update
```

The user enters a Research Objective; the system runs **one round** of the loop and records
every stage output in a central **Evidence Ledger**. Each round's analysis produces a
`next_round_rule` that changes candidate generation in the next round (closed loop).

**Hard boundary (visible in both UI and data model):** the agent is a
*candidate-hypothesis engine*. Outputs are **falsifiable candidates, not biological evidence.**
Every hypothesis carries a `falsifier`. The MVP draws structure only from AI Co-Scientist
(arXiv:2502.18864) and Robin (arXiv:2505.13400); it asserts no disease/drug/pathway conclusions.

## 2. Three-service topology

```mermaid
flowchart LR
  subgraph Browser
    U["User"]
  end

  subgraph FE["frontend (Next.js / bun) :3000"]
    UI["LoopConsole + components"]
    API_CLIENT["lib/api.ts<br/>(NEXT_PUBLIC_API_BASE)"]
  end

  subgraph BE["backend (FastAPI + Uvicorn) :8000"]
    ROUTERS["routers<br/>objectives.py / rounds.py"]
    ENGINE["LoopEngine<br/>(6 stages)"]
    PROVIDER["StubAgentProvider<br/>(deterministic)"]
    FIX["fixtures<br/>corpus.json / assay_results.json"]
  end

  subgraph DB["PostgreSQL :5432<br/>(SQLite fallback for tests)"]
    T["objectives · rounds · evidence_entries<br/>hypotheses · validation_plans · analysis_results"]
  end

  U --> UI --> API_CLIENT
  API_CLIENT -->|HTTP / JSON, CORS| ROUTERS
  ROUTERS --> ENGINE --> PROVIDER --> FIX
  ENGINE -->|SQLAlchemy 2.x| T
  ROUTERS -->|SQLAlchemy 2.x| T
```

All three services launch together via the root `docker-compose.yml`. The frontend is a
SPA-style app that reaches the backend REST API exclusively through `frontend/lib/api.ts`,
keyed off `NEXT_PUBLIC_API_BASE` (default `http://localhost:8000`). The backend talks to the
database through SQLAlchemy via `DATABASE_URL`.

## 3. Tech stack (fixed by spec)

| Layer | Choice | Notes |
|---|---|---|
| Backend | Python 3.10+, FastAPI + Uvicorn, Pydantic v2, SQLAlchemy 2.x | `backend/app/` |
| Runtime DB | PostgreSQL via `psycopg` v3 (`psycopg[binary]`), `DATABASE_URL` | `postgresql+psycopg://...` |
| Test DB | `TEST_DATABASE_URL` Postgres if set, else **SQLite file/in-memory fallback** | offline `pytest` |
| Schema init | `Base.metadata.create_all` at startup (Alembic = next step) | `backend/app/db.py` |
| Frontend | Next.js 14 (App Router, TypeScript) + TailwindCSS + shadcn/ui | `frontend/` |
| FE toolchain | **bun 1.2+** (`bun install` / `bun run` / `bun test`) — never npm/pnpm/yarn | `frontend/package.json` |
| Orchestration | `docker-compose.yml` (postgres + backend + frontend) | repo root |

The ORM uses **DB-portable types only** (Uuid string PK, `DateTime(timezone=True)`,
`String` + Python `Enum`) so one schema runs on both Postgres (runtime) and SQLite (offline
tests). No JSONB or native DB enums. shadcn/ui components are **vendored** under
`frontend/components/ui/` so builds never depend on network installs.

## 4. Backend component map

```
backend/app/
  main.py            FastAPI app: router mounting, CORS, startup create_all, GET /healthz,
                     uniform {"error": "..."} exception handlers (400/404/500)
  db.py              engine/session/Base; DATABASE_URL → Postgres (psycopg v3),
                     SQLite fallback when DATABASE_URL/TEST_DATABASE_URL unset
  models.py          SQLAlchemy ORM models (portable types only)
  schemas.py         Pydantic v2 request/response models (the API contract)
  api/
    objectives.py    POST/GET objectives + POST .../rounds (run a round)
    rounds.py        GET round detail, ledger, hypotheses
    common.py        shared 404 lookups + deterministic serialization ordering
  loop/
    engine.py        LoopEngine — runs the 6 stages in order, commits each output,
                     applies prior next_round_rule + refuted hypotheses as prior_failures,
                     marks round failed on stage error while preserving committed partials
    providers.py     AgentProvider Protocol + deterministic StubAgentProvider
                     + LLMAgentProvider interface-only TODO (out of scope)
  fixtures/
    corpus.json      fixed claim-level evidence corpus + candidate hypotheses per profile
    assay_results.json  deterministic "fixture results" feeding the Analysis stage
```

### LoopEngine ↔ AgentProvider contract

`LoopEngine.run_new_round(session, objective)` executes, in order, each stage via the injected
`AgentProvider` (default `StubAgentProvider`):

```python
class AgentProvider(Protocol):
    def gather_evidence(self, objective, ledger) -> list[EvidenceDraft]: ...
    def generate_hypotheses(self, objective, evidence, prior_failures) -> list[HypothesisDraft]: ...
    def critique_and_rank(self, hypotheses, evidence) -> list[RankedHypothesis]: ...
    def plan_validation(self, top_hypotheses) -> list[ValidationPlanDraft]: ...
    def analyze(self, plans, fixture_results=None) -> list[AnalysisDraft]: ...
```

## 5. The six stages

```mermaid
flowchart TD
  S1["1. Objective<br/>validate input; record objective + falsification rule to ledger"]
  S2["2. Evidence<br/>claim-level evidence entries from fixture corpus (not prose)"]
  S3["3. Hypothesis<br/>≥5 candidates; each has mechanism / readout / validation_path / falsifier"]
  S4["4. Critic / Rank<br/>weighted rank_score; keep top 3, reject the rest with a reason"]
  S5["5. Validation Plan<br/>one plan per top hypothesis (readout/control/method/thresholds)"]
  S6["6. Analysis / Update<br/>verdict from fixture results + next_round_rule"]
  S1 --> S2 --> S3 --> S4 --> S5 --> S6
  S6 -. "next_round_rule + refuted hypotheses fed as prior_failures" .-> S3
```

Stage contracts (from `loop/engine.py` and `loop/providers.py`):

1. **Objective** — empty `falsification`/`success_criteria` is rejected at the API layer (400).
   The engine writes two ledger entries (objective accepted; falsification rule) at confidence
   1.0.
2. **Evidence** — `StubAgentProvider` selects a corpus *profile* by matching objective text
   against `match_terms` (profiles: `stress-response`, `organoid-toxicity`, `immune-signaling`,
   else `default`) and emits claim-level `EvidenceDraft`s. Differing species/cell_line/assay are
   separate entries; contradictions are captured per-entry.
3. **Hypothesis** — ≥5 candidates required; each must have a non-empty `falsifier` (empty ⇒
   `ValueError`). When `prior_failures` exist, previously-failed candidate texts are filtered
   out and `recovery_hypotheses` are mixed in.
4. **Critic / Rank** — `rank_score` computed from named-constant weights; top 3 by score get
   `rank` 1–3, the rest get a `reject_reason`. The engine asserts the kept ranks are exactly
   `[1,2,3]`.
5. **Validation Planner** — exactly one `ValidationPlan` per top hypothesis (else `ValueError`).
6. **Analysis / Update** — `verdict` and `next_round_rule` are looked up from
   `assay_results.json` (keyed by the hypothesis fixture key, `default` fallback).

### Rank formula (StubAgentProvider, named constants)

```
rank_score = 0.30*novelty + 0.30*testability + 0.25*plausibility
             - 0.10*confounder_risk - 0.05*cost
```

Literature count is intentionally **not** a term. The same constants are mirrored on the
frontend (`lib/api.ts` `RANK_WEIGHTS`) so the ranking board can render a transparent breakdown.

## 6. Evidence Ledger

`evidence_entries` is the central Evidence Ledger. Every loop stage appends rows tagged with a
`step` (`objective | evidence | hypothesis | critic_rank | validation | analysis`), so the
ledger is a chronological, claim-level audit trail of the whole round. The
`GET /api/rounds/{id}/ledger?step=` endpoint exposes it, optionally filtered by stage.

## 7. Closed-loop data path

`analysis_results.next_round_rule` (round N) plus the round-N hypotheses whose
`verdict = refuted` are read by `LoopEngine._prior_failures` when creating round N+1, and passed
to `generate_hypotheses(..., prior_failures=...)`. This is the persisted backbone of the closed
loop; round 2's candidate set differs from round 1's.

## 8. Error handling and status semantics

- API errors return `{"error": "..."}`: Pydantic validation ⇒ **400**; not-found ⇒ **404**;
  loop stage failure ⇒ **500** with the round persisted as `failed` (committed partials kept).
- On stage failure the engine rolls back the uncommitted work, sets `round.status = failed` and
  `objective.status = failed`, then re-raises as `LoopStageError`. The failed round remains
  queryable via `GET /api/rounds/{id}`.

## 9. Frontend component map

```
frontend/
  app/                 layout.tsx, page.tsx (interpretation-boundary banner + LoopConsole), globals.css
  components/
    loop-console.tsx       top-level client orchestrator (objective list, selection, round detail)
    objective-form.tsx     create-objective form (mirrors the backend contract)
    objective picker       (inside loop-console) select an existing objective
    round-controls.tsx     round select + "Run next round" + closed-loop comparison
    stage-rail.tsx         6-stage Tabs; each tab renders that stage's real outputs
    evidence-ledger.tsx    claim-level Evidence Ledger table
    ranking-board.tsx      kept (rank 1–3) vs rejected hypotheses
    hypothesis-card.tsx    one candidate: mechanism/readout/validation_path + falsifier + score
    validation-analysis-panel.tsx  plan + verdict + next_round_rule
    ui/                    vendored shadcn/ui (Button, Card, Input, Textarea, Table, Tabs, Badge)
  lib/api.ts            typed backend client (endpoints + schemas + RANK_WEIGHTS)
  lib/format.ts         step labels/blurbs, score/percent formatting, verdict mapping
  lib/hypotheses.ts, lib/utils.ts  helpers
```

## 10. Out of scope / next steps

Real LLM provider implementation, external biology DBs (PubMed/GEO/TCGA/ChEMBL), auth &
multi-tenancy, automated wet-lab execution, real-time collaboration, and Alembic migrations are
explicit next steps (documented in the root `README.md`).
