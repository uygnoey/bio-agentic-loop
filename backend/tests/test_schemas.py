from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from pydantic import ValidationError

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app import models, schemas  # noqa: E402


NOW = datetime(2026, 5, 25, 12, 0, tzinfo=timezone.utc)


def round_summary_payload(**overrides):
    values = {
        "id": "00000000-0000-0000-0000-000000000101",
        "objective_id": "00000000-0000-0000-0000-000000000001",
        "index": 1,
        "status": models.RoundStatus.completed,
        "created_at": NOW,
        "updated_at": NOW,
    }
    values.update(overrides)
    return values


def evidence_payload(**overrides):
    values = {
        "id": "00000000-0000-0000-0000-000000000201",
        "round_id": "00000000-0000-0000-0000-000000000101",
        "step": models.LoopStep.evidence,
        "claim": "Fixture evidence supports a measurable marker shift.",
        "source": "fixture-corpus:A",
        "species": "human",
        "cell_line": "fixture-line-1",
        "assay": "expression",
        "dataset": "fixture-dataset",
        "confidence": 0.82,
        "contradiction": None,
        "provenance_link": None,
        "created_at": NOW,
        "updated_at": NOW,
    }
    values.update(overrides)
    return values


def hypothesis_payload(**overrides):
    values = {
        "id": "00000000-0000-0000-0000-000000000301",
        "round_id": "00000000-0000-0000-0000-000000000101",
        "text": "Candidate mechanism changes the fixture marker readout.",
        "mechanism_sketch": "A local fixture factor modulates the assay response.",
        "expected_readout": "The marker shift crosses the fixture threshold.",
        "validation_path": "Compare the planned control against the fixture readout.",
        "falsifier": "Falsified if the readout fails the declared threshold.",
        "novelty": 0.74,
        "plausibility": 0.69,
        "testability": 0.91,
        "confounder_risk": 0.16,
        "cost": 0.23,
        "rank_score": 0.65,
        "rank": 1,
        "reject_reason": None,
        "uncertainty_note": "Fixture-only support; external DBs are out of scope.",
        "created_at": NOW,
        "updated_at": NOW,
    }
    values.update(overrides)
    return values


def validation_plan_payload(**overrides):
    values = {
        "id": "00000000-0000-0000-0000-000000000401",
        "hypothesis_id": "00000000-0000-0000-0000-000000000301",
        "readout": "Fixture marker intensity",
        "control": "Matched fixture control",
        "method": "Deterministic fixture assay",
        "success_threshold": "readout >= 0.7",
        "failure_threshold": "readout < 0.4",
        "created_at": NOW,
        "updated_at": NOW,
    }
    values.update(overrides)
    return values


def analysis_payload(**overrides):
    values = {
        "id": "00000000-0000-0000-0000-000000000501",
        "hypothesis_id": "00000000-0000-0000-0000-000000000301",
        "verdict": models.Verdict.partially_supported,
        "interpretation": "Fixture result supports only part of the expected readout.",
        "failure_reason": "One threshold was missed.",
        "revised_hypothesis": "Narrow the mechanism to the responsive fixture context.",
        "next_round_rule": "Prioritize hypotheses that avoid the failed readout.",
        "created_at": NOW,
        "updated_at": NOW,
    }
    values.update(overrides)
    return values


def test_objective_create_trims_required_fields_and_allows_optional_exclusion_scope():
    objective = schemas.ObjectiveCreate(
        question="  Identify falsifiable fixture mechanisms.  ",
        success_criteria="  Produce ranked candidates with measurable readouts.  ",
        exclusion_scope="   ",
        falsification="  Falsified when the fixture readout misses threshold.  ",
    )

    assert objective.model_dump() == {
        "question": "Identify falsifiable fixture mechanisms.",
        "success_criteria": "Produce ranked candidates with measurable readouts.",
        "exclusion_scope": None,
        "falsification": "Falsified when the fixture readout misses threshold.",
    }

    omitted = schemas.ObjectiveCreate(
        question="Find fixture marker shift factors.",
        success_criteria="Return at least three ranked, testable candidates.",
        falsification="Falsified when the predicted readout is absent.",
    )
    assert omitted.exclusion_scope is None


@pytest.mark.parametrize("field", ["question", "success_criteria", "falsification"])
def test_objective_create_rejects_blank_required_fields(field: str):
    values = {
        "question": "Identify falsifiable fixture mechanisms.",
        "success_criteria": "Produce ranked candidates with measurable readouts.",
        "exclusion_scope": "Do not use external biology databases.",
        "falsification": "Falsified when the fixture readout misses threshold.",
    }
    values[field] = " \t "

    with pytest.raises(ValidationError) as exc_info:
        schemas.ObjectiveCreate(**values)

    errors = exc_info.value.errors()
    assert errors[0]["loc"] == (field,)
    assert "required" in errors[0]["msg"]


def test_objective_create_rejects_fields_outside_the_post_body_contract():
    with pytest.raises(ValidationError) as exc_info:
        schemas.ObjectiveCreate(
            question="Identify falsifiable fixture mechanisms.",
            success_criteria="Produce ranked candidates with measurable readouts.",
            falsification="Falsified when the fixture readout misses threshold.",
            external_database="PubMed",
        )

    errors = exc_info.value.errors()
    assert errors[0]["loc"] == ("external_database",)
    assert errors[0]["type"] == "extra_forbidden"


def test_objective_response_serializes_round_summaries_and_enum_values():
    objective = schemas.Objective(
        id="00000000-0000-0000-0000-000000000001",
        question="Identify falsifiable fixture mechanisms.",
        success_criteria="Produce ranked candidates with measurable readouts.",
        exclusion_scope=None,
        falsification="Falsified when the fixture readout misses threshold.",
        status=models.ObjectiveStatus.done,
        created_at=NOW,
        updated_at=NOW,
        rounds=[schemas.RoundSummary(**round_summary_payload())],
    )

    dumped = objective.model_dump(mode="json")

    assert set(dumped) == {
        "id",
        "question",
        "success_criteria",
        "exclusion_scope",
        "falsification",
        "status",
        "created_at",
        "updated_at",
        "rounds",
    }
    assert dumped["status"] == "done"
    assert dumped["created_at"] == "2026-05-25T12:00:00Z"
    assert dumped["rounds"][0]["status"] == "completed"
    assert dumped["rounds"][0]["index"] == 1


def test_round_detail_uses_public_api_collection_names_for_stage_outputs():
    detail = schemas.RoundDetail(
        **round_summary_payload(),
        evidence=[schemas.EvidenceEntry(**evidence_payload())],
        hypotheses=[schemas.Hypothesis(**hypothesis_payload())],
        plans=[schemas.ValidationPlan(**validation_plan_payload())],
        analysis=[schemas.AnalysisResult(**analysis_payload())],
    )

    dumped = detail.model_dump(mode="json")

    assert set(dumped) == {
        "id",
        "objective_id",
        "index",
        "status",
        "created_at",
        "updated_at",
        "evidence",
        "hypotheses",
        "plans",
        "analysis",
    }
    assert "evidence_entries" not in dumped
    assert "validation_plans" not in dumped
    assert "analysis_results" not in dumped
    assert dumped["evidence"][0]["step"] == "evidence"
    assert dumped["hypotheses"][0]["falsifier"]
    assert dumped["plans"][0]["success_threshold"] == "readout >= 0.7"
    assert dumped["analysis"][0]["verdict"] == "partially_supported"
    assert dumped["analysis"][0]["next_round_rule"]


def test_ranked_hypotheses_response_splits_top_and_rejected_candidates():
    top = schemas.Hypothesis(**hypothesis_payload(rank=1, reject_reason=None))
    rejected = schemas.Hypothesis(
        **hypothesis_payload(
            id="00000000-0000-0000-0000-000000000302",
            rank=None,
            reject_reason="Below the top-three score cutoff.",
        )
    )

    response = schemas.RankedHypotheses(top=[top], rejected=[rejected])
    dumped = response.model_dump(mode="json")

    assert set(dumped) == {"top", "rejected"}
    assert dumped["top"][0]["rank"] == 1
    assert dumped["top"][0]["reject_reason"] is None
    assert dumped["rejected"][0]["rank"] is None
    assert dumped["rejected"][0]["reject_reason"] == "Below the top-three score cutoff."


@pytest.mark.parametrize(
    ("top_overrides", "rejected_overrides", "message"),
    [
        ({"rank": None}, {}, "top hypotheses require rank"),
        ({"reject_reason": "Already rejected."}, {}, "top hypotheses must not have reject_reason"),
        ({}, {"rank": 2}, "rejected hypotheses must not have rank"),
        ({}, {"reject_reason": "   "}, "rejected hypotheses require reject_reason"),
    ],
)
def test_ranked_hypotheses_enforces_top_and_rejected_split_contract(
    top_overrides: dict, rejected_overrides: dict, message: str
):
    top = schemas.Hypothesis(**hypothesis_payload(**top_overrides))
    rejected_values = hypothesis_payload(
        id="00000000-0000-0000-0000-000000000302",
        rank=None,
        reject_reason="Below the top-three score cutoff.",
    )
    rejected_values.update(rejected_overrides)
    rejected = schemas.Hypothesis(
        **rejected_values
    )

    with pytest.raises(ValidationError) as exc_info:
        schemas.RankedHypotheses(top=[top], rejected=[rejected])

    assert message in str(exc_info.value)


@pytest.mark.parametrize(
    ("factory", "bad_field", "bad_value"),
    [
        (round_summary_payload, "status", "complete"),
        (evidence_payload, "step", "literature_search"),
        (analysis_payload, "verdict", "inconclusive"),
    ],
)
def test_response_schemas_reject_values_outside_declared_enums(
    factory, bad_field: str, bad_value: str
):
    values = factory(**{bad_field: bad_value})
    schema_type = {
        "status": schemas.RoundSummary,
        "step": schemas.EvidenceEntry,
        "verdict": schemas.AnalysisResult,
    }[bad_field]

    with pytest.raises(ValidationError) as exc_info:
        schema_type(**values)

    assert exc_info.value.errors()[0]["loc"] == (bad_field,)


@pytest.mark.parametrize(
    ("schema_type", "values"),
    [
        (schemas.RoundSummary, round_summary_payload(id="not-a-uuid")),
        (schemas.RoundDetail, {**round_summary_payload(index=0), "evidence": [], "hypotheses": [], "plans": [], "analysis": []}),
        (schemas.EvidenceEntry, evidence_payload(round_id="not-a-uuid")),
        (schemas.Hypothesis, hypothesis_payload(rank=4)),
        (schemas.ValidationPlan, validation_plan_payload(hypothesis_id="not-a-uuid")),
        (schemas.AnalysisResult, analysis_payload(id="not-a-uuid")),
    ],
)
def test_response_schemas_reject_invalid_uuid_index_and_rank_contract_edges(
    schema_type: type[schemas.ApiModel], values: dict
):
    with pytest.raises(ValidationError):
        schema_type(**values)


def test_evidence_confidence_and_hypothesis_scores_are_bounded_to_unit_interval():
    with pytest.raises(ValidationError) as evidence_exc:
        schemas.EvidenceEntry(**evidence_payload(confidence=1.01))
    assert evidence_exc.value.errors()[0]["loc"] == ("confidence",)

    score_fields = [
        "novelty",
        "plausibility",
        "testability",
        "confounder_risk",
        "cost",
    ]
    for field in score_fields:
        with pytest.raises(ValidationError) as hypothesis_exc:
            schemas.Hypothesis(**hypothesis_payload(**{field: -0.01}))
        assert hypothesis_exc.value.errors()[0]["loc"] == (field,)
