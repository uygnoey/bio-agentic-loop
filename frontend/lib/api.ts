/**
 * Typed backend client for the Bio ML Agentic Loop MVP.
 *
 * The shapes here are normative-mirrored from `docs/design/api.md` and
 * `docs/design/data-model.md`. Base URL comes from `NEXT_PUBLIC_API_BASE`
 * (default `http://localhost:8000`).
 *
 * Interpretation boundary: hypotheses are *falsifiable candidates*, not
 * biological evidence — every hypothesis carries a `falsifier`.
 */

export const API_BASE: string =
  (process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000").replace(
    /\/+$/,
    ""
  );

// ---------------------------------------------------------------------------
// Enums (string unions — must match api.md / data-model.md exactly)
// ---------------------------------------------------------------------------

export type ObjectiveStatus = "draft" | "running" | "done" | "failed";

export type RoundStatus = "pending" | "running" | "completed" | "failed";

export type LoopStep =
  | "objective"
  | "evidence"
  | "hypothesis"
  | "critic_rank"
  | "validation"
  | "analysis";

export type Verdict =
  | "supported"
  | "partially_supported"
  | "refuted"
  | "needs_more";

/** Ordered loop steps, for rendering the 6-stage rail. */
export const LOOP_STEPS: readonly LoopStep[] = [
  "objective",
  "evidence",
  "hypothesis",
  "critic_rank",
  "validation",
  "analysis",
] as const;

// ---------------------------------------------------------------------------
// Response schemas (mirror api.md "Response schemas")
// ---------------------------------------------------------------------------

export interface RoundSummary {
  id: string;
  objective_id: string;
  index: number;
  status: RoundStatus;
  created_at: string;
  updated_at: string;
}

export interface Objective {
  id: string;
  question: string;
  success_criteria: string;
  exclusion_scope: string | null;
  falsification: string;
  status: ObjectiveStatus;
  created_at: string;
  updated_at: string;
  rounds: RoundSummary[];
}

export interface EvidenceEntry {
  id: string;
  round_id: string;
  step: LoopStep;
  claim: string;
  source: string;
  species: string | null;
  cell_line: string | null;
  assay: string | null;
  dataset: string | null;
  confidence: number;
  contradiction: string | null;
  provenance_link: string | null;
  created_at: string;
  updated_at: string;
}

export interface Hypothesis {
  id: string;
  round_id: string;
  text: string;
  mechanism_sketch: string;
  expected_readout: string;
  validation_path: string;
  falsifier: string;
  novelty: number;
  plausibility: number;
  testability: number;
  confounder_risk: number;
  cost: number;
  rank_score: number;
  /** 1..3 for kept hypotheses; null when rejected. */
  rank: number | null;
  /** set when rejected (rank is null); null when kept. */
  reject_reason: string | null;
  uncertainty_note: string | null;
  created_at: string;
  updated_at: string;
}

export interface ValidationPlan {
  id: string;
  hypothesis_id: string;
  readout: string;
  control: string;
  method: string;
  success_threshold: string;
  failure_threshold: string;
  created_at: string;
  updated_at: string;
}

export interface AnalysisResult {
  id: string;
  hypothesis_id: string;
  verdict: Verdict;
  interpretation: string;
  failure_reason: string | null;
  revised_hypothesis: string | null;
  next_round_rule: string | null;
  created_at: string;
  updated_at: string;
}

export interface RoundDetail {
  id: string;
  objective_id: string;
  index: number;
  status: RoundStatus;
  created_at: string;
  updated_at: string;
  evidence: EvidenceEntry[];
  hypotheses: Hypothesis[];
  plans: ValidationPlan[];
  analysis: AnalysisResult[];
}

/** Response of GET /api/rounds/{id}/hypotheses. */
export interface RankedHypotheses {
  top: Hypothesis[];
  rejected: Hypothesis[];
}

/** Request body of POST /api/objectives. */
export interface CreateObjectiveInput {
  question: string;
  success_criteria: string;
  exclusion_scope?: string | null;
  falsification: string;
}

// ---------------------------------------------------------------------------
// Error handling
// ---------------------------------------------------------------------------

/** Thrown for any non-2xx response; carries the parsed `{error}` message. */
export class ApiError extends Error {
  readonly status: number;
  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

interface RequestOptions {
  signal?: AbortSignal;
}

async function request<T>(
  path: string,
  init: RequestInit & RequestOptions = {}
): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: {
        Accept: "application/json",
        ...(init.body ? { "Content-Type": "application/json" } : {}),
        ...init.headers,
      },
    });
  } catch (cause) {
    throw new ApiError(
      0,
      "Network error: could not reach the backend API. Is it running?"
    );
  }

  // 204 / empty body
  const text = await res.text();
  const data = text ? safeJson(text) : undefined;

  if (!res.ok) {
    const message =
      (data && typeof data === "object" && "error" in data
        ? String((data as { error: unknown }).error)
        : undefined) ?? `Request failed with status ${res.status}`;
    throw new ApiError(res.status, message);
  }

  return data as T;
}

function safeJson(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return undefined;
  }
}

// ---------------------------------------------------------------------------
// Endpoints (1:1 with api.md)
// ---------------------------------------------------------------------------

/** GET /healthz */
export function getHealth(opts?: RequestOptions): Promise<{ status: string }> {
  return request<{ status: string }>("/healthz", { signal: opts?.signal });
}

/** POST /api/objectives — create + validate an objective (201). */
export function createObjective(
  input: CreateObjectiveInput,
  opts?: RequestOptions
): Promise<Objective> {
  return request<Objective>("/api/objectives", {
    method: "POST",
    body: JSON.stringify(input),
    signal: opts?.signal,
  });
}

/** GET /api/objectives — list objectives (each with rounds summary). */
export function listObjectives(opts?: RequestOptions): Promise<Objective[]> {
  return request<Objective[]>("/api/objectives", { signal: opts?.signal });
}

/** GET /api/objectives/{id} — fetch one objective with rounds summary. */
export function getObjective(
  id: string,
  opts?: RequestOptions
): Promise<Objective> {
  return request<Objective>(`/api/objectives/${encodeURIComponent(id)}`, {
    signal: opts?.signal,
  });
}

/**
 * POST /api/objectives/{id}/rounds — run a new round synchronously (all 6
 * stages) and return the completed round (201). Drives the closed loop.
 */
export function runRound(
  objectiveId: string,
  opts?: RequestOptions
): Promise<RoundDetail> {
  return request<RoundDetail>(
    `/api/objectives/${encodeURIComponent(objectiveId)}/rounds`,
    {
      method: "POST",
      body: JSON.stringify({}),
      signal: opts?.signal,
    }
  );
}

/** GET /api/rounds/{id} — round detail (evidence + hypotheses + plans + analysis). */
export function getRound(
  id: string,
  opts?: RequestOptions
): Promise<RoundDetail> {
  return request<RoundDetail>(`/api/rounds/${encodeURIComponent(id)}`, {
    signal: opts?.signal,
  });
}

/** GET /api/rounds/{id}/ledger?step= — flat Evidence Ledger, optional step filter. */
export function getRoundLedger(
  id: string,
  step?: LoopStep,
  opts?: RequestOptions
): Promise<EvidenceEntry[]> {
  const qs = step ? `?step=${encodeURIComponent(step)}` : "";
  return request<EvidenceEntry[]>(
    `/api/rounds/${encodeURIComponent(id)}/ledger${qs}`,
    { signal: opts?.signal }
  );
}

/** GET /api/rounds/{id}/hypotheses — ranked hypotheses split top vs rejected. */
export function getRoundHypotheses(
  id: string,
  opts?: RequestOptions
): Promise<RankedHypotheses> {
  return request<RankedHypotheses>(
    `/api/rounds/${encodeURIComponent(id)}/hypotheses`,
    { signal: opts?.signal }
  );
}

/**
 * Rank-score weights (named constants — mirror data-model.md). Literature
 * count is intentionally NOT a term. Exposed so the ranking board can render a
 * transparent score breakdown.
 */
export const RANK_WEIGHTS = {
  novelty: 0.3,
  testability: 0.3,
  plausibility: 0.25,
  confounder_risk: -0.1,
  cost: -0.05,
} as const;
