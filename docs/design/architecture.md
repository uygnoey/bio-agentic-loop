# Architecture — Bio ML Agentic Loop (MVP)

## 1. Purpose & interpretation boundary

A web app that runs and observes a **closed 6-stage agentic loop** for biology research:
`Objective → Evidence → Hypothesis → Critic/Rank → Validation Plan → Analysis/Update`.
The user enters a Research Objective; the system runs **one round** of the loop and records
every stage output in a central **Evidence Ledger**. Each round's analysis produces a
`next_round_rule` that changes candidate generation in the next round (closed loop).

**Hard boundary (must be visible in UI + data model):** the agent is a *candidate-hypothesis
engine*. Outputs are **falsifiable candidates, not biological evidence**. Every hypothesis
carries a `falsifier` ("how would we judge this wrong"). The MVP draws structure only from
AI Co-Scientist (arXiv:2502.18864) and Robin (arXiv:2505.13400); it asserts no
disease/drug/pathway conclusions.

## 2. Tech stack (fixed by spec — no override)

The spec (§3–§11) fully fixes the stack; CLAUDE.md defers the decision to the architect, and
the spec is prescriptive, so **no override is needed**. Recorded here for completeness:

| Layer | Choice | Source |
|---|---|---|
| Backend | Python 3.10+, FastAPI + Uvicorn, Pydantic v2, SQLAlchemy 2.x | spec §3.1, §6, §7 |
| Runtime DB | PostgreSQL via `psycopg` v3 (`psycopg[binary]`), `DATABASE_URL` | spec §4 |
| Test DB | `TEST_DATABASE_URL` Postgres if set, else **SQLite file/in-memory fallback** | spec §4, §9 |
| Schema init | `Base.metadata.create_all` (Alembic = next step) | spec §4 |
| Frontend | Next.js (App Router, TypeScript) + TailwindCSS + shadcn/ui | spec §3.2, §8 |
| FE toolchain | **bun 1.2+** (`bun install` / `bun run` / `bun test`); no npm/pnpm/yarn/node | spec §3.2, §8 |
| Orchestration | `docker-compose.yml` (postgres + backend + frontend) | spec §3, §11 |

**Why these constraints matter:**
- ORM uses **DB-portable types only** (Uuid str PK, `JSON`, `DateTime(timezone=True)`,
  `String`+Python `Enum`) so one schema runs on both Postgres (prod) and SQLite (offline test).
  No JSONB / native enums.
- This environment has **no Postgres server/docker**; therefore `pytest` must be green offline
  via the SQLite fallback. Agents must not start a Postgres server during the build.
- shadcn/ui components are **vendored** into `frontend/components/ui/` (sources committed
  directly) so builds never depend on network installs.

## 3. Service topology

```
┌──────────────┐        HTTP/JSON (CORS)        ┌────────────────────────┐
│  frontend/   │  ───────────────────────────▶  │       backend/          │
│  Next.js SPA │   NEXT_PUBLIC_API_BASE          │  FastAPI + Uvicorn      │
│  (bun)       │   (default http://localhost:8000)│  REST API + LoopEngine │
└──────────────┘                                 └───────────┬────────────┘
                                                              │ SQLAlchemy 2.x
                                                              │ DATABASE_URL
                                                              ▼
                                                  ┌────────────────────────┐
                                                  │  PostgreSQL (runtime)   │
                                                  │  SQLite (offline tests) │
                                                  └────────────────────────┘
```

All three services are launched together by the root `docker-compose.yml`. The frontend is a
SPA-style app that calls the backend REST API exclusively through `frontend/lib/api.ts`.

## 4. Backend component map

```
backend/app/
  main.py            FastAPI app: router mounting, CORS (frontend origin),
                     startup Base.metadata.create_all, GET /healthz
  db.py              engine/session/Base; DATABASE_URL→Postgres (psycopg v3),
                     SQLite fallback when TEST_DATABASE_URL unset (test path)
  models.py          SQLAlchemy ORM (§5 of spec) — portable types only
  schemas.py         Pydantic v2 request/response models (the API contract)
  api/               routers: objectives.py, rounds.py, ledger.py
  loop/
    engine.py        LoopEngine.run_round() — runs the 6 stages in order,
                     commits each output, applies prior next_round_rule + refuted
                     hypotheses as prior_failures, marks round failed on stage
                     error while preserving committed partials
    providers.py     AgentProvider Protocol + deterministic StubAgentProvider
                     (named-constant rank weights; literature count NOT a term)
                     + LLMAgentProvider interface-only TODO (out of scope)
  fixtures/
    corpus.json      fixed claim-level evidence corpus (2–3 example objectives)
    assay_results.json  deterministic "fixture results" feeding the Analysis stage
tests/               pytest suite (offline SQLite gate)
pyproject.toml
README.md
```

### LoopEngine ↔ AgentProvider contract

`LoopEngine.run_round(objective, round)` executes, in order, each stage via the injected
`AgentProvider`:

```python
class AgentProvider(Protocol):
    def gather_evidence(self, objective, ledger) -> list[EvidenceDraft]: ...
    def generate_hypotheses(self, objective, evidence, prior_failures) -> list[HypothesisDraft]: ...
    def critique_and_rank(self, hypotheses, evidence) -> list[RankedHypothesis]: ...
    def plan_validation(self, top_hypotheses) -> list[ValidationPlanDraft]: ...
    def analyze(self, plans, fixture_results) -> list[AnalysisDraft]: ...
```

Stage contracts (1:1 with the 6 visual stages):

1. **Objective** — validate input: empty `falsification`/`success_criteria` ⇒ 400. Normalize
   without an LLM.
2. **Evidence** — produce a **claim-level evidence table** from the fixture corpus (not prose):
   claim/source/species/assay/confidence split out; contradictory evidence captured as
   separate entries. Same target with differing species/cell_line/assay ⇒ separate entry.
3. **Hypothesis** — ≥5 candidates; each has mechanism_sketch / expected_readout /
   validation_path / **falsifier** (required). Receives `prior_failures` (prior round's refuted
   + `next_round_rule`) so it never repeats the same failure.
4. **Critic & Rank** — tournament-style scoring on separate axes
   (novelty/plausibility/testability/confounder_risk/cost) → `rank_score`. **Literature count
   must not push a candidate to the top** (testability/novelty are independent axes). Keep top
   3; the rest get a `reject_reason`.
5. **Validation Planner** — turn top candidates into plans (readout/control/method/
   success_threshold/failure_threshold). Hypotheses with no plan are flagged as "ideas".
6. **Analysis & Update** — judge `verdict` from fixture results and produce `next_round_rule`,
   which feeds the next round's hypothesis input (proves the closed loop).

### StubAgentProvider (MVP default, deterministic)

No external calls; implemented from fixtures + rules; same input → same output (seeded). Rank
formula uses named-constant weights and **excludes literature count** as a direct term:

```
rank_score = 0.30*novelty + 0.30*testability + 0.25*plausibility
             - 0.10*confounder_risk - 0.05*cost
```

`LLMAgentProvider` is left as an interface-only TODO (real LLM calls = out of scope).

## 5. Frontend component map

```
frontend/
  app/                 Next.js App Router: layout.tsx, page.tsx, globals.css
  components/ui/        vendored shadcn/ui sources (Button, Card, Input, Textarea,
                        Table, Tabs, Badge) — committed, no network install
  components/           feature components (Objective form, 6-stage rail,
                        Evidence Ledger table, ranking board, Validation/Analysis panel)
  lib/api.ts            typed backend client keyed off NEXT_PUBLIC_API_BASE
  package.json, bun.lock, tsconfig.json, tailwind.config.ts,
  postcss.config.js, components.json
  README.md
```

Screens (wire the original HTML's 6-stage visual structure to live data):
Objective creation form; 6-stage rail (Tabs/Card) showing this round's real outputs; Evidence
Ledger panel (Table); ranking board (Card+Badge with score breakdown + reject reasons);
Validation/Analysis panel (plan + verdict + next_round_rule); a **"Run next round"** button with
round select/compare to show candidates changing across the closed loop. Accessibility:
semantic markup, keyboard focus, aria. Tone: paper/ink. The candidate-hypothesis boundary is
always surfaced.

## 6. Data flow — one round end to end

```
1. User submits Objective form ─▶ POST /api/objectives
       backend validates (falsification/success_criteria non-empty) ─▶ objectives row
2. User clicks "Run round" ─▶ POST /api/objectives/{id}/rounds
       LoopEngine creates round N (status=running)
       reads round N-1's next_round_rule + refuted hypotheses → prior_failures
       stage 2 gather_evidence       → evidence_entries (committed)
       stage 3 generate_hypotheses   → hypotheses (committed, ≥5, each w/ falsifier)
       stage 4 critique_and_rank     → rank_score, rank (top 3), reject_reason
       stage 5 plan_validation       → validation_plans (top only)
       stage 6 analyze               → analysis_results (verdict + next_round_rule)
       round.status = completed (or failed, preserving committed partials)
3. UI reads GET /api/rounds/{id} (+ /ledger, /hypotheses) and renders the rail.
4. "Run next round" repeats step 2; round 2's candidate set differs (closed loop).
```

## 7. Error handling & status semantics

- API errors return `{"error": "..."}` with appropriate 4xx/5xx (Pydantic validation ⇒ 400;
  not-found ⇒ 404; loop stage failure ⇒ 5xx with the round persisted as `failed`).
- If a round stage fails: `round.status = failed`, already-committed partial outputs are
  preserved, and the error is surfaced.

## 8. Build / verification policy (from spec §9–§10)

- **Backend gate:** `cd backend && pytest -q` must be **green offline** using the SQLite
  fallback (no Postgres server). This is the primary verification gate.
- **Frontend gate:** `bun install` then `bun run build` (or at minimum `bunx tsc --noEmit`) and
  `bun test`.
- During the orchestrated build, agents do **not** install deps, build prod bundles, or start
  servers beyond what their role requires; QA/CI handle full verification.

## 9. Out of scope / next steps

Real LLM provider implementation, external biology DBs (PubMed/GEO/TCGA/ChEMBL), auth &
multi-tenancy, automated wet-lab execution, real-time collaboration, Alembic migrations. These
are documented in the root README as explicit next steps.
</content>
</invoke>
