from __future__ import annotations

import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def read_project_file(relative_path: str) -> str:
    return (PROJECT_ROOT / relative_path).read_text(encoding="utf-8")


def uncommented_env_keys(env_text: str) -> set[str]:
    keys: set[str] = set()
    for raw_line in env_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        keys.add(line.split("=", 1)[0])
    return keys


def test_env_example_documents_runtime_and_offline_test_configuration() -> None:
    env_text = read_project_file(".env.example")
    keys = uncommented_env_keys(env_text)

    assert {
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
        "POSTGRES_DB",
        "DATABASE_URL",
        "NEXT_PUBLIC_API_BASE",
        "CORS_ALLOW_ORIGINS",
    } <= keys

    assert "postgresql+psycopg://bioml:bioml@localhost:5432/bioml" in env_text
    assert "TEST_DATABASE_URL" in env_text
    assert "SQLite" in env_text
    assert "pytest" in env_text
    assert "NEXT_PUBLIC_API_BASE=http://localhost:8000" in env_text
    assert "CORS_ALLOW_ORIGINS=http://localhost:3000" in env_text
    assert "API keys" in env_text
    assert "StubAgentProvider" in env_text


def test_docker_compose_wires_postgres_backend_and_frontend_services() -> None:
    compose = read_project_file("docker-compose.yml")

    assert "postgres:" in compose
    assert "backend:" in compose
    assert "frontend:" in compose
    assert "image: postgres:16-alpine" in compose
    assert '"5432:5432"' in compose
    assert '"8000:8000"' in compose
    assert '"3000:3000"' in compose
    assert "pg_isready" in compose
    assert "condition: service_healthy" in compose

    assert "DATABASE_URL: postgresql+psycopg://" in compose
    assert "@postgres:5432/" in compose
    assert "uvicorn app.main:app --host 0.0.0.0 --port 8000" in compose
    assert "CORS_ALLOW_ORIGINS: ${CORS_ALLOW_ORIGINS:-http://localhost:3000}" in compose

    assert "NEXT_PUBLIC_API_BASE: ${NEXT_PUBLIC_API_BASE:-http://localhost:8000}" in compose
    assert "command: bun run start" in compose
    assert "postgres_data:" in compose


def test_root_readme_covers_mvp_boundary_and_run_commands() -> None:
    readme = read_project_file("README.md")
    lower_readme = readme.lower()

    assert "docker compose up --build" in readme
    assert "docker compose down -v" in readme
    assert "uvicorn app.main:app" in readme
    assert "pytest -q" in readme
    assert "bun install" in readme
    assert "bun run dev" in readme
    assert "bun run build" in readme
    assert "bun test" in readme

    assert "candidate-hypothesis engine" in lower_readme
    assert "falsifiable candidate" in lower_readme
    assert "not biological evidence" in lower_readme
    assert "falsifier" in readme
    assert "no api keys" in lower_readme
    assert "fixed-fixture corpus" in lower_readme
    assert "StubAgentProvider" in readme
    assert "SQLite fallback" in readme
    assert "no database server" in readme

    for out_of_scope in ("Real LLM provider", "PubMed", "GEO", "TCGA", "ChEMBL", "Authentication", "Alembic"):
        assert out_of_scope in readme


def test_backend_metadata_and_readme_match_backend_infra_contract() -> None:
    pyproject = read_project_file("backend/pyproject.toml")
    backend_readme = read_project_file("backend/README.md")

    assert 'requires-python = ">=3.10"' in pyproject
    for dependency in (
        "fastapi",
        "uvicorn[standard]",
        "pydantic",
        "sqlalchemy",
        "psycopg[binary]",
    ):
        assert dependency in pyproject

    assert "pytest" in pyproject
    assert "httpx" in pyproject
    assert 'testpaths = ["tests"]' in pyproject
    assert 'addopts = "-q"' in pyproject

    assert "uvicorn app.main:app --reload --port 8000" in backend_readme
    assert "DATABASE_URL" in backend_readme
    assert "TEST_DATABASE_URL" in backend_readme
    assert "CORS_ALLOW_ORIGINS" in backend_readme
    assert "pytest -q" in backend_readme
    assert "SQLite fallback" in backend_readme
    assert "no Postgres required" in backend_readme
    assert "StubAgentProvider" in backend_readme


def test_frontend_readme_and_package_preserve_bun_only_frontend_contract() -> None:
    frontend_readme = read_project_file("frontend/README.md")
    package_json = json.loads(read_project_file("frontend/package.json"))

    assert package_json["scripts"]["dev"] == "next dev"
    assert package_json["scripts"]["build"] == "next build"
    assert package_json["scripts"]["start"] == "next start"
    assert package_json["scripts"]["test"] == "bun test"
    assert "next" in package_json["dependencies"]
    assert "react" in package_json["dependencies"]
    assert "tailwindcss" in package_json["devDependencies"]
    assert "typescript" in package_json["devDependencies"]

    for command in (
        "bun install",
        "bun run dev",
        "bun run build",
        "bunx tsc --noEmit",
        "bun test",
    ):
        assert command in frontend_readme

    assert "do **not** use `npm` / `pnpm` / `yarn` / `node` directly" in frontend_readme
    assert "NEXT_PUBLIC_API_BASE" in frontend_readme
    assert "lib/api.ts" in frontend_readme
    assert "shadcn/ui" in frontend_readme
    assert "candidate-hypothesis engine" in frontend_readme
    assert "falsifiable candidates, not biological" in frontend_readme
