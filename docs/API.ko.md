# API 정의서

> 언어: [English](./API.md) · **한국어** · [인덱스로](./INDEX.ko.md)

권위 있는 프런트엔드 ↔ 백엔드 계약. 소스: `backend/app/api/*`, `backend/app/schemas.py`,
`backend/app/main.py`. 모든 바디는 JSON입니다.

- **기준 URL:** 프런트엔드에서 `NEXT_PUBLIC_API_BASE`(기본 `http://localhost:8000`)로 설정.
- **ID**는 UUID 문자열; **타임스탬프**는 ISO-8601 UTC 문자열.
- 점수/confidence는 `[0,1]` Float.
- **CORS:** 허용 오리진은 `CORS_ALLOW_ORIGINS`(기본 `http://localhost:3000`).
- **인증:** 없음(MVP 범위 밖).

## 오류 형식

모든 오류는 다음을 반환합니다:

```json
{ "error": "사람이 읽을 수 있는 메시지" }
```

| 상태 | 발생 시점 |
|---|---|
| 400 | 검증 실패(예: 빈 `falsification`/`success_criteria`, 잘못된 `step`) |
| 404 | 목표/라운드 없음(잘못된 UUID 경로 파라미터 포함) |
| 500 | 루프 단계 실패(라운드는 `failed`로 영속화); 기타 서버 오류 |

## 엔드포인트 요약

| 메서드 | 경로 | 인증 | 설명 |
|---|---|---|---|
| GET | `/healthz` | 없음 | 헬스 체크 |
| POST | `/api/objectives` | 없음 | 목표 생성 + 검증 |
| GET | `/api/objectives` | 없음 | 목표 목록(각각 rounds 요약 포함) |
| GET | `/api/objectives/{id}` | 없음 | 목표 1개 + rounds 요약 조회 |
| POST | `/api/objectives/{id}/rounds` | 없음 | 새 라운드 동기 실행(6단계) |
| GET | `/api/rounds/{id}` | 없음 | 라운드 상세(evidence + hypotheses + plans + analysis) |
| GET | `/api/rounds/{id}/ledger` | 없음 | 평면 Evidence Ledger, 선택적 `step` 필터 |
| GET | `/api/rounds/{id}/hypotheses` | 없음 | 랭크된 가설을 top/rejected로 분리 |

---

## GET `/healthz`

헬스 체크. 파라미터 없음.

**200**

```json
{ "status": "ok" }
```

---

## POST `/api/objectives`

목표 생성 및 검증. 추가 필드는 금지됩니다. 빈 `question`, `success_criteria`, `falsification` ⇒
**400**.

**요청 바디**

```json
{
  "question": "string (필수, 비어있지 않음)",
  "success_criteria": "string (필수, 비어있지 않음)",
  "exclusion_scope": "string | null (선택; 공백 → null)",
  "falsification": "string (필수, 비어있지 않음)"
}
```

**응답**

- **201** → [`Objective`](#objective)(status `draft`, 빈 `rounds`).
- **400** → `{"error": "..."}`(예: `"falsification is required"`).

---

## GET `/api/objectives`

모든 목표를 최신순으로 나열하며, 각각 `rounds` 요약 배열을 포함합니다.

**200** → [`Objective`](#objective)`[]`

---

## GET `/api/objectives/{id}`

목표 1개와 그 `rounds` 요약을 조회합니다.

**응답**

- **200** → [`Objective`](#objective)
- **404** → 없음(또는 잘못된 UUID)

---

## POST `/api/objectives/{id}/rounds`

**새 라운드를 동기 실행** — 6단계 전부 — 하고 산출물 요약과 함께 완료된 라운드를 반환합니다. 이전
라운드의 `next_round_rule`과 refuted 가설은 자동으로 `prior_failures`로 적용됩니다.

**요청 바디:** 없음(프런트엔드는 `{}`를 보냄).

**응답**

- **201** → [`RoundDetail`](#rounddetail)(방금 실행된 라운드, `status=completed`).
- **404** → 목표 없음.
- **500** → 단계 실패: 라운드는 `failed`로 영속화(커밋된 부분 보존)되고 오류가 `{"error": "..."}`로
  노출됩니다. 실패한 라운드는 `GET /api/rounds/{id}`로 계속 조회 가능합니다.

---

## GET `/api/rounds/{id}`

라운드 상세: evidence + hypotheses + plans + analysis, 결정론적으로 정렬됨.

**응답**

- **200** → [`RoundDetail`](#rounddetail)
- **404** → 라운드 없음

---

## GET `/api/rounds/{id}/ledger`

라운드의 평면 Evidence Ledger 목록, 선택적으로 단계로 필터링.

**쿼리 파라미터**

| 이름 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `step` | `LoopStep` | 아니오 | 한 단계로 필터: `objective`, `evidence`, `hypothesis`, `critic_rank`, `validation`, `analysis` |

**응답**

- **200** → [`EvidenceEntry`](#evidenceentry)`[]`(`created_at`, 그다음 `id`로 정렬).
- **400** → 잘못된 `step` 값.
- **404** → 라운드 없음.

---

## GET `/api/rounds/{id}/hypotheses`

랭크된 가설을 유지(top) vs 탈락(rejected)으로 분리.

**응답**

- **200** →

```json
{
  "top": [ "Hypothesis (rank 1..3, reject_reason null)" ],
  "rejected": [ "Hypothesis (rank null, reject_reason set)" ]
}
```

- **404** → 라운드 없음.

검증 규칙(Pydantic): 모든 `top` 항목은 null이 아닌 `rank`와 null인 `reject_reason`을 가지며, 모든
`rejected` 항목은 null인 `rank`와 비어있지 않은 `reject_reason`을 가집니다.

---

## 응답 스키마

### Objective

```json
{
  "id": "uuid",
  "question": "string",
  "success_criteria": "string",
  "exclusion_scope": "string | null",
  "falsification": "string",
  "status": "draft|running|done|failed",
  "created_at": "iso-8601",
  "updated_at": "iso-8601",
  "rounds": [ "RoundSummary" ]
}
```

### RoundSummary

```json
{
  "id": "uuid",
  "objective_id": "uuid",
  "index": 1,
  "status": "pending|running|completed|failed",
  "created_at": "iso-8601",
  "updated_at": "iso-8601"
}
```

### RoundDetail

```json
{
  "id": "uuid",
  "objective_id": "uuid",
  "index": 1,
  "status": "pending|running|completed|failed",
  "created_at": "iso-8601",
  "updated_at": "iso-8601",
  "evidence": [ "EvidenceEntry" ],
  "hypotheses": [ "Hypothesis" ],
  "plans": [ "ValidationPlan" ],
  "analysis": [ "AnalysisResult" ]
}
```

### EvidenceEntry

```json
{
  "id": "uuid",
  "round_id": "uuid",
  "step": "objective|evidence|hypothesis|critic_rank|validation|analysis",
  "claim": "string",
  "source": "string",
  "species": "string | null",
  "cell_line": "string | null",
  "assay": "string | null",
  "dataset": "string | null",
  "confidence": 0.0,
  "contradiction": "string | null",
  "provenance_link": "string | null",
  "created_at": "iso-8601",
  "updated_at": "iso-8601"
}
```

### Hypothesis

```json
{
  "id": "uuid",
  "round_id": "uuid",
  "text": "string",
  "mechanism_sketch": "string",
  "expected_readout": "string",
  "validation_path": "string",
  "falsifier": "string",
  "novelty": 0.0,
  "plausibility": 0.0,
  "testability": 0.0,
  "confounder_risk": 0.0,
  "cost": 0.0,
  "rank_score": 0.0,
  "rank": 1,
  "reject_reason": "string | null",
  "uncertainty_note": "string | null",
  "created_at": "iso-8601",
  "updated_at": "iso-8601"
}
```

유지된 가설은 `rank`가 `1..3`(이때 `reject_reason`은 null); 탈락한 가설은 `rank`가 null이고
`reject_reason`이 설정됩니다. `rank_score`는 명명 상수 가중치
(`0.30 novelty + 0.30 testability + 0.25 plausibility − 0.10 confounder_risk − 0.05 cost`)를
사용하며, 문헌 수는 항이 **아닙니다**.

### ValidationPlan

```json
{
  "id": "uuid",
  "hypothesis_id": "uuid",
  "readout": "string",
  "control": "string",
  "method": "string",
  "success_threshold": "string",
  "failure_threshold": "string",
  "created_at": "iso-8601",
  "updated_at": "iso-8601"
}
```

### AnalysisResult

```json
{
  "id": "uuid",
  "hypothesis_id": "uuid",
  "verdict": "supported|partially_supported|refuted|needs_more",
  "interpretation": "string",
  "failure_reason": "string | null",
  "revised_hypothesis": "string | null",
  "next_round_rule": "string | null",
  "created_at": "iso-8601",
  "updated_at": "iso-8601"
}
```

## 닫힌 루프 참고

라운드 N의 `analysis_results.next_round_rule`과 `verdict = refuted`인 라운드 N 가설들은 라운드 N+1
실행 시 엔진이 읽어 `generate_hypotheses(prior_failures=...)`로 전달합니다. UI의 "Run next round"
버튼이 이를 구동합니다.
