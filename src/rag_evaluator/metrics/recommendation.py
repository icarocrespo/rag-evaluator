from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

from ..schemas import ActionItem, EvaluationCase, RecommendationOutput


def _has_text(value: str | None) -> bool:
    return bool(value and value.strip())


def _normalize(text: str) -> set[str]:
    normalized = unicodedata.normalize("NFKD", text.casefold())
    ascii_text = "".join(character for character in normalized if not unicodedata.combining(character))
    return {token for token in re.split(r"[^\w]+", ascii_text) if len(token) >= 3}


def _action_completeness(action: ActionItem) -> float:
    required = (
        _has_text(action.title),
        _has_text(action.description),
        _has_text(action.rationale),
        _has_text(action.owner_role),
        _has_text(action.success_metric),
        bool(action.evidence_refs),
        _has_text(action.effort),
        _has_text(action.impact),
        _has_text(action.due_date) or action.due_in_days is not None,
    )
    return sum(required) / len(required)


def _schema_valid(output: RecommendationOutput) -> bool:
    has_main_text = _has_text(output.recommendation) or _has_text(output.diagnosis)
    if not _has_text(output.title) or not has_main_text or not output.all_evidence_refs:
        return False
    return all(_action_completeness(action) == 1.0 for action in output.action_items)


def _concept_coverage(case: EvaluationCase, outputs: list[RecommendationOutput]) -> float:
    if not case.required_concepts:
        return 1.0
    output_terms = _normalize(" ".join(output.combined_text for output in outputs))
    matched = 0
    for concept in case.required_concepts:
        concept_terms = _normalize(concept)
        if concept_terms and concept_terms.issubset(output_terms):
            matched += 1
    return matched / len(case.required_concepts)


def score_recommendations(
    case: EvaluationCase,
    recommendations: Iterable[RecommendationOutput],
    judge_scores: dict[str, float] | None = None,
    *,
    had_error: bool = False,
    abstention_reported: bool = False,
) -> dict[str, float]:
    outputs = list(recommendations)
    actions = [action for output in outputs for action in output.action_items]
    valid_outputs = sum(1 for output in outputs if _schema_valid(output))
    if case.expected_abstention:
        abstention_correct = 1.0 if not outputs or abstention_reported else 0.0
    else:
        abstention_correct = 1.0 if outputs and not abstention_reported else 0.0

    metrics: dict[str, float] = {
        "recommendation.output_count": float(len(outputs)),
        "recommendation.action_item_count": float(len(actions)),
        "recommendation.schema_pass_rate": valid_outputs / len(outputs) if outputs else 0.0,
        "recommendation.action_completeness": (
            sum(_action_completeness(action) for action in actions) / len(actions) if actions else 0.0
        ),
        "recommendation.required_concept_coverage": _concept_coverage(case, outputs),
        "recommendation.abstention_correct": abstention_correct,
        "recommendation.error_rate": 1.0 if had_error else 0.0,
    }
    for name, score in (judge_scores or {}).items():
        metrics[f"judge.{name}"] = float(score)
    return metrics
