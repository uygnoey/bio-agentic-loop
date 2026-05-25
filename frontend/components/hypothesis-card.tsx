"use client";

import type { Hypothesis } from "@/lib/api";
import { RANK_WEIGHTS } from "@/lib/api";
import { fmtScore } from "@/lib/format";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

/** Axes shown in the score breakdown, with their signed weights. */
const SCORE_AXES: ReadonlyArray<{
  key: keyof typeof RANK_WEIGHTS;
  label: string;
}> = [
  { key: "novelty", label: "Novelty" },
  { key: "testability", label: "Testability" },
  { key: "plausibility", label: "Plausibility" },
  { key: "confounder_risk", label: "Confounder risk" },
  { key: "cost", label: "Cost" },
];

interface HypothesisCardProps {
  hypothesis: Hypothesis;
  /** "kept" shows rank + score breakdown; "rejected" shows the reject reason. */
  variant: "kept" | "rejected";
}

/**
 * A single candidate hypothesis. The candidate-hypothesis boundary is surfaced
 * here as a dedicated, always-present "Falsifier" block: every hypothesis is a
 * falsifiable candidate, never biological evidence.
 */
export function HypothesisCard({ hypothesis, variant }: HypothesisCardProps) {
  const h = hypothesis;

  return (
    <Card
      className={variant === "rejected" ? "border-dashed opacity-90" : undefined}
    >
      <CardHeader className="space-y-2">
        <div className="flex items-start justify-between gap-3">
          <CardTitle className="text-base leading-snug">{h.text}</CardTitle>
          {variant === "kept" && h.rank != null ? (
            <Badge variant="default" className="shrink-0">
              Rank {h.rank}
            </Badge>
          ) : (
            <Badge variant="outline" className="shrink-0">
              Rejected
            </Badge>
          )}
        </div>
        <Badge variant="secondary" className="w-fit">
          Falsifiable candidate · not evidence
        </Badge>
      </CardHeader>

      <CardContent className="space-y-4 text-sm">
        <dl className="grid gap-3 sm:grid-cols-2">
          <Field label="Mechanism sketch" value={h.mechanism_sketch} />
          <Field label="Expected readout" value={h.expected_readout} />
          <Field label="Validation path" value={h.validation_path} />
          {h.uncertainty_note ? (
            <Field label="Uncertainty note" value={h.uncertainty_note} />
          ) : null}
        </dl>

        {/* Interpretation boundary — always visible for every hypothesis. */}
        <div className="rounded-md border border-border bg-accent/40 p-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            Falsifier — how this would be judged wrong
          </p>
          <p className="mt-1 leading-relaxed">{h.falsifier}</p>
        </div>

        {variant === "kept" ? (
          <ScoreBreakdown hypothesis={h} />
        ) : h.reject_reason ? (
          <div className="rounded-md border border-destructive/30 bg-destructive/5 p-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-destructive">
              Reject reason
            </p>
            <p className="mt-1 leading-relaxed text-muted-foreground">
              {h.reject_reason}
            </p>
            <p className="mt-2 text-xs text-muted-foreground tabular-nums">
              rank_score {fmtScore(h.rank_score)}
            </p>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div className="space-y-0.5">
      <dt className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
        {label}
      </dt>
      <dd className="leading-relaxed">{value}</dd>
    </div>
  );
}

function ScoreBreakdown({ hypothesis }: { hypothesis: Hypothesis }) {
  const h = hypothesis;
  return (
    <div className="space-y-2">
      <div className="flex items-baseline justify-between">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          Score breakdown
        </p>
        <p className="text-sm font-medium tabular-nums">
          rank_score {fmtScore(h.rank_score)}
        </p>
      </div>
      <ul className="grid gap-1.5 sm:grid-cols-2">
        {SCORE_AXES.map(({ key, label }) => {
          const raw = h[key];
          const weight = RANK_WEIGHTS[key];
          return (
            <li
              key={key}
              className="flex items-center justify-between gap-2 rounded-sm bg-muted/50 px-2 py-1"
            >
              <span className="text-xs">{label}</span>
              <span className="text-xs tabular-nums text-muted-foreground">
                {fmtScore(raw)}
                <span className="ml-1 opacity-70">
                  (w {weight > 0 ? "+" : ""}
                  {weight})
                </span>
              </span>
            </li>
          );
        })}
      </ul>
      <p className="text-xs text-muted-foreground">
        Ranking weighs testability / novelty / plausibility against confounder
        risk and cost. Literature count is deliberately not a term.
      </p>
    </div>
  );
}
