# Bio ML Agentic Loop — 문서

> 언어: [English](./INDEX.md) · **한국어**

## 프로젝트 요약

**Bio ML Agentic Loop**은 생물학 연구를 위한 **닫힌 6단계 에이전트 루프**를 실행하고 관찰하는 MVP
웹 애플리케이션입니다.

```
Objective → Evidence → Hypothesis → Critic/Rank → Validation Plan → Analysis/Update
```

사용자가 연구 목표(Research Objective)를 입력하면 시스템은 루프를 **한 라운드** 실행하고 모든 단계
산출물을 중앙 **Evidence Ledger(증거 원장)** 에 기록합니다. 각 라운드의 분석은 다음 라운드의 후보
생성을 바꾸는 `next_round_rule`을 산출하여 닫힌 루프(closed loop)를 증명합니다. 구조는 AI
Co-Scientist(arXiv:2502.18864)와 Robin(arXiv:2505.13400)의 *구조만* 일반화한 것입니다.

## 범위 경계 (먼저 읽으세요)

- **에이전트는 후보 가설 엔진입니다.** 출력은 **생물학적 증거가 아니라 반박 가능한(falsifiable)
  후보**입니다. 모든 가설은 "어떻게 틀렸다고 판정할지"를 나타내는 `falsifier`를 가집니다. 이 앱은
  특정 질병/약물/pathway 결론을 제시하지 않습니다.
- **외부 생물학 DB 미연결.** PubMed / GEO / TCGA / ChEMBL 등에 붙지 않습니다. MVP는 로컬 고정
  픽스처 코퍼스(`backend/app/fixtures/`)와 결정론적 `StubAgentProvider`로만 동작합니다 — 같은 입력,
  같은 출력.
- **API 키 없음, 무비용.** 실제 LLM 호출은 인터페이스만 있는 TODO(`LLMAgentProvider`)입니다. 인증,
  멀티테넌시, wet-lab 자동 실행, 실시간 협업은 범위 밖입니다.

## 문서 목록

| # | 문서 | 영어 | 한국어 |
|---|---|---|---|
| 1 | 인덱스 (이 페이지) | [INDEX.md](./INDEX.md) | [INDEX.ko.md](./INDEX.ko.md) |
| 2 | 아키텍처 | [ARCHITECTURE.md](./ARCHITECTURE.md) | [ARCHITECTURE.ko.md](./ARCHITECTURE.ko.md) |
| 3 | ERD (개체-관계 다이어그램) | [ERD.md](./ERD.md) | [ERD.ko.md](./ERD.ko.md) |
| 4 | 시퀀스 다이어그램 | [SEQUENCE.md](./SEQUENCE.md) | [SEQUENCE.ko.md](./SEQUENCE.ko.md) |
| 5 | DB 테이블 정의서 | [DB_TABLES.md](./DB_TABLES.md) | [DB_TABLES.ko.md](./DB_TABLES.ko.md) |
| 6 | API 정의서 | [API.md](./API.md) | [API.ko.md](./API.ko.md) |
| 7 | 사용자 매뉴얼 | [USER_MANUAL.md](./USER_MANUAL.md) | [USER_MANUAL.ko.md](./USER_MANUAL.ko.md) |
| 8 | 배포 가이드 | [DEPLOY.md](./DEPLOY.md) | [DEPLOY.ko.md](./DEPLOY.ko.md) |
| 9 | 실행 가이드 | [RUN_GUIDE.md](./RUN_GUIDE.md) | [RUN_GUIDE.ko.md](./RUN_GUIDE.ko.md) |

## 설계 기준 문서

권위 있는 설계는 [`docs/design/`](./design)에 있습니다: `architecture.md`, `api.md`,
`data-model.md`. 이 문서들은 실제 소스 코드(`backend/`, `frontend/`, `db/`)에서 도출되었으며 그와
일관되게 유지됩니다.

## 기술 스택 한눈에 보기

| 서비스 | 스택 | 포트 |
|---|---|---|
| `frontend` | Next.js (App Router, TypeScript) + TailwindCSS + shadcn/ui, **bun 1.2+** 툴체인 | 3000 |
| `backend` | Python 3.10+, FastAPI + Uvicorn, Pydantic v2, SQLAlchemy 2.x | 8000 |
| `postgres` | PostgreSQL(런타임 DB), 드라이버 `psycopg` v3; 오프라인 테스트는 SQLite 폴백 | 5432 |
