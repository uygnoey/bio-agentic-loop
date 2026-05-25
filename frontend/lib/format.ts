/**
 * Small presentation helpers shared by the feature components. Pure functions
 * only — no React, no network — so they stay trivially testable.
 */

import type { LoopStep, Verdict } from "@/lib/api";

/** Human labels for the six loop steps (1:1 with the visual rail). */
export const STEP_LABELS: Record<LoopStep, string> = {
  objective: "Objective",
  evidence: "Evidence",
  hypothesis: "Hypothesis",
  critic_rank: "Critic / Rank",
  validation: "Validation Plan",
  analysis: "Analysis / Update",
};

/** One-line description of what each stage produces. */
export const STEP_BLURBS: Record<LoopStep, string> = {
  objective: "Normalized research objective with its falsification rule.",
  evidence: "Claim-level evidence entries from the fixture corpus (not prose).",
  hypothesis: "Falsifiable candidate hypotheses — each one declares its falsifier.",
  critic_rank: "Tournament scoring on independent axes; literature count is not a term.",
  validation: "Validation plans for the kept candidates (readout / control / method).",
  analysis: "Verdicts from fixture results plus the rule that drives the next round.",
};

/** Format a [0,1] score as a fixed 2-decimal string. */
export function fmtScore(value: number): string {
  return value.toFixed(2);
}

/** Format a [0,1] confidence as an integer percentage. */
export function fmtPercent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

/** Verdict → badge variant mapping (paper/ink tone, no green/red overload). */
export function verdictVariant(
  verdict: Verdict
): "default" | "secondary" | "destructive" | "outline" {
  switch (verdict) {
    case "supported":
      return "default";
    case "partially_supported":
      return "secondary";
    case "refuted":
      return "destructive";
    case "needs_more":
    default:
      return "outline";
  }
}

/** Human label for a verdict. */
export function verdictLabel(verdict: Verdict): string {
  switch (verdict) {
    case "supported":
      return "Supported";
    case "partially_supported":
      return "Partially supported";
    case "refuted":
      return "Refuted";
    case "needs_more":
    default:
      return "Needs more";
  }
}

/** Em-dash placeholder for empty optional cells. */
export const EMPTY = "—";

/** Coalesce a nullable string to the em-dash placeholder. */
export function orDash(value: string | null | undefined): string {
  return value && value.trim() ? value : EMPTY;
}
