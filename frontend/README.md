# Frontend — Bio ML Agentic Loop (MVP)

Next.js (App Router, TypeScript) + TailwindCSS + [shadcn/ui](https://ui.shadcn.com/)
single-page-style web app that runs and observes the **closed 6-stage agentic loop**
(`Objective → Evidence → Hypothesis → Critic/Rank → Validation Plan → Analysis/Update`) by
calling the backend REST API.

> **Interpretation boundary (always surfaced in the UI):** the agent is a
> *candidate-hypothesis engine*. Its outputs are **falsifiable candidates, not biological
> evidence** — every hypothesis carries a `falsifier` ("how would we judge this wrong?"). The
> MVP draws only the *structure* from AI Co-Scientist (arXiv:2502.18864) and Robin
> (arXiv:2505.13400); it asserts no disease/drug/pathway conclusions.

## Toolchain — bun (required)

The package manager, runtime, and test runner are **[bun](https://bun.sh) 1.2+**. Use the
`bun` commands below; do **not** use `npm` / `pnpm` / `yarn` / `node` directly.

| Task | Command |
|---|---|
| Install dependencies | `bun install` |
| Start the dev server (http://localhost:3000) | `bun run dev` |
| Production build | `bun run build` |
| Start the production server | `bun run start` |
| Type-check only (no emit) | `bunx tsc --noEmit` |
| Run tests | `bun test` |
| Lint | `bun run lint` |

All commands run from this `frontend/` directory.

## Quick start

```bash
cd frontend
bun install
# point the app at a running backend (see "Environment" below)
echo "NEXT_PUBLIC_API_BASE=http://localhost:8000" > .env.local
bun run dev
# open http://localhost:3000
```

The frontend needs a running backend to be useful. Start the backend on its own (see
`../backend/README.md`) or bring up the whole stack with `docker compose up` from the repo
root (see `../README.md`).

## Environment

The frontend reads a single public env var (Next.js exposes `NEXT_PUBLIC_*` vars to the
browser). The canonical values live in the root [`.env.example`](../.env.example); keep this
in sync with it.

| Variable | Default | Purpose |
|---|---|---|
| `NEXT_PUBLIC_API_BASE` | `http://localhost:8000` | Base URL of the backend REST API. All requests are issued through `lib/api.ts` against this base. |

- **Local dev:** put overrides in `frontend/.env.local` (git-ignored), e.g.
  `NEXT_PUBLIC_API_BASE=http://localhost:8000`.
- **docker-compose:** the value is injected by the compose service (the backend is reachable
  at the backend service URL); see the root `.env.example` and `docker-compose.yml`.
- If `NEXT_PUBLIC_API_BASE` is unset, `lib/api.ts` falls back to `http://localhost:8000`.

> CORS: the backend must allow this frontend's origin. The allowed origin is configured on the
> backend side via the CORS-origin env var documented in the root `.env.example`.

## Backend connection

- All backend calls go through a single typed client, **`lib/api.ts`**, keyed off
  `NEXT_PUBLIC_API_BASE`. Components never call `fetch` directly.
- The request/response shapes match the authoritative API contract in
  [`../docs/design/api.md`](../docs/design/api.md) and the data model in
  [`../docs/design/data-model.md`](../docs/design/data-model.md). Endpoints used:
  - `POST /api/objectives` — create + validate an objective.
  - `GET /api/objectives` / `GET /api/objectives/{id}` — list / fetch (with rounds summary).
  - `POST /api/objectives/{id}/rounds` — run a new round synchronously (6 stages); drives the
    "Run next round" closed-loop button.
  - `GET /api/rounds/{id}` — round detail (evidence + hypotheses + plans + analysis).
  - `GET /api/rounds/{id}/ledger?step=` — flat Evidence Ledger, optional stage filter.
  - `GET /api/rounds/{id}/hypotheses` — ranked hypotheses (top vs rejected).
  - `GET /healthz` — health check.
- Errors come back as `{ "error": "..." }` with a 4xx/5xx status; the client surfaces these as
  loading / error states in the UI.

## Project layout

```
frontend/
  app/                 Next.js App Router: layout.tsx, page.tsx, globals.css
  components/ui/        vendored shadcn/ui sources (Button, Card, Input, Textarea,
                        Table, Tabs, Badge) — committed in-tree, no network install at build
  components/           feature components (Objective form, 6-stage rail,
                        Evidence Ledger table, ranking board, Validation/Analysis panel)
  lib/api.ts            typed backend client keyed off NEXT_PUBLIC_API_BASE
  package.json          bun scripts (dev/build/start/lint/test)
  bun.lock              bun lockfile
  tsconfig.json         TypeScript config
  tailwind.config.ts    TailwindCSS config
  postcss.config.js     PostCSS config (Tailwind)
  components.json       shadcn/ui generator config (components are vendored, not fetched)
  README.md             this file
```

### shadcn/ui components are vendored

shadcn/ui is normally added with `bunx shadcn@latest add ...`, but to keep builds offline and
reproducible the required component sources are **committed directly under
`components/ui/`** and `components.json` is included. Do not rely on a network install at build
time.

## Screens

The UI wires the original 6-stage visual structure to live backend data:

- **Objective creation form** — `question` / `success_criteria` / `exclusion_scope` /
  `falsification` (shadcn Input/Textarea/Button); empty `falsification` or `success_criteria`
  is rejected by the backend (400) and surfaced inline.
- **6-stage rail** (Tabs/Card) — selecting a stage shows this round's real outputs.
- **Evidence Ledger panel** (Table) — claim / source / species / assay / confidence /
  contradiction.
- **Ranking board** (Card + Badge) — top hypotheses with score breakdown
  (novelty / plausibility / testability / confounder_risk / cost) and reject reasons.
- **Validation / Analysis panel** — validation plan + `verdict` + `next_round_rule`.
- **"Run next round"** — runs a new round on the same objective and shows the candidate set
  changing across the closed loop (round select / compare).

## Accessibility

Semantic markup, keyboard focus management, and ARIA attributes on interactive controls and
status/error regions. Design tone follows the original paper/ink reference.

## Verifying the frontend

Per the build policy, run these from `frontend/` and confirm they pass:

```bash
bun install
bun run build          # or, at minimum, a type-check:
bunx tsc --noEmit
bun test
```

## Out of scope / next steps

Authentication & multi-tenancy, real-time collaboration, and wiring to a real LLM provider or
external biology databases are **out of scope** for the MVP frontend — the backend runs on a
deterministic stub provider and fixed fixtures. See the root
[`README.md`](../README.md) for the full project scope and next steps.
