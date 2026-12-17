#!/usr/bin/env python3
"""Estimate unrouted / routed metrics for two-product or full-cover circuits.

Transpile against a live backend is classical (0 QPU minutes) when credentials exist.
The default scope is the two-product pair used by Table XII.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "circuits"))
sys.path.insert(0, str(ROOT / "scripts"))

from load_env import load_dotenv  # noqa: E402
from study_io import isa_metrics  # noqa: E402
from full_cover import (  # noqa: E402
    FULL_COVER_NAMES,
    attach_input_and_measure as attach_full_cover,
    build_full_cover,
    logical_width as full_cover_width,
)
from table_xi_two_product import (  # noqa: E402
    TWO_PRODUCT_NAMES,
    attach_input_and_measure,
    build_two_product,
    logical_width as two_product_width,
)

COVER_NAMES = FULL_COVER_NAMES
assert COVER_NAMES == TWO_PRODUCT_NAMES


def build_unitary(scope: str, benchmark: str, method: str, opt: int):
    if scope == "full":
        return build_full_cover(benchmark, method, optimization_level=opt)
    return build_two_product(benchmark, method, optimization_level=opt)


def width_of(scope: str, benchmark: str, method: str) -> int:
    if scope == "full":
        return full_cover_width(benchmark, method)
    return two_product_width(benchmark, method)


def attach(scope: str, unitary, meta):
    attach_fn = attach_full_cover if scope == "full" else attach_input_and_measure
    return attach_fn(
        unitary, n_inputs=meta.n_inputs, n_outputs=meta.n_outputs, input_bits=0,
    )


def main():
    load_dotenv()
    import os

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark", choices=COVER_NAMES, default="misex1")
    parser.add_argument("--method", choices=("nct", "trie", "both"), default="both")
    parser.add_argument(
        "--scope",
        choices=("two_product", "full"),
        default="two_product",
        help="two_product = one pair (default); full = every product",
    )
    parser.add_argument("--backend", default=os.environ.get("IBM_QUANTUM_BACKEND") or None)
    parser.add_argument(
        "--instance",
        default=os.environ.get("IBM_QUANTUM_CRN")
        or os.environ.get("IBM_QUANTUM_INSTANCE_NAME")
        or None,
    )
    parser.add_argument("--opt", type=int, default=2)
    args = parser.parse_args()

    methods = ("nct", "trie") if args.method == "both" else (args.method,)
    limit = int(os.environ.get("IBM_QUANTUM_MAX_QUBITS", "156"))
    rows = []
    measured_list = []
    for method in methods:
        width = width_of(args.scope, args.benchmark, method)
        if width > limit:
            print(f"Skip {args.benchmark}/{method}: {width} logical qubits > {limit}")
            continue
        unitary, meta = build_unitary(args.scope, args.benchmark, method, args.opt)
        measured = attach(args.scope, unitary, meta)
        row = {
            "benchmark": args.benchmark,
            "scope": args.scope,
            "method": method,
            "name": meta.name,
            "unrouted_ops": meta.operations,
            "unrouted_depth": meta.depth,
            "qubits": meta.qubits,
            "gate_counts": meta.gate_counts,
            "shared_prefix": getattr(meta, "shared_prefix", ""),
            "rank_1": getattr(meta, "rank_1", ""),
            "rank_2": getattr(meta, "rank_2", ""),
        }
        rows.append(row)
        measured_list.append((measured, row))
        print(f"{args.benchmark}/{args.scope}/{method}: unrouted {meta.operations} ops / "
              f"depth {meta.depth} / {meta.qubits}q")

    if not rows:
        raise SystemExit(f"No {args.scope} realization of {args.benchmark} fits {limit} qubits.")

    try:
        from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
        from qiskit_ibm_runtime import QiskitRuntimeService
    except ImportError:
        print("qiskit-ibm-runtime not available; skipped routed estimate")
    else:
        try:
            kwargs = {}
            if args.instance:
                kwargs["instance"] = args.instance
            service = QiskitRuntimeService(**kwargs)
            if args.backend:
                backend = service.backend(args.backend)
            else:
                names = {b.name for b in service.backends(operational=True, simulator=False)}
                backend = None
                for cand in ("ibm_kingston", "ibm_fez", "ibm_marrakesh", "ibm_torino"):
                    if cand in names:
                        backend = service.backend(cand)
                        break
                if backend is None:
                    backend = service.least_busy(operational=True, simulator=False)
            print(f"\nRouting against {backend.name} (classical; no QPU charge)...")
            pm = generate_preset_pass_manager(
                backend=backend, optimization_level=args.opt, seed_transpiler=42,
            )
            for measured, row in measured_list:
                isa = pm.run(measured)
                routed = isa_metrics(isa)
                row["backend"] = backend.name
                row["isa_ops"] = routed["ops"]
                row["isa_depth"] = routed["depth"]
                row["isa_qubits"] = routed["qubits"]
                row["isa_max_physical_index"] = routed["max_physical_index"]
                row["backend_qubits"] = routed["backend_qubits"]
                print(
                    f"  {row['method']}: ISA {routed['ops']} ops / depth {routed['depth']} / "
                    f"{routed['qubits']} qubits / max physical qubit {routed['max_physical_index']}"
                )
        except Exception as exc:
            print(f"\nCould not reach IBM Quantum for routed estimate: {exc}")

    print(
        "\nOpen Plan: run one cover at a time with "
        "`python scripts/run_ibm_hardware.py --benchmark NAME --method both --shots 256`.\n"
        "Default scope is the two-product pair. Use `--scope full` for a full cover.\n"
        "Start with rd53 / misex1 / f51m. Queue wait is free.\n"
    )

    out = ROOT / "results" / "budget_estimate.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, indent=2) + "\n")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
