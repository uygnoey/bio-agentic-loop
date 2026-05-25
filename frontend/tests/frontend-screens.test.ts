import { describe, expect, test } from "bun:test";

import {
  EMPTY,
  STEP_BLURBS,
  STEP_LABELS,
  fmtPercent,
  fmtScore,
  orDash,
  verdictLabel,
  verdictVariant,
} from "../lib/format";
import { LOOP_STEPS } from "../lib/api";

function textOf(relativePath: string): Promise<string> {
  return Bun.file(new URL(`../${relativePath}`, import.meta.url)).text();
}

async function screenSources(): Promise<string> {
  const files = [
    "app/page.tsx",
    "components/loop-console.tsx",
    "components/objective-form.tsx",
    "components/stage-rail.tsx",
    "components/evidence-ledger.tsx",
    "components/hypothesis-card.tsx",
    "components/ranking-board.tsx",
    "components/validation-analysis-panel.tsx",
    "components/round-controls.tsx",
  ];
  return (await Promise.all(files.map(textOf))).join("\n");
}

describe("format helpers", () => {
  test("fmtScore renders fixed 2-decimal [0,1] scores", () => {
    expect(fmtScore(0.3)).toBe("0.30");
    expect(fmtScore(0.125)).toBe("0.13");
    expect(fmtScore(1)).toBe("1.00");
  });

  test("fmtPercent renders integer percentages", () => {
    expect(fmtPercent(0)).toBe("0%");
    expect(fmtPercent(0.5)).toBe("50%");
    expect(fmtPercent(1)).toBe("100%");
  });

  test("orDash coalesces empty/nullable values to the em-dash", () => {
    expect(orDash(null)).toBe(EMPTY);
    expect(orDash(undefined)).toBe(EMPTY);
    expect(orDash("   ")).toBe(EMPTY);
    expect(orDash("Homo sapiens")).toBe("Homo sapiens");
  });

  test("verdict mapping covers every Verdict enum value", () => {
    expect(verdictVariant("supported")).toBe("default");
    expect(verdictVariant("partially_supported")).toBe("secondary");
    expect(verdictVariant("refuted")).toBe("destructive");
    expect(verdictVariant("needs_more")).toBe("outline");

    expect(verdictLabel("supported")).toBe("Supported");
    expect(verdictLabel("refuted")).toBe("Refuted");
  });

  test("step labels and blurbs exist for all six loop steps", () => {
    for (const step of LOOP_STEPS) {
      expect(STEP_LABELS[step]).toBeTruthy();
      expect(STEP_BLURBS[step]).toBeTruthy();
    }
  });
});

describe("screen wiring surfaces the candidate-hypothesis boundary", () => {
  test("home page mounts the live loop console and keeps the boundary banner", async () => {
    const page = await textOf("app/page.tsx");
    expect(page).toContain("LoopConsole");
    expect(page).toContain("candidate-hypothesis engine");
    expect(page).toContain("falsifiable candidates, not biological");
  });

  test("every hypothesis card renders its falsifier as a required field", async () => {
    const card = await textOf("components/hypothesis-card.tsx");
    expect(card).toContain("Falsifier — how this would be judged wrong");
    expect(card).toContain("h.falsifier");
    expect(card).toContain("Falsifiable candidate · not evidence");
  });

  test("ranking board reads rank/reject_reason and never adds a literature-count axis", async () => {
    const board = await textOf("components/hypothesis-card.tsx");
    expect(board).toContain("RANK_WEIGHTS");
    expect(board).not.toContain("literature_count");
    expect(board).not.toContain("source_count");
  });

  test("validation panel surfaces verdict and the closed-loop next_round_rule", async () => {
    const panel = await textOf("components/validation-analysis-panel.tsx");
    expect(panel).toContain("next_round_rule");
    expect(panel).toContain("Next-round rule (closed loop)");
    expect(panel).toContain("Idea only — no validation plan");
  });

  test("round controls drive the closed loop via runRound and compare candidate sets", async () => {
    const console = await textOf("components/loop-console.tsx");
    expect(console).toContain("runRound");
    const controls = await textOf("components/round-controls.tsx");
    expect(controls).toContain("Run next round");
    expect(controls).toContain("Candidate set changed");
  });

  test("evidence ledger renders the contracted columns", async () => {
    const ledger = await textOf("components/evidence-ledger.tsx");
    for (const col of [
      "Claim",
      "Source",
      "Species",
      "Assay",
      "Confidence",
      "Contradiction",
    ]) {
      expect(ledger).toContain(col);
    }
  });
});

describe("objective creation form translates sheet scenarios into asserts", () => {
  test("renders all contracted objective fields with required validation hooks", async () => {
    const form = await textOf("components/objective-form.tsx");

    for (const label of [
      "Research question",
      "Success criteria",
      "Exclusion scope",
      "Falsification rule",
    ]) {
      expect(form).toContain(label);
    }

    expect(form).toContain("noValidate");
    expect(form).toContain('aria-required="true"');
    expect(form).toContain("aria-invalid");
    expect(form).toContain('role="alert"');
    expect(form).toContain("Success criteria are required.");
    expect(form).toContain("A falsification rule is required");
  });

  test("sends optional exclusion scope as null and preserves backend errors for retry", async () => {
    const form = await textOf("components/objective-form.tsx");

    expect(form).toContain(
      "exclusion_scope: exclusionScope.trim() ? exclusionScope.trim() : null"
    );
    expect(form).toContain("createObjective(input)");
    expect(form).toContain("err instanceof ApiError");
    expect(form).toContain("setFormError");
    expect(form).toContain("Could not create the objective. Please try again.");
  });
});

describe("six-stage rail maps completed round data to user-visible panels", () => {
  test("renders the loop steps in the exported order with accessible tabs", async () => {
    const stageRail = await textOf("components/stage-rail.tsx");

    expect(LOOP_STEPS).toEqual([
      "objective",
      "evidence",
      "hypothesis",
      "critic_rank",
      "validation",
      "analysis",
    ]);
    expect(stageRail).toContain("LOOP_STEPS.map");
    expect(stageRail).toContain('aria-label="Loop stages"');
    expect(stageRail).toContain("STEP_LABELS[step]");
  });

  test("routes each stage to the round output expected by the test sheet", async () => {
    const stageRail = await textOf("components/stage-rail.tsx");

    expect(stageRail).toContain('e.step === "evidence"');
    expect(stageRail).toContain("EvidenceLedger entries={evidenceStepEntries}");
    expect(stageRail).toContain("RankingBoard top={round.hypotheses} rejected={[]}");
    expect(stageRail).toContain("RankingBoard top={top} rejected={rejected}");
    expect(stageRail).toContain("plans={round.plans}");
    expect(stageRail).toContain("analysis={round.analysis}");
    expect(stageRail).toContain("objective.falsification");
  });
});

describe("ledger, ranking, validation, and analysis panel contracts", () => {
  test("ledger exposes separate biological context and contradiction details", async () => {
    const ledger = await textOf("components/evidence-ledger.tsx");

    expect(ledger).toContain("entry.cell_line");
    expect(ledger).toContain("entry.dataset");
    expect(ledger).toContain("entry.contradiction");
    expect(ledger).toContain('Badge variant="destructive"');
    expect(ledger).toContain("Claim-level evidence ledger");
    expect(ledger).toContain("not a biological");
  });

  test("ranking card displays every score axis, ranks, reject reasons, and falsifiers", async () => {
    const card = await textOf("components/hypothesis-card.tsx");

    for (const label of [
      "Novelty",
      "Testability",
      "Plausibility",
      "Confounder risk",
      "Cost",
    ]) {
      expect(card).toContain(label);
    }

    expect(card).toContain("Rank {h.rank}");
    expect(card).toContain("Reject reason");
    expect(card).toContain("rank_score");
    expect(card).toContain("h.falsifier");
    expect(card).toContain("Literature count is deliberately not a term.");
  });

  test("validation and analysis panel joins by hypothesis id and surfaces update details", async () => {
    const panel = await textOf("components/validation-analysis-panel.tsx");

    for (const label of [
      "Readout",
      "Control",
      "Method",
      "Success threshold",
      "Failure threshold",
      "Interpretation",
      "Failure reason",
      "Revised candidate",
      "Next-round rule (closed loop)",
    ]) {
      expect(panel).toContain(label);
    }

    expect(panel).toContain("hypothesis_id");
    expect(panel).toContain("verdictLabel(result.verdict)");
    expect(panel).toContain("No plan was produced");
  });
});

describe("round controls and error states keep the workflow recoverable", () => {
  test("loads objective history, current round, and prior round for comparison", async () => {
    const console = await textOf("components/loop-console.tsx");

    expect(console).toContain("listObjectives");
    expect(console).toContain("getRound(selectedRoundId");
    expect(console).toContain("priorRoundId(selectedObjective, detail.index)");
    expect(console).toContain("getObjective(selectedObjective.id)");
    expect(console).toContain("setSelectedRoundId(detail.id)");
    expect(console).toContain("No objectives yet. Create one to begin.");
  });

  test("surfaces failed-round and network/backend errors without replacing the screen", async () => {
    const console = await textOf("components/loop-console.tsx");
    const form = await textOf("components/objective-form.tsx");

    expect(console).toContain('role="alert"');
    expect(console).toContain(
      "This round is marked failed. Committed partial outputs below are"
    );
    expect(console).toContain(
      "The round failed. Any committed partial outputs are preserved on the backend."
    );
    expect(form).toContain('role="alert"');
    expect(form).toContain("err instanceof ApiError");
  });

  test("round selector is keyboard reachable and closed-loop diff shows carried rules", async () => {
    const controls = await textOf("components/round-controls.tsx");

    expect(controls).toContain('htmlFor="round-select"');
    expect(controls).toContain('id="round-select"');
    expect(controls).toContain("focus-visible:ring-2");
    expect(controls).toContain("disabled={!hasRounds}");
    expect(controls).toContain("previous.analysis");
    expect(controls).toContain("a.next_round_rule");
    expect(controls).toContain("New this round");
    expect(controls).toContain("No longer kept");
  });
});

describe("MVP scope boundaries stay visible across frontend screens", () => {
  test("screen sources do not introduce auth, API keys, external DBs, or wet-lab claims", async () => {
    const sources = await screenSources();

    expect(sources).not.toMatch(/\bAPI key\b/i);
    expect(sources).not.toMatch(/\b(login|sign in|authenticate)\b/i);
    expect(sources).not.toMatch(/\b(PubMed|GEO|TCGA|ChEMBL)\b/);
    expect(sources).not.toMatch(/\bwet-lab\b/i);
  });

  test("candidate-not-proof framing is repeated on the page, form, stage, ledger, and card", async () => {
    const page = await textOf("app/page.tsx");
    const form = await textOf("components/objective-form.tsx");
    const stageRail = await textOf("components/stage-rail.tsx");
    const ledger = await textOf("components/evidence-ledger.tsx");
    const card = await textOf("components/hypothesis-card.tsx");

    expect(page).toContain("falsifiable candidates, not biological");
    expect(form).toContain("not biological evidence");
    expect(stageRail).toContain("never biological evidence");
    expect(ledger).toContain("not a biological");
    expect(card).toContain("never biological evidence");
  });
});
