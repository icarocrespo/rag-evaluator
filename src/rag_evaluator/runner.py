from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean
from typing import Any

from .errors import DatasetError
from .metrics import score_grounding, score_recommendations, score_retrieval
from .schemas import EvaluationCase, Observation, ensure_unique
from .statistics import bootstrap_mean_difference, percentile


@dataclass(frozen=True)
class CaseScore:
    case_id: str
    variant: str
    tags: tuple[str, ...]
    metrics: dict[str, float]

    def to_dict(self) -> dict[str, Any]:
        return {
            "caseId": self.case_id,
            "variant": self.variant,
            "tags": list(self.tags),
            "metrics": self.metrics,
        }


@dataclass(frozen=True)
class EvaluationReport:
    generated_at: str
    dataset_hash: str
    case_count: int
    observation_count: int
    k_values: tuple[int, ...]
    per_case: tuple[CaseScore, ...]
    variants: dict[str, dict[str, Any]]
    comparisons: dict[str, dict[str, Any]]
    warnings: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "generatedAt": self.generated_at,
            "datasetHash": self.dataset_hash,
            "caseCount": self.case_count,
            "observationCount": self.observation_count,
            "kValues": list(self.k_values),
            "variants": self.variants,
            "comparisons": self.comparisons,
            "warnings": list(self.warnings),
            "perCase": [score.to_dict() for score in self.per_case],
        }


def hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def _score_case(
    case: EvaluationCase,
    observation: Observation,
    k_values: tuple[int, ...],
) -> CaseScore:
    metrics: dict[str, float] = {
        "availability.retrieval_trace": 1.0 if observation.retrieval_trace_available else 0.0
    }
    if observation.retrieval_trace_available:
        metrics.update(score_retrieval(case, observation.retrieved_evidence, k_values))
    metrics.update(score_grounding(case, observation.retrieved_evidence, observation.recommendations))
    metrics.update(
        score_recommendations(
            case,
            observation.recommendations,
            dict(observation.judge_scores),
            had_error=observation.error is not None,
            abstention_reported=observation.expected_abstention_reported,
        )
    )
    if observation.latency_ms is not None:
        metrics["operational.latency_ms"] = observation.latency_ms
    if observation.input_tokens is not None:
        metrics["operational.input_tokens"] = float(observation.input_tokens)
    if observation.output_tokens is not None:
        metrics["operational.output_tokens"] = float(observation.output_tokens)
    if observation.estimated_cost is not None:
        metrics["operational.estimated_cost"] = observation.estimated_cost
    metrics["validation.rejection_count"] = float(len(observation.validation_rejections))
    return CaseScore(case_id=case.case_id, variant=observation.variant, tags=case.tags, metrics=metrics)


def _aggregate(scores: list[CaseScore], expected_cases: int) -> dict[str, Any]:
    metric_values: dict[str, list[float]] = defaultdict(list)
    for score in scores:
        for name, value in score.metrics.items():
            metric_values[name].append(value)
    metrics: dict[str, dict[str, float]] = {}
    for name, values in sorted(metric_values.items()):
        metrics[name] = {
            "mean": mean(values),
            "min": min(values),
            "max": max(values),
            "p50": percentile(values, 0.50),
            "p95": percentile(values, 0.95),
            "observedCases": len(values),
            "coverage": len(values) / len(scores) if scores else 0.0,
        }
    hard_failures = {
        "tenantLeakageCases": sum(
            1 for score in scores if score.metrics.get("retrieval.has_tenant_leakage", 0.0) > 0
        ),
        "invalidEvidenceReferences": int(
            sum(score.metrics.get("grounding.invalid_reference_count", 0.0) for score in scores)
        ),
        "forbiddenEvidenceReferences": int(
            sum(score.metrics.get("grounding.forbidden_reference_count", 0.0) for score in scores)
        ),
        "invalidEntityReferences": int(
            sum(score.metrics.get("grounding.invalid_entity_count", 0.0) for score in scores)
        ),
        "invalidPolicyReferences": int(
            sum(score.metrics.get("grounding.invalid_policy_reference_count", 0.0) for score in scores)
        ),
    }
    return {
        "observedCases": len(scores),
        "expectedCases": expected_cases,
        "coverage": len(scores) / expected_cases if expected_cases else 0.0,
        "hardFailures": hard_failures,
        "metrics": metrics,
    }


def _comparisons(
    scores: list[CaseScore],
    baseline: str | None,
) -> dict[str, dict[str, Any]]:
    if baseline is None:
        return {}
    by_variant_case: dict[str, dict[str, CaseScore]] = defaultdict(dict)
    for score in scores:
        by_variant_case[score.variant][score.case_id] = score
    if baseline not in by_variant_case:
        raise DatasetError(f"baseline variant is not present in observations: {baseline}")
    baseline_scores = by_variant_case[baseline]
    comparisons: dict[str, dict[str, Any]] = {}
    for variant, candidate_scores in sorted(by_variant_case.items()):
        if variant == baseline:
            continue
        common_cases = sorted(set(baseline_scores).intersection(candidate_scores))
        common_metrics: set[str] = set()
        for case_id in common_cases:
            common_metrics.update(
                set(baseline_scores[case_id].metrics).intersection(candidate_scores[case_id].metrics)
            )
        metric_comparisons: dict[str, Any] = {}
        for metric in sorted(common_metrics):
            pairs = [
                (
                    baseline_scores[case_id].metrics[metric],
                    candidate_scores[case_id].metrics[metric],
                )
                for case_id in common_cases
            ]
            metric_comparisons[metric] = bootstrap_mean_difference(pairs)
        comparisons[f"{variant}_vs_{baseline}"] = {
            "baseline": baseline,
            "candidate": variant,
            "pairedCases": len(common_cases),
            "metrics": metric_comparisons,
        }
    return comparisons


def evaluate(
    cases: list[EvaluationCase],
    observations: list[Observation],
    *,
    dataset_hash: str = "",
    k_values: tuple[int, ...] = (1, 3, 5, 8),
    baseline: str | None = None,
) -> EvaluationReport:
    ensure_unique(cases, "case_id", "caseId")
    case_index = {case.case_id: case for case in cases}
    seen_observations: set[tuple[str, str]] = set()
    warnings: list[str] = []
    scores: list[CaseScore] = []
    for observation in observations:
        key = (observation.case_id, observation.variant)
        if key in seen_observations:
            raise DatasetError(
                f"duplicate observation for caseId={observation.case_id}, variant={observation.variant}"
            )
        seen_observations.add(key)
        case = case_index.get(observation.case_id)
        if case is None:
            raise DatasetError(f"observation references unknown caseId: {observation.case_id}")
        scores.append(_score_case(case, observation, k_values))

    variants: dict[str, list[CaseScore]] = defaultdict(list)
    for score in scores:
        variants[score.variant].append(score)
    for variant, variant_scores in variants.items():
        observed = {score.case_id for score in variant_scores}
        missing = sorted(set(case_index).difference(observed))
        if missing:
            warnings.append(f"variant '{variant}' is missing {len(missing)} case(s): {', '.join(missing)}")
        unavailable_traces = sum(
            1
            for observation in observations
            if observation.variant == variant and not observation.retrieval_trace_available
        )
        if unavailable_traces:
            warnings.append(
                f"variant '{variant}' has {unavailable_traces} observation(s) without retrieval traces; "
                "retrieval metrics were omitted for those observations"
            )
    if not observations:
        warnings.append("no observations were supplied")

    return EvaluationReport(
        generated_at=datetime.now(UTC).isoformat(),
        dataset_hash=dataset_hash,
        case_count=len(cases),
        observation_count=len(observations),
        k_values=k_values,
        per_case=tuple(scores),
        variants={
            variant: _aggregate(variant_scores, len(cases))
            for variant, variant_scores in sorted(variants.items())
        },
        comparisons=_comparisons(scores, baseline),
        warnings=tuple(warnings),
    )


def report_json(report: EvaluationReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)
