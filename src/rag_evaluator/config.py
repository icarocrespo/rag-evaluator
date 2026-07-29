from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ServiceConfig:
    base_url: str = "http://localhost:8085"
    token: str | None = None
    company_id: str | None = None
    timeout_seconds: float = 30.0

    @classmethod
    def from_environment(cls) -> ServiceConfig:
        token = os.getenv("RAG_EVALUATOR_TOKEN") or None
        company_id = os.getenv("RAG_EVALUATOR_COMPANY_ID") or None
        return cls(
            base_url=os.getenv("RAG_EVALUATOR_BASE_URL", cls.base_url).rstrip("/"),
            token=token,
            company_id=company_id,
            timeout_seconds=float(os.getenv("RAG_EVALUATOR_TIMEOUT_SECONDS", "30")),
        )

