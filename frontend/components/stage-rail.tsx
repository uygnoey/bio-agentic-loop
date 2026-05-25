"use client";

import * as React from "react";

import type { Objective, RoundDetail } from "@/lib/api";
import { LOOP_STEPS } from "@/lib/api";
import { STEP_BLURBS, STEP_LABELS } from "@/lib/format";
import { EvidenceLedger } from "@/components/evidence-ledger";
import { RankingBoard } from "@/components/ranking-board";
import { ValidationAnalysisPanel } from "@/components/validation-analysis-panel";
import { Badge } from "@/components/ui/badge";
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/ui/tabs";

interface StageRailProps {
  objective: Objective;
  round: RoundDetail;
}

/**
 * The 6-stage rail. Each tab maps 1:1 to a loop step and renders that stage's
 * real outputs for the selected round. Evidence filters the ledger to the
 * evidence step; ranking and validation panels reuse the round's hypotheses.
 */
export function StageRail({ objective, round }: StageRailProps) {
  const top = round.hypotheses.filter((h) => h.rank != null);
  const rejected = round.hypotheses.filter(
    (h) => h.rank == null && h.reject_reason != null
  );

  const evidenceStepEntries = round.evidence.filter(
    (e) => e.step === "evidence"
  );

  return (
    <Tabs defaultValue="objective" className="w-full">
      <TabsList
        aria-label="Loop stages"
        className="flex h-auto w-full flex-wrap justify-start gap-1"
      >
        {LOOP_STEPS.map((step, i) => (
          <TabsTrigger key={step} value={step} className="gap-2">
            <span aria-hidden="true" className="text-xs opacity-60">
              {i + 1}
            </span>
            {STEP_LABELS[step]}
          </TabsTrigger>
        ))}
      </TabsList>

      <TabsContent value="objective">
        <StagePanel step="objective">
          <dl className="grid gap-4 sm:grid-cols-2">
            <Field label="Research question" value={objective.question} />
            <Field label="Success criteria" value={objective.success_criteria} />
            <Field
              label="Exclusion scope"
              value={objective.exclusion_scope ?? "—"}
            />
            <div className="space-y-1 sm:col-span-2">
              <dt className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                Falsification rule
              </dt>
              <dd className="rounded-md border border-border bg-accent/40 p-3 leading-relaxed">
                {objective.falsification}
              </dd>
            </div>
          </dl>
          <p className="mt-4 text-sm text-muted-foreground">
            This objective drives a candidate-hypothesis engine. Every downstream
            output is a falsifiable candidate, never biological evidence.
          </p>
        </StagePanel>
      </TabsContent>

      <TabsContent value="evidence">
        <StagePanel step="evidence">
          <EvidenceLedger entries={evidenceStepEntries} />
        </StagePanel>
      </TabsContent>

      <TabsContent value="hypothesis">
        <StagePanel step="hypothesis">
          <p className="mb-4 text-sm text-muted-foreground">
            {round.hypotheses.length} candidate
            {round.hypotheses.length === 1 ? "" : "s"} generated. Each declares a
            falsifier; ranking happens in the next stage.
          </p>
          <RankingBoard top={round.hypotheses} rejected={[]} />
        </StagePanel>
      </TabsContent>

      <TabsContent value="critic_rank">
        <StagePanel step="critic_rank">
          <RankingBoard top={top} rejected={rejected} />
        </StagePanel>
      </TabsContent>

      <TabsContent value="validation">
        <StagePanel step="validation">
          <ValidationAnalysisPanel
            hypotheses={round.hypotheses}
            plans={round.plans}
            analysis={[]}
          />
        </StagePanel>
      </TabsContent>

      <TabsContent value="analysis">
        <StagePanel step="analysis">
          <ValidationAnalysisPanel
            hypotheses={round.hypotheses}
            plans={round.plans}
            analysis={round.analysis}
          />
        </StagePanel>
      </TabsContent>
    </Tabs>
  );
}

function StagePanel({
  step,
  children,
}: {
  step: keyof typeof STEP_LABELS;
  children: React.ReactNode;
}) {
  return (
    <section className="mt-4 space-y-3">
      <div className="flex items-center gap-2">
        <Badge variant="outline">{STEP_LABELS[step]}</Badge>
        <p className="text-sm text-muted-foreground">{STEP_BLURBS[step]}</p>
      </div>
      {children}
    </section>
  );
}

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div className="space-y-1">
      <dt className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
        {label}
      </dt>
      <dd className="leading-relaxed">{value}</dd>
    </div>
  );
}
