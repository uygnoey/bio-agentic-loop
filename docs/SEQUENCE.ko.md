# 시퀀스 다이어그램

> 언어: [English](./SEQUENCE.md) · **한국어** · [인덱스로](./INDEX.ko.md)

흐름은 `frontend/components/*`, `frontend/lib/api.ts`, `backend/app/api/*`,
`backend/app/loop/engine.py`에서 도출되었습니다.

## 1. 목표 생성

```mermaid
sequenceDiagram
    actor User as 사용자
    participant FE as 프런트엔드 (ObjectiveForm)
    participant API as POST /api/objectives
    participant DB as 데이터베이스

    User->>FE: question, success_criteria, falsification 입력 (+ 선택 exclusion_scope)
    FE->>FE: 클라이언트 검증(필수 필드 비어있지 않음)
    FE->>API: POST /api/objectives {question, success_criteria, exclusion_scope, falsification}
    API->>API: Pydantic 검증(빈 falsification/success_criteria ⇒ 400)
    API->>DB: INSERT objectives (status=draft)
    DB-->>API: row
    API-->>FE: 201 Objective (빈 rounds[])
    FE-->>User: 목표가 선택기에 추가되고 선택됨
```

## 2. 루프 라운드 1회 실행 (엔드투엔드) — 핵심 기능

```mermaid
sequenceDiagram
    actor User as 사용자
    participant FE as 프런트엔드 (RoundControls)
    participant API as POST /api/objectives/{id}/rounds
    participant Eng as LoopEngine
    participant Prov as StubAgentProvider
    participant Fix as 픽스처 (corpus / assay_results)
    participant DB as 데이터베이스

    User->>FE: "Run next round" 클릭
    FE->>API: POST /api/objectives/{id}/rounds  (body {})
    API->>Eng: run_new_round(session, objective)
    Eng->>DB: INSERT round (status=running); objective.status=running; commit
    Eng->>DB: 이전 라운드의 next_round_rule + refuted 가설 읽기 (prior_failures)

    Note over Eng,DB: 단계 1 — Objective
    Eng->>DB: INSERT evidence_entries (step=objective ×2); commit

    Note over Eng,Prov: 단계 2 — Evidence
    Eng->>Prov: gather_evidence(objective, ledger)
    Prov->>Fix: match_terms로 프로파일 선택
    Prov-->>Eng: EvidenceDraft[]
    Eng->>DB: INSERT evidence_entries (step=evidence); commit

    Note over Eng,Prov: 단계 3 — Hypothesis
    Eng->>Prov: generate_hypotheses(objective, evidence, prior_failures)
    Prov-->>Eng: HypothesisDraft[] (5개 이상, 각각 falsifier 보유)
    Eng->>DB: INSERT hypotheses + evidence_entries (step=hypothesis); commit

    Note over Eng,Prov: 단계 4 — Critic / Rank
    Eng->>Prov: critique_and_rank(hypotheses, evidence)
    Prov-->>Eng: RankedHypothesis[] (상위 3개 랭크, 나머지 탈락)
    Eng->>DB: UPDATE hypotheses (rank_score, rank, reject_reason) + ledger (critic_rank); commit

    Note over Eng,Prov: 단계 5 — Validation Plan
    Eng->>Prov: plan_validation(top_ranked)
    Prov-->>Eng: ValidationPlanDraft[] (상위 가설당 1개)
    Eng->>DB: INSERT validation_plans + ledger (validation); commit

    Note over Eng,Prov: 단계 6 — Analysis / Update
    Eng->>Prov: analyze(plans)
    Prov->>Fix: 가설 키로 verdict + next_round_rule 조회
    Prov-->>Eng: AnalysisDraft[]
    Eng->>DB: INSERT analysis_results + ledger (analysis); commit

    Eng->>DB: round.status=completed; objective.status=done; commit
    Eng-->>API: 완료된 Round
    API->>DB: 라운드 상세 재조회 (evidence, hypotheses, plans, analysis)
    API-->>FE: 201 RoundDetail
    FE->>FE: 목표 새로고침(rounds 요약); 새 라운드 선택
    FE-->>User: 이 라운드 산출물로 6단계 레일 렌더
```

### 실패 경로

어떤 단계라도 예외가 발생하면 `LoopEngine`은 커밋되지 않은 작업을 롤백하고
`round.status=failed`, `objective.status=failed`로 설정·커밋한 뒤 `LoopStageError`로
재발생시킵니다 → API는 **500** `{"error": "..."}`를 반환합니다. 이미 커밋된 부분 산출물은 보존되며
실패한 라운드는 `GET /api/rounds/{id}`로 계속 조회 가능합니다.

## 3. 읽기 흐름 — 라운드 렌더

```mermaid
sequenceDiagram
    actor User as 사용자
    participant FE as 프런트엔드 (LoopConsole / StageRail)
    participant API as 백엔드 REST
    participant DB as 데이터베이스

    User->>FE: 앱 열기
    FE->>API: GET /api/objectives
    API->>DB: SELECT objectives (+ rounds 요약)
    API-->>FE: 200 Objective[]

    User->>FE: 목표 + 라운드 선택
    FE->>API: GET /api/rounds/{id}
    API->>DB: SELECT round + evidence + hypotheses + plans + analysis
    API-->>FE: 200 RoundDetail
    FE-->>User: 6단계 레일 (Objective..Analysis)

    Note over FE,API: 선택적 원장 / 가설 읽기
    FE->>API: GET /api/rounds/{id}/ledger?step=evidence
    API-->>FE: 200 EvidenceEntry[]
    FE->>API: GET /api/rounds/{id}/hypotheses
    API-->>FE: 200 {top[], rejected[]}
```

## 4. 닫힌 루프 비교 (라운드 N → N+1)

```mermaid
sequenceDiagram
    actor User as 사용자
    participant FE as 프런트엔드 (RoundControls)
    participant API as 백엔드
    participant Eng as LoopEngine

    User->>FE: 라운드 1 실행 (사전 실패 없음)
    FE->>API: POST /api/objectives/{id}/rounds
    API->>Eng: 라운드 1 실행 → analysis_results.next_round_rule

    User->>FE: 라운드 2 실행
    FE->>API: POST /api/objectives/{id}/rounds
    API->>Eng: 라운드 1의 next_round_rule + refuted 읽기 → prior_failures
    Eng->>Eng: generate_hypotheses가 사전 실패를 거르고 recovery 후보 추가
    API-->>FE: RoundDetail (라운드 2, 다른 후보 집합)
    FE->>API: GET /api/rounds/{round1Id} (비교용 이전 라운드)
    FE-->>User: "후보 집합 변경됨" + 이월된 next-round 규칙
```
