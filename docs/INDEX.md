# Bio ML Agentic Loop — Documentation

> Language: **English** · [한국어](./INDEX.ko.md)

## Project summary

The **Bio ML Agentic Loop** is an MVP web application that runs and observes a **closed
6-stage agentic loop** for biology research:

```
Objective → Evidence → Hypothesis → Critic/Rank → Validation Plan → Analysis/Update
```

You enter a Research Objective; the system runs **one round** of the loop and records every
stage output in a central **Evidence Ledger**. Each round's analysis emits a `next_round_rule`
that changes candidate generation in the next round — proving a closed loop. Structure is
generalized only from AI Co-Scientist (arXiv:2502.18864) and Robin (arXiv:2505.13400).

## Scope boundaries (read first)

- **The agent is a candidate-hypothesis engine.** Its outputs are **falsifiable candidates,
  not biological evidence.** Every hypothesis carries a `falsifier` (how it would be judged
  wrong). The app asserts no disease/drug/pathway conclusions.
- **No external biology databases.** No PubMed / GEO / TCGA / ChEMBL. The MVP runs entirely on
  a local fixed-fixture corpus (`backend/app/fixtures/`) and a deterministic
  `StubAgentProvider` — same input, same output.
- **No API keys, zero cost.** Real LLM provider calls are an interface-only TODO
  (`LLMAgentProvider`). Auth, multi-tenancy, wet-lab execution, and real-time collaboration are
  out of scope.

## Documents

| # | Document | English | Korean |
|---|---|---|---|
| 1 | Index (this page) | [INDEX.md](./INDEX.md) | [INDEX.ko.md](./INDEX.ko.md) |
| 2 | Architecture | [ARCHITECTURE.md](./ARCHITECTURE.md) | [ARCHITECTURE.ko.md](./ARCHITECTURE.ko.md) |
| 3 | ERD (entity-relationship diagram) | [ERD.md](./ERD.md) | [ERD.ko.md](./ERD.ko.md) |
| 4 | Sequence diagrams | [SEQUENCE.md](./SEQUENCE.md) | [SEQUENCE.ko.md](./SEQUENCE.ko.md) |
| 5 | DB tables | [DB_TABLES.md](./DB_TABLES.md) | [DB_TABLES.ko.md](./DB_TABLES.ko.md) |
| 6 | API reference | [API.md](./API.md) | [API.ko.md](./API.ko.md) |
| 7 | User manual | [USER_MANUAL.md](./USER_MANUAL.md) | [USER_MANUAL.ko.md](./USER_MANUAL.ko.md) |
| 8 | Deploy guide | [DEPLOY.md](./DEPLOY.md) | [DEPLOY.ko.md](./DEPLOY.ko.md) |
| 9 | Run guide | [RUN_GUIDE.md](./RUN_GUIDE.md) | [RUN_GUIDE.ko.md](./RUN_GUIDE.ko.md) |

## Design of record

The authoritative design lives in [`docs/design/`](./design): `architecture.md`, `api.md`,
`data-model.md`. These documents are derived from and kept consistent with the real source code
(`backend/`, `frontend/`, `db/`).

## Tech stack at a glance

| Service | Stack | Port |
|---|---|---|
| `frontend` | Next.js (App Router, TypeScript) + TailwindCSS + shadcn/ui, **bun 1.2+** toolchain | 3000 |
| `backend` | Python 3.10+, FastAPI + Uvicorn, Pydantic v2, SQLAlchemy 2.x | 8000 |
| `postgres` | PostgreSQL (runtime DB), driver `psycopg` v3; SQLite fallback for offline tests | 5432 |
