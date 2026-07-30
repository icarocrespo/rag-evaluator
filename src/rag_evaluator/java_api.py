from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from .errors import ServiceClientError


JAVA_CONTRACT = "recommendation-service-production-ready-v1"


def _object(value: Any, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ServiceClientError(f"{label} must be a JSON object")
    return value


def _required_id(value: Mapping[str, Any], label: str) -> str:
    record_id = value.get("id")
    if not isinstance(record_id, str) or not record_id.strip():
        raise ServiceClientError(f"{label}.id must be a non-empty string")
    return record_id.strip()


def _string_list(value: Any, label: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ServiceClientError(f"{label} must be an array of strings")
    return [item.strip() for item in value if item.strip()]


def normalize_knowledge_chunk(raw: Mapping[str, Any], rank: int = 1) -> dict[str, Any]:
    """Normalize KnowledgeChunkDTO or RetrievedEvidence into the trace contract."""
    data = _object(raw, "knowledge chunk")
    evidence_id = data.get("evidenceId", data.get("id"))
    if not isinstance(evidence_id, str) or not evidence_id.strip():
        raise ServiceClientError("knowledge chunk id must be a non-empty string")
    score = data.get("score", data.get("similarity"))
    return {
        "evidenceId": evidence_id.strip(),
        "rank": data.get("rank", rank),
        "companyId": data.get("companyId"),
        "sourceType": data.get("sourceType"),
        "sourceRef": data.get("sourceRef"),
        "content": data.get("content"),
        "score": score,
        "method": data.get("method"),
    }


def normalize_ai_insight(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Map the finalized AiInsightDTO to one normalized recommendation output."""
    data = _object(raw, "AI insight")
    record_id = _required_id(data, "AI insight")
    evidence_refs = _string_list(data.get("evidenceRefs"), "AI insight.evidenceRefs")
    return {
        "id": record_id,
        "sourceKind": "ai-insight",
        # Insight evidenceRefs may be quotations or close paraphrases by design.
        "evidenceReferenceMode": "textual",
        "period": data.get("period"),
        "title": data.get("title"),
        "category": data.get("category"),
        "impact": data.get("impact"),
        "recommendationText": data.get("recommendationText"),
        "evidenceRefs": evidence_refs,
        "objectiveId": data.get("objectiveId"),
        "keyResultId": data.get("keyResultId"),
        "spiInitiativeId": data.get("spiInitiativeId"),
        "confidence": data.get("confidence"),
        "status": data.get("status"),
        "generatedAt": data.get("generatedAt"),
        "updatedAt": data.get("updatedAt"),
    }


def _normalize_action_item(raw: Mapping[str, Any]) -> dict[str, Any]:
    data = _object(raw, "recommendation action item")
    return {
        "id": data.get("id"),
        "title": data.get("title"),
        "description": data.get("description"),
        "rationale": data.get("rationale"),
        "ownerRole": data.get("ownerRole"),
        "teamId": data.get("teamId"),
        "assignedUserId": data.get("assignedUserId"),
        "successMetric": data.get("successMetric"),
        "baselineValue": data.get("baselineValue"),
        "targetValue": data.get("targetValue"),
        "effort": data.get("effort"),
        "impact": data.get("impact"),
        "priority": data.get("priority"),
        "dueDate": data.get("dueDate"),
        "evidenceRef": data.get("evidenceRef"),
        "policyRef": data.get("policyRef"),
        "status": data.get("status"),
    }


def normalize_recommendation_case(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Map the finalized RecommendationCaseDTO and its nested action items."""
    data = _object(raw, "recommendation case")
    record_id = _required_id(data, "recommendation case")
    evidence_refs = _string_list(data.get("evidenceRefs"), "recommendation case.evidenceRefs")
    policy_refs = _string_list(data.get("policyRefs"), "recommendation case.policyRefs")
    action_items = data.get("actionItems", [])
    if not isinstance(action_items, list):
        raise ServiceClientError("recommendation case.actionItems must be an array")
    return {
        "id": record_id,
        "sourceKind": "recommendation-case",
        # LLM cases can mix free text with structured metric/knowledge references.
        "evidenceReferenceMode": "mixed",
        "companyId": data.get("companyId"),
        "period": data.get("period"),
        "title": data.get("title"),
        "diagnosis": data.get("diagnosis"),
        "rootCauseHypothesis": data.get("rootCauseHypothesis"),
        "impact": data.get("impact"),
        "confidence": data.get("confidence"),
        "evidenceRefs": evidence_refs,
        "policyRefs": policy_refs,
        "objectiveId": data.get("objectiveId"),
        "keyResultId": data.get("keyResultId"),
        "spiInitiativeId": data.get("spiInitiativeId"),
        "status": data.get("status"),
        "generatedAt": data.get("generatedAt"),
        "updatedAt": data.get("updatedAt"),
        "actionItems": [_normalize_action_item(_object(item, "recommendation action item")) for item in action_items],
    }


def select_records(
    records: Iterable[Mapping[str, Any]],
    record_ids: Iterable[str],
) -> list[Mapping[str, Any]]:
    requested = {record_id.strip() for record_id in record_ids if record_id.strip()}
    selected: list[Mapping[str, Any]] = []
    for record in records:
        data = _object(record, "API record")
        record_id = _required_id(data, "API record")
        if record_id in requested:
            selected.append(data)
    return selected


def build_api_observation(
    *,
    case_id: str,
    variant: str,
    source: str,
    ai_insights: Iterable[Mapping[str, Any]] = (),
    recommendation_cases: Iterable[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    insights = list(ai_insights)
    cases = list(recommendation_cases)
    recommendations: list[dict[str, Any]] = []
    recommendations.extend(normalize_ai_insight(item) for item in insights)
    recommendations.extend(normalize_recommendation_case(item) for item in cases)
    record_ids = [str(item["id"]) for item in (*insights, *cases)]
    return {
        "caseId": case_id,
        "variant": variant,
        "retrievalTraceAvailable": False,
        "retrievedEvidence": [],
        "recommendations": recommendations,
        "trace": {
            "source": source,
            "captureMode": "read-only",
            "javaContract": JAVA_CONTRACT,
            "recordIds": record_ids,
            "retrievalTraceAvailable": False,
            "retrievalNote": (
                "The finalized Java API does not expose the top-K evidence used for this output. "
                "Retrieval metrics are omitted for this observation."
            ),
        },
    }
