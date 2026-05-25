# User Manual

> Language: **English** · [한국어](./USER_MANUAL.ko.md) · [Back to index](./INDEX.md)

This manual describes how an end user uses the Bio ML Agentic Loop web app. Source:
`frontend/app/page.tsx` and `frontend/components/*`.

## Before you start — what this app does (and does not) tell you

The home page shows an **Interpretation boundary** card that stays visible. Read it first:

- The agent is a **candidate-hypothesis engine.** Its outputs are **falsifiable candidates, not
  biological evidence.**
- Every hypothesis carries a **falsifier** — a statement of how it would be judged wrong.
- The app makes no disease/drug/pathway conclusions and connects to no external biology
  database. Everything runs on a local fixture corpus, deterministically.

## 1. Open the app

Open `http://localhost:3000`. You see:

- A header with the title and the six stages of the loop.
- The **Interpretation boundary** card.
- Two side-by-side panels: **New research objective** (form) and **Existing objectives**
  (picker).

## 2. Create a research objective

In the **New research objective** form, fill in:

| Field | Required | What to enter |
|---|---|---|
| Research question | Yes | What you want the loop to generate candidates for. |
| Success criteria | Yes | What a useful set of candidate hypotheses would look like. |
| Exclusion scope | No | Targets, species, or assays to keep out of scope. |
| Falsification rule | Yes | The condition under which a candidate is considered wrong. |

The **Falsification rule** is mandatory — it enforces the interpretation boundary. If you leave
a required field empty, you get inline feedback (and the backend also rejects it with a 400).
Click **Create objective**. The new objective appears in the picker and is selected
automatically.

## 3. Select an objective

In **Existing objectives**, click any objective to select it. Each row shows the question, a
status badge (`draft` / `running` / `done` / `failed`), and the number of rounds. The selected
objective's question and status appear below, along with the round controls.

## 4. Run a loop round

Under the selected objective you'll see the **Round** controls:

- A **Round** dropdown to pick which round to view (empty until you run one).
- A button labelled **Run first round** (or **Run next round** if rounds exist).

Click it. The button shows **Running 6 stages…** and a status line describing the pipeline
(Objective → Evidence → Hypothesis → Critic/Rank → Validation → Analysis). The round runs
synchronously on the backend; when it finishes, the newest round is selected and the 6-stage
rail appears.

> If a round fails, you see a red alert that the round is marked failed; any committed partial
> outputs are still shown.

## 5. Read the 6-stage rail

The rail is a set of tabs, one per stage, each showing the selected round's real outputs:

1. **Objective** — the normalized research question, success criteria, exclusion scope, and the
   falsification rule, with a reminder that all downstream outputs are falsifiable candidates.
2. **Evidence** — the **Evidence Ledger** table: claim, source (linked if a provenance link
   exists), species, assay, confidence (as a percentage), and any contradiction. Differing
   species / cell line / assay appear as separate rows by design; confidence is a corpus signal,
   not a biological conclusion.
3. **Hypothesis** — all generated candidates (≥5). Each card shows the mechanism sketch,
   expected readout, validation path, an optional uncertainty note, and an always-present
   **Falsifier** block.
4. **Critic / Rank** — kept candidates (Rank 1–3) with a transparent **score breakdown**
   (novelty, testability, plausibility, confounder risk, cost, each with its signed weight) and
   the rejected candidates with their reject reasons. The board notes that literature count is
   deliberately not a term.
5. **Validation Plan** — for each kept candidate: readout, control, method, success threshold,
   and failure threshold. Candidates with no plan are flagged as "Idea only".
6. **Analysis / Update** — for each planned candidate: a **verdict** badge (Supported /
   Partially supported / Refuted / Needs more), an interpretation, an optional failure reason
   and revised candidate, and the **Next-round rule** that will drive the next round.

## 6. Inspect a hypothesis and its falsifier

On the Hypothesis and Critic/Rank tabs, each candidate card always shows a "Falsifiable
candidate · not evidence" badge and a **Falsifier — how this would be judged wrong** block.
This is the core interpretation boundary and is present for every hypothesis.

## 7. Run the next round (closed loop)

Click **Run next round** again. The backend reads the prior round's next-round rule and any
refuted hypotheses, filters out previously-failed candidates, and mixes in recovery candidates.
A **Closed loop** comparison box then shows:

- Whether the **candidate set changed** between the two rounds.
- The **next-round rule carried forward**.
- Which candidates are **new this round** and which are **no longer kept**.

Switch between rounds with the **Round** dropdown at any time to compare outputs.

## 8. Errors you might see

| Message | Meaning |
|---|---|
| "Network error: could not reach the backend API. Is it running?" | The backend at `NEXT_PUBLIC_API_BASE` is unreachable — start it. |
| "A falsification rule is required…" | A required field is empty; fill it in. |
| "This round is marked failed…" | A stage failed; partial outputs are preserved and still shown. |
| "Could not load objectives from the backend." | The objectives list request failed; check the backend. |
