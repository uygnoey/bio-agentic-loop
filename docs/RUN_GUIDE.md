# Run Guide

> Language: **English** · [한국어](./RUN_GUIDE.ko.md) · [Back to index](./INDEX.md)

Local development, run, and test instructions. Source: root `README.md`, `backend/README.md`,
`frontend/README.md`, `backend/pyproject.toml`, `frontend/package.json`, `.env.example`.

## Prerequisites

| Tool | Version | For |
|---|---|---|
| Python | 3.10+ | backend |
| bun | 1.2+ | frontend (use `bun`, never npm/pnpm/yarn/node) |
| Docker + Docker Compose | recent | full-stack run (optional) |
| PostgreSQL | 16 (via Docker) | backend runtime DB (tests can use SQLite) |

No API keys are needed — the MVP runs deterministically on local fixtures at zero cost.

## Option A — full stack with docker-compose (simplest)

```bash
cp .env.example .env
docker compose up --build
```

- Frontend: `http://localhost:3000`
- Backend: `http://localhost:8000` (`GET /healthz` → `{"status":"ok"}`)

Stop and remove the volume:

```bash
docker compose down -v
```

See [DEPLOY](./DEPLOY.md) for ports, env vars, and networking details.

## Option B — run services individually

### Backend (FastAPI + Uvicorn)

From `backend/` (Python 3.10+):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Run the API (needs a Postgres reachable via DATABASE_URL)
export DATABASE_URL=postgresql+psycopg://bioml:bioml@localhost:5432/bioml
uvicorn app.main:app --reload --port 8000
```

Tables are created automatically at startup via `Base.metadata.create_all`.

If you don't have Postgres handy, the backend falls back to a local SQLite file when
`DATABASE_URL` and `TEST_DATABASE_URL` are both unset (set `SQLITE_PATH` to override; default
`bioml.db`). This is intended primarily for the test path.

### Frontend (Next.js, bun toolchain)

From `frontend/` (use `bun`, never npm/pnpm/yarn/node):

```bash
cd frontend
bun install
bun run dev          # dev server at http://localhost:3000
# or
bun run build        # production build
bun run start        # serve the production build
```

Point the client at the backend with `NEXT_PUBLIC_API_BASE` (default `http://localhost:8000`).
A `frontend/.env.example` is provided.

## DB initialization

- **Runtime** = PostgreSQL via `DATABASE_URL` (`psycopg` v3). Schema is created at startup by
  `Base.metadata.create_all` — there is no manual migration step in the MVP (Alembic is a
  documented next step).
- `db/schema.sql` is a **reference** PostgreSQL DDL for humans/DBAs; it is **not** applied at
  runtime (the ORM is the source of truth).
- **Tests** = SQLite fallback when `TEST_DATABASE_URL` is unset, so the suite is green offline.

## Tests

### Backend (pytest, offline)

```bash
cd backend
pip install -e ".[test]"     # installs pytest + httpx
pytest -q
```

With `DATABASE_URL`/`TEST_DATABASE_URL` unset, this runs fully offline against the SQLite
fallback — **no Postgres server required**. Set `TEST_DATABASE_URL` to a Postgres URL to test
against Postgres instead. Backend tests live in `backend/tests/`
(`test_backend_api.py`, `test_loop_engine.py`, `test_schemas.py`, `test_data_model.py`).

### Frontend (bun)

```bash
cd frontend
bun install
bun run typecheck    # tsc --noEmit
bun test             # structure/foundation tests in frontend/tests/
```

### Repository-level tests

```bash
# from the repo root, in your backend venv (pytest is the test extra)
pytest -q tests/
```

`tests/` holds infrastructure/acceptance checks (`test_root_infra.py`,
`test_ci_workflow.py`, `test_qa_acceptance.py`).

## Quick smoke test (API)

With the backend running:

```bash
# health
curl http://localhost:8000/healthz

# create an objective
curl -X POST http://localhost:8000/api/objectives \
  -H 'Content-Type: application/json' \
  -d '{"question":"Q","success_criteria":"SC","falsification":"How it is wrong"}'

# run a round (use the id from the previous response)
curl -X POST http://localhost:8000/api/objectives/<OBJECTIVE_ID>/rounds -d '{}'
```
