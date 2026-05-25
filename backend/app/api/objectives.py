"""Objective endpoints."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import models, schemas
from app.api.common import get_objective_or_404, get_round_or_404, objective_response, round_detail_response
from app.db import get_session
from app.loop.engine import LoopEngine, LoopStageError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/objectives", tags=["objectives"])
loop_engine = LoopEngine()


@router.post("", response_model=schemas.Objective, status_code=status.HTTP_201_CREATED)
def create_objective(
    payload: schemas.ObjectiveCreate,
    session: Session = Depends(get_session),
) -> schemas.Objective:
    objective = models.Objective(
        question=payload.question,
        success_criteria=payload.success_criteria,
        exclusion_scope=payload.exclusion_scope,
        falsification=payload.falsification,
        status=models.ObjectiveStatus.draft.value,
    )
    session.add(objective)
    session.commit()
    session.refresh(objective)
    return objective_response(objective)


@router.get("", response_model=list[schemas.Objective])
def list_objectives(session: Session = Depends(get_session)) -> list[schemas.Objective]:
    objectives = list(
        session.scalars(
            select(models.Objective)
            .options(selectinload(models.Objective.rounds))
            .order_by(models.Objective.created_at.desc(), models.Objective.id)
        ).all()
    )
    return [objective_response(objective) for objective in objectives]


@router.get("/{objective_id}", response_model=schemas.Objective)
def get_objective(
    objective_id: str,
    session: Session = Depends(get_session),
) -> schemas.Objective:
    return objective_response(get_objective_or_404(session, objective_id))


@router.post(
    "/{objective_id}/rounds",
    response_model=schemas.RoundDetail,
    status_code=status.HTTP_201_CREATED,
)
def run_round(
    objective_id: str,
    session: Session = Depends(get_session),
) -> schemas.RoundDetail:
    objective = get_objective_or_404(session, objective_id)
    try:
        round_ = loop_engine.run_new_round(session, objective)
    except LoopStageError as exc:
        logger.exception("Synchronous loop run failed for objective %s", objective_id)
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return round_detail_response(get_round_or_404(session, round_.id))
