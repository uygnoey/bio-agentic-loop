"""Pydantic v2 request/response schemas for the public REST API."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models import LoopStep, ObjectiveStatus, RoundStatus, Verdict


def _non_empty(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} is required")
    return cleaned


def _uuid_string(value: str) -> str:
    try:
        return str(UUID(value))
    except (TypeError, ValueError) as exc:
        raise ValueError("must be a UUID string") from exc


class ObjectiveCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str
    success_criteria: str
    exclusion_scope: str | None = None
    falsification: str

    @field_validator("question")
    @classmethod
    def question_required(cls, value: str) -> str:
        return _non_empty(value, "question")

    @field_validator("success_criteria")
    @classmethod
    def success_criteria_required(cls, value: str) -> str:
        return _non_empty(value, "success_criteria")

    @field_validator("falsification")
    @classmethod
    def falsification_required(cls, value: str) -> str:
        return _non_empty(value, "falsification")

    @field_validator("exclusion_scope")
    @classmethod
    def normalize_exclusion_scope(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, use_enum_values=True, extra="forbid")


class RoundSummary(ApiModel):
    id: str
    objective_id: str
    index: int = Field(ge=1)
    status: RoundStatus
    created_at: datetime
    updated_at: datetime

    @field_validator("id", "objective_id")
    @classmethod
    def uuid_fields(cls, value: str) -> str:
        return _uuid_string(value)


class Objective(ApiModel):
    id: str
    question: str
    success_criteria: str
    exclusion_scope: str | None
    falsification: str
    status: ObjectiveStatus
    created_at: datetime
    updated_at: datetime
    rounds: list[RoundSummary]

    @field_validator("id")
    @classmethod
    def uuid_fields(cls, value: str) -> str:
        return _uuid_string(value)


class EvidenceEntry(ApiModel):
    id: str
    round_id: str
    step: LoopStep
    claim: str
    source: str
    species: str | None
    cell_line: str | None
    assay: str | None
    dataset: str | None
    confidence: float = Field(ge=0.0, le=1.0)
    contradiction: str | None
    provenance_link: str | None
    created_at: datetime
    updated_at: datetime

    @field_validator("id", "round_id")
    @classmethod
    def uuid_fields(cls, value: str) -> str:
        return _uuid_string(value)


class Hypothesis(ApiModel):
    id: str
    round_id: str
    text: str
    mechanism_sketch: str
    expected_readout: str
    validation_path: str
    falsifier: str
    novelty: float = Field(ge=0.0, le=1.0)
    plausibility: float = Field(ge=0.0, le=1.0)
    testability: float = Field(ge=0.0, le=1.0)
    confounder_risk: float = Field(ge=0.0, le=1.0)
    cost: float = Field(ge=0.0, le=1.0)
    rank_score: float
    rank: int | None = Field(default=None, ge=1, le=3)
    reject_reason: str | None
    uncertainty_note: str | None
    created_at: datetime
    updated_at: datetime

    @field_validator("id", "round_id")
    @classmethod
    def uuid_fields(cls, value: str) -> str:
        return _uuid_string(value)


class ValidationPlan(ApiModel):
    id: str
    hypothesis_id: str
    readout: str
    control: str
    method: str
    success_threshold: str
    failure_threshold: str
    created_at: datetime
    updated_at: datetime

    @field_validator("id", "hypothesis_id")
    @classmethod
    def uuid_fields(cls, value: str) -> str:
        return _uuid_string(value)


class AnalysisResult(ApiModel):
    id: str
    hypothesis_id: str
    verdict: Verdict
    interpretation: str
    failure_reason: str | None
    revised_hypothesis: str | None
    next_round_rule: str | None
    created_at: datetime
    updated_at: datetime

    @field_validator("id", "hypothesis_id")
    @classmethod
    def uuid_fields(cls, value: str) -> str:
        return _uuid_string(value)


class RoundDetail(ApiModel):
    id: str
    objective_id: str
    index: int = Field(ge=1)
    status: RoundStatus
    created_at: datetime
    updated_at: datetime
    evidence: list[EvidenceEntry]
    hypotheses: list[Hypothesis]
    plans: list[ValidationPlan]
    analysis: list[AnalysisResult]

    @field_validator("id", "objective_id")
    @classmethod
    def uuid_fields(cls, value: str) -> str:
        return _uuid_string(value)


class RankedHypotheses(ApiModel):
    top: list[Hypothesis]
    rejected: list[Hypothesis]

    @model_validator(mode="after")
    def validate_rank_split(self) -> "RankedHypotheses":
        for hypothesis in self.top:
            if hypothesis.rank is None:
                raise ValueError("top hypotheses require rank")
            if hypothesis.reject_reason is not None:
                raise ValueError("top hypotheses must not have reject_reason")
        for hypothesis in self.rejected:
            if hypothesis.rank is not None:
                raise ValueError("rejected hypotheses must not have rank")
            if not hypothesis.reject_reason or not hypothesis.reject_reason.strip():
                raise ValueError("rejected hypotheses require reject_reason")
        return self
