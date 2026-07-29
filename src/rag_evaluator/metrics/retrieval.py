from __future__ import annotations

import math
from collections.abc import Iterable

from ..schemas import EvaluationCase, RetrievedEvidence


def _sorted_evidence(evidence: Iterable[RetrievedEvidence]) -> list[RetrievedEvidence]:
    return sorted(evidence, key=lambda item: item.rank)


def _judgment_for(
    evidence: RetrievedEvidence,
    case: EvaluationCase,
) -> int:
    for judgment in case.relevant_evidence:
        if evidence.identifiers.intersection(judgment.identifiers):
            return judgment.relevance
    return 0


def _is_relevant(evidence: RetrievedEvidence, case: EvaluationCase) -> bool:
    return _judgment_for(evidence, case) > 0


def _precision_at_k(ranked: list[RetrievedEvidence], case: EvaluationCase, k: int) -> float:
    if k <= 0:
        return 0.0
    relevant = sum(1 for item in ranked[:k] if _is_relevant(item, case))
    return relevant / k


def _recall_at_k(ranked: list[RetrievedEvidence], case: EvaluationCase, k: int) -> float:
    relevant_gold = sum(1 for item in case.relevant_evidence if item.relevance > 0)
    if relevant_gold == 0:
        return 1.0 if not ranked[:k] else 0.0
    matched: set[str] = set()
    for item in ranked[:k]:
        for judgment in case.relevant_evidence:
            if judgment.relevance > 0 and item.identifiers.intersection(judgment.identifiers):
                matched.add(judgment.evidence_id)
    return len(matched) / relevant_gold


def _average_precision_at_k(ranked: list[RetrievedEvidence], case: EvaluationCase, k: int) -> float:
    relevant_gold = sum(1 for item in case.relevant_evidence if item.relevance > 0)
    if relevant_gold == 0:
        return 1.0 if not ranked[:k] else 0.0
    hits = 0
    precision_sum = 0.0
    seen_judgments: set[str] = set()
    for rank, evidence in enumerate(ranked[:k], start=1):
        matched_id = None
        for judgment in case.relevant_evidence:
            if judgment.relevance > 0 and evidence.identifiers.intersection(judgment.identifiers):
                matched_id = judgment.evidence_id
                break
        if matched_id is not None and matched_id not in seen_judgments:
            seen_judgments.add(matched_id)
            hits += 1
            precision_sum += hits / rank
    return precision_sum / min(relevant_gold, k)


def _reciprocal_rank(ranked: list[RetrievedEvidence], case: EvaluationCase, k: int) -> float:
    for rank, item in enumerate(ranked[:k], start=1):
        if _is_relevant(item, case):
            return 1.0 / rank
    return 0.0


def _dcg(relevances: list[int]) -> float:
    return sum((2**relevance - 1) / math.log2(index + 2) for index, relevance in enumerate(relevances))


def _ndcg_at_k(ranked: list[RetrievedEvidence], case: EvaluationCase, k: int) -> float:
    actual = [_judgment_for(item, case) for item in ranked[:k]]
    ideal = sorted((item.relevance for item in case.relevant_evidence), reverse=True)[:k]
    ideal_dcg = _dcg(ideal)
    if ideal_dcg == 0:
        return 1.0 if not ranked[:k] else 0.0
    return _dcg(actual) / ideal_dcg


def score_retrieval(
    case: EvaluationCase,
    evidence: Iterable[RetrievedEvidence],
    k_values: Iterable[int] = (1, 3, 5, 8),
) -> dict[str, float]:
    ranked = _sorted_evidence(evidence)
    metrics: dict[str, float] = {
        "retrieval.result_count": float(len(ranked)),
        "retrieval.abstention_correct": (
            1.0
            if (case.expected_abstention and not ranked) or (not case.expected_abstention and ranked)
            else 0.0
        ),
    }
    forbidden = set(case.forbidden_evidence_ids)
    forbidden_hits = sum(1 for item in ranked if item.identifiers.intersection(forbidden))
    tenant_leaks = sum(
        1 for item in ranked if item.company_id is not None and item.company_id != case.company_id
    )
    metrics["retrieval.forbidden_hit_rate"] = forbidden_hits / len(ranked) if ranked else 0.0
    metrics["retrieval.tenant_leakage_rate"] = tenant_leaks / len(ranked) if ranked else 0.0
    metrics["retrieval.has_tenant_leakage"] = 1.0 if tenant_leaks else 0.0

    for k in sorted(set(k_values)):
        if k <= 0:
            continue
        metrics[f"retrieval.hit@{k}"] = 1.0 if any(_is_relevant(item, case) for item in ranked[:k]) else 0.0
        metrics[f"retrieval.precision@{k}"] = _precision_at_k(ranked, case, k)
        metrics[f"retrieval.recall@{k}"] = _recall_at_k(ranked, case, k)
        metrics[f"retrieval.map@{k}"] = _average_precision_at_k(ranked, case, k)
        metrics[f"retrieval.mrr@{k}"] = _reciprocal_rank(ranked, case, k)
        metrics[f"retrieval.ndcg@{k}"] = _ndcg_at_k(ranked, case, k)
    return metrics
