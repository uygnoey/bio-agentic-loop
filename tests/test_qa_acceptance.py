from __future__ import annotations

import json
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = PROJECT_ROOT / "backend"
FRONTEND_ROOT = PROJECT_ROOT / "frontend"

if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app import db  # noqa: E402
from app.api import objectives as objectives_api  # noqa: E402
from app.api import rounds as rounds_api  # noqa: E402
from app.loop.providers import RANK_WEIGHTS  # noqa: E402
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

LOOP_STEPS = [
    "objective",
    "evidence",
    "hypothesis",
    "critic_rank",
    "validation",
    "analysis",
]

ALLOWED_VERDICTS = {
    "supported",
    "partially_supported",
    "refuted",
    "needs_more",
}


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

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


def project_text(relative_path: str) -> str:
    return (PROJECT_ROOT / relative_path).read_text(encoding="utf-8")


def assert_error(response: Any, status_code: int, message: str) -> None:
    assert response.status_code == status_code
    assert response.json() == {"error": message}


def create_objective(
    client: TestClient,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    response = client.post("/api/objectives", json=payload or FIXTURE_OBJECTIVE_A)
    assert response.status_code == 201
    return response.json()


def generated_signature(round_detail: dict[str, Any]) -> dict[str, Any]:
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


def first_seen_steps(entries: list[dict[str, Any]]) -> list[str]:
    seen: list[str] = []
    for entry in entries:
        if entry["step"] not in seen:
            seen.append(entry["step"])
    return seen


def test_backend_acceptance_runs_full_stub_loop_and_closed_loop_without_api_keys(
    client: TestClient,
) -> None:
    health = client.get("/healthz")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
    assert client.get("/api/objectives").json() == []

    missing_success = {**FIXTURE_OBJECTIVE_A, "success_criteria": " "}
    assert_error(
        client.post("/api/objectives", json=missing_success),
        400,
        "success_criteria is required",
    )
    missing_falsification = {**FIXTURE_OBJECTIVE_A, "falsification": ""}
    assert_error(
        client.post("/api/objectives", json=missing_falsification),
        400,
        "falsification is required",
    )
    assert client.get("/api/objectives").json() == []

    objective = create_objective(client)
    optional_scope_objective = create_objective(client, FIXTURE_OBJECTIVE_B)
    assert objective["question"] == FIXTURE_OBJECTIVE_A["question"]
    assert objective["falsification"] == FIXTURE_OBJECTIVE_A["falsification"]
    assert optional_scope_objective["exclusion_scope"] is None

    first_round_response = client.post(f"/api/objectives/{objective['id']}/rounds")
    assert first_round_response.status_code == 201
    first_round = first_round_response.json()
    assert first_round["objective_id"] == objective["id"]
    assert first_round["index"] == 1
    assert first_round["status"] == "completed"
    assert first_seen_steps(first_round["evidence"]) == LOOP_STEPS

    fetched_round = client.get(f"/api/rounds/{first_round['id']}")
    assert fetched_round.status_code == 200
    assert generated_signature(fetched_round.json()) == generated_signature(first_round)

    ledger_response = client.get(f"/api/rounds/{first_round['id']}/ledger")
    assert ledger_response.status_code == 200
    ledger = ledger_response.json()
    assert first_seen_steps(ledger) == LOOP_STEPS
    assert any(entry["contradiction"] for entry in ledger)
    assert any(entry["provenance_link"] for entry in ledger)

    evidence_response = client.get(f"/api/rounds/{first_round['id']}/ledger?step=evidence")
    assert evidence_response.status_code == 200
    evidence_entries = evidence_response.json()
    assert {entry["step"] for entry in evidence_entries} == {"evidence"}
    assert {
        (entry["species"], entry["cell_line"], entry["assay"], entry["dataset"])
        for entry in evidence_entries
    } >= {
        ("human", "fixture-default-H", "default reporter", "default-fixture-v1"),
        ("mouse", "fixture-default-M", "default reporter", "default-fixture-v1"),
    }
    assert_error(
        client.get(f"/api/rounds/{first_round['id']}/ledger?step=external_db_search"),
        400,
        "Invalid step: external_db_search",
    )

    hypotheses = first_round["hypotheses"]
    assert len(hypotheses) >= 5
    assert all(hypothesis["text"] for hypothesis in hypotheses)
    assert all(hypothesis["mechanism_sketch"] for hypothesis in hypotheses)
    assert all(hypothesis["expected_readout"] for hypothesis in hypotheses)
    assert all(hypothesis["validation_path"] for hypothesis in hypotheses)
    assert all(hypothesis["falsifier"].strip() for hypothesis in hypotheses)

    ranking_response = client.get(f"/api/rounds/{first_round['id']}/hypotheses")
    assert ranking_response.status_code == 200
    ranking = ranking_response.json()
    top = ranking["top"]
    rejected = ranking["rejected"]
    assert [hypothesis["rank"] for hypothesis in top] == [1, 2, 3]
    assert len(rejected) >= 2
    assert all(hypothesis["reject_reason"] is None for hypothesis in top)
    assert all(hypothesis["reject_reason"] for hypothesis in rejected)

    for hypothesis in hypotheses:
        expected_score = round(
            RANK_WEIGHTS["novelty"] * hypothesis["novelty"]
            + RANK_WEIGHTS["testability"] * hypothesis["testability"]
            + RANK_WEIGHTS["plausibility"] * hypothesis["plausibility"]
            + RANK_WEIGHTS["confounder_risk"] * hypothesis["confounder_risk"]
            + RANK_WEIGHTS["cost"] * hypothesis["cost"],
            4,
        )
        assert hypothesis["rank_score"] == pytest.approx(expected_score)

    corpus = json.loads((BACKEND_ROOT / "app/fixtures/corpus.json").read_text(encoding="utf-8"))
    default_profile = next(profile for profile in corpus["profiles"] if profile["key"] == "default")
    highest_literature_candidate = max(
        default_profile["hypotheses"],
        key=lambda candidate: candidate["literature_count"],
    )
    highest_literature_hypothesis = next(
        hypothesis for hypothesis in hypotheses
        if hypothesis["text"] == highest_literature_candidate["text"]
    )
    assert highest_literature_hypothesis["rank"] is None
    assert highest_literature_hypothesis["reject_reason"]

    plan_hypothesis_ids = {plan["hypothesis_id"] for plan in first_round["plans"]}
    assert len(first_round["plans"]) == 3
    assert plan_hypothesis_ids == {hypothesis["id"] for hypothesis in top}
    assert all(
        plan[field]
        for plan in first_round["plans"]
        for field in (
            "readout",
            "control",
            "method",
            "success_threshold",
            "failure_threshold",
        )
    )

    analysis_hypothesis_ids = {item["hypothesis_id"] for item in first_round["analysis"]}
    assert len(first_round["analysis"]) == 3
    assert analysis_hypothesis_ids == {hypothesis["id"] for hypothesis in top}
    assert {item["verdict"] for item in first_round["analysis"]} <= ALLOWED_VERDICTS
    assert all(item["interpretation"] for item in first_round["analysis"])
    assert any(item["next_round_rule"] for item in first_round["analysis"])
    assert any(
        item["verdict"] == "refuted" and item["failure_reason"]
        for item in first_round["analysis"]
    )

    second_round_response = client.post(f"/api/objectives/{objective['id']}/rounds")
    assert second_round_response.status_code == 201
    second_round = second_round_response.json()
    assert second_round["objective_id"] == objective["id"]
    assert second_round["index"] == 2
    assert first_seen_steps(second_round["evidence"]) == LOOP_STEPS
    assert {entry["round_id"] for entry in first_round["evidence"]} == {first_round["id"]}
    assert {entry["round_id"] for entry in second_round["evidence"]} == {second_round["id"]}

    first_texts = {hypothesis["text"] for hypothesis in first_round["hypotheses"]}
    second_texts = {hypothesis["text"] for hypothesis in second_round["hypotheses"]}
    assert first_texts != second_texts
    assert any(
        hypothesis["uncertainty_note"]
        and "Prior failure context:" in hypothesis["uncertainty_note"]
        for hypothesis in second_round["hypotheses"]
    )

    refreshed_objective = client.get(f"/api/objectives/{objective['id']}").json()
    untouched_objective = client.get(
        f"/api/objectives/{optional_scope_objective['id']}"
    ).json()
    assert [round_["index"] for round_ in refreshed_objective["rounds"]] == [1, 2]
    assert untouched_objective["rounds"] == []
    assert untouched_objective["status"] == "draft"

    repeated_objective = create_objective(client, FIXTURE_OBJECTIVE_A)
    repeated_round = client.post(
        f"/api/objectives/{repeated_objective['id']}/rounds"
    ).json()
    assert repeated_round["id"] != first_round["id"]
    assert repeated_round["objective_id"] != first_round["objective_id"]
    assert generated_signature(repeated_round) == generated_signature(first_round)


def test_frontend_acceptance_composes_required_screens_and_typed_api_client() -> None:
    api = project_text("frontend/lib/api.ts")
    page = project_text("frontend/app/page.tsx")
    form = project_text("frontend/components/objective-form.tsx")
    console = project_text("frontend/components/loop-console.tsx")
    stage_rail = project_text("frontend/components/stage-rail.tsx")
    ledger = project_text("frontend/components/evidence-ledger.tsx")
    card = project_text("frontend/components/hypothesis-card.tsx")
    ranking_board = project_text("frontend/components/ranking-board.tsx")
    round_controls = project_text("frontend/components/round-controls.tsx")
    validation_panel = project_text("frontend/components/validation-analysis-panel.tsx")

    for endpoint in (
        "getHealth",
        "createObjective",
        "listObjectives",
        "getObjective",
        "runRound",
        "getRound",
        "getRoundLedger",
        "getRoundHypotheses",
    ):
        assert f"function {endpoint}" in api

    assert "NEXT_PUBLIC_API_BASE" in api
    assert '"http://localhost:8000"' in api
    assert "class ApiError" in api
    assert "Network error: could not reach the backend API" in api
    assert "export const LOOP_STEPS" in api
    for step in LOOP_STEPS:
        assert f'"{step}"' in api
    assert "export const RANK_WEIGHTS" in api
    assert "literature" in api.lower()
    assert "literature_count" not in api
    assert "source_count" not in api

    assert "LoopConsole" in page
    assert "candidate-hypothesis engine" in page
    assert "falsifiable candidates, not biological" in page
    assert "Every hypothesis carries a falsifier" in page

    for label in (
        "Research question",
        "Success criteria",
        "Exclusion scope",
        "Falsification rule",
    ):
        assert label in form
    assert "noValidate" in form
    assert 'aria-required="true"' in form
    assert 'role="alert"' in form
    assert "Success criteria are required." in form
    assert "A falsification rule is required" in form
    assert "exclusion_scope: exclusionScope.trim() ? exclusionScope.trim() : null" in form
    assert "err instanceof ApiError" in form

    for api_call in (
        "listObjectives",
        "getObjective",
        "getRound",
        "runRound",
    ):
        assert api_call in console
    assert "No objectives yet. Create one to begin." in console
    assert "This round is marked failed. Committed partial outputs below are" in console
    assert "The round failed. Any committed partial outputs are preserved on the backend." in console

    assert "LOOP_STEPS.map" in stage_rail
    assert 'aria-label="Loop stages"' in stage_rail
    assert 'e.step === "evidence"' in stage_rail
    assert "EvidenceLedger entries={evidenceStepEntries}" in stage_rail
    assert "RankingBoard top={round.hypotheses} rejected={[]}" in stage_rail
    assert "RankingBoard top={top} rejected={rejected}" in stage_rail
    assert "ValidationAnalysisPanel" in stage_rail
    assert "objective.falsification" in stage_rail

    for column in (
        "Claim",
        "Source",
        "Species",
        "Assay",
        "Confidence",
        "Contradiction",
    ):
        assert column in ledger
    assert "entry.cell_line" in ledger
    assert "entry.dataset" in ledger
    assert "Claim-level evidence ledger" in ledger
    assert "not a biological" in ledger

    for label in (
        "Mechanism sketch",
        "Expected readout",
        "Validation path",
        "Falsifier",
        "Novelty",
        "Testability",
        "Plausibility",
        "Confounder risk",
        "Cost",
        "Reject reason",
    ):
        assert label in card
    assert "Rank {h.rank}" in card
    assert "rank_score" in card
    assert "Literature count is deliberately not a term." in card
    assert "sortedTop" in ranking_board
    assert "sortedRejected" in ranking_board
    assert "Rejected candidates" in ranking_board

    assert "Run next round" in round_controls
    assert "Candidate set changed" in round_controls
    assert "previous.analysis" in round_controls
    assert "a.next_round_rule" in round_controls
    assert 'htmlFor="round-select"' in round_controls
    assert "focus-visible:ring-2" in round_controls

    for label in (
        "Readout",
        "Control",
        "Method",
        "Success threshold",
        "Failure threshold",
        "Interpretation",
        "Failure reason",
        "Revised candidate",
        "Next-round rule (closed loop)",
    ):
        assert label in validation_panel
    assert "hypothesis_id" in validation_panel
    assert "Idea only" in validation_panel
    assert "No plan was produced" in validation_panel

    visible_sources = "\n".join(
        [page, form, console, stage_rail, ledger, card, round_controls, validation_panel]
    )
    assert "API key" not in visible_sources
    assert "login" not in visible_sources.lower()
    assert "sign in" not in visible_sources.lower()
    assert "PubMed" not in visible_sources
    assert "GEO" not in visible_sources
    assert "TCGA" not in visible_sources
    assert "ChEMBL" not in visible_sources
    assert "wet-lab" not in visible_sources.lower()


def test_declared_acceptance_commands_cover_backend_frontend_and_ci_gates() -> None:
    readme = project_text("README.md")
    workflow = project_text(".github/workflows/ci.yml")
    package_json = json.loads(project_text("frontend/package.json"))
    backend_pyproject = project_text("backend/pyproject.toml")

    assert "uvicorn app.main:app" in readme
    assert 'GET /healthz' in readme
    assert "pytest -q" in readme
    assert "SQLite fallback" in readme
    assert "bun install" in readme
    assert "bun run build" in readme
    assert "bun run typecheck" in readme
    assert "bun test" in readme
    assert "No API keys" in readme
    assert "candidate-hypothesis engine" in readme

    assert "backend-pytest:" in workflow
    assert "unset DATABASE_URL TEST_DATABASE_URL" in workflow
    assert "pytest -q" in workflow
    assert "frontend-type-structure:" in workflow
    assert "needs: backend-pytest" in workflow
    assert "bun install" in workflow
    assert "bun run typecheck" in workflow
    assert "bun test" in workflow
    assert "postgres:" not in workflow

    assert package_json["scripts"]["build"] == "next build"
    assert package_json["scripts"]["typecheck"] == "tsc --noEmit"
    assert package_json["scripts"]["test"] == "bun test"
    assert 'testpaths = ["tests"]' in backend_pyproject
    assert 'addopts = "-q"' in backend_pyproject
