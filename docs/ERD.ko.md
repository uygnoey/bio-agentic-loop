# 개체-관계 다이어그램 (ERD)

> 언어: [English](./ERD.md) · **한국어** · [인덱스로](./INDEX.ko.md)

`backend/app/models.py`와 `db/schema.sql`에서 도출. 모든 테이블은 공통 믹스인을 공유합니다:
`id`(UUID 문자열 PK), `created_at`, `updated_at`(`DateTime(timezone=True)`, UTC).

```mermaid
erDiagram
    OBJECTIVES ||--o{ ROUNDS : "보유"
    ROUNDS ||--o{ EVIDENCE_ENTRIES : "기록"
    ROUNDS ||--o{ HYPOTHESES : "생성"
    HYPOTHESES ||--o{ VALIDATION_PLANS : "계획"
    HYPOTHESES ||--o{ ANALYSIS_RESULTS : "판정"

    OBJECTIVES {
        uuid   id PK
        text   question "NOT NULL"
        text   success_criteria "NOT NULL"
        text   exclusion_scope "NULL"
        text   falsification "NOT NULL"
        string status "draft|running|done|failed"
        datetime created_at
        datetime updated_at
    }

    ROUNDS {
        uuid    id PK
        uuid    objective_id FK "NOT NULL"
        int     index "목표별 1부터 시작"
        string  status "pending|running|completed|failed"
        datetime created_at
        datetime updated_at
    }

    EVIDENCE_ENTRIES {
        uuid   id PK
        uuid   round_id FK "NOT NULL"
        string step "objective|evidence|hypothesis|critic_rank|validation|analysis"
        text   claim "NOT NULL"
        text   source "NOT NULL"
        string species "NULL"
        string cell_line "NULL"
        string assay "NULL"
        string dataset "NULL"
        float  confidence "[0,1] NOT NULL"
        text   contradiction "NULL"
        string provenance_link "NULL"
        datetime created_at
        datetime updated_at
    }

    HYPOTHESES {
        uuid   id PK
        uuid   round_id FK "NOT NULL"
        text   text "NOT NULL"
        text   mechanism_sketch "NOT NULL"
        text   expected_readout "NOT NULL"
        text   validation_path "NOT NULL"
        text   falsifier "NOT NULL (필수)"
        float  novelty "[0,1]"
        float  plausibility "[0,1]"
        float  testability "[0,1]"
        float  confounder_risk "[0,1]"
        float  cost "[0,1]"
        float  rank_score "계산값, 기본 0"
        int    rank "1..3 유지; NULL 탈락"
        text   reject_reason "NULL"
        text   uncertainty_note "NULL"
        datetime created_at
        datetime updated_at
    }

    VALIDATION_PLANS {
        uuid   id PK
        uuid   hypothesis_id FK "NOT NULL"
        text   readout "NOT NULL"
        text   control "NOT NULL"
        text   method "NOT NULL"
        text   success_threshold "NOT NULL"
        text   failure_threshold "NOT NULL"
        datetime created_at
        datetime updated_at
    }

    ANALYSIS_RESULTS {
        uuid   id PK
        uuid   hypothesis_id FK "NOT NULL"
        string verdict "supported|partially_supported|refuted|needs_more"
        text   interpretation "NOT NULL"
        text   failure_reason "NULL"
        text   revised_hypothesis "NULL"
        text   next_round_rule "NULL (다음 라운드에 공급)"
        datetime created_at
        datetime updated_at
    }
```

## 관계 설명

- `objectives (1) ──< rounds (N)` — `rounds.objective_id` FK, `ON DELETE CASCADE`. 유니크
  `(objective_id, index)`; `index`는 목표별 1부터 시작하는 순차값.
- `rounds (1) ──< evidence_entries (N)` — 모든 단계가 Evidence Ledger에 추가.
- `rounds (1) ──< hypotheses (N)` — 완료된 라운드당 후보 가설 5개 이상.
- `hypotheses (1) ──< validation_plans (N)` — 실제로는 0..1(상위 3개 가설당 1개 계획); FK는 N 허용.
- `hypotheses (1) ──< analysis_results (N)` — 실제로는 0..1(상위 3개 가설당 1개 분석); FK는 N 허용.
- 목표 삭제 시 그 라운드와 모든 자식으로 캐스케이드(ORM 캐스케이드 + FK `ondelete=CASCADE`).
- 닫힌 루프는 데이터 기반입니다: 라운드 N의 `analysis_results.next_round_rule` + refuted 가설이
  라운드 N+1의 hypothesis 단계에 공급됩니다.

전체 컬럼 정의, 인덱스, 제약은 [DB_TABLES](./DB_TABLES.ko.md)를 참고하세요.
