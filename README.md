# Bio ML Agentic Loop — MVP

A web application that runs and observes a **closed 6-stage agentic loop** for biology
research:

```
Objective → Evidence → Hypothesis → Critic/Rank → Validation Plan → Analysis/Update
```

You enter a Research Objective; the system runs **one round** of the loop and records every
stage output in a central **Evidence Ledger**. Each round's analysis emits a `next_round_rule`
that changes candidate generation in the next round — proving a closed loop.

Structure is generalized only from AI Co-Scientist (arXiv:2502.18864) and Robin
(arXiv:2505.13400). It asserts **no** disease/drug/pathway conclusions.

---

## Interpretation boundary (read this first)

- The agent is a **candidate-hypothesis engine**. Its outputs are **falsifiable candidate
  hypotheses, NOT biological evidence.**
- Every hypothesis carries a **`falsifier`** — an explicit statement of *how we would judge it
  wrong*. A hypothesis with an empty falsifier is treated as a validation failure.
- The MVP does **not** connect to any external biology database. It runs entirely on a local
  **fixed-fixture corpus** (`backend/app/fixtures/`) and a **deterministic
  `StubAgentProvider`** — same input, same output (seeded).
- Therefore it needs **no API keys** and **runs at zero cost**, end to end.

The UI and data model surface this boundary at all times.

---

## Architecture (3 services)

| Service | Stack | Port |
|---|---|---|
| `frontend` | Next.js (App Router, TypeScript) + TailwindCSS + shadcn/ui, **bun** toolchain | 3000 |
| `backend`  | Python 3.10+, FastAPI + Uvicorn, Pydantic v2, SQLAlchemy 2.x | 8000 |
| `postgres` | PostgreSQL (runtime DB); driver `psycopg` v3 | 5432 |

The frontend calls the backend REST API (base `NEXT_PUBLIC_API_BASE`, default
`http://localhost:8000`); the backend talks to Postgres via `DATABASE_URL`. See
`docs/design/architecture.md`, `docs/design/api.md`, and `docs/design/data-model.md` for the
full contract.

---

## Run the whole stack (docker-compose)

```bash
cp .env.example .env          # placeholders are fine; no real secrets needed
docker compose up --build
```

Then open:
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000  (health check: `GET /healthz` → `{"status":"ok"}`)

Stop and remove containers + the Postgres volume:

```bash
docker compose down -v
```

> Inside the compose network the backend reaches Postgres at host **`postgres`** (the service
> name). The compose backend service builds its container `DATABASE_URL` from `POSTGRES_*`
> with `@postgres:5432`; the `.env.example` `DATABASE_URL` remains `@localhost:5432` for
> local, non-docker backend commands.

---

## Backend — run & test individually

From `backend/` (Python 3.10+):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Run the API (needs a Postgres reachable via DATABASE_URL)
export DATABASE_URL=postgresql+psycopg://bioml:bioml@localhost:5432/bioml
uvicorn app.main:app --reload --port 8000
```

For backend tests, install the test extra as well:

```bash
cd backend
pip install -e ".[test]"
```

**Tests run fully offline — no Postgres server required.** When `TEST_DATABASE_URL` is unset,
the backend uses a **SQLite fallback** (the ORM uses DB-portable types only), so:

```bash
cd backend
pytest -q
```

is green with no database server running. (Set `TEST_DATABASE_URL` to a Postgres URL to test
against Postgres instead.)

See `backend/README.md` for more.

---

## Frontend — run & test individually (bun)

The frontend uses the **bun** toolchain (1.2+). Use `bun`, never npm/pnpm/yarn/node:

```bash
cd frontend
bun install
bun run dev          # dev server at http://localhost:3000
# or
bun run build        # production build
bun test             # test suite
```

Point the client at the backend with `NEXT_PUBLIC_API_BASE` (default `http://localhost:8000`).
See `frontend/README.md` for more.

## CI gates

The GitHub Actions workflow at `.github/workflows/ci.yml` keeps the backend as the primary
offline gate:

- **Backend:** installs `backend` with the `test` extra and runs `pytest -q` from
  `backend/` with `DATABASE_URL` and `TEST_DATABASE_URL` unset, forcing the SQLite fallback.
- **Frontend:** after the backend gate passes, uses bun (`bun install`, `bun run typecheck`,
  `bun test`) for the TypeScript and structure checks documented in the frontend contract.

No API keys, external biology databases, Postgres server, or local agent-run installs are
required for the CI test path.

---

## Database

- **Runtime = PostgreSQL** (via `DATABASE_URL`, `psycopg` v3 driver). Brought up by
  docker-compose.
- **Automated tests = SQLite fallback** when `TEST_DATABASE_URL` is unset, so the test gate is
  green offline with no DB server.
- Schema is initialized at startup via `Base.metadata.create_all` (Alembic migrations are a
  documented next step). The ORM uses DB-portable types only (Uuid string PK, `JSON`,
  `DateTime(timezone=True)`, `String` + Python `Enum`) so one schema runs on both engines.

---

## Out of scope / next steps

These are intentionally **not** in the MVP:

- **Real LLM provider** — only the `AgentProvider` interface + a deterministic
  `StubAgentProvider` ship. A real `LLMAgentProvider` is an interface-only TODO.
- **External biology databases** — PubMed / GEO / TCGA / ChEMBL, etc. The MVP uses a local
  fixed-fixture corpus only.
- **Authentication & multi-tenancy.**
- **Automated wet-lab execution** and **real-time collaboration.**
- **Alembic migrations** — the MVP uses `Base.metadata.create_all`; Alembic is the next step.
