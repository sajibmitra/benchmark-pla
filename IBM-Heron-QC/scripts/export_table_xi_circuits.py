#!/usr/bin/env python3
"""Export two-product and/or full-cover NCT/trie circuits that fit the current QPU.

Skips any realization whose qubit width exceeds ``--max-qubits`` (default 156,
Heron / ibm_kingston / ibm_fez capacity on Open Plan). The default scope is
the two-product realization of every cover.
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

from full_cover import FULL_COVER_NAMES, build_full_cover, logical_width as full_cover_width  # noqa: E402
from table_xi_two_product import (  # noqa: E402
    TWO_PRODUCT_NAMES,
    build_two_product,
    logical_width as two_product_width,
)

COVER_NAMES = FULL_COVER_NAMES
assert COVER_NAMES == TWO_PRODUCT_NAMES


def builders(scope: str):
    if scope == "full":
        return build_full_cover, full_cover_width, "full_cover"
    return build_two_product, two_product_width, "table_xi_two_product"


def export_one(out_dir: Path, scope: str, benchmark: str, method: str, opt: int) -> dict:
    build, _, _ = builders(scope)
    circuit, meta = build(benchmark, method, optimization_level=opt)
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
    payload["scope"] = scope
    payload["files"] = {"qpy": qpy_path.name, "qasm": qasm_path.name, "json": json_path.name}
    json_path.write_text(json.dumps(payload, indent=2) + "\n")
    return payload


def export_scope(scope: str, benchmarks: list[str], max_qubits: int, opt: int, out_dir: Path) -> None:
    _, width_of, _ = builders(scope)
    out_dir.mkdir(parents=True, exist_ok=True)
    exported, skipped = [], []
    for benchmark in benchmarks:
        for method in ("nct", "trie"):
            width = width_of(benchmark, method)
            if width > max_qubits:
                skipped.append({
                    "benchmark": benchmark,
                    "scope": scope,
                    "method": method,
                    "qubits": width,
                    "max_qubits": max_qubits,
                    "reason": f"{width} > {max_qubits} (beyond current Heron capacity)",
                })
                print(f"SKIP {scope}/{benchmark}/{method}: {width}q > {max_qubits}")
                continue
            payload = export_one(out_dir, scope, benchmark, method, opt)
            exported.append(payload)
            print(f"OK   {scope}/{benchmark}/{method}: {payload['operations']} ops / "
                  f"depth {payload['depth']} / {payload['qubits']}q")

    by_bench: dict[str, set[str]] = {}
    for row in exported:
        by_bench.setdefault(row["benchmark"], set()).add(row["method"])
    paired = sorted(b for b, methods in by_bench.items() if methods >= {"nct", "trie"})
    partial = sorted(b for b, methods in by_bench.items() if methods and methods < {"nct", "trie"})

    manuscript = (
        "Table XII two-product Heron hardware realization"
        if scope == "two_product"
        else "Full-cover Prefix-Cube / NCT Heron circuit"
    )
    index = {
        "manuscript": manuscript,
        "scope": scope,
        "max_qubits": max_qubits,
        "optimization_level": opt,
        "exported_count": len(exported),
        "skipped_count": len(skipped),
        "paired_benchmarks": paired,
        "partial_benchmarks": partial,
        "skipped": skipped,
        "exports": exported,
    }
    index_path = out_dir / "index.json"
    index_path.write_text(json.dumps(index, indent=2) + "\n")
    skip_path = out_dir / "skipped.json"
    skip_path.write_text(json.dumps(skipped, indent=2) + "\n")
    print(f"\nExported {len(exported)} {scope} circuits under {out_dir}")
    print(f"Skipped {len(skipped)} oversized: {[s['benchmark']+'/'+s['method'] for s in skipped]}")
    print(f"Paired covers (NCT+trie): {len(paired)}")
    print(f"Wrote {index_path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-qubits", type=int, default=156,
                        help="skip circuits wider than this (Heron Open Plan = 156)")
    parser.add_argument("--opt", type=int, default=2, choices=(0, 1, 2, 3))
    parser.add_argument(
        "--scope",
        choices=("two_product", "full", "both"),
        default="two_product",
        help="two_product (default), full, or both",
    )
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--benchmarks", nargs="+", choices=COVER_NAMES, default=list(COVER_NAMES))
    args = parser.parse_args()

    scopes = ("two_product", "full") if args.scope == "both" else (args.scope,)
    for scope in scopes:
        _, _, folder = builders(scope)
        out_dir = args.out if args.out and len(scopes) == 1 else ROOT / "circuits" / "exported" / folder
        export_scope(scope, args.benchmarks, args.max_qubits, args.opt, out_dir)


if __name__ == "__main__":
    main()
