"use client";

import type { RoundDetail, RoundSummary } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

interface RoundControlsProps {
  rounds: RoundSummary[];
  selectedRoundId: string | null;
  onSelectRound: (roundId: string) => void;
  onRunRound: () => void;
  running: boolean;
  /** Loaded detail for the selected round and (optionally) the prior one. */
  current: RoundDetail | null;
  previous: RoundDetail | null;
}

/**
 * Round selector + "Run next round" button + a compact closed-loop comparison.
 * Running a new round applies the prior round's next_round_rule on the backend;
 * the comparison highlights that the candidate set changes between rounds.
 */
export function RoundControls({
  rounds,
  selectedRoundId,
  onSelectRound,
  onRunRound,
  running,
  current,
  previous,
}: RoundControlsProps) {
  const sortedRounds = [...rounds].sort((a, b) => a.index - b.index);
  const hasRounds = sortedRounds.length > 0;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-1.5">
          <label htmlFor="round-select" className="text-sm font-medium">
            Round
          </label>
          <select
            id="round-select"
            value={selectedRoundId ?? ""}
            onChange={(e) => onSelectRound(e.target.value)}
            disabled={!hasRounds}
            className="flex h-10 w-48 rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {hasRounds ? (
              sortedRounds.map((r) => (
                <option key={r.id} value={r.id}>
                  Round {r.index}
                  {r.status !== "completed" ? ` (${r.status})` : ""}
                </option>
              ))
            ) : (
              <option value="">No rounds yet</option>
            )}
          </select>
        </div>

        <Button onClick={onRunRound} disabled={running}>
          {running
            ? "Running 6 stages…"
            : hasRounds
            ? "Run next round"
            : "Run first round"}
        </Button>
      </div>

      {running ? (
        <p role="status" className="text-sm text-muted-foreground">
          Running the loop synchronously — Objective → Evidence → Hypothesis →
          Critic/Rank → Validation → Analysis. This may take a moment.
        </p>
      ) : null}

      {current && previous ? (
        <ClosedLoopCompare current={current} previous={previous} />
      ) : null}
    </div>
  );
}

/**
 * Compact closed-loop diff: shows that round N's kept candidates differ from
 * round N-1's, and echoes the next_round_rule that drove the change.
 */
function ClosedLoopCompare({
  current,
  previous,
}: {
  current: RoundDetail;
  previous: RoundDetail;
}) {
  const prevTop = topTexts(previous);
  const currTop = topTexts(current);
  const prevSet = new Set(prevTop);
  const currSet = new Set(currTop);

  const added = currTop.filter((t) => !prevSet.has(t));
  const dropped = prevTop.filter((t) => !currSet.has(t));
  const changed = added.length > 0 || dropped.length > 0;

  const carriedRules = previous.analysis
    .map((a) => a.next_round_rule)
    .filter((r): r is string => Boolean(r && r.trim()));

  return (
    <section
      aria-label={`Closed-loop comparison between round ${previous.index} and round ${current.index}`}
      className="rounded-md border border-border bg-card p-4 text-sm"
    >
      <div className="mb-2 flex items-center gap-2">
        <Badge variant="secondary">Closed loop</Badge>
        <span className="text-muted-foreground">
          Round {previous.index} → Round {current.index}
        </span>
        <Badge variant={changed ? "default" : "outline"}>
          {changed ? "Candidate set changed" : "Candidate set unchanged"}
        </Badge>
      </div>

      {carriedRules.length > 0 ? (
        <div className="mb-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            Next-round rule carried forward
          </p>
          <ul className="mt-1 list-disc space-y-1 pl-5">
            {carriedRules.map((rule, i) => (
              <li key={i} className="leading-relaxed">
                {rule}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            New this round ({added.length})
          </p>
          {added.length > 0 ? (
            <ul className="mt-1 list-disc space-y-1 pl-5">
              {added.map((t, i) => (
                <li key={i} className="leading-relaxed">
                  {t}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-1 text-muted-foreground">None.</p>
          )}
        </div>
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            No longer kept ({dropped.length})
          </p>
          {dropped.length > 0 ? (
            <ul className="mt-1 list-disc space-y-1 pl-5">
              {dropped.map((t, i) => (
                <li key={i} className="leading-relaxed text-muted-foreground">
                  {t}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-1 text-muted-foreground">None.</p>
          )}
        </div>
      </div>
    </section>
  );
}

function topTexts(round: RoundDetail): string[] {
  return round.hypotheses
    .filter((h) => h.rank != null)
    .sort((a, b) => (a.rank ?? Infinity) - (b.rank ?? Infinity))
    .map((h) => h.text);
}
