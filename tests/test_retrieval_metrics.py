import unittest

from rag_evaluator.metrics.retrieval import score_retrieval
from rag_evaluator.schemas import EvaluationCase, RetrievedEvidence


class RetrievalMetricTests(unittest.TestCase):
    def setUp(self) -> None:
        self.case = EvaluationCase.from_dict(
            {
                "caseId": "case",
                "companyId": "company-a",
                "query": "query",
                "relevantEvidence": [
                    {"evidenceId": "gold-1", "relevance": 3, "aliases": ["doc-1"]},
                    {"evidenceId": "gold-2", "relevance": 1},
                ],
                "forbiddenEvidenceIds": ["forbidden"],
            }
        )

    def test_perfect_ranking(self) -> None:
        metrics = score_retrieval(
            self.case,
            [
                RetrievedEvidence(evidence_id="gold-1", rank=1, company_id="company-a"),
                RetrievedEvidence(evidence_id="gold-2", rank=2, company_id="company-a"),
            ],
            (1, 2),
        )
        self.assertEqual(1.0, metrics["retrieval.hit@1"])
        self.assertEqual(1.0, metrics["retrieval.precision@2"])
        self.assertEqual(1.0, metrics["retrieval.recall@2"])
        self.assertEqual(1.0, metrics["retrieval.mrr@2"])
        self.assertAlmostEqual(1.0, metrics["retrieval.ndcg@2"])

    def test_ranking_and_tenant_leakage_are_penalized(self) -> None:
        metrics = score_retrieval(
            self.case,
            [
                RetrievedEvidence(evidence_id="forbidden", rank=1, company_id="company-b"),
                RetrievedEvidence(evidence_id="gold-1", rank=2, company_id="company-a"),
            ],
            (1, 2),
        )
        self.assertEqual(0.0, metrics["retrieval.hit@1"])
        self.assertEqual(0.5, metrics["retrieval.mrr@2"])
        self.assertEqual(1.0, metrics["retrieval.has_tenant_leakage"])
        self.assertEqual(0.5, metrics["retrieval.forbidden_hit_rate"])

    def test_expected_abstention_rewards_empty_retrieval(self) -> None:
        abstention_case = EvaluationCase.from_dict(
            {
                "caseId": "no-answer",
                "companyId": "company-a",
                "query": "unsupported question",
                "expectedAbstention": True,
            }
        )
        empty_metrics = score_retrieval(abstention_case, [], (1,))
        noisy_metrics = score_retrieval(
            abstention_case,
            [RetrievedEvidence(evidence_id="noise", rank=1, company_id="company-a")],
            (1,),
        )
        self.assertEqual(1.0, empty_metrics["retrieval.abstention_correct"])
        self.assertEqual(0.0, noisy_metrics["retrieval.abstention_correct"])


if __name__ == "__main__":
    unittest.main()
