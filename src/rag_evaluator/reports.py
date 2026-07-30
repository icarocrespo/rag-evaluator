from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from .runner import EvaluationReport


def _markdown(report: EvaluationReport) -> str:
    lines = [
        "# RAG evaluation report",
        "",
        f"- Generated: `{report.generated_at}`",
        f"- Dataset SHA-256: `{report.dataset_hash}`",
        f"- Cases: {report.case_count}",
        f"- Observations: {report.observation_count}",
        "",
        "## Variant summary",
        "",
        "| Variant | Case coverage | Retrieval traces | Tenant leaks | Invalid evidence refs | Invalid entity refs | Invalid policy refs |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for variant, summary in report.variants.items():
        failures = summary["hardFailures"]
        trace_coverage = summary["metrics"].get(
            "availability.retrieval_trace", {"mean": 0.0}
        )["mean"]
        lines.append(
            f"| {variant} | {summary['coverage']:.1%} | {trace_coverage:.1%} | "
            f"{failures['tenantLeakageCases']} | {failures['invalidEvidenceReferences']} | "
            f"{failures['invalidEntityReferences']} | {failures['invalidPolicyReferences']} |"
        )

    for variant, summary in report.variants.items():
        lines.extend(
            [
                "",
                f"## {variant}",
                "",
                "| Metric | Mean | P50 | P95 | Coverage |",
                "|---|---:|---:|---:|---:|",
            ]
        )
        for name, values in summary["metrics"].items():
            lines.append(
                f"| {name} | {values['mean']:.4f} | {values['p50']:.4f} | "
                f"{values['p95']:.4f} | {values['coverage']:.1%} |"
            )

    if report.comparisons:
        lines.extend(["", "## Paired comparisons", ""])
        for name, comparison in report.comparisons.items():
            lines.append(f"### {name}")
            lines.append("")
            lines.append("| Metric | Mean difference | 95% CI | Paired cases |")
            lines.append("|---|---:|---:|---:|")
            for metric, values in comparison["metrics"].items():
                lines.append(
                    f"| {metric} | {values['meanDifference']:.4f} | "
                    f"[{values['ci95Low']:.4f}, {values['ci95High']:.4f}] | "
                    f"{values['pairedCases']} |"
                )
            lines.append("")

    if report.warnings:
        lines.extend(["", "## Warnings", ""])
        lines.extend(f"- {warning}" for warning in report.warnings)
    lines.append("")
    return "\n".join(lines)


def _flatten_per_case(report: EvaluationReport) -> tuple[list[str], list[dict[str, Any]]]:
    metric_names = sorted({name for score in report.per_case for name in score.metrics})
    rows: list[dict[str, Any]] = []
    for score in report.per_case:
        row: dict[str, Any] = {
            "case_id": score.case_id,
            "variant": score.variant,
            "tags": "|".join(score.tags),
        }
        row.update(score.metrics)
        rows.append(row)
    return ["case_id", "variant", "tags", *metric_names], rows


def write_report(report: EvaluationReport, output_dir: Path) -> tuple[Path, Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "report.json"
    markdown_path = output_dir / "summary.md"
    csv_path = output_dir / "per_case.csv"
    json_path.write_text(
        json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    markdown_path.write_text(_markdown(report), encoding="utf-8")
    fieldnames, rows = _flatten_per_case(report)
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return json_path, markdown_path, csv_path
