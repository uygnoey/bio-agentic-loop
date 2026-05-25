"use client";

import type {
  AnalysisResult,
  Hypothesis,
  ValidationPlan,
} from "@/lib/api";
import { verdictLabel, verdictVariant } from "@/lib/format";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

interface ValidationAnalysisPanelProps {
  hypotheses: Hypothesis[];
  plans: ValidationPlan[];
  analysis: AnalysisResult[];
}

/**
 * Validation / Analysis panel. Joins each top hypothesis to its validation plan
 * and analysis result (by hypothesis_id), then surfaces verdict + next_round_rule.
 * Hypotheses with no plan are flagged as "ideas" per the stage contract.
 */
export function ValidationAnalysisPanel({
  hypotheses,
  plans,
  analysis,
}: ValidationAnalysisPanelProps) {
  const plansBy = groupBy(plans, (p) => p.hypothesis_id);
  const analysisBy = groupBy(analysis, (a) => a.hypothesis_id);

  // Show kept candidates first; fall back to any hypothesis with a plan/analysis.
  const planned = hypotheses.filter(
    (h) => plansBy.has(h.id) || analysisBy.has(h.id)
  );
  const ordered = [...planned].sort(
    (a, b) => (a.rank ?? Infinity) - (b.rank ?? Infinity)
  );

  if (ordered.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        No validation plans or analysis results for this round yet.
      </p>
    );
  }

  return (
    <div className="grid gap-4">
      {ordered.map((h) => {
        const plan = plansBy.get(h.id)?.[0];
        const result = analysisBy.get(h.id)?.[0];
        return (
          <Card key={h.id}>
            <CardHeader className="space-y-2">
              <div className="flex items-start justify-between gap-3">
                <CardTitle className="text-base leading-snug">
                  {h.text}
                </CardTitle>
                {result ? (
                  <Badge
                    variant={verdictVariant(result.verdict)}
                    className="shrink-0"
                  >
                    {verdictLabel(result.verdict)}
                  </Badge>
                ) : null}
              </div>
              {!plan ? (
                <Badge variant="outline" className="w-fit">
                  Idea only — no validation plan
                </Badge>
              ) : null}
            </CardHeader>

            <CardContent className="space-y-4 text-sm">
              {plan ? (
                <div className="space-y-2">
                  <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Validation plan
                  </p>
                  <dl className="grid gap-3 sm:grid-cols-2">
                    <Field label="Readout" value={plan.readout} />
                    <Field label="Control" value={plan.control} />
                    <Field label="Method" value={plan.method} />
                    <Field
                      label="Success threshold"
                      value={plan.success_threshold}
                    />
                    <Field
                      label="Failure threshold"
                      value={plan.failure_threshold}
                    />
                  </dl>
                </div>
              ) : (
                <p className="text-muted-foreground">
                  No plan was produced — this candidate remains an untestable
                  idea until a validation plan exists.
                </p>
              )}

              {result ? (
                <div className="space-y-3 rounded-md border border-border bg-accent/40 p-3">
                  <div className="space-y-1">
                    <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                      Interpretation
                    </p>
                    <p className="leading-relaxed">{result.interpretation}</p>
                  </div>
                  {result.failure_reason ? (
                    <div className="space-y-1">
                      <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                        Failure reason
                      </p>
                      <p className="leading-relaxed">{result.failure_reason}</p>
                    </div>
                  ) : null}
                  {result.revised_hypothesis ? (
                    <div className="space-y-1">
                      <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                        Revised candidate
                      </p>
                      <p className="leading-relaxed">
                        {result.revised_hypothesis}
                      </p>
                    </div>
                  ) : null}
                  {result.next_round_rule ? (
                    <div className="space-y-1">
                      <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                        Next-round rule (closed loop)
                      </p>
                      <p className="leading-relaxed">
                        {result.next_round_rule}
                      </p>
                    </div>
                  ) : null}
                </div>
              ) : null}
            </CardContent>
          </Card>
        );
      })}
    </div>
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

function groupBy<T>(items: T[], key: (item: T) => string): Map<string, T[]> {
  const map = new Map<string, T[]>();
  for (const item of items) {
    const k = key(item);
    const bucket = map.get(k);
    if (bucket) bucket.push(item);
    else map.set(k, [item]);
  }
  return map;
}
