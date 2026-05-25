"""Pydantic v2 request/response schemas for the public REST API."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import LoopStep, ObjectiveStatus, RoundStatus, Verdict


def _non_empty(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} is required")
    return cleaned


class ObjectiveCreate(BaseModel):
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
    model_config = ConfigDict(from_attributes=True, use_enum_values=True)


class RoundSummary(ApiModel):
    id: str
    objective_id: str
    index: int
    status: RoundStatus
    created_at: datetime
    updated_at: datetime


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
    rank: int | None
    reject_reason: str | None
    uncertainty_note: str | None
    created_at: datetime
    updated_at: datetime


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


class RoundDetail(ApiModel):
    id: str
    objective_id: str
    index: int
    status: RoundStatus
    created_at: datetime
    updated_at: datetime
    evidence: list[EvidenceEntry]
    hypotheses: list[Hypothesis]
    plans: list[ValidationPlan]
    analysis: list[AnalysisResult]


class RankedHypotheses(ApiModel):
    top: list[Hypothesis]
    rejected: list[Hypothesis]
