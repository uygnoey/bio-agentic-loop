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
