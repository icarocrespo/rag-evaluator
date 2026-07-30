import unittest

from rag_evaluator.java_api import (
    build_api_observation,
    normalize_ai_insight,
    normalize_recommendation_case,
)
from rag_evaluator.metrics.grounding import score_grounding
from rag_evaluator.runner import evaluate
from rag_evaluator.schemas import EvaluationCase, Observation, RetrievedEvidence


class JavaApiCompatibilityTests(unittest.TestCase):
    def test_java_retrieved_evidence_aliases_and_citation_identifiers(self) -> None:
        evidence = RetrievedEvidence.from_dict(
            {
                "id": "chunk-1",
                "sourceType": "POLICY",
                "sourceRef": "release-gate",
                "similarity": 0.91,
            },
            default_rank=1,
        )
        self.assertEqual("chunk-1", evidence.evidence_id)
        self.assertEqual(0.91, evidence.score)
        self.assertIn("knowledge:POLICY:release-gate", evidence.identifiers)
        self.assertIn("policy:release-gate", evidence.identifiers)

    def test_finalized_dtos_normalize_to_observation_contract(self) -> None:
        insight = {
            "id": "insight-1",
            "title": "Release risk",
            "recommendationText": "Run a rollback rehearsal.",
            "evidenceRefs": ["The retrospective reports missing rollback practice."],
            "objectiveId": "objective-1",
            "confidence": 0.8,
        }
        recommendation_case = {
            "id": "case-1",
            "companyId": "company-1",
            "title": "Stabilize release quality",
            "diagnosis": "Rollback practice is missing.",
            "rootCauseHypothesis": "The quality gate lacks an owner.",
            "impact": "HIGH",
            "confidence": 0.8,
            "evidenceRefs": ["knowledge:RETRO_NOTES:release-retro"],
            "policyRefs": ["policy:release-quality-gate"],
            "objectiveId": "objective-1",
            "actionItems": [
                {
                    "id": "action-1",
                    "title": "Run rollback rehearsal",
                    "description": "Rehearse rollback before release.",
                    "rationale": "The retrospective identified the gap.",
                    "ownerRole": "TEAM_LEADER",
                    "successMetric": "One rehearsal is complete.",
                    "effort": "LOW",
                    "impact": "HIGH",
                    "priority": 1,
                    "dueDate": "2026-08-05",
                    "evidenceRef": "knowledge:RETRO_NOTES:release-retro",
                    "policyRef": "policy:release-quality-gate",
                }
            ],
        }

        self.assertEqual("textual", normalize_ai_insight(insight)["evidenceReferenceMode"])
        normalized_case = normalize_recommendation_case(recommendation_case)
        self.assertEqual("mixed", normalized_case["evidenceReferenceMode"])
        observation = Observation.from_dict(
            build_api_observation(
                case_id="gold-case",
                variant="production-capture",
                source="both",
                ai_insights=[insight],
                recommendation_cases=[recommendation_case],
            )
        )
        self.assertFalse(observation.retrieval_trace_available)
        self.assertEqual(2, len(observation.recommendations))
        self.assertEqual(
            "The quality gate lacks an owner.",
            observation.recommendations[1].root_cause_hypothesis,
        )

    def test_api_capture_omits_retrieval_metrics_and_marks_text_citations_unverified(self) -> None:
        case = EvaluationCase.from_dict(
            {
                "caseId": "gold-case",
                "companyId": "company-1",
                "query": "What should the team do?",
                "validEntityIds": ["objective-1"],
            }
        )
        observation = Observation.from_dict(
            build_api_observation(
                case_id="gold-case",
                variant="production-capture",
                source="ai-insights",
                ai_insights=[
                    {
                        "id": "insight-1",
                        "title": "Release risk",
                        "recommendationText": "Run a rollback rehearsal.",
                        "evidenceRefs": ["The retrospective reports missing rollback practice."],
                        "objectiveId": "objective-1",
                    }
                ],
            )
        )
        report = evaluate([case], [observation])
        metrics = report.per_case[0].metrics
        self.assertNotIn("retrieval.recall@1", metrics)
        self.assertEqual(0.0, metrics["availability.retrieval_trace"])
        self.assertEqual(1.0, metrics["grounding.unverified_reference_count"])
        self.assertEqual(0.0, metrics["grounding.invalid_reference_count"])
        self.assertTrue(any("without retrieval traces" in warning for warning in report.warnings))

        grounding = score_grounding(case, [], observation.recommendations)
        self.assertEqual(0.0, grounding["grounding.exact_reference_validation_coverage"])


if __name__ == "__main__":
    unittest.main()
