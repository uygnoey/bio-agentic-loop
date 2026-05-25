import { afterEach, describe, expect, mock, test } from "bun:test";

type ApiModule = typeof import("../lib/api");

const originalFetch = globalThis.fetch;
const originalApiBase = process.env.NEXT_PUBLIC_API_BASE;
let importCounter = 0;

afterEach(() => {
  globalThis.fetch = originalFetch;
  if (originalApiBase === undefined) {
    delete process.env.NEXT_PUBLIC_API_BASE;
  } else {
    process.env.NEXT_PUBLIC_API_BASE = originalApiBase;
  }
});

async function importApi(): Promise<ApiModule> {
  importCounter += 1;
  return import(`../lib/api.ts?test=${importCounter}`) as Promise<ApiModule>;
}

function jsonResponse(body: unknown, init: ResponseInit = {}): Response {
  return new Response(JSON.stringify(body), {
    headers: { "Content-Type": "application/json" },
    status: 200,
    ...init,
  });
}

function textOf(relativePath: string): Promise<string> {
  return Bun.file(new URL(`../${relativePath}`, import.meta.url)).text();
}

describe("frontend foundation API client", () => {
  test("defaults API_BASE to localhost and trims configured trailing slashes", async () => {
    delete process.env.NEXT_PUBLIC_API_BASE;
    const defaultApi = await importApi();
    expect(defaultApi.API_BASE).toBe("http://localhost:8000");

    process.env.NEXT_PUBLIC_API_BASE = "https://backend.example.test/api///";
    const configuredApi = await importApi();
    expect(configuredApi.API_BASE).toBe("https://backend.example.test/api");
  });

  test("posts objective creation requests with the documented JSON contract", async () => {
    process.env.NEXT_PUBLIC_API_BASE = "https://backend.example.test/";
    const calls: Array<[RequestInfo | URL, RequestInit | undefined]> = [];
    const fetchMock = mock(
      async (input: RequestInfo | URL, init?: RequestInit) => {
        calls.push([input, init]);
        return jsonResponse(
          {
            id: "objective-1",
            question: "Fixture question",
            success_criteria: "Produce ranked testable candidates.",
            exclusion_scope: null,
            falsification: "A candidate fails its declared threshold.",
            status: "draft",
            created_at: "2026-05-25T00:00:00Z",
            updated_at: "2026-05-25T00:00:00Z",
            rounds: [],
          },
          { status: 201 }
        );
      }
    );
    globalThis.fetch = fetchMock as unknown as typeof fetch;

    const api = await importApi();
    const input = {
      question: "Fixture question",
      success_criteria: "Produce ranked testable candidates.",
      exclusion_scope: null,
      falsification: "A candidate fails its declared threshold.",
    };

    const objective = await api.createObjective(input);

    expect(objective.falsification).toBe(input.falsification);
    expect(calls).toHaveLength(1);
    expect(String(calls[0][0])).toBe(
      "https://backend.example.test/api/objectives"
    );
    expect(calls[0][1]?.method).toBe("POST");
    expect(calls[0][1]?.body).toBe(JSON.stringify(input));
    expect(calls[0][1]?.headers).toMatchObject({
      Accept: "application/json",
      "Content-Type": "application/json",
    });
  });

  test("encodes path parameters and ledger step filters", async () => {
    process.env.NEXT_PUBLIC_API_BASE = "https://backend.example.test";
    const calls: Array<[RequestInfo | URL, RequestInit | undefined]> = [];
    const fetchMock = mock(
      async (input: RequestInfo | URL, init?: RequestInit) => {
        calls.push([input, init]);
        return jsonResponse({});
      }
    );
    globalThis.fetch = fetchMock as unknown as typeof fetch;

    const api = await importApi();
    await api.getObjective("objective/with space");
    await api.runRound("objective/with space");
    await api.getRoundLedger("round/with space", "critic_rank");
    await api.getRoundHypotheses("round/with space");

    expect(calls.map(([input]) => String(input))).toEqual([
      "https://backend.example.test/api/objectives/objective%2Fwith%20space",
      "https://backend.example.test/api/objectives/objective%2Fwith%20space/rounds",
      "https://backend.example.test/api/rounds/round%2Fwith%20space/ledger?step=critic_rank",
      "https://backend.example.test/api/rounds/round%2Fwith%20space/hypotheses",
    ]);
    expect(calls[1][1]?.method).toBe("POST");
    expect(calls[1][1]?.body).toBe("{}");
  });

  test("surfaces backend validation and network failures as ApiError", async () => {
    process.env.NEXT_PUBLIC_API_BASE = "https://backend.example.test";
    globalThis.fetch = mock(async () =>
      jsonResponse({ error: "success_criteria is required" }, { status: 400 })
    ) as unknown as typeof fetch;

    const validationApi = await importApi();
    let validationError: unknown;
    try {
      await validationApi.createObjective({
        question: "Fixture question",
        success_criteria: "",
        falsification: "Required falsification rule",
      });
    } catch (error) {
      validationError = error;
    }

    expect(validationError).toBeInstanceOf(validationApi.ApiError);
    expect(validationError).toMatchObject({
      status: 400,
      message: "success_criteria is required",
    });

    globalThis.fetch = mock(async () => {
      throw new Error("connection refused");
    }) as unknown as typeof fetch;

    const networkApi = await importApi();
    let networkError: unknown;
    try {
      await networkApi.getHealth();
    } catch (error) {
      networkError = error;
    }

    expect(networkError).toBeInstanceOf(networkApi.ApiError);
    expect(networkError).toMatchObject({
      status: 0,
      message: "Network error: could not reach the backend API. Is it running?",
    });
  });

  test("exports the six loop steps and rank weights without a literature-count term", async () => {
    const api = await importApi();

    expect(api.LOOP_STEPS).toEqual([
      "objective",
      "evidence",
      "hypothesis",
      "critic_rank",
      "validation",
      "analysis",
    ]);
    expect(api.RANK_WEIGHTS).toEqual({
      novelty: 0.3,
      testability: 0.3,
      plausibility: 0.25,
      confounder_risk: -0.1,
      cost: -0.05,
    });
    expect(api.RANK_WEIGHTS).not.toHaveProperty("literature_count");
    expect(api.RANK_WEIGHTS).not.toHaveProperty("source_count");
  });
});

describe("frontend foundation scaffold", () => {
  test("home route keeps the MVP interpretation boundary visible", async () => {
    const page = await textOf("app/page.tsx");

    expect(page).toContain("candidate-hypothesis engine");
    expect(page).toContain("falsifiable candidates, not biological");
    expect(page).toContain("Every hypothesis carries a falsifier");
    expect(page).not.toMatch(/api key|login|sign in|authenticate/i);
  });

  test("layout and vendored controls expose keyboard focus affordances", async () => {
    const layout = await textOf("app/layout.tsx");
    expect(layout).toContain('href="#main-content"');
    expect(layout).toContain("Skip to content");
    expect(layout).toContain("focus:not-sr-only");

    const focusableSources = await Promise.all(
      [
        "components/ui/button.tsx",
        "components/ui/input.tsx",
        "components/ui/textarea.tsx",
        "components/ui/tabs.tsx",
      ].map(textOf)
    );

    for (const source of focusableSources) {
      expect(source).toContain("focus-visible");
      expect(source).toContain("ring");
    }
  });

  test("required shadcn/ui component sources are vendored in-tree", async () => {
    const requiredComponents = [
      "button",
      "card",
      "input",
      "textarea",
      "table",
      "tabs",
      "badge",
    ];

    for (const component of requiredComponents) {
      const file = Bun.file(
        new URL(`../components/ui/${component}.tsx`, import.meta.url)
      );
      expect(await file.exists()).toBe(true);
    }

    const componentsConfig = await textOf("components.json");
    expect(componentsConfig).toContain('"ui": "@/components/ui"');
    expect(componentsConfig).toContain('"tsx": true');
  });
});
