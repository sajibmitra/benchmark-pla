"""NCT prefix-sharing ledger for a fixed ESOP cover.

SelectPrefixOrder sorts inputs by decreasing occurrence and breaks ties by
input index. misex1 keeps the published order (b, c, a, d, f, e, g, h).
BuildPrefixCubeTree charges one Toffoli for each distinct prefix of length
at least 2. A negative control is a restored NOT pair and is excluded from
the macro ledger. ConstructXORPlane is the Feynman XOR plane of Mitra and
Rahman. Identical cubes are XOR-merged, and a zero mask is dropped.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

MISEX1_ORDER = (1, 2, 0, 3, 5, 4, 6, 7)


def cover_name(source: Any) -> str:
    text = str(source or "").strip()
    if not text:
        return ""
    return Path(text).stem


def literal_order(name: str, n: int, products: list[tuple[str, int]]) -> tuple[int, ...]:
    if name == "misex1" and n == 8:
        return MISEX1_ORDER
    return tuple(
        sorted(range(n), key=lambda j: (-sum(cube[j] != "-" for cube, _ in products), j))
    )


def ordered_literals(cube: str, order: tuple[int, ...]) -> tuple[tuple[int, int], ...]:
    return tuple((j, int(cube[j])) for j in order if cube[j] != "-")


def prefix_nodes(products: list[tuple[str, int]], order: tuple[int, ...]) -> set[tuple[tuple[int, int], ...]]:
    nodes: set[tuple[tuple[int, int], ...]] = set()
    for cube, _ in products:
        full = ordered_literals(cube, order)
        for length in range(1, len(full) + 1):
            nodes.add(full[:length])
    return nodes


def polarity_controls(nodes: set[tuple[tuple[int, int], ...]]) -> set[int]:
    """Negative input rails that are a control of at least one Toffoli."""
    used: set[int] = set()
    for node in nodes:
        if len(node) < 2:
            continue
        parent = node[:-1]
        literal, polarity = node[-1]
        if polarity == 0:
            used.add(literal)
        if len(parent) == 1 and parent[0][1] == 0:
            used.add(parent[0][0])
    return used


def xor_plane(n_out: int, products: list[tuple[str, int]]) -> dict[str, int]:
    """ConstructXORPlane on the merged cover order."""
    freq = [0] * len(products)
    functions = [set() for _ in range(n_out)]
    for pi, (_, mask) in enumerate(products):
        for j in range(n_out):
            if mask & (1 << (n_out - 1 - j)):
                functions[j].add(pi)
                freq[pi] += 1
    n_oplus = sum(max(len(fn) - 1, 0) for fn in functions)
    seeded: set[int] = set()
    x_dot = 0
    copies = 0
    xors = 0
    for pi in range(len(products)):
        for j in range(n_out):
            if pi not in functions[j]:
                continue
            if j not in seeded:
                if freq[pi] == 1:
                    x_dot += 1
                else:
                    copies += 1
                    freq[pi] -= 1
                seeded.add(j)
            else:
                xors += 1
    g_xor = n_oplus + n_out - x_dot
    ai_xor = n_out - x_dot
    return {
        "n_oplus": n_oplus,
        "x_dot": x_dot,
        "copies": copies,
        "xors": xors,
        "g_xor": g_xor,
        "ai_xor": ai_xor,
        "incidences": sum(len(fn) for fn in functions),
    }


def merge_products(rows: list[tuple[str, int]], n: int) -> list[tuple[str, int]]:
    merged: dict[str, int] = {}
    order: list[str] = []
    for cube, mask in rows:
        cube = (cube or "")[:n].ljust(n, "-")
        if cube not in merged:
            order.append(cube)
        merged[cube] = merged.get(cube, 0) ^ int(mask)
    return [(cube, merged[cube]) for cube in order if merged[cube]]


def products_from_rpla(rpla: Any, n: int, m: int) -> list[tuple[str, int]]:
    products = list(getattr(rpla, "products", None) or [])
    functions = list(getattr(rpla, "functions", None) or [])
    masks = [0] * len(products)
    for j, function in enumerate(functions):
        for idx in getattr(function, "productsList", None) or []:
            index = int(idx)
            if 0 <= index < len(products):
                masks[index] |= 1 << (m - 1 - j)
    rows = []
    for product, mask in zip(products, masks):
        rows.append((getattr(product, "bitPattern", "") or "", mask))
    return merge_products(rows, n)


def independent_toffoli(products: list[tuple[str, int]]) -> int:
    total = 0
    for cube, _ in products:
        width = sum(ch != "-" for ch in cube)
        total += max(width - 1, 0)
    return total


def ledger_from_products(
    name: str,
    n: int,
    m: int,
    products: list[tuple[str, int]],
) -> dict[str, Any]:
    order = literal_order(name, n, products)
    nodes = prefix_nodes(products, order)
    and_count = sum(1 for node in nodes if len(node) >= 2)
    polarity = polarity_controls(nodes)
    xor = xor_plane(m, products)
    ai = and_count + xor["ai_xor"]
    gb = n + ai - m
    ga = and_count + xor["g_xor"]
    qc = 5 * and_count + xor["g_xor"]
    depth = max((sum(ch != "-" for ch in cube) - 1 for cube, _ in products), default=0)
    return {
        "benchmark": name,
        "n": n,
        "m": m,
        "products": len(products),
        "order": list(order),
        "and": and_count,
        "toffoli": and_count,
        "independent_toffoli": independent_toffoli(products),
        "polarity_not": len(polarity),
        "polarity_literals": sorted(polarity),
        "and_depth": max(depth, 0),
        **xor,
        "GA": ga,
        "GB": gb,
        "AI": ai,
        "QC": qc,
    }


def ledger_from_rpla(rpla: Any, total_literals: int, name: str = "") -> dict[str, Any]:
    n = int(total_literals or getattr(rpla, "totalLiterals", 0) or 0)
    functions = list(getattr(rpla, "functions", None) or [])
    m = len(functions) or int(getattr(rpla, "totalOutputs", 0) or 0)
    if n <= 0 or m <= 0:
        raise ValueError("NCT prefix sharing needs a positive input and output width")
    if not name:
        name = cover_name(getattr(rpla, "esopFileName", ""))
    products = products_from_rpla(rpla, n, m)
    if not products:
        raise ValueError("NCT prefix sharing found no ESOP products")
    return ledger_from_products(name, n, m, products)
