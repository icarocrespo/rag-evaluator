# Final Java compatibility

This document records the production-ready Java contract inspected by the
evaluator. The Java project is the system under test and was not modified.

## Production data flow

The recommendation service runs on port `8085` and requires a JWT for every API
except actuator health.

`InsightContextBuilder` gathers tenant-scoped company, department, team, user
capability, OKR, key-result, SPI initiative, and analytics-signal data. It then
builds one synthetic retrieval query from the most salient context and requests
the top 8 knowledge chunks.

`RetrievalService`:

- stores chunks in PostgreSQL `knowledge_chunk`;
- uses `text-embedding-3-small` with 1536 dimensions by default;
- performs cosine-distance ordering through pgvector;
- uses lexical retrieval only when vector retrieval is empty or fails;
- uses a deterministic hash vector for ingestion when the embedding provider is
  unavailable;
- does not expose the query, ranked top-K list, similarity, or retrieval method
  through the REST API.

The context drops similarity and method before generation. Its evidence shape is
`id`, `sourceType`, `sourceRef`, and `content`.

## Generated outputs

There are two independent output families:

1. `POST /api/v1/ai-insights/generate` always calls the configured chat model.
   Valid highlights are persisted as `AiInsightDTO`. Its `evidenceRefs` are
   permitted to be quotations or close paraphrases, so exact ID matching alone
   cannot validate their groundedness.
2. `POST /api/v1/recommendation-cases/generate` first computes deterministic
   findings, attempts LLM planning, and falls back to deterministic drafts when
   the LLM path returns no cases. It persists `RecommendationCaseDTO` with nested
   `RecommendationActionItemDTO` objects.

Recommendation-case enrichment creates these stable knowledge references:

```text
knowledge:<SOURCE_TYPE>:<sourceRef>
policy:<sourceRef>              # only when sourceType is POLICY
```

The persisted API response does not identify whether a recommendation case came
from LLM planning or the deterministic fallback. Do not infer that path from the
text; label it only when a controlled run or trace establishes it.

## Evaluator mapping

The evaluator accepts both normalized and raw Java retrieval names:

| Meaning | Normalized trace | Java retrieval DTO |
|---|---|---|
| chunk identifier | `evidenceId` | `id` |
| similarity score | `score` | `similarity` |
| source | `sourceType`, `sourceRef` | same |
| rank | `rank` | list position |

The read-only adapter maps:

- `AiInsightDTO` to a recommendation with `sourceKind: ai-insight` and textual
  citation validation;
- `RecommendationCaseDTO` to a recommendation with
  `sourceKind: recommendation-case`, mixed citation validation, and normalized
  nested action items;
- `KnowledgeChunkDTO` only for API contract validation and inventory. Stored
  chunks are never treated as retrieved chunks.

Unknown textual citations receive `grounding.unverified_reference_count` and
must be checked through blinded expert or calibrated model judging. Unknown
structured references remain hard failures.

## Evaluation boundary

A persisted-output API capture sets `retrievalTraceAvailable: false`. It can
measure recommendation structure, citations, entity IDs, policy IDs, concepts,
and judge scores. It cannot measure Recall@k, nDCG@k, tenant leakage in the
retrieved list, retrieval method, or retrieval latency.

Full end-to-end retrieval evaluation requires a non-persisting Java trace export
containing, for each generation:

- the exact context-builder retrieval query;
- ordered evidence with `id`, `companyId`, `sourceType`, `sourceRef`,
  `similarity`, and vector/lexical method;
- model, embedding model, prompt/version, token, latency, and fallback metadata;
- the pre-validation model output and validation rejections.

Until such a trace exists, use controlled/exported observations for retrieval
research and the read-only API capture for persisted-output regression testing.

## Risks to isolate experimentally

- Hash fallback embeddings do not share the OpenAI embedding space. Separate
  cases ingested under fallback from cases ingested with provider embeddings.
- Lexical retrieval is a failure/empty-result fallback, not a configurable
  production variant.
- The current query is synthesized from the whole context, not entered by the
  user. Gold retrieval cases should mark `querySource: context-builder` when
  they contain the exact production query.
- The pgvector ANN index is documented but not enabled in the initial migration;
  include corpus size and retrieval latency when studying scale.
