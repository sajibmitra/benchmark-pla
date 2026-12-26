#!/usr/bin/env python3
"""Run the Table XIX two-product jobs for NCT, Hong, and prefix sharing.

Each fitting cover is submitted on ibm_kingston with 256 shots and the
all-zero input. e64 is skipped because the NCT and Hong widths exceed 156
qubits. The script stops before a submission when fewer than 25 Open Plan
seconds remain.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from load_env import load_dotenv  # noqa: E402

PYTHON = sys.executable
RUNNER = ROOT / "scripts" / "run_ibm_hardware.py"
JOBS = ROOT / "results" / "jobs"
LOG = ROOT / "results" / "study" / "table_xix_20261226.log"
COVERS = (
    "rd53", "misex1", "f51m", "dk17", "apla", "apex3", "alu4", "b2", "table3",
    "duke2", "apex1", "ibm", "ryy6", "misex3c", "pdc", "table5", "b3", "cordic",
    "chkn",
)
METHODS = ("nct", "hong", "trie")
RESERVE_SECONDS = 25


def usage_remaining() -> int:
    from qiskit_ibm_runtime import QiskitRuntimeService

    service = QiskitRuntimeService(
        channel="ibm_quantum_platform",
        token=os.environ.get("IBM_QUANTUM_TOKEN"),
        instance=os.environ.get("IBM_QUANTUM_CRN") or os.environ.get("IBM_QUANTUM_INSTANCE_NAME"),
    )
    usage = service.usage()
    return int(usage.get("usage_remaining_seconds") or 0)


def already_done(benchmark: str, method: str) -> Path | None:
    newest = None
    for path in JOBS.glob("job_*.json"):
        if path.name.startswith("job_transpile_"):
            continue
        report = json.loads(path.read_text())
        if (
            report.get("benchmark") == benchmark
            and report.get("method") == method
            and report.get("scope", "two_product") == "two_product"
            and report.get("backend") == "ibm_kingston"
            and report.get("shots") == 256
            and report.get("input_bits") == 0
            and not report.get("dry_run")
            and not report.get("transpile_only")
            and str(report.get("timestamp_utc", "")).startswith("20261226")
            and report.get("counts")
        ):
            if newest is None or report["timestamp_utc"] > newest[0]:
                newest = (report["timestamp_utc"], path)
    return None if newest is None else newest[1]


def log(message: str) -> None:
    print(message, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as stream:
        stream.write(message + "\n")


def main() -> None:
    load_dotenv()
    for benchmark in COVERS:
        for method in METHODS:
            done = already_done(benchmark, method)
            if done is not None:
                log(f"skip {benchmark} {method} {done.name}")
                continue
            remaining = usage_remaining()
            log(f"remaining_seconds {remaining} before {benchmark} {method}")
            if remaining < RESERVE_SECONDS:
                raise SystemExit(
                    f"stop before {benchmark}/{method}: {remaining}s remain"
                )
            proc = subprocess.run(
                [
                    PYTHON, str(RUNNER),
                    "--benchmark", benchmark,
                    "--method", method,
                    "--shots", "256",
                    "--backend", "ibm_kingston",
                ],
                cwd=ROOT,
                check=False,
            )
            if proc.returncode != 0:
                raise SystemExit(f"{benchmark}/{method} failed with {proc.returncode}")
            done = already_done(benchmark, method)
            if done is None:
                raise SystemExit(f"{benchmark}/{method} finished without a saved job")
            log(f"done {benchmark} {method} {done.name}")
    log("DONE")


if __name__ == "__main__":
    main()
