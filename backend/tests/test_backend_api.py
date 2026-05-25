from __future__ import annotations

import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app import db, models  # noqa: E402
from app.api import objectives as objectives_api  # noqa: E402
from app.api import rounds as rounds_api  # noqa: E402
from app.loop.engine import LoopEngine  # noqa: E402
from app.loop.providers import (  # noqa: E402
    AnalysisDraft,
    EvidenceDraft,
    HypothesisDraft,
    RankedHypothesis,
    ValidationPlanDraft,
)
from app.main import create_app  # noqa: E402
import app.main as main_module  # noqa: E402


FIXTURE_OBJECTIVE_A = {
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
}

FIXTURE_OBJECTIVE_B = {
    "question": "Find candidate factors associated with a fixture expression marker shift.",
    "success_criteria": (
        "Return at least three ranked, testable candidates with confidence-scored "
        "evidence and validation thresholds."
    ),
    "exclusion_scope": "",
    "falsification": (
        "A candidate is falsified when its predicted readout is absent under the "
        "planned control and method."
    ),
}

MISSING_UUID = "00000000-0000-0000-0000-000000000999"


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    engine = db.create_db_engine("sqlite:///:memory:")
    db.Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=Session,
    )

    def override_session() -> Iterator[Session]:
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    monkeypatch.setattr(
        main_module,
        "create_all",
        lambda: db.Base.metadata.create_all(bind=engine),
    )
    app = create_app()
    app.dependency_overrides[db.get_session] = override_session
    app.dependency_overrides[objectives_api.get_session] = override_session
    app.dependency_overrides[rounds_api.get_session] = override_session

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    db.Base.metadata.drop_all(bind=engine)
    engine.dispose()


def assert_error(response, expected_status: int, expected_text: str) -> None:
    assert response.status_code == expected_status
    assert set(response.json()) == {"error"}
    assert expected_text in response.json()["error"]


def create_objective(client: TestClient, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    response = client.post("/api/objectives", json=payload or FIXTURE_OBJECTIVE_A)
    assert response.status_code == 201
    return response.json()


def generated_content_signature(round_detail: dict[str, Any]) -> dict[str, Any]:
    return {
        "evidence": [
            {
                key: entry[key]
                for key in (
                    "step",
                    "claim",
                    "source",
                    "species",
                    "cell_line",
                    "assay",
                    "dataset",
                    "confidence",
                    "contradiction",
                    "provenance_link",
                )
            }
            for entry in round_detail["evidence"]
        ],
        "hypotheses": [
            {
                key: hypothesis[key]
                for key in (
                    "text",
                    "mechanism_sketch",
                    "expected_readout",
                    "validation_path",
                    "falsifier",
                    "novelty",
                    "plausibility",
                    "testability",
                    "confounder_risk",
                    "cost",
                    "rank_score",
                    "rank",
                    "reject_reason",
                    "uncertainty_note",
                )
            }
            for hypothesis in round_detail["hypotheses"]
        ],
        "plans": [
            {
                key: plan[key]
                for key in (
                    "readout",
                    "control",
                    "method",
                    "success_threshold",
                    "failure_threshold",
                )
            }
            for plan in round_detail["plans"]
        ],
        "analysis": [
            {
                key: result[key]
                for key in (
                    "verdict",
                    "interpretation",
                    "failure_reason",
                    "revised_hypothesis",
                    "next_round_rule",
                )
            }
            for result in round_detail["analysis"]
        ],
    }


def test_healthz_and_cors_preflight_are_available(client: TestClient):
    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

    preflight = client.options(
        "/api/objectives",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_create_list_and_fetch_objectives_enforce_validation_contract(client: TestClient):
    missing_success = {
        **FIXTURE_OBJECTIVE_A,
        "success_criteria": "  ",
    }
    assert_error(
        client.post("/api/objectives", json=missing_success),
        400,
        "success_criteria is required",
    )

    missing_falsification = {
        **FIXTURE_OBJECTIVE_A,
        "falsification": "",
    }
    assert_error(
        client.post("/api/objectives", json=missing_falsification),
        400,
        "falsification is required",
    )
    assert client.get("/api/objectives").json() == []

    first = create_objective(client)
    second = create_objective(client, FIXTURE_OBJECTIVE_B)

    assert first["question"] == FIXTURE_OBJECTIVE_A["question"]
    assert first["success_criteria"] == FIXTURE_OBJECTIVE_A["success_criteria"]
    assert first["exclusion_scope"] == FIXTURE_OBJECTIVE_A["exclusion_scope"]
    assert first["falsification"] == FIXTURE_OBJECTIVE_A["falsification"]
    assert first["status"] == "draft"
    assert first["rounds"] == []
    assert second["exclusion_scope"] is None

    listed = client.get("/api/objectives")
    assert listed.status_code == 200
    assert {item["id"] for item in listed.json()} == {first["id"], second["id"]}

    fetched = client.get(f"/api/objectives/{first['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == first["id"]
    assert fetched.json()["rounds"] == []


def test_run_round_and_query_round_outputs_through_api(client: TestClient):
    objective = create_objective(client)

    run_response = client.post(f"/api/objectives/{objective['id']}/rounds")

    assert run_response.status_code == 201
    round_detail = run_response.json()
    assert round_detail["objective_id"] == objective["id"]
    assert round_detail["index"] == 1
    assert round_detail["status"] == "completed"
    assert {step["step"] for step in round_detail["evidence"]} == {
        "objective",
        "evidence",
        "hypothesis",
        "critic_rank",
        "validation",
        "analysis",
    }
    assert len(round_detail["hypotheses"]) >= 5
    assert all(hypothesis["falsifier"].strip() for hypothesis in round_detail["hypotheses"])
    assert all(hypothesis["mechanism_sketch"] for hypothesis in round_detail["hypotheses"])
    assert all(hypothesis["expected_readout"] for hypothesis in round_detail["hypotheses"])
    assert all(hypothesis["validation_path"] for hypothesis in round_detail["hypotheses"])
    assert len(round_detail["plans"]) == 3
    assert len(round_detail["analysis"]) == 3
    assert all(plan["readout"] and plan["control"] and plan["method"] for plan in round_detail["plans"])
    assert all(
        plan["success_threshold"] and plan["failure_threshold"]
        for plan in round_detail["plans"]
    )
    assert {item["verdict"] for item in round_detail["analysis"]} <= {
        "supported",
        "partially_supported",
        "refuted",
        "needs_more",
    }
    assert any(item["next_round_rule"] for item in round_detail["analysis"])

    fetched_round = client.get(f"/api/rounds/{round_detail['id']}")
    assert fetched_round.status_code == 200
    assert fetched_round.json()["id"] == round_detail["id"]
    assert fetched_round.json()["hypotheses"] == round_detail["hypotheses"]

    ledger_response = client.get(f"/api/rounds/{round_detail['id']}/ledger")
    assert ledger_response.status_code == 200
    ledger = ledger_response.json()
    assert len(ledger) == len(round_detail["evidence"])
    assert any(entry["contradiction"] for entry in ledger)
    assert any(entry["provenance_link"] for entry in ledger)

    evidence_response = client.get(f"/api/rounds/{round_detail['id']}/ledger?step=evidence")
    assert evidence_response.status_code == 200
    evidence_rows = evidence_response.json()
    assert evidence_rows
    assert {entry["step"] for entry in evidence_rows} == {"evidence"}
    assert {
        (entry["species"], entry["cell_line"], entry["assay"], entry["dataset"])
        for entry in evidence_rows
    } >= {
        ("human", "fixture-default-H", "default reporter", "default-fixture-v1"),
        ("mouse", "fixture-default-M", "default reporter", "default-fixture-v1"),
    }

    validation_response = client.get(
        f"/api/rounds/{round_detail['id']}/ledger?step=validation"
    )
    assert validation_response.status_code == 200
    assert {entry["step"] for entry in validation_response.json()} == {"validation"}

    assert_error(
        client.get(f"/api/rounds/{round_detail['id']}/ledger?step=literature_search"),
        400,
        "Invalid step: literature_search",
    )

    hypotheses_response = client.get(f"/api/rounds/{round_detail['id']}/hypotheses")
    assert hypotheses_response.status_code == 200
    ranked = hypotheses_response.json()
    assert [hypothesis["rank"] for hypothesis in ranked["top"]] == [1, 2, 3]
    assert len(ranked["rejected"]) >= 2
    assert all(hypothesis["reject_reason"] is None for hypothesis in ranked["top"])
    assert all(hypothesis["reject_reason"] for hypothesis in ranked["rejected"])
    assert all(
        0.0 <= hypothesis[score] <= 1.0
        for hypothesis in [*ranked["top"], *ranked["rejected"]]
        for score in (
            "novelty",
            "plausibility",
            "testability",
            "confounder_risk",
            "cost",
        )
    )


def test_identical_objectives_return_same_generated_api_content(client: TestClient):
    first_objective = create_objective(client)
    second_objective = create_objective(client)

    first_round = client.post(f"/api/objectives/{first_objective['id']}/rounds").json()
    second_round_response = client.post(f"/api/objectives/{second_objective['id']}/rounds")

    assert second_round_response.status_code == 201
    second_round = second_round_response.json()
    assert first_round["id"] != second_round["id"]
    assert first_round["objective_id"] != second_round["objective_id"]
    assert first_round["index"] == second_round["index"] == 1
    assert generated_content_signature(first_round) == generated_content_signature(second_round)


def test_run_next_round_keeps_history_isolated_and_changes_closed_loop_outputs(
    client: TestClient,
):
    first_objective = create_objective(client)
    second_objective = create_objective(client, FIXTURE_OBJECTIVE_B)

    first_round = client.post(f"/api/objectives/{first_objective['id']}/rounds").json()
    second_round_response = client.post(f"/api/objectives/{first_objective['id']}/rounds")

    assert second_round_response.status_code == 201
    second_round = second_round_response.json()
    assert first_round["index"] == 1
    assert second_round["index"] == 2
    assert first_round["objective_id"] == first_objective["id"]
    assert second_round["objective_id"] == first_objective["id"]

    refreshed_first = client.get(f"/api/objectives/{first_objective['id']}").json()
    refreshed_second = client.get(f"/api/objectives/{second_objective['id']}").json()
    assert [round_["index"] for round_ in refreshed_first["rounds"]] == [1, 2]
    assert refreshed_second["rounds"] == []
    assert refreshed_second["status"] == "draft"

    first_texts = {hypothesis["text"] for hypothesis in first_round["hypotheses"]}
    second_texts = {hypothesis["text"] for hypothesis in second_round["hypotheses"]}
    assert first_texts != second_texts
    assert any(
        hypothesis["uncertainty_note"]
        and "Prior failure context:" in hypothesis["uncertainty_note"]
        for hypothesis in second_round["hypotheses"]
    )
    assert any(
        analysis["verdict"] == "refuted" and analysis["failure_reason"]
        for analysis in first_round["analysis"]
    )
    assert any(analysis["next_round_rule"] for analysis in first_round["analysis"])

    first_round_detail = client.get(f"/api/rounds/{first_round['id']}").json()
    second_round_detail = client.get(f"/api/rounds/{second_round['id']}").json()
    assert {entry["round_id"] for entry in first_round_detail["evidence"]} == {
        first_round["id"]
    }
    assert {entry["round_id"] for entry in second_round_detail["evidence"]} == {
        second_round["id"]
    }


def test_missing_objective_and_round_urls_return_structured_errors(client: TestClient):
    assert_error(client.get("/api/objectives/not-a-uuid"), 404, "Objective not found")
    assert_error(client.get(f"/api/objectives/{MISSING_UUID}"), 404, "Objective not found")
    assert_error(
        client.post(f"/api/objectives/{MISSING_UUID}/rounds"),
        404,
        "Objective not found",
    )
    assert_error(client.get("/api/rounds/not-a-uuid"), 404, "Round not found")
    assert_error(client.get(f"/api/rounds/{MISSING_UUID}"), 404, "Round not found")
    assert_error(
        client.get(f"/api/rounds/{MISSING_UUID}/ledger?step=evidence"),
        404,
        "Round not found",
    )
    assert_error(
        client.get(f"/api/rounds/{MISSING_UUID}/hypotheses"),
        404,
        "Round not found",
    )


class FailingHypothesisProvider:
    def gather_evidence(self, objective: Any, ledger: list[Any]) -> list[EvidenceDraft]:
        return [
            EvidenceDraft(
                claim="Controlled fixture evidence committed before failure.",
                source="test-provider:evidence",
                confidence=0.8,
                species="human",
                cell_line="fixture-failure-line",
                assay="controlled failure",
                dataset="failure-fixture-v1",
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
        raise AssertionError("critic/rank stage should not run after failure")

    def plan_validation(self, top_hypotheses: list[RankedHypothesis]) -> list[ValidationPlanDraft]:
        raise AssertionError("validation stage should not run after failure")

    def analyze(
        self,
        plans: list[ValidationPlanDraft],
        fixture_results: dict[str, Any] | None = None,
    ) -> list[AnalysisDraft]:
        raise AssertionError("analysis stage should not run after failure")


def test_round_failure_returns_500_and_preserves_partial_outputs(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(
        objectives_api,
        "loop_engine",
        LoopEngine(provider=FailingHypothesisProvider()),
    )
    objective = create_objective(client)

    run_response = client.post(f"/api/objectives/{objective['id']}/rounds")

    assert_error(run_response, 500, "controlled hypothesis failure")
    refreshed = client.get(f"/api/objectives/{objective['id']}").json()
    assert refreshed["status"] == "failed"
    assert len(refreshed["rounds"]) == 1
    assert refreshed["rounds"][0]["index"] == 1
    assert refreshed["rounds"][0]["status"] == "failed"

    failed_round = client.get(f"/api/rounds/{refreshed['rounds'][0]['id']}")
    assert failed_round.status_code == 200
    detail = failed_round.json()
    assert detail["status"] == "failed"
    assert [entry["step"] for entry in detail["evidence"]] == [
        "objective",
        "objective",
        "evidence",
    ]
    assert any(
        entry["claim"] == "Controlled fixture evidence committed before failure."
        for entry in detail["evidence"]
    )
    assert detail["hypotheses"] == []
    assert detail["plans"] == []
    assert detail["analysis"] == []
