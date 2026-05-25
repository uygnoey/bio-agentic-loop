# Development Deliverables

- phase: **docs**
- units done: **11/11**
- total cost: **$109.2350**
- stack: {'stack': '아키텍트가 spec 기반으로 결정 (architect decides from the spec)'}

## Work units

| id | status | test | files | title |
|---|---|---|---|---|
| data-model | done | pass | 6 | PostgreSQL schema + SQLAlchemy ORM models |
| backend-schemas | done | pass | 3 | Pydantic v2 request/response schemas |
| loop-engine | done | pass | 6 | LoopEngine + AgentProvider + StubAgentProvider + fixtures |
| backend-api | done | pass | 6 | FastAPI app + routers (objectives, rounds, ledger) |
| backend-tests | done | pass | 6 | Backend pytest suite (offline SQLite gate) |
| frontend-foundation | done | pass | 22 | Next.js + Tailwind + shadcn/ui scaffold & API client |
| frontend-screens | done | pass | 12 | Frontend screens wired to live data |
| frontend-tests | done | pass | 14 | Frontend pure-function unit tests (bun test) |
| root-infra | done | pass | 12 | docker-compose, .env.example, root README |
| ci | done | pass | 4 | CI pipeline (backend pytest offline gate) |
| qa-acceptance | done | pass | 5 | End-to-end QA against Definition of Done |

## Design & shared artifacts

- docs/design/architecture.md
- docs/design/api.md
- docs/design/data-model.md
- docs/test/e2e-sheet.md
- .orchestrator/results/cicd__global.json
- docs/INDEX.md
- docs/INDEX.ko.md
- docs/ARCHITECTURE.md
- docs/ARCHITECTURE.ko.md
- docs/ERD.md
- docs/ERD.ko.md
- docs/SEQUENCE.md
- docs/SEQUENCE.ko.md
- docs/DB_TABLES.md
- docs/DB_TABLES.ko.md
- docs/API.md
- docs/API.ko.md
- docs/USER_MANUAL.md
- docs/USER_MANUAL.ko.md
- docs/DEPLOY.md
- docs/DEPLOY.ko.md
- docs/RUN_GUIDE.md
- docs/RUN_GUIDE.ko.md

## Per-unit files

### data-model — PostgreSQL schema + SQLAlchemy ORM models
- backend/app/db.py
- backend/app/models.py
- backend/app/__init__.py
- db/README.md
- db/schema.sql
- backend/tests/test_data_model.py

### backend-schemas — Pydantic v2 request/response schemas
- backend/app/schemas.py
- backend/tests/test_schemas.py
- .orchestrator/results/qa__backend-schemas.json

### loop-engine — LoopEngine + AgentProvider + StubAgentProvider + fixtures
- backend/app/loop/providers.py
- backend/app/loop/engine.py
- backend/app/fixtures/corpus.json
- backend/app/fixtures/assay_results.json
- backend/tests/test_loop_engine.py
- .orchestrator/results/qa__loop-engine.json

### backend-api — FastAPI app + routers (objectives, rounds, ledger)
- backend/app/main.py
- backend/app/api/common.py
- backend/app/api/objectives.py
- backend/app/api/rounds.py
- backend/requirements.txt
- backend/tests/test_backend_api.py

### backend-tests — Backend pytest suite (offline SQLite gate)
- db/README.md
- db/schema.sql
- backend/tests/test_backend_api.py
- backend/tests/test_loop_engine.py
- backend/tests/test_data_model.py
- backend/tests/test_schemas.py

### frontend-foundation — Next.js + Tailwind + shadcn/ui scaffold & API client
- frontend/package.json
- frontend/tsconfig.json
- frontend/next.config.mjs
- frontend/next-env.d.ts
- frontend/tailwind.config.ts
- frontend/postcss.config.js
- frontend/components.json
- frontend/.gitignore
- frontend/.env.example
- frontend/app/layout.tsx
- frontend/app/page.tsx
- frontend/app/globals.css
- frontend/components/ui/button.tsx
- frontend/components/ui/card.tsx
- frontend/components/ui/input.tsx
- frontend/components/ui/textarea.tsx
- frontend/components/ui/table.tsx
- frontend/components/ui/tabs.tsx
- frontend/components/ui/badge.tsx
- frontend/lib/utils.ts
- frontend/lib/api.ts
- frontend/tests/frontend-foundation.test.ts

### frontend-screens — Frontend screens wired to live data
- frontend/app/page.tsx
- frontend/lib/format.ts
- frontend/components/objective-form.tsx
- frontend/components/evidence-ledger.tsx
- frontend/components/hypothesis-card.tsx
- frontend/components/ranking-board.tsx
- frontend/components/validation-analysis-panel.tsx
- frontend/components/stage-rail.tsx
- frontend/components/round-controls.tsx
- frontend/components/loop-console.tsx
- frontend/tests/frontend-screens.test.ts
- frontend/tests/frontend-tests.test.ts

### frontend-tests — Frontend pure-function unit tests (bun test)
- frontend/lib/hypotheses.ts
- frontend/tests/frontend-tests.test.ts
- backend/app/schemas.py
- backend/app/main.py
- backend/app/api/__init__.py
- backend/app/api/common.py
- backend/app/api/objectives.py
- backend/app/api/rounds.py
- backend/app/loop/__init__.py
- backend/app/loop/providers.py
- backend/app/loop/engine.py
- backend/app/fixtures/corpus.json
- backend/app/fixtures/assay_results.json
- .orchestrator/results/qa__frontend-tests.json

### root-infra — docker-compose, .env.example, root README
- frontend/README.md
- docker-compose.yml
- .env.example
- README.md
- backend/README.md
- backend/requirements.txt
- backend/Dockerfile
- backend/.dockerignore
- frontend/Dockerfile
- frontend/.dockerignore
- backend/pyproject.toml
- tests/test_root_infra.py

### ci — CI pipeline (backend pytest offline gate)
- .github/workflows/ci.yml
- README.md
- tests/test_ci_workflow.py
- .orchestrator/results/test-engineer__ci.json

### qa-acceptance — End-to-end QA against Definition of Done
- db/schema.sql
- db/README.md
- tests/test_qa_acceptance.py
- .orchestrator/results/test-engineer__qa-acceptance.json
- .orchestrator/results/qa__qa-acceptance.json

See `docs/RUN_GUIDE.md` for how to run.
