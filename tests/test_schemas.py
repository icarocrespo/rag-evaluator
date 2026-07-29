import unittest
from pathlib import Path

from rag_evaluator.errors import SchemaError
from rag_evaluator.jsonl import load_jsonl
from rag_evaluator.schemas import EvaluationCase, Observation


ROOT = Path(__file__).resolve().parents[1]


class SchemaTests(unittest.TestCase):
    def test_example_files_load(self) -> None:
        cases = load_jsonl(ROOT / "datasets/examples/smoke.jsonl", EvaluationCase.from_dict)
        observations = load_jsonl(
            ROOT / "datasets/examples/observations.example.jsonl",
            Observation.from_dict,
        )
        self.assertEqual(3, len(cases))
        self.assertEqual(6, len(observations))
        self.assertEqual({"deterministic", "vector_rag"}, {item.variant for item in observations})

    def test_case_requires_query(self) -> None:
        with self.assertRaises(SchemaError):
            EvaluationCase.from_dict({"caseId": "missing-query", "companyId": "company"})

    def test_observation_rejects_invalid_rank(self) -> None:
        with self.assertRaises(SchemaError):
            Observation.from_dict(
                {
                    "caseId": "case",
                    "variant": "variant",
                    "retrievedEvidence": [{"evidenceId": "chunk", "rank": 0}],
                }
            )


if __name__ == "__main__":
    unittest.main()

