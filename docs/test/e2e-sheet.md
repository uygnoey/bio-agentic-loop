# End-to-End Test Sheet

This sheet defines black-box, user-facing verification scenarios for the Bio ML
Agentic Loop MVP. Scenarios assume the application is running with the default
deterministic stub provider and local fixture corpus. External biology databases,
real LLM calls, authentication, multi-tenancy, and wet-lab automation are out of
scope and must not be required for any scenario.

## Shared Test Data

Use fixture-compatible objectives documented by the app or README. If no named
fixture is exposed yet, the MVP should provide equivalent local fixture coverage
for these synthetic examples:

- **Fixture Objective A**
  - Question: Identify falsifiable candidate mechanisms that could explain a
    differential response in the local fixture assay.
  - Success criteria: Produce ranked candidate hypotheses with measurable
    readouts, validation plans, and an update rule for the next round.
  - Exclusion scope: Do not use external biology databases, patient-specific
    recommendations, or disease/drug claims outside the local fixture corpus.
  - Falsification: A candidate is falsified when the fixture assay readout fails
    its declared threshold or contradicting evidence dominates.
- **Fixture Objective B**
  - Question: Find candidate factors associated with a fixture expression marker
    shift.
  - Success criteria: Return at least three ranked, testable candidates with
    confidence-scored evidence and validation thresholds.
  - Exclusion scope: Leave blank.
  - Falsification: A candidate is falsified when its predicted readout is absent
    under the planned control and method.

## Scenarios

### Scenario 01

**Title**: First visit shows the MVP boundary and objective entry point

**Feature tags**: `frontend-screens`, `frontend-foundation`, `root-infra`,
`qa-acceptance`

**Preconditions**: The app is running against an empty runtime database with the
stub provider selected and no API keys configured.

**Steps**:

1. Open the web application home page.
2. Review the first visible workflow area.

**Expected**:

- The user can start from an Objective creation form without logging in.
- The page clearly frames generated outputs as falsifiable candidate hypotheses,
  not biological proof.
- No API key, external database credential, or authentication prompt is shown.
- If there are no objectives yet, the empty state invites objective creation
  rather than showing an error.

### Scenario 02

**Title**: Create a valid research objective

**Feature tags**: `backend-api`, `backend-schemas`, `frontend-screens`,
`data-model`, `qa-acceptance`

**Preconditions**: The app is running and no objective with the same test content
has been created in the current database.

**Steps**:

1. Fill the Objective form with Fixture Objective A.
2. Submit the form.
3. Open the created objective detail view if the app does not navigate there
   automatically.

**Expected**:

- The objective is accepted and displayed with its question, success criteria,
  exclusion scope, falsification rule, status, and creation time.
- A control to run the first round is visible.
- The objective appears in any objective list or history view.
- The falsification rule remains visible as part of the objective context.

### Scenario 03

**Title**: Required falsification and success criteria are enforced

**Feature tags**: `backend-api`, `backend-schemas`, `frontend-screens`,
`backend-tests`, `qa-acceptance`

**Preconditions**: The app is running.

**Steps**:

1. Open the Objective form.
2. Enter a question and exclusion scope, but leave `success_criteria` blank.
3. Submit the form.
4. Add success criteria, then clear `falsification`.
5. Submit the form again.

**Expected**:

- Each invalid submit is rejected with a clear validation message.
- No objective is created for either invalid submit.
- The user remains on the form and does not lose entered valid fields.
- The API-facing error shape is observable as an error response rather than a
  silent failure.

### Scenario 04

**Title**: Optional exclusion scope can be omitted

**Feature tags**: `backend-api`, `backend-schemas`, `frontend-screens`,
`data-model`

**Preconditions**: The app is running.

**Steps**:

1. Fill the Objective form with Fixture Objective B, leaving exclusion scope
   blank.
2. Submit the form.
3. Open the objective detail view.

**Expected**:

- The objective is created successfully.
- The empty exclusion scope is displayed as absent or optional, not as invalid
  input.
- Required fields remain visibly populated.

### Scenario 05

**Title**: Run the first six-stage loop round

**Feature tags**: `loop-engine`, `backend-api`, `frontend-screens`,
`data-model`, `qa-acceptance`

**Preconditions**: A valid objective exists and has no completed rounds.

**Steps**:

1. Open the objective detail view.
2. Select the control to run the first round.
3. Wait until the round completes.
4. Open each stage in the six-stage rail.

**Expected**:

- A round with index `1` is created and reaches a completed state.
- The six stages are presented in order: Objective, Evidence, Hypothesis,
  Critic/Rank, Validation Plan, Analysis/Update.
- Each stage displays persisted output for the completed round.
- The UI does not claim that a wet-lab experiment or external database search
  was executed.

### Scenario 06

**Title**: Evidence Ledger displays claim-level fixture evidence

**Feature tags**: `loop-engine`, `backend-api`, `frontend-screens`,
`data-model`, `qa-acceptance`

**Preconditions**: Round 1 has completed for Fixture Objective A.

**Steps**:

1. Open the Evidence Ledger panel.
2. Inspect the evidence rows and available columns.
3. Look for entries that differ by species, cell line, assay, or dataset.
4. Look for any contradictory evidence entries.

**Expected**:

- Evidence is shown as claim-level rows, not only as prose summaries.
- Each row exposes claim, source, confidence, and any available species, cell
  line, assay, dataset, contradiction, or provenance.
- Rows with different biological context are separate entries rather than
  collapsed into one claim.
- Contradictions are visible as separate information and are not hidden in a
  generic summary.

### Scenario 07

**Title**: Evidence Ledger can be filtered by loop step

**Feature tags**: `backend-api`, `frontend-screens`, `data-model`

**Preconditions**: A completed round has ledger entries for multiple loop steps.

**Steps**:

1. Open the Evidence Ledger panel for the completed round.
2. Apply a step filter for Evidence.
3. Change the step filter to Hypothesis or Validation.
4. Clear the filter.

**Expected**:

- The filtered view only shows ledger entries for the selected step.
- Changing the filter updates the table without changing the selected round.
- Clearing the filter returns to the full round ledger.
- Empty filter results are shown as an empty table state, not as an application
  crash.

### Scenario 08

**Title**: Hypothesis stage produces falsifiable candidate hypotheses

**Feature tags**: `loop-engine`, `backend-api`, `frontend-screens`,
`backend-tests`, `qa-acceptance`

**Preconditions**: Round 1 has completed for Fixture Objective A.

**Steps**:

1. Open the Hypothesis stage.
2. Count the generated candidates.
3. Inspect every displayed hypothesis.

**Expected**:

- At least five candidate hypotheses are available before ranking removes any.
- Every hypothesis includes text, mechanism sketch, expected readout,
  validation path, and falsifier.
- No hypothesis with an empty falsifier is presented as valid.
- The screen keeps the interpretation boundary visible: hypotheses are
  candidates to test, not conclusions.

### Scenario 09

**Title**: Critic and Rank separates top candidates from rejected candidates

**Feature tags**: `loop-engine`, `backend-api`, `frontend-screens`,
`backend-tests`, `qa-acceptance`

**Preconditions**: Round 1 has completed and produced at least five hypotheses.

**Steps**:

1. Open the Critic/Rank stage or ranking board.
2. Review the top-ranked hypotheses.
3. Review rejected hypotheses.
4. Compare the visible score breakdowns.

**Expected**:

- Exactly three hypotheses are marked as top-ranked candidates with ranks 1
  through 3.
- Non-top hypotheses remain visible or discoverable with rejection reasons.
- Each ranked hypothesis displays novelty, plausibility, testability,
  confounder risk, cost, and rank score.
- Ranking is explainable from the score breakdown and does not depend directly
  on literature/source count alone.

### Scenario 10

**Title**: Validation plans are generated for top-ranked hypotheses

**Feature tags**: `loop-engine`, `backend-api`, `frontend-screens`,
`data-model`, `qa-acceptance`

**Preconditions**: Round 1 has completed with three top-ranked hypotheses.

**Steps**:

1. Open the Validation Plan stage.
2. Inspect the validation plan for each top-ranked hypothesis.

**Expected**:

- Each top-ranked hypothesis has a validation plan.
- Every plan includes readout, control, method, success threshold, and failure
  threshold.
- If a candidate lacks a plan, the UI warns that it is only an idea and not a
  planned validation candidate.
- Plans are framed as proposed validation work, not automated wet-lab execution.

### Scenario 11

**Title**: Analysis and Update produces verdicts and next-round rules

**Feature tags**: `loop-engine`, `backend-api`, `frontend-screens`,
`data-model`, `qa-acceptance`

**Preconditions**: Round 1 has completed and includes validation plans.

**Steps**:

1. Open the Analysis/Update stage.
2. Inspect analysis results for each top-ranked hypothesis.
3. Find the next-round update rule.

**Expected**:

- Each analyzed hypothesis has a verdict from the allowed set: supported,
  partially supported, refuted, or needs more.
- Interpretation is visible for each result.
- Refuted or partially supported results expose failure reason or revision
  details when available.
- A next-round rule is visible when the result should influence the next round.

### Scenario 12

**Title**: Run next round proves the closed loop

**Feature tags**: `loop-engine`, `backend-api`, `frontend-screens`,
`data-model`, `backend-tests`, `qa-acceptance`

**Preconditions**: Round 1 has completed for an objective and includes at least
one next-round rule or refuted hypothesis.

**Steps**:

1. Select the objective detail view.
2. Choose Run next round.
3. Wait until round 2 completes.
4. Compare the round 1 and round 2 hypothesis sets.

**Expected**:

- A new round with index `2` is created for the same objective.
- Round 2 displays its own six-stage outputs and ledger entries.
- Round 2 hypotheses differ from round 1 in a way that reflects prior failures
  or next-round rules.
- The same failed candidate is not repeated without acknowledging the prior
  failure.

### Scenario 13

**Title**: Round history and comparison survive refresh

**Feature tags**: `backend-api`, `frontend-screens`, `data-model`,
`qa-acceptance`

**Preconditions**: An objective has at least two completed rounds.

**Steps**:

1. Open the objective detail view.
2. Switch between round 1 and round 2.
3. Refresh the browser.
4. Return to the same objective from the objective list or direct URL.

**Expected**:

- Both rounds remain available after refresh.
- The selected round displays matching ledger, hypotheses, validation plans,
  and analysis results.
- Round summaries show status and index clearly.
- Data from one round is not mixed into another round's detail view.

### Scenario 14

**Title**: Multiple objectives remain isolated

**Feature tags**: `backend-api`, `frontend-screens`, `data-model`

**Preconditions**: Fixture Objective A and Fixture Objective B both exist, and
at least one has a completed round.

**Steps**:

1. Open the objective list.
2. Open Fixture Objective A and note its round summary.
3. Return to the list and open Fixture Objective B.
4. Compare displayed ledgers and hypotheses.

**Expected**:

- The objective list shows each objective with its own question, status, and
  round summary.
- Opening one objective does not show the other objective's rounds or ledger.
- Running a round for one objective does not alter the other objective's
  displayed outputs.

### Scenario 15

**Title**: Stub provider output is deterministic for identical input

**Feature tags**: `loop-engine`, `backend-api`, `backend-tests`,
`qa-acceptance`

**Preconditions**: The app is using the default stub provider. A clean database
or two separately created identical objectives are available.

**Steps**:

1. Create Fixture Objective A.
2. Run round 1 and record the visible evidence claims, hypothesis texts, ranks,
   validation plans, verdicts, and next-round rule.
3. In a clean database or with a second identical objective, run round 1 again.
4. Compare the visible generated content.

**Expected**:

- Generated content is the same for identical input.
- Database IDs, timestamps, and ordering metadata may differ, but claim text,
  hypothesis content, score values, rank order, plans, verdicts, and update
  rules are stable.
- The run completes without network or API-key dependency.

### Scenario 16

**Title**: Backend or network error is surfaced without losing user input

**Feature tags**: `frontend-screens`, `backend-api`, `qa-acceptance`

**Preconditions**: The frontend is reachable and the backend API is temporarily
unreachable or configured to return a controlled error.

**Steps**:

1. Fill the Objective form with valid data.
2. Submit the form while the API is unavailable.
3. Restore the API.
4. Submit again.

**Expected**:

- The first submit shows a clear error state.
- Valid form input remains available for retry.
- The page does not crash or navigate to an invalid detail view.
- After the API is restored, the same input can be submitted successfully.

### Scenario 17

**Title**: Missing objective or round URLs show a recoverable not-found state

**Feature tags**: `backend-api`, `frontend-screens`

**Preconditions**: The app is running.

**Steps**:

1. Navigate directly to a URL for a non-existent objective.
2. Navigate directly to a URL for a non-existent round, if round detail routes
   are exposed in the UI.
3. Use the provided navigation to return to the objective list or home page.

**Expected**:

- The user sees a not-found or unavailable-resource message.
- The app provides a path back to a valid screen.
- The API exposes a structured error response rather than an empty page or
  unhandled exception.

### Scenario 18

**Title**: Controlled round failure preserves partial outputs

**Feature tags**: `loop-engine`, `backend-api`, `frontend-screens`,
`data-model`, `backend-tests`

**Preconditions**: A QA-controlled failure fixture or provider setting is
available that fails one loop stage after at least one earlier stage has
persisted output.

**Steps**:

1. Create the objective that triggers the controlled failure.
2. Run a round.
3. Open the round detail view after the failure.
4. Inspect stages before and after the failed step.

**Expected**:

- The round is marked failed.
- The user sees a clear error message.
- Outputs committed before the failed stage remain visible.
- Stages not reached are clearly empty or unavailable.
- The failure does not corrupt the objective or other rounds.

### Scenario 19

**Title**: Keyboard navigation covers the main workflow

**Feature tags**: `frontend-screens`, `frontend-foundation`,
`frontend-tests`, `qa-acceptance`

**Preconditions**: The app is loaded in a browser with keyboard available.

**Steps**:

1. Use only the keyboard to move through the Objective form.
2. Submit a valid objective.
3. Navigate the objective detail controls and six-stage rail.
4. Open the Evidence Ledger and ranking board.

**Expected**:

- All fields, buttons, tabs, tables, and round controls are reachable by
  keyboard.
- Focus is visible and logical.
- Stage tabs expose clear accessible names.
- Loading and disabled states are conveyed without trapping focus.

### Scenario 20

**Title**: Scope boundaries remain visible throughout the workflow

**Feature tags**: `frontend-screens`, `root-infra`, `qa-acceptance`

**Preconditions**: At least one objective has a completed round.

**Steps**:

1. Review the objective detail view.
2. Review the hypothesis, validation, and analysis stages.
3. Review any README-linked scope notes surfaced by the app, if present.

**Expected**:

- The app consistently frames agent output as candidate hypotheses.
- Hypotheses include falsifiers wherever they are shown.
- Validation plans are proposed plans, not evidence that work was performed.
- The app does not claim live PubMed, GEO, TCGA, ChEMBL, real LLM, auth,
  collaboration, or wet-lab automation support in the MVP.
