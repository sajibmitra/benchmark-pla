"""Check supplied ESOPs against PLA ON-sets; emit verified disjoint covers if needed."""

import argparse
from functools import lru_cache
from pathlib import Path

from heron import COVERS, PLAS


NAMES = ("chkn", "dk17", "f51m", "ibm", "misex3c", "ryy6")


def load(path):
    headers, rows = {}, []
    for line in path.read_text().splitlines():
        parts = line.split("#", 1)[0].split()
        if not parts:
            continue
        if parts[0].startswith("."):
            headers[parts[0]] = parts[1:]
        else:
            rows.append(tuple(parts))
    n, m = int(headers[".i"][0]), int(headers[".o"][0])
    if ".phase" in headers or any(len(c) != n or len(y) != m or
                                  set(c) - set("01-") or set(y) - set("012-~")
                                  for c, y in rows):
        raise ValueError(f"Unsupported PLA encoding in {path}")
    return n, m, rows


def reconcile(source, candidate, output):
    n, m, original = load(source)
    if load(candidate)[:2] != (n, m):
        raise ValueError(f"Port widths differ: {candidate}")
    _, _, supplied = load(candidate)
    order = sorted(range(n), key=lambda j: (-sum(c[j] != "-" for c, _ in original), j))

    def ordered(cube):
        return "".join(cube[j] for j in order)

    def normalize(terms, xor):
        unique = set()
        for term in terms:
            if xor and term in unique:
                unique.remove(term)
            else:
                unique.add(term)
        return tuple(sorted(unique))

    @lru_cache(None)
    def bdd(level, terms, xor):
        if not terms:
            return 0
        if not xor and "-" * (n - level) in terms:
            return 1
        if level == n:
            return 1
        low, high = (bdd(level + 1, normalize(
            (term[1:] for term in terms if term[0] in ("-", bit)), xor), xor) for bit in "01")
        return low if low == high else (level, low, high)

    def roots(rows, xor):
        return [bdd(0, normalize((ordered(c) for c, y in rows if y[i] == "1"), xor), xor)
                for i in range(m)]

    expected = roots(original, False)
    supplied_xor = roots(supplied, True)
    if supplied_xor == expected:
        print(f"{source.stem}: supplied XOR equals source ON-set", flush=True)
        return
    print(f"{source.stem}: supplied XOR differs in outputs "
          f"{[i + 1 for i in range(m) if supplied_xor[i] != expected[i]]}; "
          f"supplied OR {'matches' if roots(supplied, False) == expected else 'differs from'} source ON-set",
          flush=True)
    terms = {}

    def emit(node, path, i):
        if node == 0:
            return
        if node == 1:
            term = "".join(path)
            terms[term] = terms.get(term, 0) | 1 << (m - 1 - i)
            return
        level, low, high = node
        j = order[level]
        for bit, child in zip("01", (low, high)):
            path[j] = bit
            emit(child, path, i)
        path[j] = "-"

    for i, root in enumerate(expected):
        emit(root, ["-"] * n, i)
    derived = [(cube, f"{mask:0{m}b}") for cube, mask in sorted(terms.items())]
    if roots(derived, True) != expected:
        raise ValueError("Derived XOR differs from original ON-set")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        f"# Disjoint ESOP derived from {source.name} ON-sets (don't-cares set to zero)\n"
        f".i {n}\n.o {m}\n.p {len(derived)}\n" +
        "".join(f"{cube} {mask}\n" for cube, mask in derived) + ".e\n"
    )
    print(f"{source.stem}: verified {len(derived)} derived products", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=COVERS,
                        help="directory for verified ESOP covers (default: benchmarks/esop-pla)")
    args = parser.parse_args()
    for name in NAMES:
        reconcile(PLAS / f"{name}.pla", COVERS / f"{name}.esop", args.out / f"{name}.esop")


if __name__ == "__main__":
    main()
