import json
import tempfile
import unittest
from pathlib import Path

from rag_evaluator.jsonl import load_jsonl
from rag_evaluator.reports import write_report
from rag_evaluator.runner import evaluate
from rag_evaluator.schemas import EvaluationCase, Observation


ROOT = Path(__file__).resolve().parents[1]


class RunnerTests(unittest.TestCase):
    def test_example_experiment_produces_comparison_and_reports(self) -> None:
        cases = load_jsonl(ROOT / "datasets/examples/smoke.jsonl", EvaluationCase.from_dict)
        observations = load_jsonl(
            ROOT / "datasets/examples/observations.example.jsonl",
            Observation.from_dict,
        )
        report = evaluate(
            cases,
            observations,
            dataset_hash="test-hash",
            k_values=(1, 3),
            baseline="deterministic",
        )
        self.assertEqual({"deterministic", "vector_rag"}, set(report.variants))
        self.assertIn("vector_rag_vs_deterministic", report.comparisons)
        self.assertEqual(1.0, report.variants["vector_rag"]["metrics"]["retrieval.recall@1"]["mean"])
        self.assertEqual(
            0,
            report.variants["vector_rag"]["hardFailures"]["tenantLeakageCases"],
        )

        with tempfile.TemporaryDirectory() as directory:
            paths = write_report(report, Path(directory))
            self.assertTrue(all(path.exists() for path in paths))
            payload = json.loads(paths[0].read_text(encoding="utf-8"))
            self.assertEqual(3, payload["caseCount"])


if __name__ == "__main__":
    unittest.main()

