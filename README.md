# OKR RAG Evaluator

This project evaluates retrieval quality and AI-generated SPI/OKR recommendations
without importing or modifying the Java services. The Java application remains the
system under test; this repository owns frozen datasets, captured observations,
deterministic metrics, experiment comparisons, and reports.

The core evaluator uses only the Python 3.12 standard library. Optional dependencies
are available for data analysis, Ragas metrics, and model-based judging.

## What is implemented

- Versioned JSON/JSONL contracts for gold cases and system observations.
- Retrieval metrics: Hit@k, Precision@k, Recall@k, MAP@k, MRR@k, and nDCG@k.
- Hard checks for cross-tenant retrieval, forbidden evidence, invented evidence
  references, invented entity references, and invalid policy references.
- Recommendation checks for schema compliance, action-item completeness, required
  concepts, abstention, validation rejection count, and operational measurements.
- Arbitrary human or model-judge dimensions through `judgeScores`.
- Per-variant aggregation and paired bootstrap confidence intervals.
- JSON, CSV, and Markdown reports.
- Production DTO adapters and a read-only API capture for selected persisted
  `AiInsightDTO` and `RecommendationCaseDTO` records.
- A read-only contract/inventory probe for the finalized recommendation service.
- Smoke examples based on `docs/E2E_TEST_DATA_DML.sql`.

## Quick start

The existing virtual environment is sufficient:

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m rag_evaluator validate `
  --dataset datasets/examples/smoke.jsonl `
  --observations datasets/examples/observations.example.jsonl

.\.venv\Scripts\python.exe -m rag_evaluator evaluate `
  --dataset datasets/examples/smoke.jsonl `
  --observations datasets/examples/observations.example.jsonl `
  --baseline deterministic `
  --output-dir artifacts/smoke
```

The report command writes:

```text
artifacts/smoke/
  report.json
  summary.md
  per_case.csv
```

To install the console command and optional development tools:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
rag-evaluator --help
```

## Repository layout

```text
contracts/                    Interchange JSON Schemas
datasets/examples/            Smoke-only dataset and synthetic observations
rubrics/                      Expert/model-judge scorecards
src/rag_evaluator/
  metrics/                    Deterministic scorers
  java_api.py                 Final Java DTO normalization
  cli.py                      Command-line interface
  runner.py                   Evaluation and paired comparisons
  schemas.py                  Runtime contract validation
  sut_client.py               Read-only Java API client
tests/                        Standard-library unit tests
```

## Data model

An evaluation dataset is JSONL with one gold case per line. Important fields include:

- `caseId`, `companyId`, and `query`
- `querySource`: `controlled`, `context-builder`, or `user`
- `relevantEvidence`: graded gold chunks or documents and stable aliases
- `validEvidenceRefs` and `validPolicyRefs`: references the generator may cite
- `forbiddenEvidenceIds`: cross-tenant or known-wrong evidence
- `validEntityIds` and `forbiddenEntityIds`
- `requiredConcepts`
- `expectedAbstention`
- tags and frozen context

An observations file is JSONL with one `(caseId, variant)` run per line:

- `retrievalTraceAvailable`; when false, retrieval metrics are omitted
- ranked `retrievedEvidence`, including the tenant, score, and retrieval method
- normalized recommendations and action items
- validation rejections
- latency, token use, and estimated cost
- calibrated human or model scores under `judgeScores`
- an optional raw trace

See [contracts/evaluation-case.schema.json](contracts/evaluation-case.schema.json)
and [contracts/observation.schema.json](contracts/observation.schema.json).

## Experiment variants

Use the same frozen cases for every configuration. Useful controlled variants are:

```text
deterministic
llm_no_rag
lexical_rag
vector_rag
vector_rag_hash_ingestion
```

These are experiment labels, not all runtime switches in the finalized service.
Production performs one context-builder retrieval at `k=8`; vector retrieval is
the primary path and lexical retrieval is used only when vector results are empty
or fail. Recommendation cases may use LLM planning or deterministic fallback, but
that path is not persisted. Do not label a captured record as one path unless a
controlled run establishes it.

The `--baseline` option pairs cases by `caseId` and reports the candidate-minus-baseline
mean difference with a seeded bootstrap 95% interval. A positive difference is better
for quality metrics but worse for metrics such as latency, cost, error rate, or invalid
reference count; interpret each metric's direction explicitly.

Do not use the three supplied smoke cases for research conclusions. Build the research
dataset separately, split by source document rather than overlapping chunk, and keep
the final test split frozen.

## Human and model judging

The rubric in [rubrics/recommendation.json](rubrics/recommendation.json) defines:

- groundedness
- diagnosis correctness
- actionability
- feasibility
- specificity
- success-metric quality

Reviewers should not see variant names. Randomize pairwise output order and retain
reviewer-level labels so agreement can be calculated before averaging. A model judge
should write its scores into `judgeScores` only after it has been calibrated against
the expert labels.

Ragas and an OpenAI judge are optional extras, not the source of truth:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[ragas,judge,analysis]"
```

Deterministic ID-based metrics and human labels should remain reproducible even if a
third-party metric API changes.

## Existing Java service compatibility

The finalized service exposes authenticated read endpoints for knowledge chunks,
AI insights, and recommendation cases. It does not expose the ranked evidence used
for a generation. The evaluator therefore never invokes the generation endpoints,
because those endpoints persist data.

The safe contract/inventory probe is read-only:

```powershell
$env:RAG_EVALUATOR_BASE_URL = "http://localhost:8085"
$env:RAG_EVALUATOR_TOKEN = "<JWT>"
$env:RAG_EVALUATOR_COMPANY_ID = "<company UUID>"
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m rag_evaluator probe-api
```

This validates the visible DTO shapes and reports knowledge chunks by source type,
AI insight count, recommendation-case count, and nested action-item count. It also
states that no generation endpoint was invoked and no retrieval trace is available.

To evaluate one or more already-persisted outputs, select their IDs and map them to
one gold case:

```powershell
.\.venv\Scripts\python.exe -m rag_evaluator capture-api `
  --case-id acme-release-quality `
  --variant production-persisted `
  --source recommendation-cases `
  --record-id 1f900000-0000-0000-0000-000000000002 `
  --output artifacts/captures/acme-release-quality.jsonl
```

The capture is read-only. It sets `retrievalTraceAvailable` to `false`, so the
report evaluates the recommendation but omits Recall@k, nDCG@k, and all other
retrieval metrics rather than scoring an unavailable trace as an empty retrieval.

AI-insight citations may be quotations or paraphrases under the Java prompt. Such
references are counted as unverified for expert/model review; unknown structured
IDs remain hard failures. See
[docs/JAVA_COMPATIBILITY.md](docs/JAVA_COMPATIBILITY.md) for the complete mapping
and the trace fields needed for full end-to-end evaluation.

## Validation and CI

Run the test suite without installing dependencies:

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

For regression gating, first require zero tenant leaks, forbidden references, invalid
entity references, and invalid policy references. Add quality thresholds only after a
representative pilot establishes a credible baseline.
