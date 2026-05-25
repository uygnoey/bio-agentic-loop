from __future__ import annotations

import sys
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import DateTime, Enum as SAEnum, String, Uuid, func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app import db, models  # noqa: E402


ALL_MODELS = (
    models.Objective,
    models.Round,
    models.EvidenceEntry,
    models.Hypothesis,
    models.ValidationPlan,
    models.AnalysisResult,
)

EXPECTED_TABLES = {
    "objectives",
    "rounds",
    "evidence_entries",
    "hypotheses",
    "validation_plans",
    "analysis_results",
}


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


def objective(**overrides) -> models.Objective:
    values = {
        "question": "Identify falsifiable fixture mechanisms.",
        "success_criteria": "Rank candidates with measurable readouts.",
        "exclusion_scope": None,
        "falsification": "Reject candidates whose fixture readout misses threshold.",
    }
    values.update(overrides)
    return models.Objective(**values)


def hypothesis(round_: models.Round, index: int, **overrides) -> models.Hypothesis:
    values = {
        "round": round_,
        "text": f"Candidate mechanism {index}",
        "mechanism_sketch": f"Mechanistic sketch {index}",
        "expected_readout": f"Expected readout {index}",
        "validation_path": f"Validation path {index}",
        "falsifier": f"Falsified if readout {index} is absent.",
        "novelty": 0.8 - index * 0.03,
        "plausibility": 0.7,
        "testability": 0.9 - index * 0.02,
        "confounder_risk": 0.1 + index * 0.02,
        "cost": 0.2 + index * 0.01,
        "rank_score": 0.75 - index * 0.05,
    }
    values.update(overrides)
    return models.Hypothesis(**values)


def count_rows(session: Session, model: type) -> int:
    return session.scalar(select(func.count()).select_from(model))


def test_database_url_resolution_uses_psycopg3_and_sqlite_fallback(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    monkeypatch.setenv("SQLITE_PATH", ":memory:")

    assert db.resolve_database_url() == "sqlite:///:memory:"

    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql://tester:pw@localhost/test_db")
    assert (
        db.resolve_database_url()
        == "postgresql+psycopg://tester:pw@localhost/test_db"
    )

    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgres://runtime:pw@db/bioml")
    assert db.resolve_database_url() == "postgresql+psycopg://runtime:pw@db/bioml"

    engine = db.create_db_engine("sqlite:///:memory:")
    try:
        assert engine.dialect.name == "sqlite"
    finally:
        engine.dispose()


def test_create_all_and_drop_all_helpers_register_expected_schema(monkeypatch):
    engine = db.create_db_engine("sqlite:///:memory:")
    monkeypatch.setattr(db, "engine", engine)

    db.create_all()
    inspector = inspect(engine)

    assert set(inspector.get_table_names()) == EXPECTED_TABLES

    evidence_indexes = {index["name"] for index in inspector.get_indexes("evidence_entries")}
    assert {"ix_evidence_round_id", "ix_evidence_round_step"} <= evidence_indexes

    round_indexes = {index["name"] for index in inspector.get_indexes("rounds")}
    assert "ix_rounds_objective_id" in round_indexes

    round_uniques = {
        constraint["name"]: constraint["column_names"]
        for constraint in inspector.get_unique_constraints("rounds")
    }
    assert round_uniques["uq_rounds_objective_index"] == ["objective_id", "index"]

    db.drop_all()
    assert inspect(engine).get_table_names() == []
    engine.dispose()


def test_models_use_portable_uuid_timestamp_and_plain_string_enum_columns():
    for model in ALL_MODELS:
        table = model.__table__
        assert isinstance(table.c.id.type, Uuid)
        assert table.c.id.type.as_uuid is False
        assert isinstance(table.c.created_at.type, DateTime)
        assert table.c.created_at.type.timezone is True
        assert isinstance(table.c.updated_at.type, DateTime)
        assert table.c.updated_at.type.timezone is True

    enum_columns = (
        models.Objective.__table__.c.status,
        models.Round.__table__.c.status,
        models.EvidenceEntry.__table__.c.step,
        models.AnalysisResult.__table__.c.verdict,
    )
    for column in enum_columns:
        assert isinstance(column.type, String)
        assert not isinstance(column.type, SAEnum)
        assert column.type.length == 32

    assert [step.value for step in models.LoopStep] == [
        "objective",
        "evidence",
        "hypothesis",
        "critic_rank",
        "validation",
        "analysis",
    ]
    assert {verdict.value for verdict in models.Verdict} == {
        "supported",
        "partially_supported",
        "refuted",
        "needs_more",
    }


def test_full_data_model_persists_user_visible_loop_outputs_and_cascades(session):
    obj = objective(exclusion_scope="")
    round_ = models.Round(objective=obj, index=1, status=models.RoundStatus.completed.value)

    round_.evidence_entries.extend(
        [
            models.EvidenceEntry(
                step=models.LoopStep.evidence.value,
                claim="Marker shift is observed in fixture assay context A.",
                source="fixture-corpus:A",
                species="human",
                cell_line="fixture-line-1",
                assay="expression",
                dataset="fixture-dataset",
                confidence=0.82,
            ),
            models.EvidenceEntry(
                step=models.LoopStep.evidence.value,
                claim="Marker shift is observed in fixture assay context A.",
                source="fixture-corpus:B",
                species="mouse",
                cell_line="fixture-line-2",
                assay="expression",
                dataset="fixture-dataset",
                confidence=0.61,
                contradiction="Context B weakens the same claim.",
            ),
            models.EvidenceEntry(
                step=models.LoopStep.validation.value,
                claim="Top candidates require a thresholded validation readout.",
                source="fixture-planner",
                confidence=1.0,
            ),
        ]
    )

    hypotheses = [hypothesis(round_, index) for index in range(1, 6)]
    for rank, candidate in enumerate(hypotheses[:3], start=1):
        candidate.rank = rank
        candidate.validation_plans.append(
            models.ValidationPlan(
                readout=f"Readout {rank}",
                control=f"Control {rank}",
                method=f"Fixture method {rank}",
                success_threshold=f"success >= {rank}",
                failure_threshold=f"failure < {rank}",
            )
        )
        candidate.analysis_results.append(
            models.AnalysisResult(
                verdict=(
                    models.Verdict.refuted.value
                    if rank == 1
                    else models.Verdict.needs_more.value
                ),
                interpretation=f"Interpretation {rank}",
                failure_reason="Threshold missed." if rank == 1 else None,
                revised_hypothesis="Refine mechanism." if rank == 1 else None,
                next_round_rule="Avoid repeating the failed readout." if rank == 1 else None,
            )
        )
    for candidate in hypotheses[3:]:
        candidate.rank = None
        candidate.reject_reason = "Below top-three score cutoff."

    session.add(obj)
    session.commit()

    persisted = session.get(models.Objective, obj.id)
    assert persisted is not None
    assert str(UUID(persisted.id)) == persisted.id
    assert persisted.status == models.ObjectiveStatus.draft.value
    assert persisted.exclusion_scope == ""
    assert persisted.rounds[0].status == models.RoundStatus.completed.value

    evidence_rows = session.scalars(
        select(models.EvidenceEntry)
        .where(
            models.EvidenceEntry.round_id == round_.id,
            models.EvidenceEntry.step == models.LoopStep.evidence.value,
        )
        .order_by(models.EvidenceEntry.species)
    ).all()
    assert len(evidence_rows) == 2
    assert {
        (entry.species, entry.cell_line, entry.assay, entry.dataset)
        for entry in evidence_rows
    } == {
        ("human", "fixture-line-1", "expression", "fixture-dataset"),
        ("mouse", "fixture-line-2", "expression", "fixture-dataset"),
    }
    assert any(entry.contradiction for entry in evidence_rows)

    validation_ledger = session.scalars(
        select(models.EvidenceEntry).where(
            models.EvidenceEntry.round_id == round_.id,
            models.EvidenceEntry.step == models.LoopStep.validation.value,
        )
    ).all()
    assert [entry.claim for entry in validation_ledger] == [
        "Top candidates require a thresholded validation readout."
    ]

    top = session.scalars(
        select(models.Hypothesis)
        .where(models.Hypothesis.round_id == round_.id, models.Hypothesis.rank.is_not(None))
        .order_by(models.Hypothesis.rank)
    ).all()
    assert [candidate.rank for candidate in top] == [1, 2, 3]
    assert all(candidate.falsifier for candidate in top)
    assert all(len(candidate.validation_plans) == 1 for candidate in top)
    assert all(candidate.reject_reason is None for candidate in top)

    rejected = session.scalars(
        select(models.Hypothesis).where(
            models.Hypothesis.round_id == round_.id,
            models.Hypothesis.rank.is_(None),
        )
    ).all()
    assert len(rejected) == 2
    assert all(candidate.reject_reason for candidate in rejected)

    analyses = session.scalars(select(models.AnalysisResult)).all()
    assert {analysis.verdict for analysis in analyses} <= {
        verdict.value for verdict in models.Verdict
    }
    assert any(analysis.next_round_rule for analysis in analyses)

    session.delete(persisted)
    session.commit()

    for model in ALL_MODELS:
        assert count_rows(session, model) == 0


def test_round_indexes_are_unique_per_objective_but_not_globally(session):
    obj = objective()
    session.add(obj)
    session.flush()

    session.add_all(
        [
            models.Round(objective_id=obj.id, index=1),
            models.Round(objective_id=obj.id, index=1),
        ]
    )
    with pytest.raises(IntegrityError):
        session.commit()

    session.rollback()

    first = objective(question="First objective")
    second = objective(question="Second objective")
    session.add_all([first, second])
    session.flush()
    session.add_all(
        [
            models.Round(objective_id=first.id, index=1),
            models.Round(objective_id=second.id, index=1),
        ]
    )
    session.commit()

    assert count_rows(session, models.Round) == 2
