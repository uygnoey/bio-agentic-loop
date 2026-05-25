# API Reference

> Language: **English** · [한국어](./API.ko.md) · [Back to index](./INDEX.md)

Authoritative frontend ↔ backend contract. Source: `backend/app/api/*`,
`backend/app/schemas.py`, `backend/app/main.py`. All bodies are JSON.

- **Base URL:** configured on the frontend via `NEXT_PUBLIC_API_BASE` (default
  `http://localhost:8000`).
- **IDs** are UUID strings; **timestamps** are ISO-8601 UTC strings.
- **Floats** in `[0,1]` for scores/confidence.
- **CORS:** allowed origins from `CORS_ALLOW_ORIGINS` (default `http://localhost:3000`).
- **Auth:** none (out of scope for the MVP).

## Error format

All errors return:

```json
{ "error": "human-readable message" }
```

| Status | When |
|---|---|
| 400 | Validation failure (e.g. empty `falsification`/`success_criteria`, invalid `step`) |
| 404 | Objective / round not found (also for malformed UUID path params) |
| 500 | Loop stage failure (round persisted as `failed`); other server errors |

## Endpoint summary

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/healthz` | none | Health check |
| POST | `/api/objectives` | none | Create + validate an objective |
| GET | `/api/objectives` | none | List objectives (each with rounds summary) |
| GET | `/api/objectives/{id}` | none | Fetch one objective with rounds summary |
| POST | `/api/objectives/{id}/rounds` | none | Run a new round synchronously (6 stages) |
| GET | `/api/rounds/{id}` | none | Round detail (evidence + hypotheses + plans + analysis) |
| GET | `/api/rounds/{id}/ledger` | none | Flat Evidence Ledger, optional `step` filter |
| GET | `/api/rounds/{id}/hypotheses` | none | Ranked hypotheses split top vs rejected |

---

## GET `/healthz`

Health check. No params.

**200**

```json
{ "status": "ok" }
```

---

## POST `/api/objectives`

Create and validate an objective. Extra fields are forbidden. Empty `question`,
`success_criteria`, or `falsification` ⇒ **400**.

**Request body**

```json
{
  "question": "string (required, non-empty)",
  "success_criteria": "string (required, non-empty)",
  "exclusion_scope": "string | null (optional; blank → null)",
  "falsification": "string (required, non-empty)"
}
```

**Responses**

- **201** → [`Objective`](#objective) (status `draft`, empty `rounds`).
- **400** → `{"error": "..."}` (e.g. `"falsification is required"`).

---

## GET `/api/objectives`

List all objectives, newest first, each with a `rounds` summary array.

**200** → [`Objective`](#objective)`[]`

---

## GET `/api/objectives/{id}`

Fetch one objective with its `rounds` summary.

**Responses**

- **200** → [`Objective`](#objective)
- **404** → not found (or malformed UUID)

---

## POST `/api/objectives/{id}/rounds`

Run a **new round synchronously** — all six stages — and return the completed round with output
summaries. The prior round's `next_round_rule` and refuted hypotheses are applied automatically
as `prior_failures`.

**Request body:** none (the frontend sends `{}`).

**Responses**

- **201** → [`RoundDetail`](#rounddetail) (the freshly run round, `status=completed`).
- **404** → objective not found.
- **500** → a stage failed: the round is persisted as `failed` (committed partials preserved)
  and the error is surfaced as `{"error": "..."}`. The failed round stays queryable via
  `GET /api/rounds/{id}`.

---

## GET `/api/rounds/{id}`

Round detail: evidence + hypotheses + plans + analysis, deterministically ordered.

**Responses**

- **200** → [`RoundDetail`](#rounddetail)
- **404** → round not found

---

## GET `/api/rounds/{id}/ledger`

Flat Evidence Ledger list for the round, optionally filtered by stage.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `step` | `LoopStep` | no | Filter to one stage: `objective`, `evidence`, `hypothesis`, `critic_rank`, `validation`, `analysis` |

**Responses**

- **200** → [`EvidenceEntry`](#evidenceentry)`[]` (ordered by `created_at`, then `id`).
- **400** → invalid `step` value.
- **404** → round not found.

---

## GET `/api/rounds/{id}/hypotheses`

Ranked hypotheses split into kept (top) vs rejected.

**Responses**

- **200** →

```json
{
  "top": [ "Hypothesis (rank 1..3, reject_reason null)" ],
  "rejected": [ "Hypothesis (rank null, reject_reason set)" ]
}
```

- **404** → round not found.

Validation rules (Pydantic): every `top` item has a non-null `rank` and null `reject_reason`;
every `rejected` item has null `rank` and a non-empty `reject_reason`.

---

## Response schemas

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

`rank` is `1..3` for kept hypotheses (then `reject_reason` is null); `rank` is null and
`reject_reason` is set for rejected ones. `rank_score` uses the named-constant weights
(`0.30 novelty + 0.30 testability + 0.25 plausibility − 0.10 confounder_risk − 0.05 cost`);
literature count is **not** a term.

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

## Closed-loop note

`analysis_results.next_round_rule` from round N, plus round-N hypotheses with
`verdict = refuted`, are read by the engine when running round N+1 (passed to
`generate_hypotheses(prior_failures=...)`). The UI's "Run next round" button drives this.
