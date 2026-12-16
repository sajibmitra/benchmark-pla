#!/usr/bin/env python3
"""Export Table XI two-product NCT/trie circuits that fit the current QPU.

Skips any realization whose qubit width exceeds ``--max-qubits`` (default 156,
Heron / ibm_kingston / ibm_fez capacity on Open Plan).
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from qiskit import qpy
from qiskit.qasm2 import dumps as qasm2_dumps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "circuits"))

from table_xi_two_product import TABLE_XI_NAMES, build_two_product  # noqa: E402


def export_one(out_dir: Path, benchmark: str, method: str, opt: int) -> dict:
    circuit, meta = build_two_product(benchmark, method, optimization_level=opt)
    stem = meta.name
    qpy_path = out_dir / f"{stem}.qpy"
    qasm_path = out_dir / f"{stem}.qasm"
    json_path = out_dir / f"{stem}.json"
    with qpy_path.open("wb") as stream:
        qpy.dump(circuit, stream)
    try:
        qasm_path.write_text(qasm2_dumps(circuit))
    except Exception as exc:  # pragma: no cover
        qasm_path.write_text(f"// OpenQASM export failed: {exc}\n")
    payload = asdict(meta)
    payload["files"] = {"qpy": qpy_path.name, "qasm": qasm_path.name, "json": json_path.name}
    json_path.write_text(json.dumps(payload, indent=2) + "\n")
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-qubits", type=int, default=156,
                        help="skip circuits wider than this (Heron Open Plan = 156)")
    parser.add_argument("--opt", type=int, default=2, choices=(0, 1, 2, 3))
    parser.add_argument("--out", type=Path, default=ROOT / "circuits" / "exported" / "table_xi_two_product")
    parser.add_argument("--benchmarks", nargs="+", choices=TABLE_XI_NAMES, default=list(TABLE_XI_NAMES))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    exported, skipped = [], []
    for benchmark in args.benchmarks:
        for method in ("nct", "trie"):
            _, meta = build_two_product(benchmark, method, optimization_level=args.opt)
            if meta.qubits > args.max_qubits:
                skipped.append({
                    "benchmark": benchmark,
                    "method": method,
                    "qubits": meta.qubits,
                    "max_qubits": args.max_qubits,
                    "reason": f"{meta.qubits} > {args.max_qubits} (beyond current Heron capacity)",
                    "operations": meta.operations,
                    "depth": meta.depth,
                })
                print(f"SKIP {benchmark}/{method}: {meta.qubits}q > {args.max_qubits}")
                continue
            payload = export_one(args.out, benchmark, method, args.opt)
            exported.append(payload)
            print(f"OK   {benchmark}/{method}: {meta.operations} ops / depth {meta.depth} / "
                  f"{meta.qubits}q")

    # Covers where both methods exported (usable for paired hardware compare)
    by_bench: dict[str, set[str]] = {}
    for row in exported:
        by_bench.setdefault(row["benchmark"], set()).add(row["method"])
    paired = sorted(b for b, methods in by_bench.items() if methods >= {"nct", "trie"})
    partial = sorted(b for b, methods in by_bench.items() if methods and methods < {"nct", "trie"})

    index = {
        "manuscript": "Table XI two-product companion (clean reversible Heron basis)",
        "max_qubits": args.max_qubits,
        "optimization_level": args.opt,
        "exported_count": len(exported),
        "skipped_count": len(skipped),
        "paired_benchmarks": paired,
        "partial_benchmarks": partial,
        "skipped": skipped,
        "exports": exported,
    }
    index_path = args.out / "index.json"
    index_path.write_text(json.dumps(index, indent=2) + "\n")
    skip_path = args.out / "skipped.json"
    skip_path.write_text(json.dumps(skipped, indent=2) + "\n")
    print(f"\nExported {len(exported)} circuits under {args.out}")
    print(f"Skipped {len(skipped)} oversized: {[s['benchmark']+'/'+s['method'] for s in skipped]}")
    print(f"Paired covers (NCT+trie): {len(paired)}")
    print(f"Wrote {index_path}")


if __name__ == "__main__":
    main()
