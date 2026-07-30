from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

from .errors import SchemaError


def _mapping(value: Any, field_name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise SchemaError(f"{field_name} must be a JSON object")
    return value


def _string(value: Any, field_name: str, *, required: bool = True) -> str | None:
    if value is None and not required:
        return None
    if not isinstance(value, str) or (required and not value.strip()):
        raise SchemaError(f"{field_name} must be a non-empty string")
    normalized = value.strip()
    return normalized or None


def _strings(value: Any, field_name: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise SchemaError(f"{field_name} must be an array of strings")
    return tuple(item.strip() for item in value if item.strip())


def _optional_number(value: Any, field_name: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SchemaError(f"{field_name} must be a number")
    return float(value)


def _optional_int(value: Any, field_name: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise SchemaError(f"{field_name} must be an integer")
    return value


@dataclass(frozen=True)
class RelevanceJudgment:
    evidence_id: str
    relevance: int = 1
    aliases: tuple[str, ...] = ()

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> RelevanceJudgment:
        evidence_id = _string(data.get("evidenceId"), "relevantEvidence[].evidenceId")
        relevance = data.get("relevance", 1)
        if isinstance(relevance, bool) or not isinstance(relevance, int) or not 0 <= relevance <= 3:
            raise SchemaError("relevantEvidence[].relevance must be an integer from 0 to 3")
        return cls(
            evidence_id=evidence_id,
            relevance=relevance,
            aliases=_strings(data.get("aliases"), "relevantEvidence[].aliases"),
        )

    @property
    def identifiers(self) -> frozenset[str]:
        return frozenset((self.evidence_id, *self.aliases))


@dataclass(frozen=True)
class EvaluationCase:
    case_id: str
    company_id: str
    query: str
    query_source: str = "controlled"
    relevant_evidence: tuple[RelevanceJudgment, ...] = ()
    valid_evidence_refs: tuple[str, ...] = ()
    valid_policy_refs: tuple[str, ...] = ()
    forbidden_evidence_ids: tuple[str, ...] = ()
    valid_entity_ids: tuple[str, ...] = ()
    forbidden_entity_ids: tuple[str, ...] = ()
    required_concepts: tuple[str, ...] = ()
    expected_abstention: bool = False
    reference_recommendation: str | None = None
    context: Mapping[str, Any] = field(default_factory=dict)
    tags: tuple[str, ...] = ()
    metadata: Mapping[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> EvaluationCase:
        data = _mapping(raw, "evaluation case")
        relevant_raw = data.get("relevantEvidence", [])
        if not isinstance(relevant_raw, list):
            raise SchemaError("relevantEvidence must be an array")
        relevant = tuple(RelevanceJudgment.from_dict(_mapping(item, "relevantEvidence[]")) for item in relevant_raw)
        expected_abstention = data.get("expectedAbstention", False)
        if not isinstance(expected_abstention, bool):
            raise SchemaError("expectedAbstention must be a boolean")
        context = data.get("context", {})
        metadata = data.get("metadata", {})
        query_source = data.get("querySource", "controlled")
        if query_source not in {"controlled", "context-builder", "user"}:
            raise SchemaError("querySource must be controlled, context-builder, or user")
        return cls(
            case_id=_string(data.get("caseId"), "caseId"),
            company_id=_string(data.get("companyId"), "companyId"),
            query=_string(data.get("query"), "query"),
            query_source=query_source,
            relevant_evidence=relevant,
            valid_evidence_refs=_strings(data.get("validEvidenceRefs"), "validEvidenceRefs"),
            valid_policy_refs=_strings(data.get("validPolicyRefs"), "validPolicyRefs"),
            forbidden_evidence_ids=_strings(data.get("forbiddenEvidenceIds"), "forbiddenEvidenceIds"),
            valid_entity_ids=_strings(data.get("validEntityIds"), "validEntityIds"),
            forbidden_entity_ids=_strings(data.get("forbiddenEntityIds"), "forbiddenEntityIds"),
            required_concepts=_strings(data.get("requiredConcepts"), "requiredConcepts"),
            expected_abstention=expected_abstention,
            reference_recommendation=_string(
                data.get("referenceRecommendation"), "referenceRecommendation", required=False
            ),
            context=_mapping(context, "context"),
            tags=_strings(data.get("tags"), "tags"),
            metadata=_mapping(metadata, "metadata"),
        )


@dataclass(frozen=True)
class RetrievedEvidence:
    evidence_id: str
    rank: int
    document_id: str | None = None
    source_ref: str | None = None
    company_id: str | None = None
    source_type: str | None = None
    score: float | None = None
    content: str | None = None
    method: str | None = None

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any], default_rank: int) -> RetrievedEvidence:
        data = _mapping(raw, "retrievedEvidence[]")
        rank = data.get("rank", default_rank)
        if isinstance(rank, bool) or not isinstance(rank, int) or rank < 1:
            raise SchemaError("retrievedEvidence[].rank must be a positive integer")
        evidence_id = data.get("evidenceId", data.get("id"))
        score = data.get("score", data.get("similarity"))
        return cls(
            evidence_id=_string(evidence_id, "retrievedEvidence[].evidenceId"),
            rank=rank,
            document_id=_string(data.get("documentId"), "retrievedEvidence[].documentId", required=False),
            source_ref=_string(data.get("sourceRef"), "retrievedEvidence[].sourceRef", required=False),
            company_id=_string(data.get("companyId"), "retrievedEvidence[].companyId", required=False),
            source_type=_string(data.get("sourceType"), "retrievedEvidence[].sourceType", required=False),
            score=_optional_number(score, "retrievedEvidence[].score"),
            content=_string(data.get("content"), "retrievedEvidence[].content", required=False),
            method=_string(data.get("method"), "retrievedEvidence[].method", required=False),
        )

    @property
    def identifiers(self) -> frozenset[str]:
        values = {
            value for value in (self.evidence_id, self.document_id, self.source_ref) if value is not None
        }
        if self.source_ref and self.source_type:
            values.add(f"knowledge:{self.source_type.upper()}:{self.source_ref}")
            if self.source_type.upper() == "POLICY":
                values.add(f"policy:{self.source_ref}")
        return frozenset(values)


@dataclass(frozen=True)
class ActionItem:
    title: str | None = None
    description: str | None = None
    rationale: str | None = None
    owner_role: str | None = None
    success_metric: str | None = None
    evidence_refs: tuple[str, ...] = ()
    policy_refs: tuple[str, ...] = ()
    due_date: str | None = None
    due_in_days: int | None = None
    effort: str | None = None
    impact: str | None = None
    priority: int | None = None

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> ActionItem:
        data = _mapping(raw, "actionItems[]")
        evidence_refs = list(_strings(data.get("evidenceRefs"), "actionItems[].evidenceRefs"))
        if isinstance(data.get("evidenceRef"), str) and data["evidenceRef"].strip():
            evidence_refs.append(data["evidenceRef"].strip())
        policy_refs = list(_strings(data.get("policyRefs"), "actionItems[].policyRefs"))
        if isinstance(data.get("policyRef"), str) and data["policyRef"].strip():
            policy_refs.append(data["policyRef"].strip())
        return cls(
            title=_string(data.get("title"), "actionItems[].title", required=False),
            description=_string(data.get("description"), "actionItems[].description", required=False),
            rationale=_string(data.get("rationale"), "actionItems[].rationale", required=False),
            owner_role=_string(data.get("ownerRole"), "actionItems[].ownerRole", required=False),
            success_metric=_string(data.get("successMetric"), "actionItems[].successMetric", required=False),
            evidence_refs=tuple(dict.fromkeys(evidence_refs)),
            policy_refs=tuple(dict.fromkeys(policy_refs)),
            due_date=_string(data.get("dueDate"), "actionItems[].dueDate", required=False),
            due_in_days=_optional_int(data.get("dueInDays"), "actionItems[].dueInDays"),
            effort=_string(data.get("effort"), "actionItems[].effort", required=False),
            impact=_string(data.get("impact"), "actionItems[].impact", required=False),
            priority=_optional_int(data.get("priority"), "actionItems[].priority"),
        )


@dataclass(frozen=True)
class RecommendationOutput:
    title: str | None = None
    diagnosis: str | None = None
    recommendation: str | None = None
    root_cause_hypothesis: str | None = None
    category: str | None = None
    impact: str | None = None
    evidence_refs: tuple[str, ...] = ()
    policy_refs: tuple[str, ...] = ()
    entity_ids: tuple[str, ...] = ()
    action_items: tuple[ActionItem, ...] = ()
    confidence: float | None = None
    source_kind: str | None = None
    evidence_reference_mode: str = "structured"
    raw: Mapping[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> RecommendationOutput:
        data = _mapping(raw, "recommendations[]")
        entity_ids: list[str] = list(_strings(data.get("entityIds"), "recommendations[].entityIds"))
        for field_name in ("objectiveId", "keyResultId", "spiInitiativeId"):
            value = data.get(field_name)
            if isinstance(value, str) and value.strip():
                entity_ids.append(value.strip())
        actions_raw = data.get("actionItems", [])
        if not isinstance(actions_raw, list):
            raise SchemaError("recommendations[].actionItems must be an array")
        recommendation = data.get("recommendation")
        if recommendation is None:
            recommendation = data.get("recommendationText")
        reference_mode = data.get("evidenceReferenceMode", "structured")
        if reference_mode not in {"structured", "textual", "mixed"}:
            raise SchemaError(
                "recommendations[].evidenceReferenceMode must be structured, textual, or mixed"
            )
        return cls(
            title=_string(data.get("title"), "recommendations[].title", required=False),
            diagnosis=_string(data.get("diagnosis"), "recommendations[].diagnosis", required=False),
            recommendation=_string(recommendation, "recommendations[].recommendation", required=False),
            root_cause_hypothesis=_string(
                data.get("rootCauseHypothesis"),
                "recommendations[].rootCauseHypothesis",
                required=False,
            ),
            category=_string(data.get("category"), "recommendations[].category", required=False),
            impact=_string(data.get("impact"), "recommendations[].impact", required=False),
            evidence_refs=_strings(data.get("evidenceRefs"), "recommendations[].evidenceRefs"),
            policy_refs=_strings(data.get("policyRefs"), "recommendations[].policyRefs"),
            entity_ids=tuple(dict.fromkeys(entity_ids)),
            action_items=tuple(ActionItem.from_dict(item) for item in actions_raw),
            confidence=_optional_number(data.get("confidence"), "recommendations[].confidence"),
            source_kind=_string(data.get("sourceKind"), "recommendations[].sourceKind", required=False),
            evidence_reference_mode=reference_mode,
            raw=data,
        )

    @property
    def combined_text(self) -> str:
        values = [self.title, self.diagnosis, self.root_cause_hypothesis, self.recommendation]
        for action in self.action_items:
            values.extend((action.title, action.description, action.rationale, action.success_metric))
        return " ".join(value for value in values if value)

    @property
    def all_evidence_refs(self) -> tuple[str, ...]:
        refs = list(self.evidence_refs)
        for action in self.action_items:
            refs.extend(action.evidence_refs)
        return tuple(dict.fromkeys(refs))

    @property
    def all_policy_refs(self) -> tuple[str, ...]:
        refs = list(self.policy_refs)
        for action in self.action_items:
            refs.extend(action.policy_refs)
        return tuple(dict.fromkeys(refs))


@dataclass(frozen=True)
class Observation:
    case_id: str
    variant: str
    retrieval_trace_available: bool = True
    retrieved_evidence: tuple[RetrievedEvidence, ...] = ()
    recommendations: tuple[RecommendationOutput, ...] = ()
    judge_scores: Mapping[str, float] = field(default_factory=dict)
    validation_rejections: tuple[str, ...] = ()
    expected_abstention_reported: bool = False
    latency_ms: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    estimated_cost: float | None = None
    error: str | None = None
    trace: Mapping[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> Observation:
        data = _mapping(raw, "observation")
        retrieved_raw = data.get("retrievedEvidence", [])
        recommendations_raw = data.get("recommendations", [])
        if not isinstance(retrieved_raw, list):
            raise SchemaError("retrievedEvidence must be an array")
        if not isinstance(recommendations_raw, list):
            raise SchemaError("recommendations must be an array")
        judge_scores_raw = _mapping(data.get("judgeScores", {}), "judgeScores")
        judge_scores: dict[str, float] = {}
        for name, value in judge_scores_raw.items():
            if not isinstance(name, str):
                raise SchemaError("judgeScores keys must be strings")
            score = _optional_number(value, f"judgeScores.{name}")
            if score is None:
                raise SchemaError(f"judgeScores.{name} must be a number")
            judge_scores[name] = score
        abstention = data.get("expectedAbstentionReported", False)
        if not isinstance(abstention, bool):
            raise SchemaError("expectedAbstentionReported must be a boolean")
        trace = data.get("trace", {})
        retrieval_trace_available = data.get("retrievalTraceAvailable", True)
        if not isinstance(retrieval_trace_available, bool):
            raise SchemaError("retrievalTraceAvailable must be a boolean")
        if not retrieval_trace_available and retrieved_raw:
            raise SchemaError(
                "retrievedEvidence must be empty when retrievalTraceAvailable is false"
            )
        return cls(
            case_id=_string(data.get("caseId"), "caseId"),
            variant=_string(data.get("variant"), "variant"),
            retrieval_trace_available=retrieval_trace_available,
            retrieved_evidence=tuple(
                RetrievedEvidence.from_dict(item, rank)
                for rank, item in enumerate(retrieved_raw, start=1)
            ),
            recommendations=tuple(RecommendationOutput.from_dict(item) for item in recommendations_raw),
            judge_scores=judge_scores,
            validation_rejections=_strings(data.get("validationRejections"), "validationRejections"),
            expected_abstention_reported=abstention,
            latency_ms=_optional_number(data.get("latencyMs"), "latencyMs"),
            input_tokens=_optional_int(data.get("inputTokens"), "inputTokens"),
            output_tokens=_optional_int(data.get("outputTokens"), "outputTokens"),
            estimated_cost=_optional_number(data.get("estimatedCost"), "estimatedCost"),
            error=_string(data.get("error"), "error", required=False),
            trace=_mapping(trace, "trace"),
        )


def ensure_unique(items: Iterable[Any], key: str, label: str) -> None:
    seen: set[Any] = set()
    for item in items:
        value = getattr(item, key)
        if value in seen:
            raise SchemaError(f"duplicate {label}: {value}")
        seen.add(value)
