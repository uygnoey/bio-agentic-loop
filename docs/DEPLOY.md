# Deploy Guide

> Language: **English** · [한국어](./DEPLOY.ko.md) · [Back to index](./INDEX.md)

How to deploy/run the full stack. Source: `docker-compose.yml`, `.env.example`,
`backend/Dockerfile`, `frontend/Dockerfile`, `.github/workflows/ci.yml`.

## Services and ports

| Service | Image / build | Host port | Container command |
|---|---|---|---|
| `postgres` | `postgres:16-alpine` | 5432 | (default) |
| `backend` | build `./backend` (`python:3.12-slim`) | 8000 | `uvicorn app.main:app --host 0.0.0.0 --port 8000` |
| `frontend` | build `./frontend` (`oven/bun:1.2`) | 3000 | `bun run start` |

`backend` waits for `postgres` to be healthy (`pg_isready`); `frontend` depends on `backend`.
A named volume `postgres_data` persists the database.

## Environment variables

Copy `.env.example` to `.env` (placeholders are fine — there are **no real secrets**, no API
keys, zero cost):

```bash
cp .env.example .env
```

| Variable | Default | Used by | Purpose |
|---|---|---|---|
| `POSTGRES_USER` | `bioml` | postgres | DB user |
| `POSTGRES_PASSWORD` | `bioml` | postgres | DB password |
| `POSTGRES_DB` | `bioml` | postgres | DB name |
| `DATABASE_URL` | `postgresql+psycopg://bioml:bioml@localhost:5432/bioml` | backend (host runs) | SQLAlchemy connection (psycopg v3) |
| `TEST_DATABASE_URL` | unset | backend tests | If set, tests use this Postgres; unset ⇒ SQLite fallback |
| `NEXT_PUBLIC_API_BASE` | `http://localhost:8000` | frontend | Browser-facing backend base URL |
| `CORS_ALLOW_ORIGINS` | `http://localhost:3000` | backend | Allowed CORS origins (comma-separated) |

> **Important — host vs compose networking.** Inside the compose network the backend reaches
> Postgres at host `postgres` (the service name). The compose `backend` service builds its
> container `DATABASE_URL` from `POSTGRES_*` as
> `postgresql+psycopg://...@postgres:5432/...`, **not** from the `.env` `DATABASE_URL` (which
> points at `localhost` for host-run backend commands). `NEXT_PUBLIC_API_BASE` must be reachable
> from the user's **browser** — i.e. the host-published backend port, not the compose-internal
> hostname.

No LLM/provider API key exists or is needed (deterministic `StubAgentProvider` + local
fixtures).

## Deploy with docker-compose

```bash
cp .env.example .env          # placeholders are fine
docker compose up --build
```

Then open:

- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000` (health check: `GET /healthz` → `{"status":"ok"}`)

Tear down (including the Postgres volume):

```bash
docker compose down -v
```

## What happens on startup

1. `postgres` starts and becomes healthy.
2. `backend` starts; on FastAPI startup `Base.metadata.create_all` creates all tables in the
   Postgres DB (no Alembic migration step — that is a documented next step).
3. `frontend` builds with `NEXT_PUBLIC_API_BASE` baked in (`bun run build`) and serves with
   `bun run start`.

## Image build details

- **Backend** (`backend/Dockerfile`): `python:3.12-slim`, installs `requirements.txt`
  (fastapi, uvicorn[standard], pydantic, sqlalchemy, psycopg[binary]), copies source, runs
  uvicorn on port 8000.
- **Frontend** (`frontend/Dockerfile`): `oven/bun:1.2`, takes `NEXT_PUBLIC_API_BASE` as a build
  arg, runs `bun install` then `bun run build`, serves with `bun run start` on port 3000.

## CI / verification

`.github/workflows/ci.yml` runs on push, pull request, and manual dispatch:

1. **Backend pytest (offline SQLite)** — sets `SQLITE_PATH=":memory:"`, installs
   `backend` with the `test` extra, unsets `DATABASE_URL`/`TEST_DATABASE_URL`, and runs
   `pytest -q` from `backend/`. This is the primary gate and needs no Postgres server.
2. **Frontend type and structure checks** — after the backend gate, sets up bun 1.2, runs
   `bun install`, `bun run typecheck`, and `bun test` from `frontend/`.

No API keys, external biology databases, Postgres server, or local installs are required for
the CI path.

## Production notes / next steps

- **Alembic migrations** replace `Base.metadata.create_all` (next step).
- Manage Postgres credentials via your platform's secret store; never commit real secrets.
- Set `NEXT_PUBLIC_API_BASE` and `CORS_ALLOW_ORIGINS` to the real public origins of each
  service when deploying beyond localhost.
