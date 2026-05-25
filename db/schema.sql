-- Bio ML Agentic Loop (MVP) — reference DDL (PostgreSQL flavor).
-- NOT applied at runtime: `Base.metadata.create_all` (backend/app/models.py) is the
-- source of truth. This file mirrors the ORM for humans/DBAs.
--
-- Portability: UUID PKs are stored as strings (SQLAlchemy `Uuid(as_uuid=False)`);
-- on Postgres this maps to `uuid`. Enum fields are plain VARCHAR validated by Python
-- Enums (no native DB enum). No JSONB / ARRAY / Postgres-only types.

CREATE TABLE objectives (
    id               UUID PRIMARY KEY,
    question         TEXT        NOT NULL,
    success_criteria TEXT        NOT NULL,
    exclusion_scope  TEXT,
    falsification    TEXT        NOT NULL,
    status           VARCHAR(32) NOT NULL DEFAULT 'draft',  -- ObjectiveStatus
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE rounds (
    id           UUID PRIMARY KEY,
    objective_id UUID        NOT NULL REFERENCES objectives(id) ON DELETE CASCADE,
    index        INTEGER     NOT NULL,                          -- 1-based per objective
    status       VARCHAR(32) NOT NULL DEFAULT 'pending',        -- RoundStatus
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_rounds_objective_index UNIQUE (objective_id, index)
);
CREATE INDEX ix_rounds_objective_id ON rounds (objective_id);

CREATE TABLE evidence_entries (
    id              UUID PRIMARY KEY,
    round_id        UUID        NOT NULL REFERENCES rounds(id) ON DELETE CASCADE,
    step            VARCHAR(32) NOT NULL,                        -- LoopStep
    claim           TEXT        NOT NULL,
    source          TEXT        NOT NULL,
    species         VARCHAR(255),
    cell_line       VARCHAR(255),
    assay           VARCHAR(255),
    dataset         VARCHAR(255),
    confidence      DOUBLE PRECISION NOT NULL,                   -- [0,1]
    contradiction   TEXT,
    provenance_link VARCHAR(1024),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_evidence_round_id   ON evidence_entries (round_id);
CREATE INDEX ix_evidence_round_step ON evidence_entries (round_id, step);

CREATE TABLE hypotheses (
    id                UUID PRIMARY KEY,
    round_id          UUID        NOT NULL REFERENCES rounds(id) ON DELETE CASCADE,
    text              TEXT        NOT NULL,
    mechanism_sketch  TEXT        NOT NULL,
    expected_readout  TEXT        NOT NULL,
    validation_path   TEXT        NOT NULL,
    falsifier         TEXT        NOT NULL,                      -- required
    novelty           DOUBLE PRECISION NOT NULL,                 -- [0,1]
    plausibility      DOUBLE PRECISION NOT NULL,                 -- [0,1]
    testability       DOUBLE PRECISION NOT NULL,                 -- [0,1]
    confounder_risk   DOUBLE PRECISION NOT NULL,                 -- [0,1]
    cost              DOUBLE PRECISION NOT NULL,                 -- [0,1]
    rank_score        DOUBLE PRECISION NOT NULL DEFAULT 0,       -- computed
    rank              INTEGER,                                   -- 1..3 kept; null rejected
    reject_reason     TEXT,
    uncertainty_note  TEXT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_hypotheses_round_id ON hypotheses (round_id);

CREATE TABLE validation_plans (
    id                UUID PRIMARY KEY,
    hypothesis_id     UUID        NOT NULL REFERENCES hypotheses(id) ON DELETE CASCADE,
    readout           TEXT        NOT NULL,
    control           TEXT        NOT NULL,
    method            TEXT        NOT NULL,
    success_threshold TEXT        NOT NULL,
    failure_threshold TEXT        NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_validation_plans_hypothesis_id ON validation_plans (hypothesis_id);

CREATE TABLE analysis_results (
    id                 UUID PRIMARY KEY,
    hypothesis_id      UUID        NOT NULL REFERENCES hypotheses(id) ON DELETE CASCADE,
    verdict            VARCHAR(32) NOT NULL,                     -- Verdict
    interpretation     TEXT        NOT NULL,
    failure_reason     TEXT,
    revised_hypothesis TEXT,
    next_round_rule    TEXT,                                     -- feeds next round's prior_failures
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_analysis_results_hypothesis_id ON analysis_results (hypothesis_id);
