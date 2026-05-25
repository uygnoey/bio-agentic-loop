"""Closed-loop six-stage round engine."""

from __future__ import annotations

import logging
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app import models
from app.loop.providers import (
    AgentProvider,
    EvidenceDraft,
    HypothesisDraft,
    RankedHypothesis,
    StubAgentProvider,
    ValidationPlanDraft,
)

logger = logging.getLogger(__name__)


class LoopStageError(RuntimeError):
    """Raised when a loop stage fails after the failed round is persisted."""


class LoopEngine:
    def __init__(self, provider: AgentProvider | None = None) -> None:
        self.provider = provider or StubAgentProvider()

    def run_round(self, session: Session, objective: models.Objective) -> models.Round:
        """Create and synchronously run the next round for an objective."""

        return self._run_round(session, objective)

    def run_new_round(self, session: Session, objective: models.Objective) -> models.Round:
        """Create and synchronously run the next round for an objective."""

        return self._run_round(session, objective)

    def _run_round(self, session: Session, objective: models.Objective) -> models.Round:
        next_index = self._next_round_index(session, objective.id)
        round_ = models.Round(
            objective_id=objective.id,
            index=next_index,
            status=models.RoundStatus.running.value,
        )
        objective.status = models.ObjectiveStatus.running.value
        session.add_all([objective, round_])
        session.commit()
        session.refresh(round_)

        prior_failures = self._prior_failures(session, objective.id, next_index)

        try:
            self._record_objective_stage(session, round_, objective)
            evidence = self._run_evidence_stage(session, round_, objective)
            hypothesis_drafts = self._run_hypothesis_stage(
                session, round_, objective, evidence, prior_failures
            )
            ranked, hypothesis_by_key = self._run_rank_stage(
                session, round_, hypothesis_drafts, evidence
            )
            top_ranked = [item for item in ranked if item.rank is not None]
            plans = self._run_validation_stage(session, round_, top_ranked, hypothesis_by_key)
            self._run_analysis_stage(session, round_, plans, hypothesis_by_key)

            round_.status = models.RoundStatus.completed.value
            objective.status = models.ObjectiveStatus.done.value
            session.add_all([objective, round_])
            session.commit()
            session.refresh(round_)
            return round_
        except Exception as exc:
            logger.exception("Loop round %s failed", round_.id)
            session.rollback()
            failed_round = session.get(models.Round, round_.id) or round_
            failed_objective = session.get(models.Objective, objective.id) or objective
            failed_round.status = models.RoundStatus.failed.value
            failed_objective.status = models.ObjectiveStatus.failed.value
            session.add_all([failed_objective, failed_round])
            session.commit()
            raise LoopStageError(str(exc)) from exc

    def _record_objective_stage(
        self,
        session: Session,
        round_: models.Round,
        objective: models.Objective,
    ) -> None:
        self._add_ledger_entry(
            session,
            round_,
            step=models.LoopStep.objective,
            claim=f"Objective accepted: {objective.question}",
            source="user-objective",
            confidence=1.0,
        )
        self._add_ledger_entry(
            session,
            round_,
            step=models.LoopStep.objective,
            claim=f"Falsification rule: {objective.falsification}",
            source="user-objective",
            confidence=1.0,
        )
        session.commit()

    def _run_evidence_stage(
        self,
        session: Session,
        round_: models.Round,
        objective: models.Objective,
    ) -> list[EvidenceDraft]:
        ledger = list(round_.evidence_entries)
        evidence = self.provider.gather_evidence(objective, ledger)
        for draft in evidence:
            self._add_ledger_entry(
                session,
                round_,
                step=models.LoopStep.evidence,
                claim=draft.claim,
                source=draft.source,
                confidence=draft.confidence,
                species=draft.species,
                cell_line=draft.cell_line,
                assay=draft.assay,
                dataset=draft.dataset,
                contradiction=draft.contradiction,
                provenance_link=draft.provenance_link,
            )
        session.commit()
        return evidence

    def _run_hypothesis_stage(
        self,
        session: Session,
        round_: models.Round,
        objective: models.Objective,
        evidence: list[EvidenceDraft],
        prior_failures: list[str],
    ) -> list[HypothesisDraft]:
        drafts = self.provider.generate_hypotheses(objective, evidence, prior_failures)
        for draft in drafts:
            if not draft.falsifier.strip():
                raise ValueError("Hypothesis generated without a falsifier")
            session.add(
                models.Hypothesis(
                    round_id=round_.id,
                    text=draft.text,
                    mechanism_sketch=draft.mechanism_sketch,
                    expected_readout=draft.expected_readout,
                    validation_path=draft.validation_path,
                    falsifier=draft.falsifier,
                    novelty=draft.novelty,
                    plausibility=draft.plausibility,
                    testability=draft.testability,
                    confounder_risk=draft.confounder_risk,
                    cost=draft.cost,
                    rank_score=0.0,
                    uncertainty_note=draft.uncertainty_note,
                )
            )
            self._add_ledger_entry(
                session,
                round_,
                step=models.LoopStep.hypothesis,
                claim=f"Candidate hypothesis: {draft.text}",
                source="stub-provider:hypothesis",
                confidence=max(0.0, min(1.0, (draft.plausibility + draft.testability) / 2)),
            )
        session.commit()
        return drafts

    def _run_rank_stage(
        self,
        session: Session,
        round_: models.Round,
        hypothesis_drafts: list[HypothesisDraft],
        evidence: list[EvidenceDraft],
    ) -> tuple[list[RankedHypothesis], dict[str, models.Hypothesis]]:
        ranked = self.provider.critique_and_rank(hypothesis_drafts, evidence)
        assert_top_three(ranked)
        stored_hypotheses = self._hypotheses_for_round(session, round_.id)
        hypothesis_by_text = {hypothesis.text: hypothesis for hypothesis in stored_hypotheses}
        hypothesis_by_key: dict[str, models.Hypothesis] = {}

        for item in ranked:
            hypothesis = hypothesis_by_text[item.draft.text]
            hypothesis.rank_score = item.rank_score
            hypothesis.rank = item.rank
            hypothesis.reject_reason = item.reject_reason
            hypothesis_by_key[item.draft.fixture_key] = hypothesis
            label = (
                f"Rank {item.rank}"
                if item.rank is not None
                else "Rejected after critic/rank review"
            )
            self._add_ledger_entry(
                session,
                round_,
                step=models.LoopStep.critic_rank,
                claim=f"{label}: {item.draft.text} (score={item.rank_score:.4f})",
                source="stub-provider:critic-rank",
                confidence=max(0.0, min(1.0, item.rank_score)),
                contradiction=item.reject_reason,
            )
        session.commit()
        return ranked, hypothesis_by_key

    def _run_validation_stage(
        self,
        session: Session,
        round_: models.Round,
        top_ranked: list[RankedHypothesis],
        hypothesis_by_key: dict[str, models.Hypothesis],
    ) -> list[ValidationPlanDraft]:
        plans = self.provider.plan_validation(top_ranked)
        if len(plans) != len(top_ranked):
            raise ValueError("Validation planner did not return one plan per top hypothesis")

        for plan in plans:
            hypothesis = hypothesis_by_key[plan.hypothesis_key]
            session.add(
                models.ValidationPlan(
                    hypothesis_id=hypothesis.id,
                    readout=plan.readout,
                    control=plan.control,
                    method=plan.method,
                    success_threshold=plan.success_threshold,
                    failure_threshold=plan.failure_threshold,
                )
            )
            self._add_ledger_entry(
                session,
                round_,
                step=models.LoopStep.validation,
                claim=f"Validation plan for rank {hypothesis.rank}: {plan.readout}",
                source="stub-provider:validation",
                confidence=1.0,
            )
        session.commit()
        return plans

    def _run_analysis_stage(
        self,
        session: Session,
        round_: models.Round,
        plans: list[ValidationPlanDraft],
        hypothesis_by_key: dict[str, models.Hypothesis],
    ) -> None:
        analyses = self.provider.analyze(plans)
        for analysis in analyses:
            hypothesis = hypothesis_by_key[analysis.hypothesis_key]
            session.add(
                models.AnalysisResult(
                    hypothesis_id=hypothesis.id,
                    verdict=analysis.verdict.value,
                    interpretation=analysis.interpretation,
                    failure_reason=analysis.failure_reason,
                    revised_hypothesis=analysis.revised_hypothesis,
                    next_round_rule=analysis.next_round_rule,
                )
            )
            self._add_ledger_entry(
                session,
                round_,
                step=models.LoopStep.analysis,
                claim=(
                    f"Analysis verdict for rank {hypothesis.rank}: "
                    f"{analysis.verdict.value}. {analysis.interpretation}"
                ),
                source="stub-provider:analysis",
                confidence=0.85,
                contradiction=analysis.failure_reason,
            )
        session.commit()

    def _add_ledger_entry(
        self,
        session: Session,
        round_: models.Round,
        *,
        step: models.LoopStep,
        claim: str,
        source: str,
        confidence: float,
        species: str | None = None,
        cell_line: str | None = None,
        assay: str | None = None,
        dataset: str | None = None,
        contradiction: str | None = None,
        provenance_link: str | None = None,
    ) -> None:
        session.add(
            models.EvidenceEntry(
                round_id=round_.id,
                step=step.value,
                claim=claim,
                source=source,
                species=species,
                cell_line=cell_line,
                assay=assay,
                dataset=dataset,
                confidence=max(0.0, min(1.0, confidence)),
                contradiction=contradiction,
                provenance_link=provenance_link,
            )
        )

    @staticmethod
    def _next_round_index(session: Session, objective_id: str) -> int:
        current = session.scalar(
            select(func.max(models.Round.index)).where(models.Round.objective_id == objective_id)
        )
        return int(current or 0) + 1

    @staticmethod
    def _hypotheses_for_round(session: Session, round_id: str) -> list[models.Hypothesis]:
        return list(
            session.scalars(
                select(models.Hypothesis).where(models.Hypothesis.round_id == round_id)
            ).all()
        )

    @staticmethod
    def _prior_failures(session: Session, objective_id: str, before_index: int) -> list[str]:
        previous_round = session.scalar(
            select(models.Round)
            .options(
                selectinload(models.Round.hypotheses).selectinload(
                    models.Hypothesis.analysis_results
                )
            )
            .where(
                models.Round.objective_id == objective_id,
                models.Round.index < before_index,
            )
            .order_by(models.Round.index.desc())
            .limit(1)
        )
        if previous_round is None:
            return []

        failures: list[str] = []
        for hypothesis in previous_round.hypotheses:
            for result in hypothesis.analysis_results:
                if result.next_round_rule:
                    failures.append(f"next_round_rule: {result.next_round_rule}")
                if result.verdict == models.Verdict.refuted.value:
                    reason = result.failure_reason or result.interpretation
                    failures.append(f"refuted hypothesis: {hypothesis.text}; reason: {reason}")
        return failures


def assert_top_three(ranked: Sequence[RankedHypothesis]) -> None:
    ranks = sorted(item.rank for item in ranked if item.rank is not None)
    if ranks != [1, 2, 3]:
        raise ValueError("Critic/rank stage must produce exactly ranks 1, 2, and 3")
