# Evaluator contracts

The evaluator intentionally communicates through JSONL files instead of importing
Java implementation classes.

- `evaluation-case.schema.json` describes one gold-standard scenario.
- `observation.schema.json` describes one system run for one scenario and one
  experimental variant.

Every line in a JSONL file is one object matching the corresponding schema.
The Python implementation performs its own validation and does not require a
JSON Schema package at runtime.

The current production-facing Java API does not expose retrieval traces. Until a
non-persisting trace export exists, observations can be assembled from controlled
experiments or exported logs. Never treat all knowledge-base chunks as if they
had been retrieved.

Read-only captures produced by `capture-api` set
`retrievalTraceAvailable: false`. The runner then omits retrieval metrics for that
observation while still evaluating the persisted AI insight or recommendation case.

The runtime adapter accepts both the normalized retrieval names (`evidenceId`,
`score`) and the finalized Java names (`id`, `similarity`). Persisted Java outputs
are tagged with:

- `sourceKind: ai-insight` and `evidenceReferenceMode: textual`, because the insight
  prompt permits quotations or close paraphrases;
- `sourceKind: recommendation-case` and `evidenceReferenceMode: mixed`, because a
  case may contain both free text and structured references such as
  `metric:...`, `knowledge:POLICY:...`, and `policy:...`.

Unknown textual citations are counted as unverified and require human/model judging.
Unknown structured references remain hard failures.
