"""Compile a documented pair of ESOP products from each Table XI cover."""

import argparse
import csv
from hashlib import sha256
from itertools import combinations
from pathlib import Path

import qiskit
from qiskit import qpy

from heron import BASIS, COVERS, METHODS, METRICS, NAMES, check, compile_heron, load_cover, plan


def prefix_length(a, b):
    return next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))


def reduce_cover(name, n, m, products):
    """Choose a pair, preserving the original incidences and relative wire order."""
    order = (1, 2, 0, 3, 5, 4, 6, 7) if name == "misex1" and n == 8 else tuple(
        sorted(range(n), key=lambda j: (-sum(cube[j] != "-" for cube in products), j))
    )
    ranked = sorted(products)
    if len(ranked) < 2:
        raise ValueError(f"{name}: fewer than two distinct nonzero products")
    keys = {c: tuple((j, c[j]) for j in order if c[j] != "-") for c in ranked}
    published = ("0000--0-", "1001----")
    if name == "misex1" and all(c in keys for c in published):
        pair = published
    else:
        # Stable ties: combinations of the lexicographically sorted input strings.
        pair = max(combinations(ranked, 2), key=lambda p: prefix_length(keys[p[0]], keys[p[1]]))
    ids = tuple(ranked.index(c) + 1 for c in pair)
    inputs = [j for j in order if any(c[j] != "-" for c in pair)]
    outputs = [i for i in range(m) if any(products[c] & (1 << (m - 1 - i)) for c in pair)]
    reduced = {
        "".join(c[j] for j in inputs): int(
            "".join(str((products[c] >> (m - 1 - i)) & 1) for i in outputs), 2
        ) for c in pair
    }
    return pair, ids, inputs, outputs, prefix_length(keys[pair[0]], keys[pair[1]]), reduced


COUNTS = (*BASIS, *METRICS)


def latex_table(rows):
    lines = [
        r"\begin{tabular*}{\textwidth}{@{\extracolsep{\fill}}lcr*{14}{r}@{}}", r"\toprule",
        r" & & & \multicolumn{7}{c}{Existing: NCT chains~\cite{shende2006,fazel2007esop}}"
        r" & \multicolumn{7}{c}{Proposed: UMG/UNG prefix trie} \\",
        r"\cmidrule(lr){4-10}\cmidrule(lr){11-17}",
        r"Cover & Pair ranks & Shared & $R_z$ & SX & CZ & X & $G$ & $D$ & $Q$"
        r" & $R_z$ & SX & CZ & X & $G$ & $D$ & $Q$ \\", r"\midrule",
    ]
    for row in rows:
        values = [rf"\texttt{{{row['benchmark']}}}", f"{row['rank_1']}, {row['rank_2']}",
                  str(row["shared_prefix"])]
        values.extend(str(row[f"{method}_{k}"]) for method in METHODS for k in COUNTS)
        lines.append(" & ".join(values) + r" \\")
    return "\n".join([*lines, r"\bottomrule", r"\end{tabular*}", ""])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--tex", type=Path, required=True)
    parser.add_argument("--misex1-qpy-dir", type=Path)
    args = parser.parse_args()
    rows = []
    for name in NAMES:
        path = COVERS / f"{name}.esop"
        verified = Path(__file__).with_name("verified_covers") / path.name
        data = (verified if verified.is_file() else path).read_bytes()
        n, m, _, products = load_cover(data.decode())
        pair, ids, inputs, outputs, common, reduced = reduce_cover(name, n, m, products)
        row = dict(benchmark=name, qiskit=qiskit.__version__, esop_sha256=sha256(data).hexdigest(),
                   rank_1=ids[0], rank_2=ids[1], pattern_1=pair[0], pattern_2=pair[1],
                   mask_1=f"{products[pair[0]]:0{m}b}", mask_2=f"{products[pair[1]]:0{m}b}",
                   active_inputs=" ".join(str(i + 1) for i in inputs),
                   active_outputs=" ".join(str(i + 1) for i in outputs), shared_prefix=common)
        n, m = len(inputs), len(outputs)
        for method in METHODS:
            out, ops = plan(n, m, reduced, range(n), method == "trie")
            row["checks_per_target"] = check(n, m, list(reduced.items()), out, ops)
            qc = compile_heron(out + m, ops)
            counts = qc.count_ops()
            vals = {g: counts.get(g, 0) for g in BASIS} | dict(g=qc.size(), d=qc.depth(), q=qc.num_qubits)
            row.update({f"{method}_{k}": vals[k] for k in COUNTS})
            if name == "misex1" and args.misex1_qpy_dir:
                args.misex1_qpy_dir.mkdir(parents=True, exist_ok=True)
                qc.metadata = {"input_names": [chr(97 + i) for i in inputs],
                               "output_names": [f"f{i + 1}" for i in outputs]}
                with (args.misex1_qpy_dir / f"misex1_{method}.qpy").open("wb") as stream:
                    qpy.dump(qc, stream)
        rows.append(row)
    with args.csv.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    args.tex.write_text(latex_table(rows))


if __name__ == "__main__":
    main()
