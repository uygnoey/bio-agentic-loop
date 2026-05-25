# DB 테이블 정의서

> 언어: [English](./DB_TABLES.md) · **한국어** · [인덱스로](./INDEX.ko.md)

기준 소스: `backend/app/models.py`(SQLAlchemy 2.x), `db/schema.sql`(PostgreSQL 참조 DDL)로 미러링.
스키마는 기동 시 `Base.metadata.create_all`로 생성됩니다.

## 규칙

- **PK** = `Uuid(as_uuid=False)` — UUID를 문자열로 저장, `uuid4`로 앱 측에서 생성. PostgreSQL에서는
  `uuid`로 매핑.
- **타임스탬프** = `DateTime(timezone=True)`(Postgres `TIMESTAMPTZ`), UTC; 모든 테이블에
  `created_at`/`updated_at`이 있고 서버 기본값은 `now()`.
- **Enum** = Python `Enum`으로 검증되는 평범한 `String(32)` 컬럼(네이티브 DB enum 없음).
- **Float**는 `[0,1]`(Postgres `DOUBLE PRECISION`).
- JSONB / ARRAY / Postgres 전용 타입 없음 — 하나의 스키마가 Postgres와 SQLite에서 동작.

Enum 값:

| Enum | 값 |
|---|---|
| `ObjectiveStatus` | `draft`, `running`, `done`, `failed` |
| `RoundStatus` | `pending`, `running`, `completed`, `failed` |
| `LoopStep` | `objective`, `evidence`, `hypothesis`, `critic_rank`, `validation`, `analysis` |
| `Verdict` | `supported`, `partially_supported`, `refuted`, `needs_more` |

---

## `objectives`

| 컬럼 | 타입 | Null | 키 | 기본값 | 설명 |
|---|---|---|---|---|---|
| id | UUID (str) | NO | PK | `uuid4()` | 기본 키 |
| question | TEXT | NO | | | 연구 질문(비어있지 않음 검증) |
| success_criteria | TEXT | NO | | | 유용한 후보 집합의 모습(비어있지 않음) |
| exclusion_scope | TEXT | YES | | NULL | 범위 밖 대상/종/assay(선택) |
| falsification | TEXT | NO | | | **필수** 반증 규칙(비어있지 않음) |
| status | VARCHAR(32) | NO | | `draft` | `ObjectiveStatus` |
| created_at | TIMESTAMPTZ | NO | | `now()` | |
| updated_at | TIMESTAMPTZ | NO | | `now()` | 변경 시 갱신 |

---

## `rounds`

| 컬럼 | 타입 | Null | 키 | 기본값 | 설명 |
|---|---|---|---|---|---|
| id | UUID (str) | NO | PK | `uuid4()` | 기본 키 |
| objective_id | UUID (str) | NO | FK → `objectives.id` | | `ON DELETE CASCADE` |
| index | INTEGER | NO | | | 목표별 1부터 시작하는 순차값 |
| status | VARCHAR(32) | NO | | `pending` | `RoundStatus` |
| created_at | TIMESTAMPTZ | NO | | `now()` | |
| updated_at | TIMESTAMPTZ | NO | | `now()` | |

**제약/인덱스:** 유니크 `uq_rounds_objective_index (objective_id, index)`; 인덱스
`ix_rounds_objective_id (objective_id)`.

---

## `evidence_entries` (Evidence Ledger 핵심)

| 컬럼 | 타입 | Null | 키 | 기본값 | 설명 |
|---|---|---|---|---|---|
| id | UUID (str) | NO | PK | `uuid4()` | 기본 키 |
| round_id | UUID (str) | NO | FK → `rounds.id` | | `ON DELETE CASCADE` |
| step | VARCHAR(32) | NO | | | `LoopStep` — 이 항목을 생성한 단계 |
| claim | TEXT | NO | | | claim-level 진술(산문 요약 아님) |
| source | TEXT | NO | | | 출처 라벨(예: `user-objective`, `stub-provider:*`) |
| species | VARCHAR(255) | YES | | NULL | 선택 |
| cell_line | VARCHAR(255) | YES | | NULL | 선택 |
| assay | VARCHAR(255) | YES | | NULL | 선택 |
| dataset | VARCHAR(255) | YES | | NULL | 선택 |
| confidence | DOUBLE PRECISION | NO | | | `[0,1]` 코퍼스 신호(클램프됨) |
| contradiction | TEXT | YES | | NULL | 상충 증거를 별도 기록 |
| provenance_link | VARCHAR(1024) | YES | | NULL | 선택 링크 |
| created_at | TIMESTAMPTZ | NO | | `now()` | |
| updated_at | TIMESTAMPTZ | NO | | `now()` | |

**인덱스:** `ix_evidence_round_id (round_id)`; 복합 `ix_evidence_round_step (round_id, step)`(원장
`step` 필터용).

규칙: 동일 대상이라도 종/세포주/assay가 다르면 **별도 항목**입니다.

---

## `hypotheses`

| 컬럼 | 타입 | Null | 키 | 기본값 | 설명 |
|---|---|---|---|---|---|
| id | UUID (str) | NO | PK | `uuid4()` | 기본 키 |
| round_id | UUID (str) | NO | FK → `rounds.id` | | `ON DELETE CASCADE` |
| text | TEXT | NO | | | 후보 가설 진술 |
| mechanism_sketch | TEXT | NO | | | 제안된 메커니즘 |
| expected_readout | TEXT | NO | | | 기대 실험 판독 |
| validation_path | TEXT | NO | | | 검증 방법 |
| falsifier | TEXT | NO | | | **필수**; 후보가 틀렸다고 판정하는 방법 |
| novelty | DOUBLE PRECISION | NO | | | `[0,1]` |
| plausibility | DOUBLE PRECISION | NO | | | `[0,1]` |
| testability | DOUBLE PRECISION | NO | | | `[0,1]` |
| confounder_risk | DOUBLE PRECISION | NO | | | `[0,1]` |
| cost | DOUBLE PRECISION | NO | | | `[0,1]` |
| rank_score | DOUBLE PRECISION | NO | | `0` | 계산값(아래 가중치) |
| rank | INTEGER | YES | | NULL | 유지는 `1..3`; 탈락이면 NULL |
| reject_reason | TEXT | YES | | NULL | 탈락(상위 외) 후보에 설정 |
| uncertainty_note | TEXT | YES | | NULL | 선택 |
| created_at | TIMESTAMPTZ | NO | | `now()` | |
| updated_at | TIMESTAMPTZ | NO | | `now()` | |

**인덱스:** `ix_hypotheses_round_id (round_id)`.

**랭크 공식 (코드의 명명 상수; 문헌 수는 항이 아님):**

```
rank_score = 0.30*novelty + 0.30*testability + 0.25*plausibility
             - 0.10*confounder_risk - 0.05*cost
```

`rank_score` 상위 3개가 `rank` 1–3; 나머지는 `reject_reason`을 받습니다.

---

## `validation_plans`

| 컬럼 | 타입 | Null | 키 | 기본값 | 설명 |
|---|---|---|---|---|---|
| id | UUID (str) | NO | PK | `uuid4()` | 기본 키 |
| hypothesis_id | UUID (str) | NO | FK → `hypotheses.id` | | `ON DELETE CASCADE` |
| readout | TEXT | NO | | | 측정 판독 |
| control | TEXT | NO | | | 대조 조건 |
| method | TEXT | NO | | | 방법/assay |
| success_threshold | TEXT | NO | | | 통과 조건 |
| failure_threshold | TEXT | NO | | | 실패 조건 |
| created_at | TIMESTAMPTZ | NO | | `now()` | |
| updated_at | TIMESTAMPTZ | NO | | `now()` | |

**인덱스:** `ix_validation_plans_hypothesis_id (hypothesis_id)`.

---

## `analysis_results`

| 컬럼 | 타입 | Null | 키 | 기본값 | 설명 |
|---|---|---|---|---|---|
| id | UUID (str) | NO | PK | `uuid4()` | 기본 키 |
| hypothesis_id | UUID (str) | NO | FK → `hypotheses.id` | | `ON DELETE CASCADE` |
| verdict | VARCHAR(32) | NO | | | `Verdict` |
| interpretation | TEXT | NO | | | 평문 해석 |
| failure_reason | TEXT | YES | | NULL | 선택 |
| revised_hypothesis | TEXT | YES | | NULL | 선택 수정 후보 |
| next_round_rule | TEXT | YES | | NULL | 다음 라운드 `prior_failures`에 공급(닫힌 루프) |
| created_at | TIMESTAMPTZ | NO | | `now()` | |
| updated_at | TIMESTAMPTZ | NO | | `now()` | |

**인덱스:** `ix_analysis_results_hypothesis_id (hypothesis_id)`.

---

## 닫힌 루프 데이터 경로

라운드 N의 `analysis_results.next_round_rule`과 `verdict = refuted`인 라운드 N 가설들은 라운드 N+1
생성 시 `LoopEngine`이 읽어 `generate_hypotheses(..., prior_failures=...)`로 전달합니다. 이
영속화된 척추 덕분에 라운드 2의 후보 집합은 라운드 1과 달라집니다.
