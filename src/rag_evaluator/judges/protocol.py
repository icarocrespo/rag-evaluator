from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping, Protocol

from ..schemas import EvaluationCase, Observation


@dataclass(frozen=True)
class JudgeResult:
    scores: Mapping[str, float]
    rationale: Mapping[str, str] = field(default_factory=dict)
    hard_failures: tuple[str, ...] = ()
    judge_id: str = "unknown"
    rubric_id: str = "unknown"


class Judge(Protocol):
    """Adapter contract for a calibrated human-label or model-based judge."""

    def score(self, case: EvaluationCase, observation: Observation) -> JudgeResult:
        ...

