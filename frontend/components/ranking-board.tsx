"use client";

import type { Hypothesis } from "@/lib/api";
import { HypothesisCard } from "@/components/hypothesis-card";

interface RankingBoardProps {
  top: Hypothesis[];
  rejected: Hypothesis[];
}

/**
 * Ranking board. Kept candidates (rank 1..3) with their score breakdown on top,
 * rejected candidates with reject reasons below. Every card surfaces the
 * falsifier, keeping the candidate-not-evidence boundary explicit.
 */
export function RankingBoard({ top, rejected }: RankingBoardProps) {
  if (top.length === 0 && rejected.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        No ranked candidates for this round yet.
      </p>
    );
  }

  const sortedTop = [...top].sort(
    (a, b) => (a.rank ?? Infinity) - (b.rank ?? Infinity)
  );
  const sortedRejected = [...rejected].sort(
    (a, b) => b.rank_score - a.rank_score
  );

  return (
    <div className="space-y-8">
      <section aria-labelledby="ranking-kept-heading" className="space-y-3">
        <h3
          id="ranking-kept-heading"
          className="text-sm font-semibold uppercase tracking-wide text-muted-foreground"
        >
          Kept candidates ({sortedTop.length})
        </h3>
        {sortedTop.length > 0 ? (
          <div className="grid gap-4">
            {sortedTop.map((h) => (
              <HypothesisCard key={h.id} hypothesis={h} variant="kept" />
            ))}
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">
            No candidates were kept this round.
          </p>
        )}
      </section>

      {sortedRejected.length > 0 ? (
        <section
          aria-labelledby="ranking-rejected-heading"
          className="space-y-3"
        >
          <h3
            id="ranking-rejected-heading"
            className="text-sm font-semibold uppercase tracking-wide text-muted-foreground"
          >
            Rejected candidates ({sortedRejected.length})
          </h3>
          <div className="grid gap-4">
            {sortedRejected.map((h) => (
              <HypothesisCard key={h.id} hypothesis={h} variant="rejected" />
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}
