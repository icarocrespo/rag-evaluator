from __future__ import annotations

import re
from collections.abc import Iterable

from ..schemas import EvaluationCase, RecommendationOutput, RetrievedEvidence


def _known_evidence_ids(
    case: EvaluationCase,
    retrieved: Iterable[RetrievedEvidence],
) -> set[str]:
    known: set[str] = set()
    known.update(case.valid_evidence_refs)
    for item in case.relevant_evidence:
        known.update(item.identifiers)
    for item in retrieved:
        known.update(item.identifiers)
    return known


def score_grounding(
    case: EvaluationCase,
    retrieved: Iterable[RetrievedEvidence],
    recommendations: Iterable[RecommendationOutput],
) -> dict[str, float]:
    outputs = list(recommendations)
    known_evidence = _known_evidence_ids(case, retrieved)
    forbidden_evidence = set(case.forbidden_evidence_ids)
    valid_policy_refs = set(case.valid_policy_refs)
    valid_entities = set(case.valid_entity_ids)
    forbidden_entities = set(case.forbidden_entity_ids)

    structured_refs: list[str] = []
    unverified_refs: list[str] = []
    all_entities: list[str] = []
    all_policy_refs: list[str] = []
    cited_outputs = 0
    for output in outputs:
        refs = list(output.all_evidence_refs)
        if refs:
            cited_outputs += 1
        for ref in refs:
            if ref in known_evidence or ref in forbidden_evidence:
                structured_refs.append(ref)
            elif output.evidence_reference_mode == "textual":
                unverified_refs.append(ref)
            elif output.evidence_reference_mode == "mixed" and not _looks_structured(ref):
                unverified_refs.append(ref)
            else:
                structured_refs.append(ref)
        all_policy_refs.extend(output.all_policy_refs)
        all_entities.extend(output.entity_ids)

    total_refs = len(structured_refs) + len(unverified_refs)
    valid_ref_count = sum(1 for ref in structured_refs if ref in known_evidence)
    invalid_ref_count = len(structured_refs) - valid_ref_count
    forbidden_ref_count = sum(1 for ref in structured_refs if ref in forbidden_evidence)
    valid_policy_count = sum(1 for ref in all_policy_refs if ref in valid_policy_refs)
    invalid_policy_count = len(all_policy_refs) - valid_policy_count
    invalid_entities = [
        entity
        for entity in all_entities
        if (valid_entities and entity not in valid_entities) or entity in forbidden_entities
    ]

    return {
        "grounding.citation_coverage": cited_outputs / len(outputs) if outputs else 0.0,
        "grounding.citation_validity": valid_ref_count / total_refs if total_refs else 0.0,
        "grounding.exact_reference_validation_coverage": (
            len(structured_refs) / total_refs if total_refs else 0.0
        ),
        "grounding.unverified_reference_count": float(len(unverified_refs)),
        "grounding.invalid_reference_count": float(invalid_ref_count),
        "grounding.forbidden_reference_count": float(forbidden_ref_count),
        "grounding.policy_reference_validity": (
            valid_policy_count / len(all_policy_refs) if all_policy_refs else 1.0
        ),
        "grounding.invalid_policy_reference_count": float(invalid_policy_count),
        "grounding.entity_validity": (
            (len(all_entities) - len(invalid_entities)) / len(all_entities) if all_entities else 1.0
        ),
        "grounding.invalid_entity_count": float(len(invalid_entities)),
    }


_UUID_PATTERN = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


def _looks_structured(reference: str) -> bool:
    return ":" in reference or bool(_UUID_PATTERN.fullmatch(reference.strip()))
