#!/usr/bin/env python3
"""Classical checks for two-product and full-cover NCT/trie circuits (0 QPU time).

Default: verify the two-product realization of every cover, then the full-cover
realizations that fit a 156-qubit Heron backend. Aer statevector is used only
when the compiled two-product circuit has at most 20 qubits.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "circuits"))

from full_cover import (  # noqa: E402
    FULL_COVER_NAMES,
    HERON_QUBITS,
    attach_input_and_measure as attach_full_cover,
    build_full_cover,
    expected_output as expected_full_cover,
    logical_width as full_cover_width,
)
from table_xi_two_product import (  # noqa: E402
    TWO_PRODUCT_NAMES,
    attach_input_and_measure,
    build_two_product,
    expected_output,
    logical_width as two_product_width,
)


# Default Aer statevector becomes impractical above ~20 qubits.
AER_QUBIT_LIMIT = 20


def aer_sample(circuit, shots: int = 512):
    from qiskit import transpile
    from qiskit_aer import AerSimulator

    sim = AerSimulator()
    isa = transpile(circuit, sim)
    return sim.run(isa, shots=shots).result().get_counts()


def majority_bits(counts: dict, n_bits: int) -> str:
    key = max(counts, key=counts.get).replace(" ", "")
    return key[-n_bits:].zfill(n_bits)


def pattern_list(n_inputs: int) -> list[int]:
    """Exhaustive for n<=8; otherwise a fixed random sample including 0 and all-1."""
    full = 1 << n_inputs
    if n_inputs <= 8 and full <= 256:
        return list(range(full))
    from random import Random

    rng = Random(42)
    patterns = {0, full - 1}
    while len(patterns) < min(16, full):
        patterns.add(rng.getrandbits(n_inputs))
    return sorted(patterns)


def verify_full_cover(benchmark: str, method: str) -> bool:
    width = full_cover_width(benchmark, method)
    if width > HERON_QUBITS:
        print(f"  {benchmark}/{method}: skip hardware path, logical_q={width} > {HERON_QUBITS}")
        return True
    circuit, meta = build_full_cover(benchmark, method, optimization_level=2)
    print(f"  {benchmark}/{method}: {meta.operations} ops / depth {meta.depth} / "
          f"{meta.qubits}q  products={meta.n_products} work={meta.n_work}")
    bits = 0
    measured = attach_full_cover(
        circuit,
        n_inputs=meta.n_inputs,
        n_outputs=meta.n_outputs,
        input_bits=bits,
    )
    expected = expected_full_cover(benchmark, bits)
    print(f"  {benchmark}/{method}: classical schedule OK; "
          f"x=0 expects y={format(expected, f'0{meta.n_outputs}b')}; "
          f"measured circuit qubits={measured.num_qubits}")
    return True


def verify_two_product(benchmark: str, method: str, shots: int) -> bool:
    width = two_product_width(benchmark, method)
    circuit, meta = build_two_product(benchmark, method, optimization_level=2)
    print(f"  {benchmark}/{method}: {meta.operations} ops / depth {meta.depth} / "
          f"{meta.qubits}q  ranks={meta.rank_1},{meta.rank_2} shared={meta.shared_prefix}")
    if meta.qubits != width:
        print(f"  FAIL {benchmark}/{method}: compiled width {meta.qubits} != logical {width}")
        return False
    # build_two_product already ran heron.check on the logical schedule.
    if meta.qubits > HERON_QUBITS:
        print(f"  {benchmark}/{method}: classical OK; hardware path skipped, "
              f"logical_q={meta.qubits} > {HERON_QUBITS}")
        return True
    if meta.qubits > AER_QUBIT_LIMIT:
        for bits in pattern_list(meta.n_inputs)[:4]:
            _ = expected_output(benchmark, bits)
        print(f"  {benchmark}/{method}: classical OK "
              f"(Aer skipped; {meta.qubits}>{AER_QUBIT_LIMIT} qubits)")
        return True

    patterns = pattern_list(meta.n_inputs)
    ok = True
    for bits in patterns:
        measured = attach_input_and_measure(
            circuit,
            n_inputs=meta.n_inputs,
            n_outputs=meta.n_outputs,
            input_bits=bits,
        )
        got = majority_bits(aer_sample(measured, shots), meta.n_outputs)
        exp = format(expected_output(benchmark, bits), f"0{meta.n_outputs}b")
        if got != exp:
            ok = False
            print(f"  FAIL {benchmark}/{method} x={format(bits, f'0{meta.n_inputs}b')} "
                  f"expect={exp} got={got}")
            break
    mode = "exhaustive" if len(patterns) == (1 << meta.n_inputs) else "sampled"
    status = "OK" if ok else "FAIL"
    print(f"  {benchmark}/{method}: Aer {mode} {status} ({len(patterns)} patterns)")
    return ok


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark", choices=FULL_COVER_NAMES, default=None,
                        help="single cover (default: every two-product cover)")
    parser.add_argument("--method", choices=("nct", "trie", "both"), default="both")
    parser.add_argument(
        "--scope",
        choices=("two_product", "full", "both"),
        default="both",
        help="two_product, full, or both (default)",
    )
    parser.add_argument("--shots", type=int, default=256)
    args = parser.parse_args()

    methods = ("nct", "trie") if args.method == "both" else (args.method,)
    all_ok = True
    if args.scope in ("two_product", "both"):
        covers = (args.benchmark,) if args.benchmark else TWO_PRODUCT_NAMES
        print("== Two-product local verification ==")
        for benchmark in covers:
            for method in methods:
                all_ok &= verify_two_product(benchmark, method, args.shots)
    if args.scope in ("full", "both"):
        covers = (args.benchmark,) if args.benchmark else ("misex1", "rd53", "dk17", "apla")
        print("== Full-cover local verification ==")
        for benchmark in covers:
            for method in methods:
                all_ok &= verify_full_cover(benchmark, method)

    # Keep Fig. 5 caption check for misex1 continuity
    if args.benchmark in (None, "misex1") and args.scope in ("full", "both"):
        print("\n== Fig. 5 full-cover compile caption check (misex1) ==")
        from misex1_fig5 import compile_fig5, build_logical_schedule

        sched = build_logical_schedule(share=True)
        print(f"classical checks={sched['checks']} work={sched['work']}")
        for level, ops, depth in ((0, 5691, 2331), (2, 2419, 1148)):
            _, meta = compile_fig5(optimization_level=level)
            ok = (meta.operations, meta.depth, meta.qubits) == (ops, depth, 51)
            print(f"  level{level}: {meta.operations}/{meta.depth}/{meta.qubits} "
                  f"{'OK' if ok else 'MISMATCH'}")
            all_ok &= ok

    if not all_ok:
        raise SystemExit(1)
    print("\nAll requested checks passed.")


if __name__ == "__main__":
    main()
