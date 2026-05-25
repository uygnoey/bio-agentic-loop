"""Agent provider interface and deterministic MVP stub provider."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Protocol

from app.models import Verdict

RANK_WEIGHT_NOVELTY: Final = 0.30
RANK_WEIGHT_TESTABILITY: Final = 0.30
RANK_WEIGHT_PLAUSIBILITY: Final = 0.25
RANK_WEIGHT_CONFOUNDER_RISK: Final = -0.10
RANK_WEIGHT_COST: Final = -0.05

RANK_WEIGHTS: Final = {
    "novelty": RANK_WEIGHT_NOVELTY,
    "testability": RANK_WEIGHT_TESTABILITY,
    "plausibility": RANK_WEIGHT_PLAUSIBILITY,
    "confounder_risk": RANK_WEIGHT_CONFOUNDER_RISK,
    "cost": RANK_WEIGHT_COST,
}


@dataclass(frozen=True)
class EvidenceDraft:
    claim: str
    source: str
    confidence: float
    species: str | None = None
    cell_line: str | None = None
    assay: str | None = None
    dataset: str | None = None
    contradiction: str | None = None
    provenance_link: str | None = None


@dataclass(frozen=True)
class HypothesisDraft:
    fixture_key: str
    text: str
    mechanism_sketch: str
    expected_readout: str
    validation_path: str
    falsifier: str
    novelty: float
    plausibility: float
    testability: float
    confounder_risk: float
    cost: float
    uncertainty_note: str | None
    plan: dict[str, str]


@dataclass(frozen=True)
class RankedHypothesis:
    draft: HypothesisDraft
    rank_score: float
    rank: int | None
    reject_reason: str | None


@dataclass(frozen=True)
class ValidationPlanDraft:
    hypothesis_key: str
    readout: str
    control: str
    method: str
    success_threshold: str
    failure_threshold: str


@dataclass(frozen=True)
class AnalysisDraft:
    hypothesis_key: str
    verdict: Verdict
    interpretation: str
    failure_reason: str | None
    revised_hypothesis: str | None
    next_round_rule: str | None


class AgentProvider(Protocol):
    def gather_evidence(self, objective: Any, ledger: list[Any]) -> list[EvidenceDraft]:
        ...

    def generate_hypotheses(
        self,
        objective: Any,
        evidence: list[EvidenceDraft],
        prior_failures: list[str],
    ) -> list[HypothesisDraft]:
        ...

    def critique_and_rank(
        self,
        hypotheses: list[HypothesisDraft],
        evidence: list[EvidenceDraft],
    ) -> list[RankedHypothesis]:
        ...

    def plan_validation(self, top_hypotheses: list[RankedHypothesis]) -> list[ValidationPlanDraft]:
        ...

    def analyze(
        self,
        plans: list[ValidationPlanDraft],
        fixture_results: dict[str, Any] | None = None,
    ) -> list[AnalysisDraft]:
        ...


class StubAgentProvider:
    """Deterministic, no-network provider backed by local fixture JSON."""

    def __init__(self, fixture_dir: Path | None = None) -> None:
        self.fixture_dir = fixture_dir or Path(__file__).resolve().parents[1] / "fixtures"
        self._corpus = self._read_json("corpus.json")
        self._assay_results = self._read_json("assay_results.json")

    def gather_evidence(self, objective: Any, ledger: list[Any]) -> list[EvidenceDraft]:
        profile = self._select_profile(objective)
        return [EvidenceDraft(**entry) for entry in profile["evidence"]]

    def generate_hypotheses(
        self,
        objective: Any,
        evidence: list[EvidenceDraft],
        prior_failures: list[str],
    ) -> list[HypothesisDraft]:
        profile = self._select_profile(objective)
        prior_blob = " ".join(prior_failures).lower()
        base_candidates = profile["hypotheses"]

        if prior_failures:
            filtered = [
                candidate
                for candidate in base_candidates
                if candidate["text"].lower() not in prior_blob
            ]
            candidates = [*profile.get("recovery_hypotheses", []), *filtered]
        else:
            candidates = base_candidates

        unique: dict[str, dict[str, Any]] = {}
        for candidate in candidates:
            unique.setdefault(candidate["key"], candidate)

        drafts: list[HypothesisDraft] = []
        prior_note = "; ".join(prior_failures)[:240] if prior_failures else None
        for candidate in unique.values():
            uncertainty_note = candidate.get("uncertainty_note")
            if prior_note:
                uncertainty_note = (
                    f"{uncertainty_note} Prior failure context: {prior_note}"
                    if uncertainty_note
                    else f"Prior failure context: {prior_note}"
                )
            drafts.append(
                HypothesisDraft(
                    fixture_key=candidate["key"],
                    text=candidate["text"],
                    mechanism_sketch=candidate["mechanism_sketch"],
                    expected_readout=candidate["expected_readout"],
                    validation_path=candidate["validation_path"],
                    falsifier=candidate["falsifier"],
                    novelty=float(candidate["novelty"]),
                    plausibility=float(candidate["plausibility"]),
                    testability=float(candidate["testability"]),
                    confounder_risk=float(candidate["confounder_risk"]),
                    cost=float(candidate["cost"]),
                    uncertainty_note=uncertainty_note,
                    plan=dict(candidate["plan"]),
                )
            )

        if len(drafts) < 5:
            raise ValueError("Stub provider must produce at least five hypotheses")
        return drafts

    def critique_and_rank(
        self,
        hypotheses: list[HypothesisDraft],
        evidence: list[EvidenceDraft],
    ) -> list[RankedHypothesis]:
        scored = [
            (self._rank_score(hypothesis), hypothesis)
            for hypothesis in hypotheses
        ]
        scored.sort(key=lambda item: (-item[0], item[1].text))

        ranked: list[RankedHypothesis] = []
        for position, (score, hypothesis) in enumerate(scored, start=1):
            if position <= 3:
                ranked.append(
                    RankedHypothesis(
                        draft=hypothesis,
                        rank_score=score,
                        rank=position,
                        reject_reason=None,
                    )
                )
            else:
                ranked.append(
                    RankedHypothesis(
                        draft=hypothesis,
                        rank_score=score,
                        rank=None,
                        reject_reason=(
                            "Below top-three score after novelty, testability, "
                            "plausibility, confounder-risk, and cost review."
                        ),
                    )
                )
        return ranked

    def plan_validation(self, top_hypotheses: list[RankedHypothesis]) -> list[ValidationPlanDraft]:
        plans: list[ValidationPlanDraft] = []
        for item in top_hypotheses:
            plan = item.draft.plan
            plans.append(
                ValidationPlanDraft(
                    hypothesis_key=item.draft.fixture_key,
                    readout=plan["readout"],
                    control=plan["control"],
                    method=plan["method"],
                    success_threshold=plan["success_threshold"],
                    failure_threshold=plan["failure_threshold"],
                )
            )
        return plans

    def analyze(
        self,
        plans: list[ValidationPlanDraft],
        fixture_results: dict[str, Any] | None = None,
    ) -> list[AnalysisDraft]:
        results = fixture_results or self._assay_results
        analyses: list[AnalysisDraft] = []
        for plan in plans:
            result = results.get(plan.hypothesis_key, results["default"])
            analyses.append(
                AnalysisDraft(
                    hypothesis_key=plan.hypothesis_key,
                    verdict=Verdict(result["verdict"]),
                    interpretation=result["interpretation"],
                    failure_reason=result.get("failure_reason"),
                    revised_hypothesis=result.get("revised_hypothesis"),
                    next_round_rule=result.get("next_round_rule"),
                )
            )
        return analyses

    def _read_json(self, filename: str) -> Any:
        return json.loads((self.fixture_dir / filename).read_text(encoding="utf-8"))

    def _select_profile(self, objective: Any) -> dict[str, Any]:
        objective_text = " ".join(
            [
                getattr(objective, "question", "") or "",
                getattr(objective, "success_criteria", "") or "",
                getattr(objective, "exclusion_scope", "") or "",
                getattr(objective, "falsification", "") or "",
            ]
        ).lower()
        default_profile = self._corpus["profiles"][-1]
        for profile in self._corpus["profiles"]:
            if profile.get("key") == "default":
                default_profile = profile
                continue
            if any(term.lower() in objective_text for term in profile.get("match_terms", [])):
                return profile
        return default_profile

    @staticmethod
    def _rank_score(hypothesis: HypothesisDraft) -> float:
        score = (
            RANK_WEIGHT_NOVELTY * hypothesis.novelty
            + RANK_WEIGHT_TESTABILITY * hypothesis.testability
            + RANK_WEIGHT_PLAUSIBILITY * hypothesis.plausibility
            + RANK_WEIGHT_CONFOUNDER_RISK * hypothesis.confounder_risk
            + RANK_WEIGHT_COST * hypothesis.cost
        )
        return round(score, 4)


class LLMAgentProvider:
    """Interface placeholder for a future real provider.

    Real LLM/API calls are intentionally out of scope for the MVP. Keep secrets
    in environment variables when this is implemented later.
    """

    def __init__(self, *_: Any, **__: Any) -> None:
        raise NotImplementedError("Real LLM provider is out of scope for the MVP")
