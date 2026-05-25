"""SQLAlchemy 2.x ORM models for the Bio ML Agentic Loop (MVP).

Portable types only (Postgres + SQLite from one schema):
  - PK = ``Uuid`` stored as string, generated app-side via ``uuid4``.
  - Structured fields = ``JSON`` (never Postgres JSONB).
  - Timestamps = ``DateTime(timezone=True)``, UTC, ``created_at`` + ``updated_at``.
  - Enum columns = plain ``String`` validated by Python ``Enum`` (no native DB enum).

See ``docs/design/data-model.md`` and ``docs/design/api.md`` for the contract.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


# --------------------------------------------------------------------------- #
# Python Enums (validation layer; columns stay plain String for portability)
# --------------------------------------------------------------------------- #
class ObjectiveStatus(str, enum.Enum):
    draft = "draft"
    running = "running"
    done = "done"
    failed = "failed"


class RoundStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class LoopStep(str, enum.Enum):
    objective = "objective"
    evidence = "evidence"
    hypothesis = "hypothesis"
    critic_rank = "critic_rank"
    validation = "validation"
    analysis = "analysis"


class Verdict(str, enum.Enum):
    supported = "supported"
    partially_supported = "partially_supported"
    refuted = "refuted"
    needs_more = "needs_more"


# --------------------------------------------------------------------------- #
# Helpers / mixin
# --------------------------------------------------------------------------- #
def _uuid_str() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    """Common ``id`` / ``created_at`` / ``updated_at`` columns for every table."""

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid_str)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
        server_default=func.now(),
    )


# --------------------------------------------------------------------------- #
# Tables
# --------------------------------------------------------------------------- #
class Objective(TimestampMixin, Base):
    __tablename__ = "objectives"

    question: Mapped[str] = mapped_column(Text, nullable=False)
    success_criteria: Mapped[str] = mapped_column(Text, nullable=False)
    exclusion_scope: Mapped[str | None] = mapped_column(Text, nullable=True)
    falsification: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ObjectiveStatus.draft.value
    )

    rounds: Mapped[list["Round"]] = relationship(
        back_populates="objective",
        cascade="all, delete-orphan",
        order_by="Round.index",
    )


class Round(TimestampMixin, Base):
    __tablename__ = "rounds"
    __table_args__ = (
        UniqueConstraint("objective_id", "index", name="uq_rounds_objective_index"),
        Index("ix_rounds_objective_id", "objective_id"),
    )

    objective_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("objectives.id", ondelete="CASCADE"),
        nullable=False,
    )
    index: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=RoundStatus.pending.value
    )

    objective: Mapped["Objective"] = relationship(back_populates="rounds")
    evidence_entries: Mapped[list["EvidenceEntry"]] = relationship(
        back_populates="round", cascade="all, delete-orphan"
    )
    hypotheses: Mapped[list["Hypothesis"]] = relationship(
        back_populates="round", cascade="all, delete-orphan"
    )


class EvidenceEntry(TimestampMixin, Base):
    __tablename__ = "evidence_entries"
    __table_args__ = (
        Index("ix_evidence_round_id", "round_id"),
        Index("ix_evidence_round_step", "round_id", "step"),
    )

    round_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("rounds.id", ondelete="CASCADE"),
        nullable=False,
    )
    step: Mapped[str] = mapped_column(String(32), nullable=False)
    claim: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    species: Mapped[str | None] = mapped_column(String(255), nullable=True)
    cell_line: Mapped[str | None] = mapped_column(String(255), nullable=True)
    assay: Mapped[str | None] = mapped_column(String(255), nullable=True)
    dataset: Mapped[str | None] = mapped_column(String(255), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    contradiction: Mapped[str | None] = mapped_column(Text, nullable=True)
    provenance_link: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    round: Mapped["Round"] = relationship(back_populates="evidence_entries")


class Hypothesis(TimestampMixin, Base):
    __tablename__ = "hypotheses"
    __table_args__ = (Index("ix_hypotheses_round_id", "round_id"),)

    round_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("rounds.id", ondelete="CASCADE"),
        nullable=False,
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    mechanism_sketch: Mapped[str] = mapped_column(Text, nullable=False)
    expected_readout: Mapped[str] = mapped_column(Text, nullable=False)
    validation_path: Mapped[str] = mapped_column(Text, nullable=False)
    falsifier: Mapped[str] = mapped_column(Text, nullable=False)
    novelty: Mapped[float] = mapped_column(Float, nullable=False)
    plausibility: Mapped[float] = mapped_column(Float, nullable=False)
    testability: Mapped[float] = mapped_column(Float, nullable=False)
    confounder_risk: Mapped[float] = mapped_column(Float, nullable=False)
    cost: Mapped[float] = mapped_column(Float, nullable=False)
    rank_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reject_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    uncertainty_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    round: Mapped["Round"] = relationship(back_populates="hypotheses")
    validation_plans: Mapped[list["ValidationPlan"]] = relationship(
        back_populates="hypothesis", cascade="all, delete-orphan"
    )
    analysis_results: Mapped[list["AnalysisResult"]] = relationship(
        back_populates="hypothesis", cascade="all, delete-orphan"
    )


class ValidationPlan(TimestampMixin, Base):
    __tablename__ = "validation_plans"
    __table_args__ = (Index("ix_validation_plans_hypothesis_id", "hypothesis_id"),)

    hypothesis_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("hypotheses.id", ondelete="CASCADE"),
        nullable=False,
    )
    readout: Mapped[str] = mapped_column(Text, nullable=False)
    control: Mapped[str] = mapped_column(Text, nullable=False)
    method: Mapped[str] = mapped_column(Text, nullable=False)
    success_threshold: Mapped[str] = mapped_column(Text, nullable=False)
    failure_threshold: Mapped[str] = mapped_column(Text, nullable=False)

    hypothesis: Mapped["Hypothesis"] = relationship(back_populates="validation_plans")


class AnalysisResult(TimestampMixin, Base):
    __tablename__ = "analysis_results"
    __table_args__ = (Index("ix_analysis_results_hypothesis_id", "hypothesis_id"),)

    hypothesis_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("hypotheses.id", ondelete="CASCADE"),
        nullable=False,
    )
    verdict: Mapped[str] = mapped_column(String(32), nullable=False)
    interpretation: Mapped[str] = mapped_column(Text, nullable=False)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    revised_hypothesis: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_round_rule: Mapped[str | None] = mapped_column(Text, nullable=True)

    hypothesis: Mapped["Hypothesis"] = relationship(back_populates="analysis_results")
