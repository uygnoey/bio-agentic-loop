# 아키텍처

> 언어: [English](./ARCHITECTURE.md) · **한국어** · [인덱스로](./INDEX.ko.md)

## 1. 목적과 해석 경계

생물학 연구를 위한 **닫힌 6단계 에이전트 루프**를 실행/관찰하는 웹 앱입니다.

```
Objective → Evidence → Hypothesis → Critic/Rank → Validation Plan → Analysis/Update
```

사용자가 연구 목표를 입력하면 시스템은 루프를 **한 라운드** 실행하고 모든 단계 산출물을 중앙
**Evidence Ledger**에 기록합니다. 각 라운드의 분석은 다음 라운드의 후보 생성을 바꾸는
`next_round_rule`을 산출합니다(닫힌 루프).

**강한 경계(UI와 데이터 모델 모두에서 항상 노출):** 에이전트는 *후보 가설 엔진*입니다. 출력은
**생물학적 증거가 아니라 반박 가능한 후보**입니다. 모든 가설은 `falsifier`를 가집니다. MVP는 AI
Co-Scientist(arXiv:2502.18864)와 Robin(arXiv:2505.13400)의 *구조만* 일반화하며 어떤 질병/약물/pathway
결론도 주장하지 않습니다.

## 2. 3-서비스 토폴로지

```mermaid
flowchart LR
  subgraph Browser["브라우저"]
    U["사용자"]
  end

  subgraph FE["frontend (Next.js / bun) :3000"]
    UI["LoopConsole + 컴포넌트"]
    API_CLIENT["lib/api.ts<br/>(NEXT_PUBLIC_API_BASE)"]
  end

  subgraph BE["backend (FastAPI + Uvicorn) :8000"]
    ROUTERS["라우터<br/>objectives.py / rounds.py"]
    ENGINE["LoopEngine<br/>(6단계)"]
    PROVIDER["StubAgentProvider<br/>(결정론적)"]
    FIX["픽스처<br/>corpus.json / assay_results.json"]
  end

  subgraph DB["PostgreSQL :5432<br/>(테스트는 SQLite 폴백)"]
    T["objectives · rounds · evidence_entries<br/>hypotheses · validation_plans · analysis_results"]
  end

  U --> UI --> API_CLIENT
  API_CLIENT -->|HTTP / JSON, CORS| ROUTERS
  ROUTERS --> ENGINE --> PROVIDER --> FIX
  ENGINE -->|SQLAlchemy 2.x| T
  ROUTERS -->|SQLAlchemy 2.x| T
```

세 서비스는 루트 `docker-compose.yml`로 함께 기동됩니다. 프런트엔드는 SPA 스타일 앱으로
`frontend/lib/api.ts`를 통해서만 백엔드 REST API에 접근하며, 기준 URL은 `NEXT_PUBLIC_API_BASE`(기본
`http://localhost:8000`)입니다. 백엔드는 `DATABASE_URL`을 통해 SQLAlchemy로 DB와 통신합니다.

## 3. 기술 스택 (스펙으로 고정)

| 레이어 | 선택 | 비고 |
|---|---|---|
| 백엔드 | Python 3.10+, FastAPI + Uvicorn, Pydantic v2, SQLAlchemy 2.x | `backend/app/` |
| 런타임 DB | PostgreSQL, `psycopg` v3(`psycopg[binary]`), `DATABASE_URL` | `postgresql+psycopg://...` |
| 테스트 DB | 설정 시 `TEST_DATABASE_URL` Postgres, 아니면 **SQLite 파일/인메모리 폴백** | 오프라인 `pytest` |
| 스키마 초기화 | 기동 시 `Base.metadata.create_all` (Alembic = 다음 단계) | `backend/app/db.py` |
| 프런트엔드 | Next.js 14 (App Router, TypeScript) + TailwindCSS + shadcn/ui | `frontend/` |
| FE 툴체인 | **bun 1.2+** (`bun install` / `bun run` / `bun test`) — npm/pnpm/yarn 금지 | `frontend/package.json` |
| 오케스트레이션 | `docker-compose.yml` (postgres + backend + frontend) | 저장소 루트 |

ORM은 **DB 이식성 있는 타입만** 사용합니다(Uuid 문자열 PK, `DateTime(timezone=True)`, `String` +
Python `Enum`). 덕분에 하나의 스키마가 Postgres(런타임)와 SQLite(오프라인 테스트) 모두에서 동작합니다.
JSONB나 네이티브 DB enum은 없습니다. shadcn/ui 컴포넌트는 `frontend/components/ui/` 아래에
**벤더링**되어 있어 빌드가 네트워크 설치에 의존하지 않습니다.

## 4. 백엔드 컴포넌트 맵

```
backend/app/
  main.py            FastAPI 앱: 라우터 마운트, CORS, 기동 시 create_all, GET /healthz,
                     통일된 {"error": "..."} 예외 핸들러(400/404/500)
  db.py              engine/session/Base; DATABASE_URL → Postgres(psycopg v3),
                     DATABASE_URL/TEST_DATABASE_URL 미설정 시 SQLite 폴백
  models.py          SQLAlchemy ORM 모델(이식성 있는 타입만)
  schemas.py         Pydantic v2 요청/응답 모델(API 계약)
  api/
    objectives.py    objectives POST/GET + POST .../rounds(라운드 실행)
    rounds.py        라운드 상세, 원장, 가설 GET
    common.py        공통 404 조회 + 결정론적 직렬화 정렬
  loop/
    engine.py        LoopEngine — 6단계를 순서대로 실행, 각 산출물 커밋,
                     이전 next_round_rule + refuted 가설을 prior_failures로 적용,
                     단계 실패 시 커밋된 부분은 보존하고 라운드를 failed로 표시
    providers.py     AgentProvider Protocol + 결정론적 StubAgentProvider
                     + 인터페이스만 있는 LLMAgentProvider TODO(범위 밖)
  fixtures/
    corpus.json      프로파일별 고정 claim-level 증거 코퍼스 + 후보 가설
    assay_results.json  Analysis 단계에 공급되는 결정론적 "픽스처 결과"
```

### LoopEngine ↔ AgentProvider 계약

`LoopEngine.run_new_round(session, objective)`는 주입된 `AgentProvider`(기본 `StubAgentProvider`)를
통해 각 단계를 순서대로 실행합니다.

```python
class AgentProvider(Protocol):
    def gather_evidence(self, objective, ledger) -> list[EvidenceDraft]: ...
    def generate_hypotheses(self, objective, evidence, prior_failures) -> list[HypothesisDraft]: ...
    def critique_and_rank(self, hypotheses, evidence) -> list[RankedHypothesis]: ...
    def plan_validation(self, top_hypotheses) -> list[ValidationPlanDraft]: ...
    def analyze(self, plans, fixture_results=None) -> list[AnalysisDraft]: ...
```

## 5. 6단계

```mermaid
flowchart TD
  S1["1. Objective<br/>입력 검증; objective + falsification 규칙을 원장에 기록"]
  S2["2. Evidence<br/>픽스처 코퍼스에서 claim-level 증거 항목(산문 아님)"]
  S3["3. Hypothesis<br/>후보 5개 이상; 각각 mechanism / readout / validation_path / falsifier 보유"]
  S4["4. Critic / Rank<br/>가중 rank_score; 상위 3개 유지, 나머지는 사유와 함께 탈락"]
  S5["5. Validation Plan<br/>상위 가설당 1개 계획(readout/control/method/임계값)"]
  S6["6. Analysis / Update<br/>픽스처 결과로부터 verdict + next_round_rule"]
  S1 --> S2 --> S3 --> S4 --> S5 --> S6
  S6 -. "next_round_rule + refuted 가설을 prior_failures로 공급" .-> S3
```

단계별 계약(`loop/engine.py`, `loop/providers.py` 기준):

1. **Objective** — 빈 `falsification`/`success_criteria`는 API 계층에서 거부(400). 엔진은 두 개의
   원장 항목(objective accepted, falsification rule)을 confidence 1.0으로 기록합니다.
2. **Evidence** — `StubAgentProvider`가 목표 텍스트를 `match_terms`와 매칭하여 코퍼스 *프로파일*을
   선택하고(프로파일: `stress-response`, `organoid-toxicity`, `immune-signaling`, 그 외 `default`)
   claim-level `EvidenceDraft`를 산출합니다. 종/세포주/assay가 다르면 별도 항목이며, contradiction은
   항목별로 기록됩니다.
3. **Hypothesis** — 후보 5개 이상 필수; 각각 비어 있지 않은 `falsifier` 필요(비어 있으면
   `ValueError`). `prior_failures`가 있으면 이전 실패 후보 텍스트를 걸러내고 `recovery_hypotheses`를
   섞습니다.
4. **Critic / Rank** — 명명 상수 가중치로 `rank_score` 계산; 점수 상위 3개가 `rank` 1–3, 나머지는
   `reject_reason`. 엔진은 유지된 rank가 정확히 `[1,2,3]`인지 단언합니다.
5. **Validation Planner** — 상위 가설당 정확히 1개의 `ValidationPlan`(아니면 `ValueError`).
6. **Analysis / Update** — `verdict`와 `next_round_rule`을 `assay_results.json`에서 조회(가설
   픽스처 키 기준, 없으면 `default`).

### 랭크 공식 (StubAgentProvider, 명명 상수)

```
rank_score = 0.30*novelty + 0.30*testability + 0.25*plausibility
             - 0.10*confounder_risk - 0.05*cost
```

문헌 수(literature count)는 의도적으로 항(term)이 **아닙니다**. 동일한 상수가 프런트엔드
(`lib/api.ts`의 `RANK_WEIGHTS`)에 미러링되어 랭킹 보드가 투명한 점수 분해를 렌더링합니다.

## 6. Evidence Ledger

`evidence_entries`가 중앙 Evidence Ledger입니다. 모든 루프 단계가 `step`
(`objective | evidence | hypothesis | critic_rank | validation | analysis`)으로 태깅된 행을
추가하므로, 원장은 라운드 전체의 시간순 claim-level 감사 추적이 됩니다.
`GET /api/rounds/{id}/ledger?step=` 엔드포인트가 이를 노출하며 단계별 필터링이 가능합니다.

## 7. 닫힌 루프 데이터 경로

`analysis_results.next_round_rule`(라운드 N)과 `verdict = refuted`인 라운드 N 가설들은 라운드 N+1
생성 시 `LoopEngine._prior_failures`에서 읽혀 `generate_hypotheses(..., prior_failures=...)`로
전달됩니다. 이것이 닫힌 루프의 영속화된 척추이며, 라운드 2의 후보 집합은 라운드 1과 달라집니다.

## 8. 오류 처리와 상태 의미

- API 오류는 `{"error": "..."}`를 반환합니다: Pydantic 검증 ⇒ **400**, not-found ⇒ **404**, 루프
  단계 실패 ⇒ **500**(라운드는 `failed`로 영속화, 커밋된 부분은 보존).
- 단계 실패 시 엔진은 커밋되지 않은 작업을 롤백하고 `round.status = failed`,
  `objective.status = failed`로 설정한 뒤 `LoopStageError`로 재발생시킵니다. 실패한 라운드는
  `GET /api/rounds/{id}`로 계속 조회 가능합니다.

## 9. 프런트엔드 컴포넌트 맵

```
frontend/
  app/                 layout.tsx, page.tsx(해석 경계 배너 + LoopConsole), globals.css
  components/
    loop-console.tsx       최상위 클라이언트 오케스트레이터(목표 목록, 선택, 라운드 상세)
    objective-form.tsx     목표 생성 폼(백엔드 계약과 동일)
    목표 선택기            (loop-console 내) 기존 목표 선택
    round-controls.tsx     라운드 선택 + "Run next round" + 닫힌 루프 비교
    stage-rail.tsx         6단계 Tabs; 각 탭이 해당 단계의 실제 산출물 렌더
    evidence-ledger.tsx    claim-level Evidence Ledger 테이블
    ranking-board.tsx      유지(rank 1–3) vs 탈락 가설
    hypothesis-card.tsx    후보 1개: mechanism/readout/validation_path + falsifier + 점수
    validation-analysis-panel.tsx  계획 + verdict + next_round_rule
    ui/                    벤더링된 shadcn/ui (Button, Card, Input, Textarea, Table, Tabs, Badge)
  lib/api.ts            타입드 백엔드 클라이언트(엔드포인트 + 스키마 + RANK_WEIGHTS)
  lib/format.ts         단계 라벨/설명, 점수/퍼센트 포맷, verdict 매핑
  lib/hypotheses.ts, lib/utils.ts  헬퍼
```

## 10. 범위 밖 / 다음 단계

실제 LLM 프로바이더 구현, 외부 생물학 DB(PubMed/GEO/TCGA/ChEMBL), 인증 & 멀티테넌시, wet-lab 자동
실행, 실시간 협업, Alembic 마이그레이션은 명시적 다음 단계입니다(루트 `README.md`에 문서화).
