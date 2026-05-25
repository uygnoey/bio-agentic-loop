"""Round detail, ledger, and hypothesis endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.api.common import get_round_or_404, round_detail_response
from app.db import get_session

router = APIRouter(prefix="/api/rounds", tags=["rounds"])


@router.get("/{round_id}", response_model=schemas.RoundDetail)
def get_round(
    round_id: str,
    session: Session = Depends(get_session),
) -> schemas.RoundDetail:
    return round_detail_response(get_round_or_404(session, round_id))


@router.get("/{round_id}/ledger", response_model=list[schemas.EvidenceEntry])
def get_round_ledger(
    round_id: str,
    step: str | None = None,
    session: Session = Depends(get_session),
) -> list[schemas.EvidenceEntry]:
    round_ = get_round_or_404(session, round_id)
    step_value: str | None = None
    if step is not None:
        try:
            step_value = models.LoopStep(step).value
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid step: {step}") from exc

    statement = select(models.EvidenceEntry).where(models.EvidenceEntry.round_id == round_.id)
    if step_value is not None:
        statement = statement.where(models.EvidenceEntry.step == step_value)
    entries = session.scalars(
        statement.order_by(models.EvidenceEntry.created_at, models.EvidenceEntry.id)
    ).all()
    return [schemas.EvidenceEntry.model_validate(entry) for entry in entries]


@router.get("/{round_id}/hypotheses", response_model=schemas.RankedHypotheses)
def get_round_hypotheses(
    round_id: str,
    session: Session = Depends(get_session),
) -> schemas.RankedHypotheses:
    round_ = get_round_or_404(session, round_id)
    hypotheses = list(
        session.scalars(
            select(models.Hypothesis)
            .where(models.Hypothesis.round_id == round_.id)
            .order_by(
                models.Hypothesis.rank.is_(None),
                models.Hypothesis.rank,
                models.Hypothesis.rank_score.desc(),
                models.Hypothesis.created_at,
            )
        ).all()
    )
    top = [hypothesis for hypothesis in hypotheses if hypothesis.rank is not None]
    rejected = [hypothesis for hypothesis in hypotheses if hypothesis.rank is None]
    return schemas.RankedHypotheses(top=top, rejected=rejected)
