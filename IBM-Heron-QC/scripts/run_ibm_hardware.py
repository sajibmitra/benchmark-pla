#!/usr/bin/env python3
"""Submit Table XI two-product NCT vs UMG/UNG trie circuits to IBM Open Plan.

Primary workflow (one cover at a time)::

    python scripts/run_ibm_hardware.py --benchmark misex1 --method both --shots 256
    python scripts/run_ibm_hardware.py --benchmark rd53 --method both --shots 256

Legacy aliases (deprecated)::

    --circuit two_product  ->  --benchmark misex1 --method trie
    --circuit fig5         ->  full misex1 Fig. 5 trie (expensive; not Table XI two-product)

Prerequisites: save Open Plan credentials with ``scripts/save_account.py``.
Queue wait is free; only QPU execution burns the ~10 free minutes.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "circuits"))
sys.path.insert(0, str(ROOT / "scripts"))

from load_env import load_dotenv  # noqa: E402
from study_io import save_comparison, save_job_report  # noqa: E402
from table_xi_two_product import (  # noqa: E402
    TABLE_XI_NAMES,
    attach_input_and_measure,
    build_two_product,
    expected_output,
    load_two_product,
)


def parse_input_bits(text: str, n_inputs: int) -> int:
    text = text.strip().lower().replace("_", "")
    if text.startswith("0b"):
        value = int(text, 2)
    elif text.startswith("0x"):
        value = int(text, 16)
    elif set(text) <= {"0", "1"} and len(text) == n_inputs:
        value = int(text, 2)
    else:
        value = int(text, 0)
    if value < 0 or value >= (1 << n_inputs):
        raise ValueError(f"input_bits {value} out of range for {n_inputs} inputs")
    return value


def pick_backend(service, name: str | None):
    if name:
        return service.backend(name)
    preferred = ("ibm_kingston", "ibm_fez", "ibm_marrakesh", "ibm_torino")
    available = {b.name: b for b in service.backends(operational=True, simulator=False)}
    for cand in preferred:
        if cand in available:
            return available[cand]
    return service.least_busy(operational=True, simulator=False)


def get_counts(result0):
    data = result0.data
    for attr in ("c", "meas", "measure"):
        if hasattr(data, attr):
            return getattr(data, attr).get_counts()
    for name in data:
        try:
            return data[name].get_counts()
        except Exception:
            continue
    raise RuntimeError(f"Could not extract counts from result data fields: {list(data)}")


def build_measured_table_xi(benchmark: str, method: str, input_bits: int, opt: int):
    unitary, meta = build_two_product(benchmark, method, optimization_level=opt)
    expected = expected_output(benchmark, input_bits)
    measured = attach_input_and_measure(
        unitary,
        n_inputs=meta.n_inputs,
        n_outputs=meta.n_outputs,
        input_bits=input_bits,
    )
    return measured, meta, expected


def build_measured_fig5(input_bits: int, opt: int):
    from misex1_fig5 import (  # local import keeps Table XI path light
        attach_input_and_measure as attach,
        build_logical_schedule,
        compile_fig5,
        expected_outputs,
    )

    unitary, meta = compile_fig5(optimization_level=opt)
    products = build_logical_schedule()["products"]
    expected = expected_outputs(products, meta.n_inputs, meta.n_outputs, input_bits)
    measured = attach(
        unitary,
        n_inputs=meta.n_inputs,
        n_outputs=meta.n_outputs,
        input_bits=input_bits,
    )
    return measured, meta, expected


def run_one(
    *,
    benchmark: str,
    method: str,
    input_bits: int,
    shots: int,
    backend,
    opt: int,
    dry_run: bool,
    transpile_only: bool,
    stamp: str,
    sampler_cls,
    pm,
) -> dict:
    if method == "fig5":
        measured, meta, expected = build_measured_fig5(input_bits, opt)
        report_benchmark = "misex1"
        report_method = "fig5_trie"
        gate_counts = getattr(meta, "gate_counts", {})
        shared_prefix = ""
        rank_1 = rank_2 = ""
        pattern_1 = pattern_2 = ""
        n_out = meta.n_outputs
        n_in = meta.n_inputs
    else:
        measured, meta, expected = build_measured_table_xi(benchmark, method, input_bits, opt)
        report_benchmark = benchmark
        report_method = method
        gate_counts = meta.gate_counts
        shared_prefix = meta.shared_prefix
        rank_1, rank_2 = meta.rank_1, meta.rank_2
        pattern_1, pattern_2 = meta.pattern_1, meta.pattern_2
        n_out = meta.n_outputs
        n_in = meta.n_inputs

    # Open Plan Heron targets (ibm_kingston / ibm_fez) have 156 programmable qubits.
    max_qubits = int(__import__("os").environ.get("IBM_QUANTUM_MAX_QUBITS", "156"))
    if meta.qubits > max_qubits:
        raise SystemExit(
            f"Skip {report_benchmark}/{report_method}: {meta.qubits} qubits > "
            f"{max_qubits} (beyond current backend capacity). "
            f"Export with scripts/export_table_xi_circuits.py to see the skip list."
        )

    print(f"circuit={getattr(meta, 'name', report_method)}  "
          f"qubits={meta.qubits}  ops={meta.operations}  depth={meta.depth}")
    print(f"backend={backend.name}  method={report_method}  "
          f"input={format(input_bits, f'0{n_in}b')}  "
          f"expected_y={format(expected, f'0{n_out}b')}  shots={shots}")

    isa = pm.run(measured)
    print(f"ISA after routing: ops={isa.size()}  depth={isa.depth()}  qubits={isa.num_qubits}")

    report = {
        "timestamp_utc": stamp,
        "benchmark": report_benchmark,
        "method": report_method,
        "circuit": getattr(meta, "name", report_method),
        "manuscript_ref": getattr(meta, "manuscript_ref", ""),
        "backend": backend.name,
        "input_bits": input_bits,
        "input_bits_bin": format(input_bits, f"0{n_in}b"),
        "expected_output_bits": expected,
        "expected_output_bin": format(expected, f"0{n_out}b"),
        "shots": shots,
        "gate_counts": gate_counts,
        "unrouted": {"ops": meta.operations, "depth": meta.depth, "qubits": meta.qubits},
        "isa": {"ops": isa.size(), "depth": isa.depth(), "qubits": isa.num_qubits},
        "shared_prefix": shared_prefix,
        "rank_1": rank_1,
        "rank_2": rank_2,
        "pattern_1": pattern_1,
        "pattern_2": pattern_2,
        "dry_run": dry_run,
        "transpile_only": transpile_only,
    }

    if transpile_only:
        path = save_job_report(ROOT / "results", report)
        print(f"Wrote {path} (no job submitted)")
        return report

    sampler = sampler_cls(mode=backend)
    run_kwargs = {"shots": shots}
    try:
        job = sampler.run([isa], dry_run=dry_run, **run_kwargs)
    except TypeError:
        if dry_run:
            print("This runtime build does not accept dry_run=; aborting to avoid QPU charge.")
            raise SystemExit(2)
        job = sampler.run([isa], **run_kwargs)

    print(f"job_id={job.job_id()}  status={job.status()}")
    report["job_id"] = job.job_id()
    try:
        usage = getattr(job, "usage", None)
        if callable(usage):
            usage = usage()
        if usage is not None:
            report["usage"] = str(usage)
    except Exception:
        pass

    result = job.result()
    counts = get_counts(result[0])
    report["counts"] = counts
    mode = max(counts, key=counts.get)
    mode_norm = mode.replace(" ", "")[-n_out:].zfill(n_out)
    report["mode_output_bin"] = mode_norm
    report["match_expected"] = mode_norm == format(expected, f"0{n_out}b")
    path = save_job_report(ROOT / "results", report)
    print(f"mode={mode_norm}  match_expected={report['match_expected']}")
    print(f"Wrote {path}")
    return report


def main():
    load_dotenv()
    import os

    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--benchmark",
        choices=TABLE_XI_NAMES,
        default=None,
        help="Table XI MCNC cover (two-product NCT/trie). Default: misex1 when using --method",
    )
    parser.add_argument(
        "--method",
        choices=("nct", "trie", "both"),
        default=None,
        help="Realization to run (default: both when --benchmark is set)",
    )
    parser.add_argument(
        "--circuit",
        choices=("two_product", "fig5"),
        default=None,
        help="Deprecated alias: two_product=misex1 trie; fig5=full misex1 Fig.5",
    )
    parser.add_argument("--input-bits", default="0",
                        help="classical input pattern (int, 0b..., or binary string)")
    parser.add_argument("--shots", type=int, default=256)
    parser.add_argument(
        "--backend",
        default=os.environ.get("IBM_QUANTUM_BACKEND") or None,
        help="e.g. ibm_kingston (default: .env IBM_QUANTUM_BACKEND / preferred Heron)",
    )
    parser.add_argument(
        "--instance",
        default=os.environ.get("IBM_QUANTUM_CRN")
        or os.environ.get("IBM_QUANTUM_INSTANCE_NAME")
        or None,
        help="Open instance CRN or name (default: .env IBM_QUANTUM_CRN)",
    )
    parser.add_argument("--opt", type=int, default=2, choices=(0, 1, 2, 3))
    parser.add_argument("--dry-run", action="store_true",
                        help="Sampler dry_run when supported (no QPU charge)")
    parser.add_argument("--transpile-only", action="store_true",
                        help="transpile to backend ISA and write metrics; do not submit")
    args = parser.parse_args()

    # Resolve legacy / default modes
    if args.circuit == "fig5":
        benchmark = "misex1"
        methods = ["fig5"]
    elif args.benchmark or args.method:
        benchmark = args.benchmark or "misex1"
        method = args.method or "both"
        methods = ["nct", "trie"] if method == "both" else [method]
    elif args.circuit == "two_product":
        benchmark = "misex1"
        methods = ["trie"]
        print("NOTE: --circuit two_product is deprecated; "
              "use --benchmark misex1 --method trie|both")
    else:
        # Primary default: Table XI misex1 both methods
        benchmark = "misex1"
        methods = ["nct", "trie"]

    info = None
    if methods != ["fig5"]:
        info = load_two_product(benchmark)
        n_inputs = info["n"]
    else:
        n_inputs = 8
    input_bits = parse_input_bits(args.input_bits, n_inputs)

    from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
    from qiskit_ibm_runtime import QiskitRuntimeService

    try:
        from qiskit_ibm_runtime import SamplerV2 as Sampler
    except ImportError:  # pragma: no cover
        from qiskit_ibm_runtime import Sampler

    service_kwargs = {}
    if args.instance:
        service_kwargs["instance"] = args.instance
    service = QiskitRuntimeService(**service_kwargs)
    backend = pick_backend(service, args.backend)
    pm = generate_preset_pass_manager(
        backend=backend, optimization_level=args.opt, seed_transpiler=42,
    )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    reports = []
    for method in methods:
        report = run_one(
            benchmark=benchmark,
            method=method,
            input_bits=input_bits,
            shots=args.shots,
            backend=backend,
            opt=args.opt,
            dry_run=args.dry_run,
            transpile_only=args.transpile_only,
            stamp=stamp,
            sampler_cls=Sampler,
            pm=pm,
        )
        reports.append(report)

    if len(reports) == 2 and {r["method"] for r in reports} == {"nct", "trie"}:
        by_method = {r["method"]: r for r in reports}
        path = save_comparison(ROOT / "results", by_method["nct"], by_method["trie"], stamp)
        print(f"Wrote comparison {path}")

    print("Queue wait does not consume Open Plan minutes; only QPU execution time does.")


if __name__ == "__main__":
    main()
