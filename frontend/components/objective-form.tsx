"use client";

import * as React from "react";

import {
  ApiError,
  createObjective,
  type CreateObjectiveInput,
  type Objective,
} from "@/lib/api";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";

interface ObjectiveFormProps {
  /** Called with the freshly created objective once the backend accepts it. */
  onCreated: (objective: Objective) => void;
}

interface FieldErrors {
  question?: string;
  success_criteria?: string;
  falsification?: string;
}

/**
 * Objective creation form. Mirrors the backend contract exactly
 * (question / success_criteria / exclusion_scope / falsification). The backend
 * rejects empty `falsification` / `success_criteria` with a 400; we also do a
 * light client-side check so keyboard users get inline feedback before the
 * round-trip.
 */
export function ObjectiveForm({ onCreated }: ObjectiveFormProps) {
  const [question, setQuestion] = React.useState("");
  const [successCriteria, setSuccessCriteria] = React.useState("");
  const [exclusionScope, setExclusionScope] = React.useState("");
  const [falsification, setFalsification] = React.useState("");

  const [fieldErrors, setFieldErrors] = React.useState<FieldErrors>({});
  const [formError, setFormError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  function validate(): FieldErrors {
    const errors: FieldErrors = {};
    if (!question.trim()) errors.question = "A research question is required.";
    if (!successCriteria.trim())
      errors.success_criteria = "Success criteria are required.";
    if (!falsification.trim())
      errors.falsification =
        "A falsification rule is required — define how a candidate would be judged wrong.";
    return errors;
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);

    const errors = validate();
    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) return;

    const input: CreateObjectiveInput = {
      question: question.trim(),
      success_criteria: successCriteria.trim(),
      exclusion_scope: exclusionScope.trim() ? exclusionScope.trim() : null,
      falsification: falsification.trim(),
    };

    setSubmitting(true);
    try {
      const objective = await createObjective(input);
      // Reset on success so the next objective starts clean.
      setQuestion("");
      setSuccessCriteria("");
      setExclusionScope("");
      setFalsification("");
      setFieldErrors({});
      onCreated(objective);
    } catch (err) {
      setFormError(
        err instanceof ApiError
          ? err.message
          : "Could not create the objective. Please try again."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-xl">New research objective</CardTitle>
        <CardDescription>
          The loop turns this objective into <strong>falsifiable candidate
          hypotheses</strong> — not biological evidence. Every objective must
          declare how a candidate would be judged wrong.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} noValidate className="space-y-5">
          <div className="space-y-1.5">
            <label htmlFor="objective-question" className="text-sm font-medium">
              Research question <span aria-hidden="true">*</span>
            </label>
            <Textarea
              id="objective-question"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              required
              aria-required="true"
              aria-invalid={fieldErrors.question ? true : undefined}
              aria-describedby={
                fieldErrors.question ? "objective-question-error" : undefined
              }
              placeholder="What do you want the loop to generate candidates for?"
            />
            {fieldErrors.question ? (
              <p
                id="objective-question-error"
                role="alert"
                className="text-sm text-destructive"
              >
                {fieldErrors.question}
              </p>
            ) : null}
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="objective-success"
              className="text-sm font-medium"
            >
              Success criteria <span aria-hidden="true">*</span>
            </label>
            <Textarea
              id="objective-success"
              value={successCriteria}
              onChange={(e) => setSuccessCriteria(e.target.value)}
              required
              aria-required="true"
              aria-invalid={fieldErrors.success_criteria ? true : undefined}
              aria-describedby={
                fieldErrors.success_criteria
                  ? "objective-success-error"
                  : undefined
              }
              placeholder="What would a useful set of candidate hypotheses look like?"
            />
            {fieldErrors.success_criteria ? (
              <p
                id="objective-success-error"
                role="alert"
                className="text-sm text-destructive"
              >
                {fieldErrors.success_criteria}
              </p>
            ) : null}
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="objective-exclusion"
              className="text-sm font-medium"
            >
              Exclusion scope{" "}
              <span className="font-normal text-muted-foreground">
                (optional)
              </span>
            </label>
            <Input
              id="objective-exclusion"
              value={exclusionScope}
              onChange={(e) => setExclusionScope(e.target.value)}
              placeholder="Targets, species, or assays to keep out of scope."
            />
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="objective-falsification"
              className="text-sm font-medium"
            >
              Falsification rule <span aria-hidden="true">*</span>
            </label>
            <Textarea
              id="objective-falsification"
              value={falsification}
              onChange={(e) => setFalsification(e.target.value)}
              required
              aria-required="true"
              aria-invalid={fieldErrors.falsification ? true : undefined}
              aria-describedby="objective-falsification-help objective-falsification-error"
              placeholder="State the condition under which a candidate is considered wrong."
            />
            <p
              id="objective-falsification-help"
              className="text-xs text-muted-foreground"
            >
              Required: this enforces the interpretation boundary — outputs are
              candidates that can be judged wrong, not conclusions.
            </p>
            {fieldErrors.falsification ? (
              <p
                id="objective-falsification-error"
                role="alert"
                className="text-sm text-destructive"
              >
                {fieldErrors.falsification}
              </p>
            ) : null}
          </div>

          {formError ? (
            <p
              role="alert"
              className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive"
            >
              {formError}
            </p>
          ) : null}

          <Button type="submit" disabled={submitting}>
            {submitting ? "Creating…" : "Create objective"}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
