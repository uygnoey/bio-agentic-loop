/**
 * Unit tests for the pure presentation helpers in `lib/` — ranking display
 * ordering, top/rejected splitting, the rank-score formula, and formatting.
 *
 * These cover `lib/hypotheses.ts` and `lib/format.ts`. They are pure-function
 * tests: no network, no React, no DOM. Run from `frontend/` with `bun test`.
 *
 * Contract sources: `docs/design/data-model.md` (rank formula + top-3 split)
 * and `docs/design/api.md` (RankedHypotheses shape, enums).
 */

import { describe, expect, test } from "bun:test";

import { RANK_WEIGHTS, type Hypothesis } from "../lib/api";
import {
  computeRankScore,
  isTopHypothesis,
  sortByRank,
  sortByRankScoreDesc,
  splitRankedHypotheses,
  TOP_RANK_LIMIT,
} from "../lib/hypotheses";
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

// ---------------------------------------------------------------------------
// Fixtures
// ---------------------------------------------------------------------------

const TIMESTAMP = "2026-05-25T00:00:00Z";

/** Build a Hypothesis with sensible defaults; override the fields a test cares about. */
function makeHypothesis(overrides: Partial<Hypothesis> = {}): Hypothesis {
  return {
    id: "hyp-default",
    round_id: "round-1",
    text: "Candidate hypothesis",
    mechanism_sketch: "Mechanism sketch",
    expected_readout: "Expected readout",
    validation_path: "Validation path",
    falsifier: "Fails its declared threshold",
    novelty: 0.5,
    plausibility: 0.5,
    testability: 0.5,
    confounder_risk: 0.5,
    cost: 0.5,
    rank_score: 0,
    rank: null,
    reject_reason: null,
    uncertainty_note: null,
    created_at: TIMESTAMP,
    updated_at: TIMESTAMP,
    ...overrides,
  };
}

// ---------------------------------------------------------------------------
// computeRankScore — mirrors the data-model rank formula
// ---------------------------------------------------------------------------

describe("computeRankScore", () => {
  test("applies the named-constant weights from the data model", () => {
    const scores = {
      novelty: 0.8,
      testability: 0.6,
      plausibility: 0.7,
      confounder_risk: 0.4,
      cost: 0.2,
    };

    const expected =
      0.3 * 0.8 + 0.3 * 0.6 + 0.25 * 0.7 - 0.1 * 0.4 - 0.05 * 0.2;

    expect(computeRankScore(scores)).toBeCloseTo(expected, 10);
  });

  test("penalty factors (confounder_risk, cost) lower the score", () => {
    const base = {
      novelty: 0.5,
      testability: 0.5,
      plausibility: 0.5,
      confounder_risk: 0,
      cost: 0,
    };
    const penalized = { ...base, confounder_risk: 1, cost: 1 };

    expect(computeRankScore(penalized)).toBeLessThan(computeRankScore(base));
  });

  test("weights match the exported RANK_WEIGHTS constants exactly", () => {
    // Isolate each factor by setting all others to 0.
    const onlyNovelty = computeRankScore({
      novelty: 1,
      testability: 0,
      plausibility: 0,
      confounder_risk: 0,
      cost: 0,
    });
    expect(onlyNovelty).toBeCloseTo(RANK_WEIGHTS.novelty, 10);

    const onlyConfounder = computeRankScore({
      novelty: 0,
      testability: 0,
      plausibility: 0,
      confounder_risk: 1,
      cost: 0,
    });
    expect(onlyConfounder).toBeCloseTo(RANK_WEIGHTS.confounder_risk, 10);
  });
});

// ---------------------------------------------------------------------------
// isTopHypothesis
// ---------------------------------------------------------------------------

describe("isTopHypothesis", () => {
  test("kept when rank is set and reject_reason is null", () => {
    expect(
      isTopHypothesis(makeHypothesis({ rank: 1, reject_reason: null }))
    ).toBe(true);
  });

  test("rejected when rank is null", () => {
    expect(
      isTopHypothesis(
        makeHypothesis({ rank: null, reject_reason: "Lower rank score" })
      )
    ).toBe(false);
  });

  test("rejected when a reject_reason is present even if rank is set (defensive)", () => {
    expect(
      isTopHypothesis(makeHypothesis({ rank: 4, reject_reason: "Edge case" }))
    ).toBe(false);
  });
});

// ---------------------------------------------------------------------------
// Ordering helpers
// ---------------------------------------------------------------------------

describe("sortByRank", () => {
  test("orders ascending by rank (1 first) without mutating input", () => {
    const input = [
      makeHypothesis({ id: "c", rank: 3 }),
      makeHypothesis({ id: "a", rank: 1 }),
      makeHypothesis({ id: "b", rank: 2 }),
    ];
    const inputCopy = [...input];

    const sorted = sortByRank(input);

    expect(sorted.map((h) => h.id)).toEqual(["a", "b", "c"]);
    expect(input).toEqual(inputCopy); // original untouched
    expect(sorted).not.toBe(input); // new array
  });

  test("pushes null-rank hypotheses to the end", () => {
    const sorted = sortByRank([
      makeHypothesis({ id: "null", rank: null }),
      makeHypothesis({ id: "two", rank: 2 }),
      makeHypothesis({ id: "one", rank: 1 }),
    ]);

    expect(sorted.map((h) => h.id)).toEqual(["one", "two", "null"]);
  });
});

describe("sortByRankScoreDesc", () => {
  test("orders descending by rank_score without mutating input", () => {
    const input = [
      makeHypothesis({ id: "low", rank_score: 0.1 }),
      makeHypothesis({ id: "high", rank_score: 0.9 }),
      makeHypothesis({ id: "mid", rank_score: 0.5 }),
    ];
    const inputCopy = [...input];

    const sorted = sortByRankScoreDesc(input);

    expect(sorted.map((h) => h.id)).toEqual(["high", "mid", "low"]);
    expect(input).toEqual(inputCopy);
    expect(sorted).not.toBe(input);
  });
});

// ---------------------------------------------------------------------------
// splitRankedHypotheses — matches GET /api/rounds/{id}/hypotheses
// ---------------------------------------------------------------------------

describe("splitRankedHypotheses", () => {
  test("uses the documented top-rank limit of exactly three candidates", () => {
    expect(TOP_RANK_LIMIT).toBe(3);
  });

  test("splits kept vs rejected and orders each group per the contract", () => {
    const input = [
      makeHypothesis({ id: "r-low", rank: null, rank_score: 0.2, reject_reason: "x" }),
      makeHypothesis({ id: "t2", rank: 2, rank_score: 0.7 }),
      makeHypothesis({ id: "r-high", rank: null, rank_score: 0.4, reject_reason: "y" }),
      makeHypothesis({ id: "t1", rank: 1, rank_score: 0.8 }),
      makeHypothesis({ id: "t3", rank: 3, rank_score: 0.6 }),
    ];

    const { top, rejected } = splitRankedHypotheses(input);

    // top: ascending by rank
    expect(top.map((h) => h.id)).toEqual(["t1", "t2", "t3"]);
    // rejected: descending by rank_score
    expect(rejected.map((h) => h.id)).toEqual(["r-high", "r-low"]);
  });

  test("keeps unranked candidates visible as rejected even without a reason", () => {
    const { top, rejected } = splitRankedHypotheses([
      makeHypothesis({ id: "top", rank: 1, rank_score: 0.8 }),
      makeHypothesis({ id: "unranked", rank: null, rank_score: 0.5 }),
    ]);

    expect(top.map((h) => h.id)).toEqual(["top"]);
    expect(rejected.map((h) => h.id)).toEqual(["unranked"]);
  });

  test("matches the RankedHypotheses structure (top + rejected arrays only)", () => {
    const result = splitRankedHypotheses([makeHypothesis({ rank: 1 })]);
    expect(Object.keys(result).sort()).toEqual(["rejected", "top"]);
    expect(Array.isArray(result.top)).toBe(true);
    expect(Array.isArray(result.rejected)).toBe(true);
  });

  test("handles an empty list", () => {
    expect(splitRankedHypotheses([])).toEqual({ top: [], rejected: [] });
  });

  test("does not mutate the input array", () => {
    const input = [
      makeHypothesis({ id: "b", rank: 2 }),
      makeHypothesis({ id: "a", rank: 1 }),
    ];
    const inputCopy = [...input];

    splitRankedHypotheses(input);

    expect(input.map((h) => h.id)).toEqual(inputCopy.map((h) => h.id));
  });

  test("keeps the top group within the documented TOP_RANK_LIMIT in normal data", () => {
    const input = [1, 2, 3].map((rank) =>
      makeHypothesis({ id: `t${rank}`, rank })
    );
    const { top } = splitRankedHypotheses(input);
    expect(top.length).toBeLessThanOrEqual(TOP_RANK_LIMIT);
  });
});

// ---------------------------------------------------------------------------
// Formatting helpers (lib/format.ts)
// ---------------------------------------------------------------------------

describe("fmtScore", () => {
  test("formats a [0,1] score as a fixed 2-decimal string", () => {
    expect(fmtScore(0.5)).toBe("0.50");
    expect(fmtScore(0)).toBe("0.00");
    expect(fmtScore(1)).toBe("1.00");
    expect(fmtScore(0.123)).toBe("0.12");
  });
});

describe("fmtPercent", () => {
  test("formats a [0,1] confidence as an integer percentage", () => {
    expect(fmtPercent(0)).toBe("0%");
    expect(fmtPercent(0.42)).toBe("42%");
    expect(fmtPercent(1)).toBe("100%");
  });

  test("rounds to the nearest whole percent", () => {
    expect(fmtPercent(0.005)).toBe("1%");
    expect(fmtPercent(0.004)).toBe("0%");
  });
});

describe("orDash", () => {
  test("returns the em-dash placeholder for empty / nullish values", () => {
    expect(orDash(null)).toBe(EMPTY);
    expect(orDash(undefined)).toBe(EMPTY);
    expect(orDash("")).toBe(EMPTY);
    expect(orDash("   ")).toBe(EMPTY);
  });

  test("passes through non-empty values unchanged", () => {
    expect(orDash("CRISPRi")).toBe("CRISPRi");
  });
});

describe("verdictLabel / verdictVariant", () => {
  test("maps every verdict to a human label", () => {
    expect(verdictLabel("supported")).toBe("Supported");
    expect(verdictLabel("partially_supported")).toBe("Partially supported");
    expect(verdictLabel("refuted")).toBe("Refuted");
    expect(verdictLabel("needs_more")).toBe("Needs more");
  });

  test("maps every verdict to a badge variant", () => {
    expect(verdictVariant("supported")).toBe("default");
    expect(verdictVariant("partially_supported")).toBe("secondary");
    expect(verdictVariant("refuted")).toBe("destructive");
    expect(verdictVariant("needs_more")).toBe("outline");
  });
});

// ---------------------------------------------------------------------------
// Step metadata structural integrity
// ---------------------------------------------------------------------------

describe("STEP_LABELS / STEP_BLURBS", () => {
  const STEPS = [
    "objective",
    "evidence",
    "hypothesis",
    "critic_rank",
    "validation",
    "analysis",
  ] as const;

  test("cover exactly the six loop steps", () => {
    expect(Object.keys(STEP_LABELS).sort()).toEqual([...STEPS].sort());
    expect(Object.keys(STEP_BLURBS).sort()).toEqual([...STEPS].sort());
  });

  test("every step has a non-empty label and blurb", () => {
    for (const step of STEPS) {
      expect(STEP_LABELS[step].length).toBeGreaterThan(0);
      expect(STEP_BLURBS[step].length).toBeGreaterThan(0);
    }
  });

  test("the critic_rank blurb states literature count is not a scoring term", () => {
    expect(STEP_BLURBS.critic_rank.toLowerCase()).toContain(
      "literature count is not a term"
    );
  });
});
