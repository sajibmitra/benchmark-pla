"""Reproduce the clean, unrouted Heron-basis comparison for Table XI."""

import argparse
import csv
from hashlib import sha256
from pathlib import Path
from random import Random
from statistics import mean

import qiskit
from qiskit import QuantumCircuit, qpy, transpile


ROOT = Path(__file__).resolve().parents[2]
COVERS = ROOT / "benchmarks/mcnc/Combinational/pla/All_PLAs"
NAMES = ("alu4 apex1 apex3 apla b2 b3 chkn cordic dk17 duke2 e64 f51m ibm "
         "misex1 misex3c pdc rd53 ryy6 table3 table5").split()
BASIS = ("rz", "sx", "cz", "x")
METHODS = ("nct", "trie")
METRICS = ("g", "d", "q")


def load_cover(text):
    """Parse a committed ESOP; duplicate patterns combine by XOR, not OR."""
    n = m = None
    raw, merged = [], {}
    for line in text.splitlines():
        fields = line.split("#", 1)[0].split()
        if not fields:
            continue
        if fields[0] == ".i":
            n = int(fields[1])
        elif fields[0] == ".o":
            m = int(fields[1])
        elif fields[0] == ".type" and fields[1] not in {"esop", "xor"}:
            raise ValueError(f"Expected ESOP semantics, got {fields[1]}")
        elif not fields[0].startswith("."):
            cube, outputs = fields
            if len(cube) != n or len(outputs) != m or set(cube) - set("01-") or set(outputs) - set("01"):
                raise ValueError(f"Invalid ESOP row: {line}")
            mask = int(outputs, 2)
            raw.append((cube, mask))
            merged[cube] = merged.get(cube, 0) ^ mask
    if not n or not m:
        raise ValueError("Missing input or output width")
    return n, m, raw, {cube: mask for cube, mask in merged.items() if mask}


def plan(n, m, products, order, share):
    """Return a complete schedule over positive-control CX, CCX, and X."""
    terms = {cube: tuple((j, int(cube[j])) for j in order if cube[j] != "-")
             for cube in products}
    keys = sorted({("" if share else cube, full[:i])
                   for cube, full in terms.items() for i in range(2, len(full) + 1)},
                  key=lambda key: (len(key[1]), key))
    rails = {key: i for i, key in enumerate(keys, n)}
    out = n + len(rails)
    forward, parity = [], []
    for (owner, prefix), target in rails.items():
        literal, polarity = prefix[-1]
        if len(prefix) == 2:
            parent, parent_polarity = prefix[0]
        else:
            parent, parent_polarity = rails[owner, prefix[:-1]], 1
        if share and not (parent_polarity or polarity):
            # UNG toggles the target by OR; a target X changes OR to NOR.
            forward.extend(((parent, target), (literal, target), (parent, literal, target), (target,)))
            continue
        negative = [(wire,) for wire, bit in ((parent, parent_polarity), (literal, polarity)) if not bit]
        forward.extend(negative)
        if share:
            # UMG(a,b,t) = (a,b xor t,t xor a(b xor t)).
            forward.append((target, literal))
        forward.append((parent, literal, target))
        forward.extend(reversed(negative))
    for cube in sorted(terms):
        full = terms[cube]
        for i in range(m):
            if not products[cube] & (1 << (m - 1 - i)):
                continue
            if not full:
                parity.append((out + i,))
            elif len(full) == 1:
                wire, bit = full[0]
                if not bit:
                    parity.append((wire,))
                parity.append((wire, out + i))
                if not bit:
                    parity.append((wire,))
            else:
                parity.append((rails["" if share else cube, full], out + i))
    return out, forward + parity + list(reversed(forward))


def check(n, m, rows, out, operations):
    """Verify ESOP XOR semantics, preservation of inputs, and clean work wires."""
    rng = Random(42)
    tests = (range(1 << n) if n <= 12 else
             [0, (1 << n) - 1, *(rng.getrandbits(n) for _ in range(4094))])
    ones = (1 << len(tests)) - 1
    xs = [sum(((v >> j) & 1) << i for i, v in enumerate(tests)) for j in range(n)]
    expected = [0] * m
    for cube, mask in rows:
        active = ones
        for j, char in enumerate(cube):
            if char != "-":
                active &= xs[j] if char == "1" else ones ^ xs[j]
        for i in range(m):
            if mask & (1 << (m - 1 - i)):
                expected[i] ^= active
    for targets in ([0] * m, [rng.getrandbits(len(tests)) for _ in range(m)]):
        actual = xs + [0] * (out - n) + targets
        for *controls, target in operations:
            active = ones
            for control in controls:
                active &= actual[control]
            actual[target] ^= active
        if actual[:n] != xs or any(actual[n:out]) or actual[out:] != [
            init ^ delta for init, delta in zip(targets, expected)
        ]:
            raise ValueError("ESOP equivalence or work-register cleanup failed")
    return len(tests)


def phase_circuit(width, operations):
    # Explicit phase-gate expansion gives both methods the same optimization input.
    circuit = QuantumCircuit(width)
    for *controls, target in operations:
        if not controls:
            circuit.x(target)
        else:
            circuit.h(target)
            (circuit.cz if len(controls) == 1 else circuit.ccz)(*controls, target)
            circuit.h(target)
    return circuit


def compile_heron(width, operations, *, optimization_level=2):
    circuit = phase_circuit(width, operations)
    native = transpile(circuit, basis_gates=list(BASIS), optimization_level=optimization_level,
                       seed_transpiler=42)
    if set(native.count_ops()) - set(BASIS) or native.num_qubits != width:
        raise ValueError("Unexpected basis or width after unrouted compilation")
    return native


def latex_table(rows):
    available = [row for row in rows if row["status"] == "compiled"]
    keys = [f"{method}_{metric}" for method in METHODS for metric in METRICS]
    lines = [
        r"\begin{tabular}{@{}lrrrrrr@{}}", r"\toprule",
        r" & \multicolumn{3}{c}{Existing: NCT~\cite{shende2006,fazel2007esop}}"
        r" & \multicolumn{3}{c}{Proposed: Prefix Cube} \\",
        r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}",
        r"\textbf{Cover} & $G$ & $D$ & $Q$ & $G$ & $D$ & $Q$ \\", r"\midrule",
    ]
    for row in rows:
        cells = [str(row[key]) for key in keys] if row["status"] == "compiled" else ["--"] * len(keys)
        lines.append(r"\texttt{" + row["benchmark"] + "} & " +
                     " & ".join(cells) + r" \\")
    if available:
        lines.extend([r"\midrule", f"Mean ({len(available)}) & " +
                      " & ".join(f"{mean(row[key] for row in available):.1f}" for key in keys) + r" \\"])
    return "\n".join([*lines, r"\bottomrule", r"\end{tabular}", ""])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--covers", type=Path, default=COVERS)
    parser.add_argument("--overrides", type=Path, help="directory of verified replacement ESOPs")
    parser.add_argument("--benchmarks", nargs="+", choices=NAMES, default=NAMES)
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--tex", type=Path)
    parser.add_argument("--qpy-dir", type=Path)
    args = parser.parse_args()
    overrides = args.overrides
    if overrides is None and args.covers.resolve() == COVERS.resolve():
        overrides = Path(__file__).with_name("verified_covers")
    if args.qpy_dir:
        args.qpy_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for name in dict.fromkeys(args.benchmarks):
        path = args.covers / f"{name}.esop"
        if overrides and (overrides / path.name).is_file():
            path = overrides / path.name
        row = dict(benchmark=name, status="missing ESOP", qiskit=qiskit.__version__)
        rows.append(row)
        if not path.is_file():
            print(f"{name}: matching ESOP unavailable", flush=True)
            continue
        data = path.read_bytes()
        n, m, raw, products = load_cover(data.decode())
        order = (1, 2, 0, 3, 5, 4, 6, 7) if name == "misex1" and n == 8 else tuple(
            sorted(range(n), key=lambda j: (-sum(cube[j] != "-" for cube in products), j))
        )
        row.update(esop_sha256=sha256(data).hexdigest(), status="compiled")
        for method in METHODS:
            out, ops = plan(n, m, products, order, method == "trie")
            row["checks_per_target"] = check(n, m, raw, out, ops)
            circuit = compile_heron(out + m, ops)
            counts = circuit.count_ops()
            values = dict(g=circuit.size(), d=circuit.depth(), q=circuit.num_qubits,
                          **{gate: counts.get(gate, 0) for gate in BASIS})
            row.update({f"{method}_{k}": value for k, value in values.items()})
            print(name, method, *(values[k] for k in METRICS), flush=True)
            if args.qpy_dir:
                with (args.qpy_dir / f"{name}_{method}.qpy").open("wb") as stream:
                    qpy.dump(circuit, stream)
    if args.csv:
        with args.csv.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, ("benchmark", "status", "qiskit", "esop_sha256",
                                              "checks_per_target", *(f"{method}_{metric}"
                                              for method in METHODS for metric in METRICS + BASIS)))
            writer.writeheader()
            writer.writerows(rows)
    if args.tex:
        args.tex.write_text(latex_table(rows))


if __name__ == "__main__":
    main()
