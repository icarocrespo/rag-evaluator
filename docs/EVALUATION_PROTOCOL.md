# Evaluation protocol

## Objectives

The evaluator separates four questions:

1. Did retrieval rank the correct organizational evidence?
2. Did the generated output cite only valid evidence and entities?
3. Is the recommendation correct, specific, feasible, and actionable?
4. Does the quality gain justify latency and cost?

## Initial variants

For controlled experiments, run the same case IDs through:

1. `deterministic`
2. `llm_no_rag`
3. `lexical_rag`
4. `vector_rag`
5. `vector_rag_hash_ingestion`

Pin all non-tested parameters. Record model identifiers, prompt/context hashes,
temperature, retrieval `k`, embedding identifiers, latency, tokens, and errors.

The finalized Java service uses one synthetic context-builder query with `k=8`.
Vector retrieval is primary; lexical retrieval is only an empty/error fallback.
Treat the variants above as experimental conditions, not as claims that every
condition is selectable through the production API.

## Dataset stages

- Development: prompt, rule, retrieval, and rubric iteration.
- Validation: threshold and judge calibration.
- Test: final held-out comparison; no tuning.

Group splits by source document. Stratify by tenant, evidence type, scenario,
difficulty, language, and abstention requirement.

## Repeated runs

Retrieval-only configurations are usually deterministic and need one run unless the
provider changes behavior. Run model generation at least three times per case and
variant. Preserve each repeat as a separate experiment file; do not average outputs
before scoring.

The base observation contract allows one `(caseId, variant)` pair per file. Encode
repetitions in the variant or place each repetition in a separate observation file,
for example `vector_rag_run_01`.

## Primary measurements

Retrieval:

- Recall@k and nDCG@k as primary measures.
- Precision@k, MAP@k, MRR@k, tenant leakage, and latency as secondary measures.

Only report retrieval metrics when `retrievalTraceAvailable` is true and the trace
contains the actual ordered top-K list. A knowledge inventory from
`GET /api/v1/knowledge/documents` is not a retrieval trace.

Recommendation:

- hard-gate pass/fail;
- blinded pairwise expert preference;
- groundedness, diagnosis correctness, actionability, feasibility, specificity,
  and success-metric quality;
- abstention accuracy.

Operations:

- error rate;
- p50/p95 latency;
- input/output tokens;
- estimated cost per successful recommendation.

## Hard gates

The following must remain zero:

- cross-tenant retrieval;
- forbidden evidence use;
- invented evidence references;
- invented entity references;
- invalid policy references.

Textual evidenceRefs permitted by the AI-insight prompt are not automatically
classified as invented. Report them as unverified and adjudicate groundedness with
the blinded review rubric. Structured IDs and prefixed references remain exact
hard gates.

Use `--fail-on-hard-gates` in automated regression runs.

## Human review

Use at least two reviewers for the calibration set. Hide variant names, randomize
pairwise order, and require a short rationale. Adjudicate large disagreements and
retain individual labels to calculate agreement.

Do not scale a model judge until its labels agree sufficiently with the expert set.
Report the judge model and rubric version alongside every automated score.

## Statistical reporting

Compare variants on paired cases. Report:

- number of paired cases;
- mean candidate-minus-baseline difference;
- bootstrap 95% interval;
- the complete per-case CSV;
- failures and missing-case coverage.

For dissertation claims, choose the final sample size with a power analysis based on
pilot variance or paired preference rate. Do not treat smoke-data scores as evidence.
