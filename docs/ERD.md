# Entity-Relationship Diagram

> Language: **English** · [한국어](./ERD.ko.md) · [Back to index](./INDEX.md)

Derived from `backend/app/models.py` and `db/schema.sql`. Every table shares a common mixin:
`id` (UUID string PK), `created_at`, `updated_at` (`DateTime(timezone=True)`, UTC).

```mermaid
erDiagram
    OBJECTIVES ||--o{ ROUNDS : "has"
    ROUNDS ||--o{ EVIDENCE_ENTRIES : "records"
    ROUNDS ||--o{ HYPOTHESES : "produces"
    HYPOTHESES ||--o{ VALIDATION_PLANS : "planned by"
    HYPOTHESES ||--o{ ANALYSIS_RESULTS : "judged by"

    OBJECTIVES {
        uuid   id PK
        text   question "NOT NULL"
        text   success_criteria "NOT NULL"
        text   exclusion_scope "NULL"
        text   falsification "NOT NULL"
        string status "draft|running|done|failed"
        datetime created_at
        datetime updated_at
    }

    ROUNDS {
        uuid    id PK
        uuid    objective_id FK "NOT NULL"
        int     index "1-based per objective"
        string  status "pending|running|completed|failed"
        datetime created_at
        datetime updated_at
    }

    EVIDENCE_ENTRIES {
        uuid   id PK
        uuid   round_id FK "NOT NULL"
        string step "objective|evidence|hypothesis|critic_rank|validation|analysis"
        text   claim "NOT NULL"
        text   source "NOT NULL"
        string species "NULL"
        string cell_line "NULL"
        string assay "NULL"
        string dataset "NULL"
        float  confidence "[0,1] NOT NULL"
        text   contradiction "NULL"
        string provenance_link "NULL"
        datetime created_at
        datetime updated_at
    }

    HYPOTHESES {
        uuid   id PK
        uuid   round_id FK "NOT NULL"
        text   text "NOT NULL"
        text   mechanism_sketch "NOT NULL"
        text   expected_readout "NOT NULL"
        text   validation_path "NOT NULL"
        text   falsifier "NOT NULL (required)"
        float  novelty "[0,1]"
        float  plausibility "[0,1]"
        float  testability "[0,1]"
        float  confounder_risk "[0,1]"
        float  cost "[0,1]"
        float  rank_score "computed, default 0"
        int    rank "1..3 kept; NULL rejected"
        text   reject_reason "NULL"
        text   uncertainty_note "NULL"
        datetime created_at
        datetime updated_at
    }

    VALIDATION_PLANS {
        uuid   id PK
        uuid   hypothesis_id FK "NOT NULL"
        text   readout "NOT NULL"
        text   control "NOT NULL"
        text   method "NOT NULL"
        text   success_threshold "NOT NULL"
        text   failure_threshold "NOT NULL"
        datetime created_at
        datetime updated_at
    }

    ANALYSIS_RESULTS {
        uuid   id PK
        uuid   hypothesis_id FK "NOT NULL"
        string verdict "supported|partially_supported|refuted|needs_more"
        text   interpretation "NOT NULL"
        text   failure_reason "NULL"
        text   revised_hypothesis "NULL"
        text   next_round_rule "NULL (feeds next round)"
        datetime created_at
        datetime updated_at
    }
```

## Relationship notes

- `objectives (1) ──< rounds (N)` — `rounds.objective_id` FK, `ON DELETE CASCADE`. Unique
  `(objective_id, index)`; `index` is 1-based and sequential per objective.
- `rounds (1) ──< evidence_entries (N)` — every stage appends to the Evidence Ledger.
- `rounds (1) ──< hypotheses (N)` — ≥5 candidate hypotheses per completed round.
- `hypotheses (1) ──< validation_plans (N)` — in practice 0..1 (one plan per top-3 hypothesis);
  the FK allows N.
- `hypotheses (1) ──< analysis_results (N)` — in practice 0..1 (one analysis per top-3
  hypothesis); the FK allows N.
- Deleting an objective cascades to its rounds and all their children (ORM cascade + FK
  `ondelete=CASCADE`).
- The closed loop is data-driven: `analysis_results.next_round_rule` + refuted hypotheses from
  round N feed the hypothesis stage of round N+1.

See [DB_TABLES](./DB_TABLES.md) for full column-level definitions, indexes, and constraints.
