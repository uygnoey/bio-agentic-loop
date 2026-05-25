"""Shared API query and serialization helpers."""

from __future__ import annotations

from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import models, schemas

STEP_ORDER = {step.value: index for index, step in enumerate(models.LoopStep)}


def validate_uuid(value: str, label: str) -> None:
    try:
        UUID(value)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=f"{label} not found") from exc


def get_objective_or_404(session: Session, objective_id: str) -> models.Objective:
    validate_uuid(objective_id, "Objective")
    objective = session.scalar(
        select(models.Objective)
        .options(selectinload(models.Objective.rounds))
        .where(models.Objective.id == objective_id)
    )
    if objective is None:
        raise HTTPException(status_code=404, detail="Objective not found")
    return objective


def get_round_or_404(session: Session, round_id: str) -> models.Round:
    validate_uuid(round_id, "Round")
    round_ = session.scalar(
        select(models.Round)
        .options(
            selectinload(models.Round.evidence_entries),
            selectinload(models.Round.hypotheses).selectinload(
                models.Hypothesis.validation_plans
            ),
            selectinload(models.Round.hypotheses).selectinload(
                models.Hypothesis.analysis_results
            ),
        )
        .where(models.Round.id == round_id)
    )
    if round_ is None:
        raise HTTPException(status_code=404, detail="Round not found")
    return round_


def objective_response(objective: models.Objective) -> schemas.Objective:
    objective.rounds.sort(key=lambda item: item.index)
    return schemas.Objective.model_validate(objective)


def round_detail_response(round_: models.Round) -> schemas.RoundDetail:
    hypotheses = sorted(
        round_.hypotheses,
        key=lambda item: (
            item.rank is None,
            item.rank or 999,
            -item.rank_score,
            item.created_at,
            item.id,
        ),
    )
    hypothesis_order = {hypothesis.id: index for index, hypothesis in enumerate(hypotheses)}
    plans = sorted(
        [plan for hypothesis in hypotheses for plan in hypothesis.validation_plans],
        key=lambda item: (
            hypothesis_order.get(item.hypothesis_id, 999),
            item.created_at,
            item.id,
        ),
    )
    analysis = sorted(
        [result for hypothesis in hypotheses for result in hypothesis.analysis_results],
        key=lambda item: (
            hypothesis_order.get(item.hypothesis_id, 999),
            item.created_at,
            item.id,
        ),
    )
    evidence = sorted(
        round_.evidence_entries,
        key=lambda item: (STEP_ORDER.get(item.step, 999), item.created_at, item.id),
    )
    return schemas.RoundDetail(
        id=round_.id,
        objective_id=round_.objective_id,
        index=round_.index,
        status=round_.status,
        created_at=round_.created_at,
        updated_at=round_.updated_at,
        evidence=evidence,
        hypotheses=hypotheses,
        plans=plans,
        analysis=analysis,
    )
