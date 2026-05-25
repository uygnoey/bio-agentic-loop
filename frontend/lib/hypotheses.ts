/**
 * Pure presentation helpers for ranked hypotheses.
 *
 * These are deterministic, side-effect-free functions used by the ranking
 * board / hypothesis panels. They mirror the rank formula and top/rejected
 * split defined in `docs/design/data-model.md` and `docs/design/api.md`.
 *
 * The backend already computes `rank_score`, `rank`, and `reject_reason`; these
 * helpers exist so the UI can (a) re-derive the score breakdown transparently,
 * (b) split a flat hypothesis list the same way the backend does, and (c)
 * present a stable, human-friendly ordering without re-implementing policy.
 */

import { RANK_WEIGHTS, type Hypothesis, type RankedHypotheses } from "@/lib/api";

/** Number of hypotheses kept as "top" per round (rank 1..3). */
export const TOP_RANK_LIMIT = 3;

/**
 * Recompute a hypothesis rank score from the named-constant weights.
 * Mirrors data-model.md exactly; literature count is intentionally NOT a term.
 * Used to render a transparent score breakdown next to the backend value.
 */
export function computeRankScore(
  scores: Pick<
    Hypothesis,
    "novelty" | "testability" | "plausibility" | "confounder_risk" | "cost"
  >
): number {
  return (
    RANK_WEIGHTS.novelty * scores.novelty +
    RANK_WEIGHTS.testability * scores.testability +
    RANK_WEIGHTS.plausibility * scores.plausibility +
    RANK_WEIGHTS.confounder_risk * scores.confounder_risk +
    RANK_WEIGHTS.cost * scores.cost
  );
}

/**
 * True when a hypothesis is "kept" (top): it has a 1-based `rank` and no
 * `reject_reason`. Rejected hypotheses have `rank === null` and a reason set.
 */
export function isTopHypothesis(h: Hypothesis): boolean {
  return h.rank !== null && h.reject_reason === null;
}

/**
 * Display order for kept hypotheses: ascending by `rank` (1 first). Hypotheses
 * with a null rank are pushed to the end (defensive — they should not appear in
 * `top`). Returns a new array; does not mutate the input.
 */
export function sortByRank(hypotheses: readonly Hypothesis[]): Hypothesis[] {
  return [...hypotheses].sort((a, b) => {
    const ra = a.rank ?? Number.POSITIVE_INFINITY;
    const rb = b.rank ?? Number.POSITIVE_INFINITY;
    return ra - rb;
  });
}

/**
 * Display order for rejected (or any) hypotheses: descending by `rank_score`
 * (highest near-miss first). Returns a new array; does not mutate the input.
 */
export function sortByRankScoreDesc(
  hypotheses: readonly Hypothesis[]
): Hypothesis[] {
  return [...hypotheses].sort((a, b) => b.rank_score - a.rank_score);
}

/**
 * Split a flat hypothesis list into kept (top) vs rejected, matching the
 * `GET /api/rounds/{id}/hypotheses` contract. `top` is ordered ascending by
 * rank; `rejected` descending by rank score. Pure — input is not mutated.
 */
export function splitRankedHypotheses(
  hypotheses: readonly Hypothesis[]
): RankedHypotheses {
  const top: Hypothesis[] = [];
  const rejected: Hypothesis[] = [];
  for (const h of hypotheses) {
    if (isTopHypothesis(h)) {
      top.push(h);
    } else {
      rejected.push(h);
    }
  }
  return {
    top: sortByRank(top),
    rejected: sortByRankScoreDesc(rejected),
  };
}
