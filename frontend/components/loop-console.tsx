"use client";

import * as React from "react";

import {
  ApiError,
  getObjective,
  getRound,
  listObjectives,
  runRound,
  type Objective,
  type RoundDetail,
} from "@/lib/api";
import { ObjectiveForm } from "@/components/objective-form";
import { RoundControls } from "@/components/round-controls";
import { StageRail } from "@/components/stage-rail";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

/**
 * Top-level client orchestrator for the loop. Owns the cross-screen state:
 * the objective list, the selected objective + round, and the loaded round
 * detail (current + previous for closed-loop comparison). All backend access
 * goes through lib/api.ts.
 */
export function LoopConsole() {
  const [objectives, setObjectives] = React.useState<Objective[]>([]);
  const [objectivesError, setObjectivesError] = React.useState<string | null>(
    null
  );
  const [objectivesLoading, setObjectivesLoading] = React.useState(true);

  const [selectedObjective, setSelectedObjective] =
    React.useState<Objective | null>(null);
  const [selectedRoundId, setSelectedRoundId] = React.useState<string | null>(
    null
  );

  const [currentRound, setCurrentRound] = React.useState<RoundDetail | null>(
    null
  );
  const [previousRound, setPreviousRound] = React.useState<RoundDetail | null>(
    null
  );
  const [roundError, setRoundError] = React.useState<string | null>(null);
  const [roundLoading, setRoundLoading] = React.useState(false);
  const [running, setRunning] = React.useState(false);

  // --- Load the objective list once on mount. ---
  React.useEffect(() => {
    const controller = new AbortController();
    setObjectivesLoading(true);
    listObjectives({ signal: controller.signal })
      .then((list) => {
        setObjectives(list);
        setObjectivesError(null);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setObjectivesError(
          err instanceof ApiError
            ? err.message
            : "Could not load objectives from the backend."
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) setObjectivesLoading(false);
      });
    return () => controller.abort();
  }, []);

  // --- Load round detail (and the prior round) when the selection changes. ---
  React.useEffect(() => {
    if (!selectedRoundId || !selectedObjective) {
      setCurrentRound(null);
      setPreviousRound(null);
      return;
    }
    const controller = new AbortController();
    setRoundLoading(true);
    setRoundError(null);

    getRound(selectedRoundId, { signal: controller.signal })
      .then(async (detail) => {
        if (controller.signal.aborted) return;
        setCurrentRound(detail);

        const prior = priorRoundId(selectedObjective, detail.index);
        if (prior) {
          try {
            const prev = await getRound(prior, { signal: controller.signal });
            if (!controller.signal.aborted) setPreviousRound(prev);
          } catch {
            if (!controller.signal.aborted) setPreviousRound(null);
          }
        } else {
          setPreviousRound(null);
        }
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setRoundError(
          err instanceof ApiError
            ? err.message
            : "Could not load this round's detail."
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) setRoundLoading(false);
      });

    return () => controller.abort();
  }, [selectedRoundId, selectedObjective]);

  function handleObjectiveCreated(objective: Objective) {
    setObjectives((prev) => [objective, ...prev]);
    selectObjective(objective);
  }

  function selectObjective(objective: Objective) {
    setSelectedObjective(objective);
    const rounds = [...objective.rounds].sort((a, b) => b.index - a.index);
    setSelectedRoundId(rounds[0]?.id ?? null);
  }

  async function refreshSelectedObjective(): Promise<Objective | null> {
    if (!selectedObjective) return null;
    try {
      const fresh = await getObjective(selectedObjective.id);
      setSelectedObjective(fresh);
      setObjectives((prev) =>
        prev.map((o) => (o.id === fresh.id ? fresh : o))
      );
      return fresh;
    } catch {
      return selectedObjective;
    }
  }

  async function handleRunRound() {
    if (!selectedObjective) return;
    setRunning(true);
    setRoundError(null);
    try {
      const detail = await runRound(selectedObjective.id);
      // Refresh the objective so its rounds summary includes the new round.
      await refreshSelectedObjective();
      setSelectedRoundId(detail.id);
    } catch (err) {
      setRoundError(
        err instanceof ApiError
          ? err.message
          : "The round failed. Any committed partial outputs are preserved on the backend."
      );
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-10">
      <section aria-labelledby="objectives-heading" className="space-y-4">
        <h2 id="objectives-heading" className="sr-only">
          Objectives
        </h2>
        <div className="grid gap-6 lg:grid-cols-2">
          <ObjectiveForm onCreated={handleObjectiveCreated} />
          <ObjectivePicker
            objectives={objectives}
            loading={objectivesLoading}
            error={objectivesError}
            selectedId={selectedObjective?.id ?? null}
            onSelect={selectObjective}
          />
        </div>
      </section>

      {selectedObjective ? (
        <section aria-labelledby="round-heading" className="space-y-6">
          <div className="space-y-1">
            <h2 id="round-heading" className="text-2xl font-semibold tracking-tight">
              {selectedObjective.question}
            </h2>
            <p className="text-sm text-muted-foreground">
              Status: {selectedObjective.status} ·{" "}
              {selectedObjective.rounds.length} round
              {selectedObjective.rounds.length === 1 ? "" : "s"}
            </p>
          </div>

          <RoundControls
            rounds={selectedObjective.rounds}
            selectedRoundId={selectedRoundId}
            onSelectRound={setSelectedRoundId}
            onRunRound={handleRunRound}
            running={running}
            current={currentRound}
            previous={previousRound}
          />

          {roundError ? (
            <p
              role="alert"
              className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive"
            >
              {roundError}
            </p>
          ) : null}

          {roundLoading ? (
            <p role="status" className="text-sm text-muted-foreground">
              Loading round detail…
            </p>
          ) : currentRound ? (
            <>
              {currentRound.status === "failed" ? (
                <p
                  role="alert"
                  className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive"
                >
                  This round is marked failed. Committed partial outputs below are
                  preserved.
                </p>
              ) : null}
              <StageRail objective={selectedObjective} round={currentRound} />
            </>
          ) : selectedObjective.rounds.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No rounds yet. Run the first round to populate the 6-stage rail.
            </p>
          ) : null}
        </section>
      ) : null}
    </div>
  );
}

function ObjectivePicker({
  objectives,
  loading,
  error,
  selectedId,
  onSelect,
}: {
  objectives: Objective[];
  loading: boolean;
  error: string | null;
  selectedId: string | null;
  onSelect: (objective: Objective) => void;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-xl">Existing objectives</CardTitle>
        <CardDescription>
          Select an objective to view its rounds, or run a new round to drive the
          closed loop.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {loading ? (
          <p role="status" className="text-sm text-muted-foreground">
            Loading objectives…
          </p>
        ) : error ? (
          <p
            role="alert"
            className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive"
          >
            {error}
          </p>
        ) : objectives.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            No objectives yet. Create one to begin.
          </p>
        ) : (
          <ul className="space-y-2">
            {objectives.map((o) => {
              const selected = o.id === selectedId;
              return (
                <li key={o.id}>
                  <Button
                    type="button"
                    variant={selected ? "secondary" : "ghost"}
                    onClick={() => onSelect(o)}
                    aria-pressed={selected}
                    className="h-auto w-full flex-col items-start gap-1 whitespace-normal px-3 py-2 text-left"
                  >
                    <span className="font-medium">{o.question}</span>
                    <span className="flex items-center gap-2 text-xs text-muted-foreground">
                      <Badge variant="outline">{o.status}</Badge>
                      {o.rounds.length} round
                      {o.rounds.length === 1 ? "" : "s"}
                    </span>
                  </Button>
                </li>
              );
            })}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

/** Find the id of the round immediately before `index` (for loop comparison). */
function priorRoundId(objective: Objective, index: number): string | null {
  const prior = objective.rounds
    .filter((r) => r.index < index)
    .sort((a, b) => b.index - a.index)[0];
  return prior?.id ?? null;
}
