from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app import db, models  # noqa: E402
from app.loop.engine import LoopEngine, LoopStageError  # noqa: E402
from app.loop.providers import (  # noqa: E402
    AnalysisDraft,
    EvidenceDraft,
    HypothesisDraft,
    RankedHypothesis,
    RANK_WEIGHTS,
    StubAgentProvider,
    ValidationPlanDraft,
)


EXPECTED_STAGE_ORDER = [
    models.LoopStep.objective.value,
    models.LoopStep.evidence.value,
    models.LoopStep.hypothesis.value,
    models.LoopStep.critic_rank.value,
    models.LoopStep.validation.value,
    models.LoopStep.analysis.value,
]


@pytest.fixture()
def sqlite_engine():
    engine = db.create_db_engine("sqlite:///:memory:")
    db.Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        db.Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def session(sqlite_engine):
    session_factory = sessionmaker(
        bind=sqlite_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=Session,
    )
    with session_factory() as session:
        yield session
        session.rollback()


def fixture_objective(**overrides: Any) -> models.Objective:
    values = {
        "question": (
            "Identify falsifiable candidate mechanisms that could explain a "
            "differential response in the local fixture assay."
        ),
        "success_criteria": (
            "Produce ranked candidate hypotheses with measurable readouts, "
            "validation plans, and an update rule for the next round."
        ),
        "exclusion_scope": (
            "Do not use external biology databases, patient-specific recommendations, "
            "or disease/drug claims outside the local fixture corpus."
        ),
        "falsification": (
            "A candidate is falsified when the fixture assay readout fails its "
            "declared threshold or contradicting evidence dominates."
        ),
        "status": models.ObjectiveStatus.draft.value,
    }
    values.update(overrides)
    return models.Objective(**values)


def persist_objective(session: Session, **overrides: Any) -> models.Objective:
    objective = fixture_objective(**overrides)
    session.add(objective)
    session.commit()
    session.refresh(objective)
    return objective


def ordered_ledger(session: Session, round_id: str) -> list[models.EvidenceEntry]:
    return list(
        session.scalars(
            select(models.EvidenceEntry)
            .where(models.EvidenceEntry.round_id == round_id)
            .order_by(models.EvidenceEntry.created_at, models.EvidenceEntry.id)
        ).all()
    )


def round_hypotheses(session: Session, round_id: str) -> list[models.Hypothesis]:
    return list(
        session.scalars(
            select(models.Hypothesis)
            .where(models.Hypothesis.round_id == round_id)
            .order_by(
                models.Hypothesis.rank.is_(None),
                models.Hypothesis.rank,
                models.Hypothesis.rank_score.desc(),
                models.Hypothesis.text,
            )
        ).all()
    )


def round_plans(session: Session, round_id: str) -> list[models.ValidationPlan]:
    return list(
        session.scalars(
            select(models.ValidationPlan)
            .join(models.Hypothesis)
            .where(models.Hypothesis.round_id == round_id)
            .order_by(models.Hypothesis.rank)
        ).all()
    )


def round_analysis(session: Session, round_id: str) -> list[models.AnalysisResult]:
    return list(
        session.scalars(
            select(models.AnalysisResult)
            .join(models.Hypothesis)
            .where(models.Hypothesis.round_id == round_id)
            .order_by(models.Hypothesis.rank)
        ).all()
    )


def first_seen_steps(entries: list[models.EvidenceEntry]) -> list[str]:
    seen: list[str] = []
    for entry in entries:
        if entry.step not in seen:
            seen.append(entry.step)
    return seen


def hypothesis_signature(hypotheses: list[models.Hypothesis]) -> list[tuple[Any, ...]]:
    return [
        (
            hypothesis.text,
            hypothesis.mechanism_sketch,
            hypothesis.expected_readout,
            hypothesis.validation_path,
            hypothesis.falsifier,
            hypothesis.rank,
            hypothesis.rank_score,
            hypothesis.reject_reason,
        )
        for hypothesis in hypotheses
    ]


def test_stub_provider_is_deterministic_and_does_not_rank_by_literature_count():
    objective = fixture_objective()
    provider = StubAgentProvider()

    first_evidence = provider.gather_evidence(objective, [])
    second_evidence = provider.gather_evidence(objective, [])
    assert first_evidence == second_evidence

    first_hypotheses = provider.generate_hypotheses(objective, first_evidence, [])
    second_hypotheses = provider.generate_hypotheses(objective, second_evidence, [])
    assert first_hypotheses == second_hypotheses
    assert len(first_hypotheses) >= 5
    assert all(hypothesis.falsifier.strip() for hypothesis in first_hypotheses)

    first_ranking = provider.critique_and_rank(first_hypotheses, first_evidence)
    second_ranking = provider.critique_and_rank(second_hypotheses, second_evidence)
    assert first_ranking == second_ranking
    assert [item.rank for item in first_ranking[:3]] == [1, 2, 3]

    for ranked in first_ranking:
        draft = ranked.draft
        expected = round(
            RANK_WEIGHTS["novelty"] * draft.novelty
            + RANK_WEIGHTS["testability"] * draft.testability
            + RANK_WEIGHTS["plausibility"] * draft.plausibility
            + RANK_WEIGHTS["confounder_risk"] * draft.confounder_risk
            + RANK_WEIGHTS["cost"] * draft.cost,
            4,
        )
        assert ranked.rank_score == expected

    assert "literature_count" not in RANK_WEIGHTS
    corpus = json.loads((BACKEND_ROOT / "app/fixtures/corpus.json").read_text(encoding="utf-8"))
    default_profile = next(profile for profile in corpus["profiles"] if profile["key"] == "default")
    highest_literature_candidate = max(
        default_profile["hypotheses"], key=lambda candidate: candidate["literature_count"]
    )
    highest_literature_ranked = next(
        item for item in first_ranking if item.draft.fixture_key == highest_literature_candidate["key"]
    )
    assert highest_literature_ranked.rank is None
    assert highest_literature_ranked.reject_reason


def test_run_round_persists_six_stage_outputs_and_fixture_ledger(session: Session):
    objective = persist_objective(session)

    round_ = LoopEngine(provider=StubAgentProvider()).run_new_round(session, objective)

    persisted_round = session.get(models.Round, round_.id)
    persisted_objective = session.get(models.Objective, objective.id)
    assert persisted_round is not None
    assert persisted_objective is not None
    assert persisted_round.index == 1
    assert persisted_round.status == models.RoundStatus.completed.value
    assert persisted_objective.status == models.ObjectiveStatus.done.value

    ledger = ordered_ledger(session, round_.id)
    assert first_seen_steps(ledger) == EXPECTED_STAGE_ORDER
    assert all(entry.claim and entry.source for entry in ledger)
    assert all(0.0 <= entry.confidence <= 1.0 for entry in ledger)

    evidence_rows = [entry for entry in ledger if entry.step == models.LoopStep.evidence.value]
    assert len(evidence_rows) >= 2
    assert {
        (entry.species, entry.cell_line, entry.assay, entry.dataset)
        for entry in evidence_rows
    } >= {
        ("human", "fixture-default-H", "default reporter", "default-fixture-v1"),
        ("mouse", "fixture-default-M", "default reporter", "default-fixture-v1"),
    }
    assert any(entry.contradiction for entry in evidence_rows)
    assert all(entry.provenance_link for entry in evidence_rows)

    hypotheses = round_hypotheses(session, round_.id)
    assert len(hypotheses) >= 5
    assert all(hypothesis.text for hypothesis in hypotheses)
    assert all(hypothesis.mechanism_sketch for hypothesis in hypotheses)
    assert all(hypothesis.expected_readout for hypothesis in hypotheses)
    assert all(hypothesis.validation_path for hypothesis in hypotheses)
    assert all(hypothesis.falsifier.strip() for hypothesis in hypotheses)

    top = [hypothesis for hypothesis in hypotheses if hypothesis.rank is not None]
    rejected = [hypothesis for hypothesis in hypotheses if hypothesis.rank is None]
    assert [hypothesis.rank for hypothesis in top] == [1, 2, 3]
    assert len(rejected) >= 2
    assert all(hypothesis.reject_reason for hypothesis in rejected)
    assert all(hypothesis.reject_reason is None for hypothesis in top)
    assert all(
        0.0 <= score <= 1.0
        for hypothesis in hypotheses
        for score in (
            hypothesis.novelty,
            hypothesis.plausibility,
            hypothesis.testability,
            hypothesis.confounder_risk,
            hypothesis.cost,
        )
    )
    assert any(
        hypothesis.rank is None
        and "common marker alone explains every default fixture output" in hypothesis.text
        for hypothesis in hypotheses
    )

    plans = round_plans(session, round_.id)
    assert len(plans) == 3
    assert {
        plan.hypothesis_id
        for plan in plans
    } == {hypothesis.id for hypothesis in top}
    assert all(plan.readout for plan in plans)
    assert all(plan.control for plan in plans)
    assert all(plan.method for plan in plans)
    assert all(plan.success_threshold for plan in plans)
    assert all(plan.failure_threshold for plan in plans)

    analyses = round_analysis(session, round_.id)
    assert len(analyses) == 3
    assert {analysis.hypothesis_id for analysis in analyses} == {hypothesis.id for hypothesis in top}
    assert {analysis.verdict for analysis in analyses} <= {verdict.value for verdict in models.Verdict}
    assert all(analysis.interpretation for analysis in analyses)
    assert any(analysis.next_round_rule for analysis in analyses)
    assert any(
        analysis.verdict == models.Verdict.refuted.value and analysis.failure_reason
        for analysis in analyses
    )


def test_second_round_uses_prior_failures_and_changes_hypothesis_set(session: Session):
    objective = persist_objective(session)
    engine = LoopEngine(provider=StubAgentProvider())

    first_round = engine.run_new_round(session, objective)
    second_round = engine.run_new_round(session, objective)

    assert first_round.index == 1
    assert second_round.index == 2
    assert first_round.status == models.RoundStatus.completed.value
    assert second_round.status == models.RoundStatus.completed.value

    first_hypotheses = round_hypotheses(session, first_round.id)
    second_hypotheses = round_hypotheses(session, second_round.id)
    first_texts = {hypothesis.text for hypothesis in first_hypotheses}
    second_texts = {hypothesis.text for hypothesis in second_hypotheses}

    assert first_texts != second_texts
    assert "A temporal gate links the early fixture signal to the later endpoint." in first_texts
    assert "A temporal gate links the early fixture signal to the later endpoint." not in second_texts
    assert {
        "Sampling cadence aliases a gradual fixture response into an apparent early signal.",
        "A small fixture subpopulation drives the early signal while the bulk endpoint lags.",
    } <= second_texts
    assert any(
        hypothesis.uncertainty_note and "Prior failure context:" in hypothesis.uncertainty_note
        for hypothesis in second_hypotheses
    )

    assert first_seen_steps(ordered_ledger(session, first_round.id)) == EXPECTED_STAGE_ORDER
    assert first_seen_steps(ordered_ledger(session, second_round.id)) == EXPECTED_STAGE_ORDER
    assert hypothesis_signature(first_hypotheses) != hypothesis_signature(second_hypotheses)


class FailingHypothesisProvider:
    def gather_evidence(self, objective: Any, ledger: list[Any]) -> list[EvidenceDraft]:
        return [
            EvidenceDraft(
                claim="Controlled fixture evidence committed before failure.",
                source="test-provider:evidence",
                species="human",
                cell_line="fixture-failure-line",
                assay="controlled failure",
                dataset="failure-fixture-v1",
                confidence=0.8,
            )
        ]

    def generate_hypotheses(
        self,
        objective: Any,
        evidence: list[EvidenceDraft],
        prior_failures: list[str],
    ) -> list[HypothesisDraft]:
        raise RuntimeError("controlled hypothesis failure")

    def critique_and_rank(
        self,
        hypotheses: list[HypothesisDraft],
        evidence: list[EvidenceDraft],
    ) -> list[RankedHypothesis]:
        raise AssertionError("critic/rank stage should not run after controlled failure")

    def plan_validation(self, top_hypotheses: list[RankedHypothesis]) -> list[ValidationPlanDraft]:
        raise AssertionError("validation stage should not run after controlled failure")

    def analyze(
        self,
        plans: list[ValidationPlanDraft],
        fixture_results: dict[str, Any] | None = None,
    ) -> list[AnalysisDraft]:
        raise AssertionError("analysis stage should not run after controlled failure")


def test_stage_failure_marks_round_failed_and_preserves_committed_partials(session: Session):
    objective = persist_objective(session)

    with pytest.raises(LoopStageError, match="controlled hypothesis failure"):
        LoopEngine(provider=FailingHypothesisProvider()).run_new_round(session, objective)

    persisted_objective = session.get(models.Objective, objective.id)
    failed_round = session.scalar(
        select(models.Round).where(models.Round.objective_id == objective.id)
    )
    assert persisted_objective is not None
    assert failed_round is not None
    assert persisted_objective.status == models.ObjectiveStatus.failed.value
    assert failed_round.status == models.RoundStatus.failed.value
    assert failed_round.index == 1

    ledger = ordered_ledger(session, failed_round.id)
    assert first_seen_steps(ledger) == [
        models.LoopStep.objective.value,
        models.LoopStep.evidence.value,
    ]
    assert any(entry.claim.startswith("Objective accepted:") for entry in ledger)
    assert any(entry.claim == "Controlled fixture evidence committed before failure." for entry in ledger)
    assert (
        session.scalar(
            select(models.Hypothesis).where(models.Hypothesis.round_id == failed_round.id)
        )
        is None
    )
    assert round_plans(session, failed_round.id) == []
    assert round_analysis(session, failed_round.id) == []
