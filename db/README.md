# Database — Bio ML Agentic Loop (MVP)

Authoritative schema lives in the SQLAlchemy ORM (`backend/app/models.py`); this
directory mirrors the DDL for reference and documents indexes. The contract is
defined in `docs/design/data-model.md` and `docs/design/api.md`.

## Engine selection (`backend/app/db.py`)

URL resolution order:

1. `DATABASE_URL` — runtime PostgreSQL. Plain `postgres://` / `postgresql://`
   URLs are auto-rewritten to `postgresql+psycopg://` (psycopg v3).
2. `TEST_DATABASE_URL` — test Postgres if provided.
3. SQLite fallback — used when neither env var is set (offline test path).
   On-disk file `bioml.db` by default; override with `SQLITE_PATH`
   (`:memory:` for in-memory single-process tests).

No plaintext secrets: the connection string comes only from env vars.

## Schema init

```python
from app.db import create_all
create_all()   # Base.metadata.create_all (Alembic = next step)
```

`backend/app/main.py` calls this on startup. Tests can call `create_all()` /
`drop_all()` against the SQLite fallback.

## Clean SQLite schema per test (backend pytest gate)

The offline backend suite (`cd backend && pytest -q`) builds a **fresh, isolated
schema for every test** so cases never leak state. The DB-layer contract the
suite relies on:

- Each test fixture creates its own engine over `sqlite:///:memory:` and calls
  `Base.metadata.create_all(bind=engine)` to materialize the full schema below,
  then `drop_all` + `engine.dispose()` on teardown. In-memory + `StaticPool`
  (set automatically in `create_db_engine` for `:memory:`) keeps one shared DB
  across the request threadpool while remaining unique per test.
- No `DATABASE_URL` / `TEST_DATABASE_URL` is set in the offline path, so the
  engine resolves to SQLite with **zero external dependencies** (no Postgres, no
  network, no API keys).
- The ORM (`backend/app/models.py`) is the single source of truth; this `db/`
  directory is the human-readable mirror. `schema.sql` and the table below must
  stay byte-for-byte consistent with the ORM so a SQLite DB seeded from either
  path is identical.

### Index ↔ test-query map

The indexes are not cosmetic — they back the exact query paths the API
integration tests exercise:

| test query path | SQL predicate | backing index |
|---|---|---|
| `GET /rounds/{id}/ledger` (+ `?step=`) | `WHERE round_id = ? [AND step = ?]` | `ix_evidence_round_id`, `ix_evidence_round_step (round_id, step)` |
| `GET /rounds/{id}/hypotheses` | `WHERE round_id = ?` then rank/rank_score order | `ix_hypotheses_round_id` |
| round lookup / list under an objective | `WHERE objective_id = ?` | `ix_rounds_objective_id` |
| validation / analysis fetch by hypothesis | `WHERE hypothesis_id = ?` | `ix_validation_plans_hypothesis_id`, `ix_analysis_results_hypothesis_id` |

SQLite honors all of the above `CREATE INDEX` statements identically to Postgres,
so the same schema validates the determinism, closed-loop, and ledger/hypotheses
query tests with no dialect-specific branches.

## Portability rules

- PK = `Uuid(as_uuid=False)` (UUID stored as string, generated app-side via `uuid4`).
- Structured fields = `JSON` (never Postgres JSONB). *(None used yet; reserved.)*
- Timestamps = `DateTime(timezone=True)`, UTC; `created_at` + `updated_at` everywhere.
- Enum columns = plain `String` validated by Python `Enum` (no native DB enum).
- No Postgres-only types — one schema runs on both Postgres and SQLite.

## Tables & indexes

| table | PK | FKs (ondelete) | indexes |
|---|---|---|---|
| `objectives` | `id` | — | — |
| `rounds` | `id` | `objective_id → objectives.id (CASCADE)` | `ix_rounds_objective_id`; unique `(objective_id, index)` |
| `evidence_entries` | `id` | `round_id → rounds.id (CASCADE)` | `ix_evidence_round_id`; `ix_evidence_round_step (round_id, step)` |
| `hypotheses` | `id` | `round_id → rounds.id (CASCADE)` | `ix_hypotheses_round_id` |
| `validation_plans` | `id` | `hypothesis_id → hypotheses.id (CASCADE)` | `ix_validation_plans_hypothesis_id` |
| `analysis_results` | `id` | `hypothesis_id → hypotheses.id (CASCADE)` | `ix_analysis_results_hypothesis_id` |

Deleting an objective cascades to rounds and all their children (ORM
`cascade="all, delete-orphan"` + FK `ondelete="CASCADE"` where supported).

## Enum value sets

- `ObjectiveStatus`: `draft | running | done | failed` (default `draft`)
- `RoundStatus`: `pending | running | completed | failed` (default `pending`)
- `LoopStep`: `objective | evidence | hypothesis | critic_rank | validation | analysis`
- `Verdict`: `supported | partially_supported | refuted | needs_more`

## Reference DDL

`schema.sql` is a PostgreSQL-flavored reference dump for humans/DBAs. It is **not**
applied at runtime — `Base.metadata.create_all` is the source of truth. SQLite
omits `ondelete`/some constraint enforcement; the ORM cascade covers deletes there.
