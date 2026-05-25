# 실행 가이드

> 언어: [English](./RUN_GUIDE.md) · **한국어** · [인덱스로](./INDEX.ko.md)

로컬 개발/실행/테스트 안내. 소스: 루트 `README.md`, `backend/README.md`, `frontend/README.md`,
`backend/pyproject.toml`, `frontend/package.json`, `.env.example`.

## 사전 요구 사항

| 도구 | 버전 | 용도 |
|---|---|---|
| Python | 3.10+ | 백엔드 |
| bun | 1.2+ | 프런트엔드(`bun` 사용, npm/pnpm/yarn/node 금지) |
| Docker + Docker Compose | 최신 | 풀스택 실행(선택) |
| PostgreSQL | 16(Docker 경유) | 백엔드 런타임 DB(테스트는 SQLite 가능) |

API 키는 필요 없습니다 — MVP는 로컬 픽스처에서 무비용으로 결정론적으로 실행됩니다.

## 옵션 A — docker-compose로 풀스택 (가장 간단)

```bash
cp .env.example .env
docker compose up --build
```

- 프런트엔드: `http://localhost:3000`
- 백엔드: `http://localhost:8000`(`GET /healthz` → `{"status":"ok"}`)

중지 및 볼륨 제거:

```bash
docker compose down -v
```

포트, 환경 변수, 네트워킹 세부는 [DEPLOY](./DEPLOY.ko.md)를 참고하세요.

## 옵션 B — 서비스 개별 실행

### 백엔드 (FastAPI + Uvicorn)

`backend/`에서(Python 3.10+):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# API 실행 (DATABASE_URL로 도달 가능한 Postgres 필요)
export DATABASE_URL=postgresql+psycopg://bioml:bioml@localhost:5432/bioml
uvicorn app.main:app --reload --port 8000
```

테이블은 기동 시 `Base.metadata.create_all`로 자동 생성됩니다.

Postgres가 준비되지 않았다면 `DATABASE_URL`과 `TEST_DATABASE_URL`이 모두 미설정일 때 백엔드는 로컬
SQLite 파일로 폴백합니다(`SQLITE_PATH`로 덮어쓰기, 기본 `bioml.db`). 이는 주로 테스트 경로용입니다.

### 프런트엔드 (Next.js, bun 툴체인)

`frontend/`에서(`bun` 사용, npm/pnpm/yarn/node 금지):

```bash
cd frontend
bun install
bun run dev          # http://localhost:3000 개발 서버
# 또는
bun run build        # 프로덕션 빌드
bun run start        # 프로덕션 빌드 서빙
```

`NEXT_PUBLIC_API_BASE`(기본 `http://localhost:8000`)로 클라이언트를 백엔드에 연결합니다.
`frontend/.env.example`이 제공됩니다.

## DB 초기화

- **런타임** = `DATABASE_URL`(`psycopg` v3)을 통한 PostgreSQL. 스키마는 기동 시
  `Base.metadata.create_all`로 생성 — MVP에는 수동 마이그레이션 단계가 없습니다(Alembic은 문서화된
  다음 단계).
- `db/schema.sql`은 사람/DBA용 **참조** PostgreSQL DDL이며, 런타임에 적용되지 **않습니다**(ORM이 기준
  소스).
- **테스트** = `TEST_DATABASE_URL`이 미설정일 때 SQLite 폴백이므로 스위트가 오프라인에서 통과합니다.

## 테스트

### 백엔드 (pytest, 오프라인)

```bash
cd backend
pip install -e ".[test]"     # pytest + httpx 설치
pytest -q
```

`DATABASE_URL`/`TEST_DATABASE_URL`이 미설정이면 SQLite 폴백으로 완전히 오프라인 실행됩니다 —
**Postgres 서버 불필요**. Postgres로 테스트하려면 `TEST_DATABASE_URL`을 Postgres URL로 설정하세요.
백엔드 테스트는 `backend/tests/`에 있습니다
(`test_backend_api.py`, `test_loop_engine.py`, `test_schemas.py`, `test_data_model.py`).

### 프런트엔드 (bun)

```bash
cd frontend
bun install
bun run typecheck    # tsc --noEmit
bun test             # frontend/tests/ 의 구조/기초 테스트
```

### 저장소 레벨 테스트

```bash
# 저장소 루트에서, 백엔드 venv 내에서(pytest는 test extra)
pytest -q tests/
```

`tests/`에는 인프라/수용 검사(`test_root_infra.py`, `test_ci_workflow.py`,
`test_qa_acceptance.py`)가 있습니다.

## 빠른 스모크 테스트 (API)

백엔드 실행 중:

```bash
# 헬스
curl http://localhost:8000/healthz

# 목표 생성
curl -X POST http://localhost:8000/api/objectives \
  -H 'Content-Type: application/json' \
  -d '{"question":"Q","success_criteria":"SC","falsification":"틀렸다고 판정하는 방법"}'

# 라운드 실행 (이전 응답의 id 사용)
curl -X POST http://localhost:8000/api/objectives/<OBJECTIVE_ID>/rounds -d '{}'
```
