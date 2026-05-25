# Database Table Definitions

> Language: **English** · [한국어](./DB_TABLES.ko.md) · [Back to index](./INDEX.md)

Source of truth: `backend/app/models.py` (SQLAlchemy 2.x), mirrored by `db/schema.sql`
(PostgreSQL reference DDL). Schema is created at startup via `Base.metadata.create_all`.

## Conventions

- **PK** = `Uuid(as_uuid=False)` — UUID stored as a string, generated app-side via `uuid4`. On
  PostgreSQL this maps to `uuid`.
- **Timestamps** = `DateTime(timezone=True)` (Postgres `TIMESTAMPTZ`), UTC; every table has
  `created_at` and `updated_at` with server default `now()`.
- **Enums** = plain `String(32)` columns validated by Python `Enum`s (no native DB enum).
- **Floats** in `[0,1]` (Postgres `DOUBLE PRECISION`).
- No JSONB / ARRAY / Postgres-only types — one schema runs on Postgres and SQLite.

Enum values:

| Enum | Values |
|---|---|
| `ObjectiveStatus` | `draft`, `running`, `done`, `failed` |
| `RoundStatus` | `pending`, `running`, `completed`, `failed` |
| `LoopStep` | `objective`, `evidence`, `hypothesis`, `critic_rank`, `validation`, `analysis` |
| `Verdict` | `supported`, `partially_supported`, `refuted`, `needs_more` |

---

## `objectives`

| Column | Type | Null | Key | Default | Description |
|---|---|---|---|---|---|
| id | UUID (str) | NO | PK | `uuid4()` | Primary key |
| question | TEXT | NO | | | Research question (validated non-empty) |
| success_criteria | TEXT | NO | | | What a useful candidate set looks like (non-empty) |
| exclusion_scope | TEXT | YES | | NULL | Optional out-of-scope targets/species/assays |
| falsification | TEXT | NO | | | **Required** falsification rule (non-empty) |
| status | VARCHAR(32) | NO | | `draft` | `ObjectiveStatus` |
| created_at | TIMESTAMPTZ | NO | | `now()` | |
| updated_at | TIMESTAMPTZ | NO | | `now()` | Updated on change |

---

## `rounds`

| Column | Type | Null | Key | Default | Description |
|---|---|---|---|---|---|
| id | UUID (str) | NO | PK | `uuid4()` | Primary key |
| objective_id | UUID (str) | NO | FK → `objectives.id` | | `ON DELETE CASCADE` |
| index | INTEGER | NO | | | 1-based, sequential per objective |
| status | VARCHAR(32) | NO | | `pending` | `RoundStatus` |
| created_at | TIMESTAMPTZ | NO | | `now()` | |
| updated_at | TIMESTAMPTZ | NO | | `now()` | |

**Constraints / indexes:** unique `uq_rounds_objective_index (objective_id, index)`; index
`ix_rounds_objective_id (objective_id)`.

---

## `evidence_entries` (Evidence Ledger core)

| Column | Type | Null | Key | Default | Description |
|---|---|---|---|---|---|
| id | UUID (str) | NO | PK | `uuid4()` | Primary key |
| round_id | UUID (str) | NO | FK → `rounds.id` | | `ON DELETE CASCADE` |
| step | VARCHAR(32) | NO | | | `LoopStep` — which stage produced this entry |
| claim | TEXT | NO | | | Claim-level statement (not a prose summary) |
| source | TEXT | NO | | | Source label (e.g. `user-objective`, `stub-provider:*`) |
| species | VARCHAR(255) | YES | | NULL | Optional |
| cell_line | VARCHAR(255) | YES | | NULL | Optional |
| assay | VARCHAR(255) | YES | | NULL | Optional |
| dataset | VARCHAR(255) | YES | | NULL | Optional |
| confidence | DOUBLE PRECISION | NO | | | `[0,1]` corpus signal (clamped) |
| contradiction | TEXT | YES | | NULL | Contradictory evidence captured separately |
| provenance_link | VARCHAR(1024) | YES | | NULL | Optional link |
| created_at | TIMESTAMPTZ | NO | | `now()` | |
| updated_at | TIMESTAMPTZ | NO | | `now()` | |

**Indexes:** `ix_evidence_round_id (round_id)`; composite `ix_evidence_round_step (round_id,
step)` for the ledger `step` filter.

Rule: the same target with differing species/cell_line/assay is a **separate entry**.

---

## `hypotheses`

| Column | Type | Null | Key | Default | Description |
|---|---|---|---|---|---|
| id | UUID (str) | NO | PK | `uuid4()` | Primary key |
| round_id | UUID (str) | NO | FK → `rounds.id` | | `ON DELETE CASCADE` |
| text | TEXT | NO | | | Candidate hypothesis statement |
| mechanism_sketch | TEXT | NO | | | Proposed mechanism |
| expected_readout | TEXT | NO | | | Expected experimental readout |
| validation_path | TEXT | NO | | | How it would be validated |
| falsifier | TEXT | NO | | | **Required**; how the candidate is judged wrong |
| novelty | DOUBLE PRECISION | NO | | | `[0,1]` |
| plausibility | DOUBLE PRECISION | NO | | | `[0,1]` |
| testability | DOUBLE PRECISION | NO | | | `[0,1]` |
| confounder_risk | DOUBLE PRECISION | NO | | | `[0,1]` |
| cost | DOUBLE PRECISION | NO | | | `[0,1]` |
| rank_score | DOUBLE PRECISION | NO | | `0` | Computed (weights below) |
| rank | INTEGER | YES | | NULL | `1..3` for kept; NULL if rejected |
| reject_reason | TEXT | YES | | NULL | Set for rejected (non-top) candidates |
| uncertainty_note | TEXT | YES | | NULL | Optional |
| created_at | TIMESTAMPTZ | NO | | `now()` | |
| updated_at | TIMESTAMPTZ | NO | | `now()` | |

**Index:** `ix_hypotheses_round_id (round_id)`.

**Rank formula (named constants in code; literature count is NOT a term):**

```
rank_score = 0.30*novelty + 0.30*testability + 0.25*plausibility
             - 0.10*confounder_risk - 0.05*cost
```

Top 3 by `rank_score` get `rank` 1–3; the rest get a `reject_reason`.

---

## `validation_plans`

| Column | Type | Null | Key | Default | Description |
|---|---|---|---|---|---|
| id | UUID (str) | NO | PK | `uuid4()` | Primary key |
| hypothesis_id | UUID (str) | NO | FK → `hypotheses.id` | | `ON DELETE CASCADE` |
| readout | TEXT | NO | | | Measured readout |
| control | TEXT | NO | | | Control condition |
| method | TEXT | NO | | | Method/assay |
| success_threshold | TEXT | NO | | | Pass condition |
| failure_threshold | TEXT | NO | | | Fail condition |
| created_at | TIMESTAMPTZ | NO | | `now()` | |
| updated_at | TIMESTAMPTZ | NO | | `now()` | |

**Index:** `ix_validation_plans_hypothesis_id (hypothesis_id)`.

---

## `analysis_results`

| Column | Type | Null | Key | Default | Description |
|---|---|---|---|---|---|
| id | UUID (str) | NO | PK | `uuid4()` | Primary key |
| hypothesis_id | UUID (str) | NO | FK → `hypotheses.id` | | `ON DELETE CASCADE` |
| verdict | VARCHAR(32) | NO | | | `Verdict` |
| interpretation | TEXT | NO | | | Plain-language interpretation |
| failure_reason | TEXT | YES | | NULL | Optional |
| revised_hypothesis | TEXT | YES | | NULL | Optional revised candidate |
| next_round_rule | TEXT | YES | | NULL | Feeds next round's `prior_failures` (closed loop) |
| created_at | TIMESTAMPTZ | NO | | `now()` | |
| updated_at | TIMESTAMPTZ | NO | | `now()` | |

**Index:** `ix_analysis_results_hypothesis_id (hypothesis_id)`.

---

## Closed-loop data path

`analysis_results.next_round_rule` (round N) plus round-N hypotheses with `verdict = refuted`
are read by `LoopEngine` when creating round N+1 and passed to
`generate_hypotheses(..., prior_failures=...)`. This persisted backbone makes round 2's
candidate set differ from round 1's.
