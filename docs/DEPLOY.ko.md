# 배포 가이드

> 언어: [English](./DEPLOY.md) · **한국어** · [인덱스로](./INDEX.ko.md)

전체 스택을 배포/실행하는 방법. 소스: `docker-compose.yml`, `.env.example`,
`backend/Dockerfile`, `frontend/Dockerfile`, `.github/workflows/ci.yml`.

## 서비스와 포트

| 서비스 | 이미지 / 빌드 | 호스트 포트 | 컨테이너 명령 |
|---|---|---|---|
| `postgres` | `postgres:16-alpine` | 5432 | (기본) |
| `backend` | `./backend` 빌드(`python:3.12-slim`) | 8000 | `uvicorn app.main:app --host 0.0.0.0 --port 8000` |
| `frontend` | `./frontend` 빌드(`oven/bun:1.2`) | 3000 | `bun run start` |

`backend`는 `postgres`가 healthy(`pg_isready`)가 될 때까지 대기하고, `frontend`는 `backend`에
의존합니다. 명명 볼륨 `postgres_data`가 데이터베이스를 영속화합니다.

## 환경 변수

`.env.example`을 `.env`로 복사합니다(플레이스홀더로 충분 — **실제 비밀 없음**, API 키 없음, 무비용):

```bash
cp .env.example .env
```

| 변수 | 기본값 | 사용처 | 목적 |
|---|---|---|---|
| `POSTGRES_USER` | `bioml` | postgres | DB 사용자 |
| `POSTGRES_PASSWORD` | `bioml` | postgres | DB 비밀번호 |
| `POSTGRES_DB` | `bioml` | postgres | DB 이름 |
| `DATABASE_URL` | `postgresql+psycopg://bioml:bioml@localhost:5432/bioml` | backend(호스트 실행) | SQLAlchemy 연결(psycopg v3) |
| `TEST_DATABASE_URL` | 미설정 | backend 테스트 | 설정 시 테스트가 이 Postgres 사용; 미설정 ⇒ SQLite 폴백 |
| `NEXT_PUBLIC_API_BASE` | `http://localhost:8000` | frontend | 브라우저용 백엔드 기준 URL |
| `CORS_ALLOW_ORIGINS` | `http://localhost:3000` | backend | 허용 CORS 오리진(쉼표 구분) |

> **중요 — 호스트 vs compose 네트워킹.** compose 네트워크 내부에서 백엔드는 Postgres에 호스트
> `postgres`(서비스 이름)로 도달합니다. compose `backend` 서비스는 컨테이너 `DATABASE_URL`을
> `POSTGRES_*`로부터 `postgresql+psycopg://...@postgres:5432/...`로 구성하며, `.env`의
> `DATABASE_URL`(호스트 실행용으로 `localhost`를 가리킴)을 사용하지 **않습니다**.
> `NEXT_PUBLIC_API_BASE`는 사용자 **브라우저**에서 도달 가능해야 합니다 — 즉 compose 내부 호스트명이
> 아니라 호스트에 게시된 백엔드 포트입니다.

LLM/프로바이더 API 키는 존재하지도 필요하지도 않습니다(결정론적 `StubAgentProvider` + 로컬 픽스처).

## docker-compose로 배포

```bash
cp .env.example .env          # 플레이스홀더로 충분
docker compose up --build
```

그다음 엽니다:

- 프런트엔드: `http://localhost:3000`
- 백엔드 API: `http://localhost:8000`(헬스 체크: `GET /healthz` → `{"status":"ok"}`)

정리(Postgres 볼륨 포함):

```bash
docker compose down -v
```

## 기동 시 일어나는 일

1. `postgres`가 시작되고 healthy가 됩니다.
2. `backend`가 시작됩니다; FastAPI 기동 시 `Base.metadata.create_all`이 Postgres DB에 모든 테이블을
   생성합니다(Alembic 마이그레이션 단계 없음 — 문서화된 다음 단계).
3. `frontend`가 `NEXT_PUBLIC_API_BASE`를 빌드에 포함하여(`bun run build`) 빌드되고 `bun run start`로
   서빙됩니다.

## 이미지 빌드 세부

- **Backend**(`backend/Dockerfile`): `python:3.12-slim`, `requirements.txt`
  설치(fastapi, uvicorn[standard], pydantic, sqlalchemy, psycopg[binary]), 소스 복사, 포트 8000에서
  uvicorn 실행.
- **Frontend**(`frontend/Dockerfile`): `oven/bun:1.2`, `NEXT_PUBLIC_API_BASE`를 빌드 인수로 받음,
  `bun install` 후 `bun run build`, 포트 3000에서 `bun run start`로 서빙.

## CI / 검증

`.github/workflows/ci.yml`은 push, pull request, 수동 디스패치에서 실행됩니다:

1. **Backend pytest (offline SQLite)** — `SQLITE_PATH=":memory:"` 설정, `backend`를 `test` extra로
   설치, `DATABASE_URL`/`TEST_DATABASE_URL` 해제 후 `backend/`에서 `pytest -q` 실행. 이것이 기본
   게이트이며 Postgres 서버가 필요 없습니다.
2. **Frontend type and structure checks** — 백엔드 게이트 통과 후 bun 1.2 설정, `frontend/`에서
   `bun install`, `bun run typecheck`, `bun test` 실행.

CI 경로에는 API 키, 외부 생물학 DB, Postgres 서버, 로컬 설치가 필요 없습니다.

## 프로덕션 참고 / 다음 단계

- `Base.metadata.create_all`을 **Alembic 마이그레이션**으로 대체(다음 단계).
- Postgres 자격 증명은 플랫폼의 시크릿 스토어로 관리; 실제 비밀은 절대 커밋하지 않음.
- localhost를 넘어 배포할 때는 `NEXT_PUBLIC_API_BASE`와 `CORS_ALLOW_ORIGINS`를 각 서비스의 실제 공개
  오리진으로 설정.
