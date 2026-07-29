class EvaluationError(Exception):
    """Base exception for evaluator failures."""


class SchemaError(EvaluationError):
    """Raised when a JSONL item does not satisfy the evaluator contract."""


class DatasetError(EvaluationError):
    """Raised when dataset and observation files cannot be evaluated together."""


class ServiceClientError(EvaluationError):
    """Raised when the recommendation service cannot be queried."""

