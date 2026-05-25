# Backend — Bio ML Agentic Loop (MVP)

Python 3.10+ · FastAPI + Uvicorn · Pydantic v2 · SQLAlchemy 2.x. REST API plus the
deterministic 6-stage `LoopEngine`. Contract: `docs/design/api.md`,
`docs/design/data-model.md`, `docs/design/architecture.md`.

## Setup

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Run the API

The runtime DB is **PostgreSQL** via `DATABASE_URL` (driver `psycopg` v3). Start Postgres (e.g.
`docker compose up postgres` from the repo root) and then:

```bash
export DATABASE_URL=postgresql+psycopg://bioml:bioml@localhost:5432/bioml
export CORS_ALLOW_ORIGINS=http://localhost:3000      # frontend origin
uvicorn app.main:app --reload --port 8000
```

- Schema is created at startup via `Base.metadata.create_all` (Alembic = next step).
- Health check: `GET /healthz` → `{"status": "ok"}`.
- API base path: `/api` (see `docs/design/api.md`).

## Tests (offline, no Postgres required)

When `TEST_DATABASE_URL` is unset the suite uses a **SQLite fallback** — the ORM uses
DB-portable types only, so the same schema runs on SQLite and Postgres. Do **not** start a
Postgres server to run tests:

```bash
cd backend
pip install -e ".[test]"
pytest -q
```

To run against Postgres instead, set `TEST_DATABASE_URL` to a Postgres URL before invoking
`pytest`.

## Environment variables

| Var | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | Runtime Postgres connection | `postgresql+psycopg://bioml:bioml@localhost:5432/bioml` |
| `TEST_DATABASE_URL` | If set, tests use this Postgres URL; else SQLite fallback | _(unset → SQLite)_ |
| `CORS_ALLOW_ORIGINS` | Allowed CORS origin(s), comma-separated | `http://localhost:3000` |

No LLM/provider API keys: the MVP uses the deterministic `StubAgentProvider` over a local
fixture corpus, so it runs at zero cost.

## Layout

```
app/
  main.py        FastAPI app, routers, CORS, startup create_all, GET /healthz
  db.py          engine/session/Base; DATABASE_URL → Postgres, SQLite test fallback
  models.py      SQLAlchemy ORM (portable types only)
  schemas.py     Pydantic v2 request/response models
  api/           routers: objectives, rounds, ledger
  loop/
    engine.py    LoopEngine.run_round() — 6 stages in order
    providers.py AgentProvider Protocol + deterministic StubAgentProvider
  fixtures/      corpus.json, assay_results.json
tests/           pytest suite (SQLite offline gate)
```
