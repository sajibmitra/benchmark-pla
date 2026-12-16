#!/usr/bin/env python3
"""Rebuild comparative-study CSV/Markdown from saved job JSON (no QPU time)."""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys_path_scripts = ROOT / "scripts"

import sys

sys.path.insert(0, str(sys_path_scripts))

from study_io import (  # noqa: E402
    PAIR_COLUMNS,
    STUDY_COLUMNS,
    ensure_dirs,
    job_row_from_report,
    pair_row_from_reports,
)


def load_jobs(jobs_dir: Path) -> list[dict]:
    reports = []
    if not jobs_dir.is_dir():
        return reports
    for path in sorted(jobs_dir.glob("job_*.json")):
        reports.append(json.loads(path.read_text()))
    return reports


def write_csv(path: Path, fieldnames: tuple[str, ...], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def pair_key(report: dict) -> tuple:
    return (
        report.get("benchmark"),
        report.get("backend"),
        report.get("shots"),
        report.get("input_bits"),
        report.get("timestamp_utc"),
        report.get("dry_run"),
        report.get("transpile_only"),
    )


def rebuild_pairs(reports: list[dict]) -> list[dict]:
    buckets: dict[tuple, dict[str, dict]] = defaultdict(dict)
    for report in reports:
        method = report.get("method")
        if method not in ("nct", "trie"):
            continue
        buckets[pair_key(report)][method] = report
    rows = []
    for items in buckets.values():
        if "nct" in items and "trie" in items:
            rows.append(pair_row_from_reports(items["nct"], items["trie"]))
    return rows


def report_scope(report: dict) -> str:
    return "full" if report.get("scope") == "full" else "two_product"


def write_markdown(path: Path, study_rows: list[dict], pair_rows: list[dict], title: str) -> None:
    lines = [
        f"# {title}",
        "",
        f"Jobs: **{len(study_rows)}**  |  Paired NCT/trie comparisons: **{len(pair_rows)}**",
        "",
        "## Per-method jobs",
        "",
        "| benchmark | method | backend | shots | match | unrouted G/D/Q | ISA G/D/Q | job_id |",
        "| --- | --- | --- | ---: | --- | --- | --- | --- |",
    ]
    for row in study_rows:
        lines.append(
            f"| {row.get('benchmark')} | {row.get('method')} | {row.get('backend')} | "
            f"{row.get('shots')} | {row.get('match_expected')} | "
            f"{row.get('unrouted_g')}/{row.get('unrouted_d')}/{row.get('unrouted_q')} | "
            f"{row.get('isa_g')}/{row.get('isa_d')}/{row.get('isa_q')} | "
            f"{row.get('job_id') or '—'} |"
        )
    lines.extend([
        "",
        "## Paired NCT vs trie",
        "",
        "| benchmark | ΔG (trie-nct) | ΔD | ΔQ | nct match | trie match |",
        "| --- | ---: | ---: | ---: | --- | --- |",
    ])
    for row in pair_rows:
        lines.append(
            f"| {row.get('benchmark')} | {row.get('delta_unrouted_g')} | "
            f"{row.get('delta_unrouted_d')} | {row.get('delta_unrouted_q')} | "
            f"{row.get('nct_match')} | {row.get('trie_match')} |"
        )
    lines.append("")
    path.write_text("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    paths = ensure_dirs(args.results)
    reports = load_jobs(paths["jobs"])
    groups = {
        "two_product": (
            "table_xi_two_product",
            "Table XII two-product study summary",
            [r for r in reports if report_scope(r) == "two_product"],
        ),
        "full": (
            "full_cover",
            "Full-cover study summary",
            [r for r in reports if report_scope(r) == "full"],
        ),
    }
    for stem, title, scoped in groups.values():
        study_rows = [job_row_from_report(r) for r in scoped]
        pair_rows = rebuild_pairs(scoped)
        study_csv = paths["study"] / f"{stem}_study.csv"
        pairs_csv = paths["study"] / f"{stem}_pairs.csv"
        md = paths["study"] / f"{stem}_summary.md"
        write_csv(study_csv, STUDY_COLUMNS, study_rows)
        write_csv(pairs_csv, PAIR_COLUMNS, pair_rows)
        write_markdown(md, study_rows, pair_rows, title)
        print(f"Rebuilt {study_csv} ({len(study_rows)} rows)")
        print(f"Rebuilt {pairs_csv} ({len(pair_rows)} rows)")
        print(f"Wrote {md}")


if __name__ == "__main__":
    main()
