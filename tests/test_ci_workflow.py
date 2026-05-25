from __future__ import annotations

import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = PROJECT_ROOT / ".github" / "workflows" / "ci.yml"


def read_project_file(relative_path: str) -> str:
    return (PROJECT_ROOT / relative_path).read_text(encoding="utf-8")


def read_workflow() -> str:
    return WORKFLOW_PATH.read_text(encoding="utf-8")


def extract_job(workflow: str, job_id: str) -> str:
    lines = workflow.splitlines()
    start_marker = f"  {job_id}:"
    try:
        start = lines.index(start_marker)
    except ValueError as exc:
        raise AssertionError(f"Missing workflow job {job_id!r}") from exc

    end = len(lines)
    for index in range(start + 1, len(lines)):
        line = lines[index]
        if (
            line.startswith("  ")
            and not line.startswith("    ")
            and line.strip().endswith(":")
        ):
            end = index
            break
    return "\n".join(lines[start:end])


def test_ci_workflow_runs_on_review_events_and_cancels_superseded_runs() -> None:
    workflow = read_workflow()

    assert WORKFLOW_PATH.exists()
    assert workflow.startswith("name: CI")
    assert "on:" in workflow
    assert "  push:" in workflow
    assert "  pull_request:" in workflow
    assert "  workflow_dispatch:" in workflow
    assert "concurrency:" in workflow
    assert "group: bioml-ci-${{ github.ref }}" in workflow
    assert "cancel-in-progress: true" in workflow


def test_backend_pytest_job_is_the_primary_offline_sqlite_gate() -> None:
    workflow = read_workflow()
    backend_job = extract_job(workflow, "backend-pytest")

    assert "name: Backend pytest (offline SQLite)" in backend_job
    assert "runs-on: ubuntu-latest" in backend_job
    assert "SQLITE_PATH: \":memory:\"" in backend_job
    assert "uses: actions/checkout@v4" in backend_job
    assert "uses: actions/setup-python@v5" in backend_job
    assert 'python-version: "3.10"' in backend_job
    assert "working-directory: backend" in backend_job
    assert "python -m pip install -e \".[test]\"" in backend_job
    assert "unset DATABASE_URL TEST_DATABASE_URL" in backend_job
    assert "pytest -q" in backend_job

    assert "needs:" not in backend_job
    assert "services:" not in backend_job
    assert "postgres:" not in backend_job
    assert "DATABASE_URL:" not in backend_job
    assert "TEST_DATABASE_URL:" not in backend_job
    assert "uvicorn" not in backend_job
    assert "docker compose" not in backend_job


def test_frontend_checks_wait_for_backend_gate_and_use_bun_only() -> None:
    workflow = read_workflow()
    frontend_job = extract_job(workflow, "frontend-type-structure")

    assert "name: Frontend type and structure checks" in frontend_job
    assert "needs: backend-pytest" in frontend_job
    assert "uses: oven-sh/setup-bun@v2" in frontend_job
    assert 'bun-version: "1.2.0"' in frontend_job
    assert "working-directory: frontend" in frontend_job
    assert "run: bun install" in frontend_job
    assert "run: bun run typecheck" in frontend_job
    assert "run: bun test" in frontend_job

    for forbidden_command in (
        "npm ",
        "pnpm ",
        "yarn ",
        "node ",
        "bun run dev",
        "bun run build",
    ):
        assert forbidden_command not in frontend_job


def test_ci_docs_and_frontend_scripts_match_workflow_commands() -> None:
    workflow = read_workflow()
    readme = read_project_file("README.md")
    package_json = json.loads(read_project_file("frontend/package.json"))

    assert "CI gates" in readme
    assert "Backend" in readme
    assert "primary" in readme
    assert "offline gate" in readme
    assert "DATABASE_URL" in readme
    assert "TEST_DATABASE_URL" in readme
    assert "SQLite fallback" in readme
    assert "Frontend" in readme
    assert "bun install" in readme
    assert "bun run typecheck" in readme
    assert "bun test" in readme
    assert "No API keys" in readme
    assert "Postgres server" in readme

    assert package_json["scripts"]["typecheck"] == "tsc --noEmit"
    assert package_json["scripts"]["test"] == "bun test"

    assert "run: bun run typecheck" in workflow
    assert "run: bun test" in workflow
