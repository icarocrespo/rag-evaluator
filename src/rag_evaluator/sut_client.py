from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

from .config import ServiceConfig
from .errors import ServiceClientError


@dataclass(frozen=True)
class ServiceSnapshot:
    knowledge_chunks: int
    ai_insights: int
    recommendation_cases: int

    def to_dict(self) -> dict[str, int]:
        return {
            "knowledgeChunks": self.knowledge_chunks,
            "aiInsights": self.ai_insights,
            "recommendationCases": self.recommendation_cases,
        }


class RecommendationServiceClient:
    """Read-only black-box client for the current Java recommendation service."""

    def __init__(self, config: ServiceConfig):
        self.config = config

    def _get(self, path: str, query: dict[str, str] | None = None) -> Any:
        query_string = urllib.parse.urlencode(query or {})
        url = f"{self.config.base_url}{path}"
        if query_string:
            url = f"{url}?{query_string}"
        headers = {"Accept": "application/json"}
        if self.config.token:
            headers["Authorization"] = f"Bearer {self.config.token}"
        request = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(request, timeout=self.config.timeout_seconds) as response:
                body = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise ServiceClientError(f"GET {url} returned HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise ServiceClientError(f"GET {url} failed: {exc}") from exc
        try:
            return json.loads(body)
        except json.JSONDecodeError as exc:
            raise ServiceClientError(f"GET {url} returned invalid JSON") from exc

    def list_knowledge(self) -> list[dict[str, Any]]:
        query = {"companyId": self.config.company_id} if self.config.company_id else None
        value = self._get("/api/v1/knowledge/documents", query)
        if not isinstance(value, list):
            raise ServiceClientError("knowledge endpoint did not return an array")
        return value

    def list_ai_insights(self) -> list[dict[str, Any]]:
        value = self._get("/api/v1/ai-insights")
        if not isinstance(value, list):
            raise ServiceClientError("AI insights endpoint did not return an array")
        return value

    def list_recommendation_cases(self) -> list[dict[str, Any]]:
        query = {"companyId": self.config.company_id} if self.config.company_id else None
        value = self._get("/api/v1/recommendation-cases", query)
        if not isinstance(value, list):
            raise ServiceClientError("recommendation cases endpoint did not return an array")
        return value

    def read_only_snapshot(self) -> ServiceSnapshot:
        return ServiceSnapshot(
            knowledge_chunks=len(self.list_knowledge()),
            ai_insights=len(self.list_ai_insights()),
            recommendation_cases=len(self.list_recommendation_cases()),
        )

