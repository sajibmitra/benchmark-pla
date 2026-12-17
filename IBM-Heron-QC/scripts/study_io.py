"""Append-only JSON/CSV writers for two-product and full-cover Heron studies."""

from __future__ import annotations

import csv
import json
from pathlib import Path

STUDY_COLUMNS = (
    "timestamp_utc",
    "benchmark",
    "method",
    "backend",
    "job_id",
    "shots",
    "input_bits",
    "input_bits_bin",
    "expected_output_bits",
    "expected_output_bin",
    "mode_output_bin",
    "match_expected",
    "unrouted_g",
    "unrouted_d",
    "unrouted_q",
    "isa_g",
    "isa_d",
    "isa_q",
    "rz",
    "sx",
    "cz",
    "x",
    "shared_prefix",
    "rank_1",
    "rank_2",
    "pattern_1",
    "pattern_2",
    "dry_run",
    "transpile_only",
)

PAIR_COLUMNS = (
    "timestamp_utc",
    "benchmark",
    "backend",
    "shots",
    "input_bits",
    "input_bits_bin",
    "expected_output_bin",
    "nct_job_id",
    "trie_job_id",
    "nct_mode_output_bin",
    "trie_mode_output_bin",
    "nct_match",
    "trie_match",
    "nct_unrouted_g",
    "trie_unrouted_g",
    "delta_unrouted_g",
    "nct_unrouted_d",
    "trie_unrouted_d",
    "delta_unrouted_d",
    "nct_unrouted_q",
    "trie_unrouted_q",
    "delta_unrouted_q",
    "nct_isa_g",
    "trie_isa_g",
    "delta_isa_g",
    "nct_isa_d",
    "trie_isa_d",
    "delta_isa_d",
    "nct_isa_q",
    "trie_isa_q",
    "delta_isa_q",
    "shared_prefix",
    "rank_1",
    "rank_2",
    "dry_run",
    "transpile_only",
)


def ensure_dirs(results_root: Path) -> dict[str, Path]:
    paths = {
        "root": results_root,
        "jobs": results_root / "jobs",
        "comparisons": results_root / "comparisons",
        "study": results_root / "study",
    }
    for path in paths.values():
        path.mkdir(parents=True, exist_ok=True)
    return paths


def _append_csv(path: Path, fieldnames: tuple[str, ...], row: dict) -> None:
    write_header = not path.is_file() or path.stat().st_size == 0
    with path.open("a", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames, extrasaction="ignore")
        if write_header:
            writer.writeheader()
        writer.writerow({key: row.get(key, "") for key in fieldnames})


def isa_metrics(circuit) -> dict:
    """Routed metrics of the circuit that is actually submitted.

    ``circuit.num_qubits`` after a backend pass manager is the processor
    register width, 156 on Heron. IBM Quantum draws the mapped circuit on the
    physical wires that carry operations, so the reported width is the number
    of those active wires. ``max_physical_index`` is the highest wire label.
    """
    used = set()
    for instruction in circuit.data:
        for qubit in instruction.qubits:
            used.add(circuit.find_bit(qubit).index)
    ordered = sorted(used)
    return {
        "ops": circuit.size(),
        "depth": circuit.depth(),
        "qubits": len(ordered),
        "max_physical_index": ordered[-1] if ordered else -1,
        "backend_qubits": circuit.num_qubits,
    }


def job_row_from_report(report: dict) -> dict:
    gates = report.get("gate_counts") or {}
    unrouted = report.get("unrouted") or {}
    isa = report.get("isa") or {}
    return {
        "timestamp_utc": report.get("timestamp_utc", ""),
        "benchmark": report.get("benchmark", ""),
        "method": report.get("method", ""),
        "backend": report.get("backend", ""),
        "job_id": report.get("job_id", ""),
        "shots": report.get("shots", ""),
        "input_bits": report.get("input_bits", ""),
        "input_bits_bin": report.get("input_bits_bin", ""),
        "expected_output_bits": report.get("expected_output_bits", ""),
        "expected_output_bin": report.get("expected_output_bin", ""),
        "mode_output_bin": report.get("mode_output_bin", ""),
        "match_expected": report.get("match_expected", ""),
        "unrouted_g": unrouted.get("ops", ""),
        "unrouted_d": unrouted.get("depth", ""),
        "unrouted_q": unrouted.get("qubits", ""),
        "isa_g": isa.get("ops", ""),
        "isa_d": isa.get("depth", ""),
        "isa_q": isa.get("qubits", ""),
        "rz": gates.get("rz", ""),
        "sx": gates.get("sx", ""),
        "cz": gates.get("cz", ""),
        "x": gates.get("x", ""),
        "shared_prefix": report.get("shared_prefix", ""),
        "rank_1": report.get("rank_1", ""),
        "rank_2": report.get("rank_2", ""),
        "pattern_1": report.get("pattern_1", ""),
        "pattern_2": report.get("pattern_2", ""),
        "dry_run": report.get("dry_run", False),
        "transpile_only": report.get("transpile_only", False),
    }


def pair_row_from_reports(nct: dict, trie: dict) -> dict:
    def u(report, key):
        return (report.get("unrouted") or {}).get(key, 0) or 0

    def i(report, key):
        return (report.get("isa") or {}).get(key, 0) or 0

    return {
        "timestamp_utc": trie.get("timestamp_utc") or nct.get("timestamp_utc", ""),
        "benchmark": nct.get("benchmark", ""),
        "backend": nct.get("backend", ""),
        "shots": nct.get("shots", ""),
        "input_bits": nct.get("input_bits", ""),
        "input_bits_bin": nct.get("input_bits_bin", ""),
        "expected_output_bin": nct.get("expected_output_bin", ""),
        "nct_job_id": nct.get("job_id", ""),
        "trie_job_id": trie.get("job_id", ""),
        "nct_mode_output_bin": nct.get("mode_output_bin", ""),
        "trie_mode_output_bin": trie.get("mode_output_bin", ""),
        "nct_match": nct.get("match_expected", ""),
        "trie_match": trie.get("match_expected", ""),
        "nct_unrouted_g": u(nct, "ops"),
        "trie_unrouted_g": u(trie, "ops"),
        "delta_unrouted_g": u(trie, "ops") - u(nct, "ops"),
        "nct_unrouted_d": u(nct, "depth"),
        "trie_unrouted_d": u(trie, "depth"),
        "delta_unrouted_d": u(trie, "depth") - u(nct, "depth"),
        "nct_unrouted_q": u(nct, "qubits"),
        "trie_unrouted_q": u(trie, "qubits"),
        "delta_unrouted_q": u(trie, "qubits") - u(nct, "qubits"),
        "nct_isa_g": i(nct, "ops"),
        "trie_isa_g": i(trie, "ops"),
        "delta_isa_g": i(trie, "ops") - i(nct, "ops"),
        "nct_isa_d": i(nct, "depth"),
        "trie_isa_d": i(trie, "depth"),
        "delta_isa_d": i(trie, "depth") - i(nct, "depth"),
        "nct_isa_q": i(nct, "qubits"),
        "trie_isa_q": i(trie, "qubits"),
        "delta_isa_q": i(trie, "qubits") - i(nct, "qubits"),
        "shared_prefix": nct.get("shared_prefix", ""),
        "rank_1": nct.get("rank_1", ""),
        "rank_2": nct.get("rank_2", ""),
        "dry_run": nct.get("dry_run", False),
        "transpile_only": nct.get("transpile_only", False),
    }


def _study_stem(report: dict) -> str:
    return "full_cover" if report.get("scope") == "full" else "table_xi_two_product"


def save_job_report(results_root: Path, report: dict) -> Path:
    paths = ensure_dirs(results_root)
    job_id = report.get("job_id") or f"transpile_{report.get('benchmark')}_{report.get('method')}_{report.get('timestamp_utc')}"
    path = paths["jobs"] / f"job_{job_id}.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    _append_csv(paths["study"] / f"{_study_stem(report)}_study.csv", STUDY_COLUMNS, job_row_from_report(report))
    return path


def save_comparison(results_root: Path, nct: dict, trie: dict, stamp: str) -> Path:
    paths = ensure_dirs(results_root)
    benchmark = nct.get("benchmark", "unknown")
    payload = {
        "timestamp_utc": stamp,
        "benchmark": benchmark,
        "nct": nct,
        "trie": trie,
        "deltas": {
            "unrouted_g": (trie.get("unrouted") or {}).get("ops", 0) - (nct.get("unrouted") or {}).get("ops", 0),
            "unrouted_d": (trie.get("unrouted") or {}).get("depth", 0) - (nct.get("unrouted") or {}).get("depth", 0),
            "unrouted_q": (trie.get("unrouted") or {}).get("qubits", 0) - (nct.get("unrouted") or {}).get("qubits", 0),
            "isa_g": (trie.get("isa") or {}).get("ops", 0) - (nct.get("isa") or {}).get("ops", 0),
            "isa_d": (trie.get("isa") or {}).get("depth", 0) - (nct.get("isa") or {}).get("depth", 0),
            "isa_q": (trie.get("isa") or {}).get("qubits", 0) - (nct.get("isa") or {}).get("qubits", 0),
        },
    }
    scope = nct.get("scope") or trie.get("scope") or "two_product"
    stem = "full_cover" if scope == "full" else "table_xi_two_product"
    path = paths["comparisons"] / f"{stem}_{benchmark}_{stamp}.json"
    path.write_text(json.dumps(payload, indent=2) + "\n")
    _append_csv(paths["study"] / f"{stem}_pairs.csv", PAIR_COLUMNS, pair_row_from_reports(nct, trie))
    return path
