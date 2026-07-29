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

