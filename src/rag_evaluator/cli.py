from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import ServiceConfig
from .errors import EvaluationError, ServiceClientError
from .java_api import build_api_observation, select_records
from .jsonl import load_jsonl, write_jsonl
from .reports import write_report
from .runner import evaluate, hash_file
from .schemas import EvaluationCase, Observation, ensure_unique
from .sut_client import RecommendationServiceClient


def _k_values(value: str) -> tuple[int, ...]:
    try:
        values = tuple(sorted({int(item.strip()) for item in value.split(",") if item.strip()}))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("k values must be comma-separated integers") from exc
    if not values or any(item <= 0 for item in values):
        raise argparse.ArgumentTypeError("k values must be positive")
    return values


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rag-evaluator",
        description="Evaluate RAG retrieval and AI recommendations from JSONL traces.",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)

    validate = subcommands.add_parser("validate", help="Validate dataset and optional observation JSONL files.")
    validate.add_argument("--dataset", type=Path, required=True)
    validate.add_argument("--observations", type=Path)

    run = subcommands.add_parser("evaluate", help="Score observations and write JSON, CSV, and Markdown reports.")
    run.add_argument("--dataset", type=Path, required=True)
    run.add_argument("--observations", type=Path, required=True)
    run.add_argument("--output-dir", type=Path, default=Path("artifacts/latest"))
    run.add_argument("--k", type=_k_values, default=(1, 3, 5, 8))
    run.add_argument("--baseline", help="Variant used for paired bootstrap comparisons.")
    run.add_argument(
        "--fail-on-hard-gates",
        action="store_true",
        help="Exit with status 3 when tenant/entity/evidence/policy hard failures are present.",
    )

    probe = subcommands.add_parser("probe-api", help="Read current service counts without generating or persisting data.")
    probe.add_argument("--base-url")
    probe.add_argument("--token")
    probe.add_argument("--company-id")
    probe.add_argument("--timeout", type=float)

    capture = subcommands.add_parser(
        "capture-api",
        help="Capture selected persisted Java DTOs as one read-only normalized observation.",
    )
    capture.add_argument("--case-id", required=True, help="Gold dataset caseId for this observation.")
    capture.add_argument("--variant", required=True, help="Experiment variant label.")
    capture.add_argument(
        "--source",
        choices=("ai-insights", "recommendation-cases", "both"),
        default="recommendation-cases",
    )
    capture.add_argument(
        "--record-id",
        action="append",
        required=True,
        help="Persisted AI insight or recommendation case UUID; repeat for multiple records.",
    )
    capture.add_argument("--output", type=Path, required=True, help="JSONL file to create.")
    capture.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace an existing output file.",
    )
    capture.add_argument("--base-url")
    capture.add_argument("--token")
    capture.add_argument("--company-id")
    capture.add_argument("--timeout", type=float)
    return parser


def _load_dataset(path: Path) -> list[EvaluationCase]:
    cases = load_jsonl(path, EvaluationCase.from_dict)
    ensure_unique(cases, "case_id", "caseId")
    return cases


def _load_observations(path: Path) -> list[Observation]:
    return load_jsonl(path, Observation.from_dict)


def _validate(args: argparse.Namespace) -> int:
    cases = _load_dataset(args.dataset)
    observations: list[Observation] = []
    if args.observations:
        observations = _load_observations(args.observations)
        evaluate(cases, observations, dataset_hash=hash_file(args.dataset))
    print(f"valid dataset: {len(cases)} case(s)")
    if args.observations:
        variants = sorted({item.variant for item in observations})
        print(f"valid observations: {len(observations)} item(s), variants={','.join(variants)}")
    return 0


def _evaluate(args: argparse.Namespace) -> int:
    cases = _load_dataset(args.dataset)
    observations = _load_observations(args.observations)
    report = evaluate(
        cases,
        observations,
        dataset_hash=hash_file(args.dataset),
        k_values=args.k,
        baseline=args.baseline,
    )
    paths = write_report(report, args.output_dir)
    print(f"evaluated {len(observations)} observation(s) across {len(report.variants)} variant(s)")
    for path in paths:
        print(path.resolve())
    hard_failure_total = sum(
        sum(summary["hardFailures"].values()) for summary in report.variants.values()
    )
    if hard_failure_total:
        print(f"hard failures detected: {hard_failure_total}", file=sys.stderr)
        if args.fail_on_hard_gates:
            return 3
    return 0


def _service_config(args: argparse.Namespace) -> ServiceConfig:
    environment = ServiceConfig.from_environment()
    return ServiceConfig(
        base_url=(args.base_url or environment.base_url).rstrip("/"),
        token=args.token or environment.token,
        company_id=args.company_id or environment.company_id,
        timeout_seconds=args.timeout or environment.timeout_seconds,
    )


def _probe(args: argparse.Namespace) -> int:
    snapshot = RecommendationServiceClient(_service_config(args)).read_only_snapshot()
    print(json.dumps(snapshot.to_dict(), indent=2, sort_keys=True))
    return 0


def _capture(args: argparse.Namespace) -> int:
    if args.output.exists() and not args.overwrite:
        raise ServiceClientError(
            f"{args.output} already exists; use --overwrite or choose another output path"
        )
    client = RecommendationServiceClient(_service_config(args))
    requested_ids = set(args.record_id)
    insights: list[dict[str, object]] = []
    cases: list[dict[str, object]] = []
    if args.source in {"ai-insights", "both"}:
        insights = list(select_records(client.list_ai_insights(), requested_ids))
    if args.source in {"recommendation-cases", "both"}:
        cases = list(select_records(client.list_recommendation_cases(), requested_ids))

    found_ids = {str(item["id"]) for item in (*insights, *cases)}
    missing_ids = sorted(requested_ids.difference(found_ids))
    if missing_ids:
        raise ServiceClientError(
            "requested record IDs were not visible in the selected endpoint(s): "
            + ", ".join(missing_ids)
        )

    observation = build_api_observation(
        case_id=args.case_id,
        variant=args.variant,
        source=args.source,
        ai_insights=insights,
        recommendation_cases=cases,
    )
    # Validate the adapter output before writing the interchange file.
    Observation.from_dict(observation)
    write_jsonl(args.output, [observation])
    print(
        f"captured {len(insights)} AI insight(s) and {len(cases)} recommendation case(s)"
    )
    print(args.output.resolve())
    print("retrieval trace unavailable: retrieval metrics will be omitted")
    return 0


def main(argv: list[str] | None = None) -> None:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            status = _validate(args)
        elif args.command == "evaluate":
            status = _evaluate(args)
        elif args.command == "probe-api":
            status = _probe(args)
        elif args.command == "capture-api":
            status = _capture(args)
        else:
            parser.error(f"unknown command: {args.command}")
            return
    except EvaluationError as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
    raise SystemExit(status)
