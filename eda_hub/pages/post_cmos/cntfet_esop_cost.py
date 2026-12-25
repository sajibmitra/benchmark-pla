"""NCT prefix-sharing CNFET inventory of a fixed ESOP cover.

ConstructCNFETDatapath places one Toffoli at every prefix of length at least 2
and one polarity inverter on each negative literal used as a Toffoli control.
A Toffoli has 30 VS-CNFET devices and a polarity inverter has 2. Independent
chains repeat a prefix on every product. Shared NCT prefixes instantiate each
ordered prefix once. This count does not run ngspice and does not scale a
Tong cell constant.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from eda_hub.pages.benchmarks.nct_prefix_sharing import (
    independent_toffoli,
    ledger_from_products,
    polarity_controls,
    prefix_nodes,
)
from eda_hub.shared.benchmark_paths import esop_pla_dir

TOFFOLI_CNFETS = 30
POLARITY_CNFETS = 2

# The Qiskit audit keeps this published order for the running example.
MISEX1_ORDER = (1, 2, 0, 3, 5, 4, 6, 7)

MCNC20: tuple[str, ...] = (
    "alu4",
    "apex1",
    "apex3",
    "apla",
    "b2",
    "b3",
    "chkn",
    "cordic",
    "dk17",
    "duke2",
    "e64",
    "f51m",
    "ibm",
    "misex1",
    "misex3c",
    "pdc",
    "rd53",
    "ryy6",
    "table3",
    "table5",
)


class EsopCoverError(ValueError):
    """The requested name is not a readable ESOP cover in esop-pla."""


def _cover_path(name: str) -> Path:
    stem = name.strip()
    if not stem or "/" in stem or "\\" in stem or stem.startswith("."):
        raise EsopCoverError(f"Unknown ESOP cover {name!r}.")
    if stem.lower().endswith(".esop"):
        stem = stem[:-5]
    path = (esop_pla_dir() / f"{stem}.esop").resolve()
    root = esop_pla_dir().resolve()
    if path.parent != root or not path.is_file():
        raise EsopCoverError(f"ESOP cover {stem!r} is not in {root}.")
    return path


def load_esop_cover(text: str) -> dict[str, Any]:
    """Parse an ESOP-PLA. Identical cubes combine by XOR, and a zero mask drops out."""
    n = m = None
    labels: list[str] = []
    merged: dict[str, int] = {}
    raw_rows = 0
    for line in text.splitlines():
        fields = line.split("#", 1)[0].split()
        if not fields:
            continue
        head = fields[0]
        if head == ".i":
            n = int(fields[1])
        elif head == ".o":
            m = int(fields[1])
        elif head == ".ilb" and len(fields) > 1:
            labels = fields[1:]
        elif head == ".type" and fields[1].lower() not in {"esop", "xor"}:
            raise EsopCoverError(f"Expected ESOP semantics, got {fields[1]!r}.")
        elif not head.startswith("."):
            if len(fields) < 2:
                raise EsopCoverError(f"Invalid ESOP row: {line}")
            cube, outputs = fields[0], fields[1]
            raw_rows += 1
            merged[cube] = merged.get(cube, 0) ^ int(outputs, 2)
    if not n or not m:
        raise EsopCoverError("ESOP cover is missing .i or .o.")
    products = {cube: mask for cube, mask in merged.items() if mask}
    for cube, mask in products.items():
        if len(cube) != n or len(f"{mask:0{m}b}") != m or set(cube) - set("01-"):
            raise EsopCoverError(f"Invalid cube {cube!r}.")
    return {
        "inputs": n,
        "outputs": m,
        "labels": labels,
        "raw_rows": raw_rows,
        "products": products,
    }


def literal_order(name: str, inputs: int, products: dict[str, int]) -> tuple[int, ...]:
    """Occurrence order, with the manuscript's published order on misex1."""
    if name == "misex1" and inputs == 8:
        return MISEX1_ORDER
    return tuple(sorted(range(inputs), key=lambda j: (-sum(cube[j] != "-" for cube in products), j)))


def _index_name(index: int, inputs: int) -> str:
    if inputs <= 26:
        return chr(ord("a") + index)
    return f"x{index}"


def _named_labels(labels: list[str], inputs: int) -> list[str] | None:
    """Keep a .ilb list when it carries signal names rather than pi0, pi1, ..."""
    if len(labels) < inputs:
        return None
    generic = all(labels[i].lower() in {f"pi{i}", f"x{i}", f"in{i}"} for i in range(inputs))
    if generic:
        return None
    return labels


def _literal_name(index: int, labels: list[str] | None, inputs: int) -> str:
    if labels and index < len(labels):
        return labels[index]
    return _index_name(index, inputs)


def _product_list(products: dict[str, int]) -> list[tuple[str, int]]:
    return list(products.items())


def _count_sites(name: str, products: dict[str, int], *, share: bool) -> dict[str, int]:
    rows = _product_list(products)
    n = len(next(iter(products))) if products else 0
    row = ledger_from_products(name, n, 1, rows) if rows else {
        "toffoli": 0,
        "independent_toffoli": 0,
        "polarity_not": 0,
        "and_depth": 0,
        "order": [],
    }
    if rows:
        order = tuple(row["order"])
        nodes = prefix_nodes(rows, order)
        polarity = len(polarity_controls(nodes))
    else:
        polarity = 0
    toffoli = int(row["toffoli"] if share else independent_toffoli(rows))
    n_vs = TOFFOLI_CNFETS * toffoli + POLARITY_CNFETS * polarity
    return {
        "n_umg": 0,
        "n_ung": 0,
        "n_toffoli": toffoli,
        "n_polarity": polarity,
        "sites": toffoli,
        "n_prefix": toffoli,
        "n_vs": n_vs,
        "and_depth": int(row["and_depth"]),
    }


def _side(stats: dict[str, int]) -> dict[str, Any]:
    return {
        "n_umg": stats["n_umg"],
        "n_ung": stats["n_ung"],
        "n_toffoli": stats["n_toffoli"],
        "n_polarity": stats["n_polarity"],
        "sites": stats["sites"],
        "n_prefix": stats["n_prefix"],
        "n_vs": stats["n_vs"],
        "and_depth": stats["and_depth"],
        "prefix_area_um2": None,
        "prefix_power_mw": None,
        "delay_ns": None,
        "n_other": None,
        "n_cnfet": stats["n_vs"],
        "area_um2": None,
        "power_mw": None,
    }


def _incidences(products: dict[str, int], outputs: int) -> int:
    total = 0
    for mask in products.values():
        total += bin(mask).count("1") if outputs else 0
    return total


def compute_cover_cost(name: str) -> dict[str, Any]:
    path = _cover_path(name)
    cover = load_esop_cover(path.read_text(encoding="utf-8", errors="replace"))
    products: dict[str, int] = cover["products"]
    order = literal_order(path.stem, cover["inputs"], products)
    names = _named_labels(cover["labels"], cover["inputs"])
    labels = [_literal_name(i, names, cover["inputs"]) for i in order]
    independent = _count_sites(path.stem, products, share=False)
    shared = _count_sites(path.stem, products, share=True)
    ind = _side(independent)
    sh = _side(shared)
    delta = ind["n_toffoli"] - sh["n_toffoli"]
    reduction = round(100.0 * delta / ind["n_toffoli"], 1) if ind["n_toffoli"] else 0.0
    row = {
        "benchmark": path.stem,
        "path": str(path),
        "inputs": cover["inputs"],
        "outputs": cover["outputs"],
        "raw_rows": cover["raw_rows"],
        "products": len(products),
        "incidences": _incidences(products, cover["outputs"]),
        "literal_order": labels,
        "order_rule": (
            "published misex1 order (b, c, a, d, f, e, g, h)"
            if path.stem == "misex1"
            else "occurrence frequency, ties broken by input index"
        ),
        "independent": ind,
        "shared": sh,
        "delta_n_prefix": delta,
        "reduction_percent": reduction,
    }
    row["calculation_report"] = _report(row)
    return row


def _report(row: dict[str, Any]) -> str:
    ind = row["independent"]
    sh = row["shared"]
    lines = [
        f"ConstructCNFETDatapath — NCT prefix sharing on {row['benchmark']}",
        "Fixed ESOP cover from benchmarks/esop-pla. Identical cubes are XOR-merged.",
        f"Cover: {row['inputs']} inputs, {row['outputs']} outputs, "
        f"{row['products']} products, {row['incidences']} product-output incidences.",
        f"Literal order ({row['order_rule']}): {', '.join(row['literal_order'])}.",
        "",
        "Each prefix of length at least 2 is one Toffoli site.",
        f"A Toffoli has {TOFFOLI_CNFETS} VS-CNFET devices. A polarity inverter has {POLARITY_CNFETS}.",
        "Independent Toffoli chains repeat a prefix on every product.",
        "Shared NCT prefixes keep one Toffoli per distinct ordered prefix.",
        "Polarity inverters are counted once per negative literal used as a control.",
        "",
        f"Independent: N_TOF={ind['n_toffoli']}, N_pol={ind['n_polarity']}, "
        f"N_VS={ind['n_vs']}.",
        f"Shared:      N_TOF={sh['n_toffoli']}, N_pol={sh['n_polarity']}, "
        f"N_VS={sh['n_vs']}.",
        f"N_VS = {TOFFOLI_CNFETS}*N_TOF + {POLARITY_CNFETS}*N_pol.",
        f"Sharing removes {row['delta_n_prefix']} Toffoli sites ({row['reduction_percent']}%).",
        "",
        "Area, power, and delay are left blank. This inventory does not run ngspice",
        "and does not scale a reference-cell constant.",
    ]
    return "\n".join(lines)


def list_esop_covers() -> list[dict[str, Any]]:
    root = esop_pla_dir()
    rows: list[dict[str, Any]] = []
    if not root.is_dir():
        return rows
    for path in sorted(root.glob("*.esop"), key=lambda p: p.stem.lower()):
        try:
            cover = load_esop_cover(path.read_text(encoding="utf-8", errors="replace"))
        except (EsopCoverError, ValueError):
            continue
        rows.append(
            {
                "benchmark": path.stem,
                "inputs": cover["inputs"],
                "outputs": cover["outputs"],
                "products": len(cover["products"]),
                "mcnc20": path.stem in MCNC20,
            }
        )
    return rows


def compute_mcnc20_table() -> dict[str, Any]:
    rows = [compute_cover_cost(name) for name in MCNC20]
    reductions = [row["reduction_percent"] for row in rows if row["independent"]["n_toffoli"]]
    mean_reduction = round(sum(reductions) / len(reductions), 1) if reductions else 0.0
    def _mean(key: str, side: str) -> float:
        return round(sum(row[side][key] for row in rows) / len(rows), 1)

    return {
        "suite": "mcnc20",
        "rows": rows,
        "mean": {
            "independent_sites": _mean("sites", "independent"),
            "shared_sites": _mean("sites", "shared"),
            "independent_n_prefix": _mean("n_prefix", "independent"),
            "shared_n_prefix": _mean("n_prefix", "shared"),
            "independent_toffoli": _mean("n_toffoli", "independent"),
            "shared_toffoli": _mean("n_toffoli", "shared"),
            "reduction_percent": mean_reduction,
        },
    }


__all__ = [
    "MCNC20",
    "EsopCoverError",
    "compute_cover_cost",
    "compute_mcnc20_table",
    "list_esop_covers",
]
