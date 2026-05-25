# API Contract — Bio ML Agentic Loop (MVP)

Authoritative **frontend ↔ backend contract**. All bodies are JSON. Errors return
`{"error": "..."}` with an appropriate 4xx/5xx status. CORS allows the frontend origin.
Base URL is configured on the frontend via `NEXT_PUBLIC_API_BASE` (default
`http://localhost:8000`).

Field names, types, and shapes here are normative for both `backend/app/schemas.py` and
`frontend/lib/api.ts`. Enum values, entity columns, and the rank formula are defined in
`data-model.md` and are not repeated exhaustively here.

## Conventions

- IDs are UUID strings.
- Timestamps are ISO-8601 UTC strings (tz-aware).
- Floats in `[0,1]` for scores/confidence.
- Enum values: `ObjectiveStatus` = `draft|running|done|failed`;
  `RoundStatus` = `pending|running|completed|failed`;
  `LoopStep` = `objective|evidence|hypothesis|critic_rank|validation|analysis`;
  `Verdict` = `supported|partially_supported|refuted|needs_more`.

## Error format

```json
{ "error": "human-readable message" }
```

| Status | When |
|---|---|
| 400 | Validation failure (e.g. empty `falsification` or `success_criteria`) |
| 404 | Objective / round not found |
| 500 | Loop stage failure (round persisted as `failed`); other server errors |

---

## GET /healthz

Health check.

**200**
```json
{ "status": "ok" }
```

---

## POST /api/objectives

Create + validate an objective. Empty `falsification` or `success_criteria` ⇒ **400**.

**Request**
```json
{
  "question": "string (required, non-empty)",
  "success_criteria": "string (required, non-empty)",
  "exclusion_scope": "string | null (optional)",
  "falsification": "string (required, non-empty)"
}
```

**201** → `Objective` (see schema below). Validation error ⇒ **400** `{"error": "..."}`.

---

## GET /api/objectives

List objectives (each with a rounds summary).

**200**
```json
[ { "...Objective with rounds[] summary..." } ]
```

---

## GET /api/objectives/{id}

Fetch one objective with its rounds summary.

**200** → `Objective` (with `rounds: RoundSummary[]`). Not found ⇒ **404**.

---

## POST /api/objectives/{id}/rounds

Run a **new round synchronously** (all 6 stages) and return the completed round with output
summaries. The prior round's `next_round_rule` (and refuted hypotheses) are applied
automatically as `prior_failures`.

**Request body:** none (or `{}`).

**201** → `RoundDetail` (the freshly run round, `status=completed`).
- Objective not found ⇒ **404**.
- A stage failure persists `round.status=failed` (committed partials preserved) and surfaces
  the error ⇒ **500** `{"error": "..."}` (the failed round remains queryable via GET).

---

## GET /api/rounds/{id}

Round detail: evidence + hypotheses + plans + analysis.

**200** → `RoundDetail`. Not found ⇒ **404**.

---

## GET /api/rounds/{id}/ledger?step=

Flat Evidence Ledger list for the round, optionally filtered by stage.

**Query:** `step` (optional) ∈ `LoopStep`.

**200**
```json
[ { "...EvidenceEntry..." } ]
```
Round not found ⇒ **404**. (Invalid `step` value ⇒ **400**.)

---

## GET /api/rounds/{id}/hypotheses

Ranked hypotheses split into kept (top) vs rejected.

**200**
```json
{
  "top": [ { "...Hypothesis (rank 1..3, reject_reason null)..." } ],
  "rejected": [ { "...Hypothesis (rank null, reject_reason set)..." } ]
}
```
Round not found ⇒ **404**.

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
`reject_reason` is set for rejected ones. `rank_score` uses the named-constant weights in
`data-model.md` (literature count is **not** a direct term).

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

---

## Closed-loop note

`analysis_results.next_round_rule` from round N, plus round-N hypotheses with
`verdict = refuted`, are read by the engine when running round N+1 (passed to
`generate_hypotheses(prior_failures=...)`). The UI's "Run next round" button drives this; the
backend regression test asserts round 2's candidate set differs from round 1's.
</content>
