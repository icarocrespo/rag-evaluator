import unittest

from rag_evaluator.metrics.grounding import score_grounding
from rag_evaluator.metrics.recommendation import score_recommendations
from rag_evaluator.schemas import EvaluationCase, RecommendationOutput, RetrievedEvidence


class RecommendationMetricTests(unittest.TestCase):
    def setUp(self) -> None:
        self.case = EvaluationCase.from_dict(
            {
                "caseId": "case",
                "companyId": "company",
                "query": "query",
                "validEvidenceRefs": ["metric:1"],
                "validPolicyRefs": ["policy:1"],
                "validEntityIds": ["entity:1"],
                "requiredConcepts": ["weekly review"],
            }
        )

    def test_complete_grounded_recommendation_passes(self) -> None:
        output = RecommendationOutput.from_dict(
            {
                "title": "Weekly recovery review",
                "diagnosis": "The metric needs a weekly review.",
                "evidenceRefs": ["metric:1"],
                "policyRefs": ["policy:1"],
                "entityIds": ["entity:1"],
                "actionItems": [
                    {
                        "title": "Run weekly review",
                        "description": "Review the metric.",
                        "rationale": "Frequent feedback reduces drift.",
                        "ownerRole": "TEAM_LEADER",
                        "successMetric": "One update every week.",
                        "evidenceRefs": ["metric:1"],
                        "policyRefs": ["policy:1"],
                        "dueInDays": 7,
                        "effort": "LOW",
                        "impact": "HIGH",
                    }
                ],
            }
        )
        recommendation = score_recommendations(self.case, [output])
        grounding = score_grounding(self.case, [], [output])
        self.assertEqual(1.0, recommendation["recommendation.schema_pass_rate"])
        self.assertEqual(1.0, recommendation["recommendation.action_completeness"])
        self.assertEqual(1.0, recommendation["recommendation.required_concept_coverage"])
        self.assertEqual(1.0, grounding["grounding.citation_validity"])
        self.assertEqual(1.0, grounding["grounding.entity_validity"])
        self.assertEqual(1.0, grounding["grounding.policy_reference_validity"])

    def test_invalid_references_are_counted(self) -> None:
        output = RecommendationOutput.from_dict(
            {
                "title": "Bad output",
                "recommendation": "Do something.",
                "evidenceRefs": ["invented"],
                "policyRefs": ["invented-policy"],
                "entityIds": ["invented-entity"],
            }
        )
        metrics = score_grounding(
            self.case,
            [RetrievedEvidence(evidence_id="retrieved", rank=1)],
            [output],
        )
        self.assertEqual(1.0, metrics["grounding.invalid_reference_count"])
        self.assertEqual(1.0, metrics["grounding.invalid_policy_reference_count"])
        self.assertEqual(1.0, metrics["grounding.invalid_entity_count"])


if __name__ == "__main__":
    unittest.main()

