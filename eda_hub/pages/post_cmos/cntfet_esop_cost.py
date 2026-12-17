"""Algorithm 5 CNFET cost of a fixed ESOP cover.

ConstructCNFETDatapath places one UMG site (88 CNFETs) or one UNG+X site
(40 CNFETs) on every length >= 2 prefix edge. A length-2 edge whose two
literals are both negative is the UNG+X site. Independent chains repeat that
edge on every product. Prefix-Cube sharing instantiates each ordered prefix
once. Area, power, and delay follow the manuscript's Tong calibration.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from eda_hub.shared.benchmark_paths import esop_pla_dir

UMG_CNFETS = 88
UNG_CNFETS = 40
# Reference UMG cell used to calibrate per-CNFET area and power.
A_UMG_UM2 = 0.2153
P_UMG_W = 0.013e-4
TAU_NS = 64.395
A_PER_CNFET = A_UMG_UM2 / UMG_CNFETS
P_PER_CNFET_W = P_UMG_W / UMG_CNFETS

# The Qiskit audit keeps this published order for the running example.
MISEX1_ORDER = (1, 2, 0, 3, 5, 4, 6, 7)
# Manuscript EXOR-plane and control count for misex1. It is the same on both
# realizations because the incidence list does not change with sharing.
MISEX1_N_OTHER = 776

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


def _count_sites(products: dict[str, int], order: tuple[int, ...], *, share: bool) -> dict[str, int]:
    terms = {
        cube: tuple((j, int(cube[j])) for j in order if cube[j] != "-")
        for cube in products
    }
    keys: list[tuple[tuple[int, int], ...]] = []
    if share:
        seen: set[tuple[tuple[int, int], ...]] = set()
        for full in terms.values():
            for length in range(2, len(full) + 1):
                key = full[:length]
                if key not in seen:
                    seen.add(key)
                    keys.append(key)
    else:
        for full in terms.values():
            keys.extend(full[:length] for length in range(2, len(full) + 1))
    umg = ung = 0
    for key in keys:
        if len(key) == 2 and key[0][1] == 0 and key[1][1] == 0:
            ung += 1
        else:
            umg += 1
    depth = max((len(full) - 1 for full in terms.values()), default=0)
    return {
        "n_umg": umg,
        "n_ung": ung,
        "sites": umg + ung,
        "n_prefix": UMG_CNFETS * umg + UNG_CNFETS * ung,
        "and_depth": max(depth, 0),
    }


def _scaled(n_cnfet: int, and_depth: int) -> dict[str, float]:
    delay_ns = (2 * and_depth + 1) * TAU_NS
    return {
        "n_cnfet": n_cnfet,
        "area_um2": round(A_PER_CNFET * n_cnfet, 2),
        "power_mw": round(P_PER_CNFET_W * n_cnfet * 1e3, 3),
        "delay_ns": round(delay_ns, 1),
    }


def _side(stats: dict[str, int], n_other: int | None) -> dict[str, Any]:
    prefix = _scaled(stats["n_prefix"], stats["and_depth"])
    out: dict[str, Any] = {
        "n_umg": stats["n_umg"],
        "n_ung": stats["n_ung"],
        "sites": stats["sites"],
        "n_prefix": stats["n_prefix"],
        "and_depth": stats["and_depth"],
        "prefix_area_um2": prefix["area_um2"],
        "prefix_power_mw": prefix["power_mw"],
        "delay_ns": prefix["delay_ns"],
        "n_other": n_other,
    }
    if n_other is not None:
        full = _scaled(stats["n_prefix"] + n_other, stats["and_depth"])
        out.update(
            n_cnfet=full["n_cnfet"],
            area_um2=full["area_um2"],
            power_mw=full["power_mw"],
        )
    return out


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
    independent = _count_sites(products, order, share=False)
    shared = _count_sites(products, order, share=True)
    n_other = MISEX1_N_OTHER if path.stem == "misex1" else None
    ind = _side(independent, n_other)
    sh = _side(shared, n_other)
    delta = ind["n_prefix"] - sh["n_prefix"]
    reduction = round(100.0 * delta / ind["n_prefix"], 1) if ind["n_prefix"] else 0.0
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
        f"Algorithm 5 — ConstructCNFETDatapath on {row['benchmark']}",
        "Fixed ESOP cover from benchmarks/esop-pla. Identical cubes are XOR-merged.",
        f"Cover: {row['inputs']} inputs, {row['outputs']} outputs, "
        f"{row['products']} products, {row['incidences']} product-output incidences.",
        f"Literal order ({row['order_rule']}): {', '.join(row['literal_order'])}.",
        "",
        "Each length >= 2 prefix edge is one site. A length-2 double-negative edge",
        f"is a UNG+X site ({UNG_CNFETS} CNFETs). Every other edge is a UMG site ({UMG_CNFETS} CNFETs).",
        "Independent chains repeat an edge on every product. Sharing keeps one site",
        "per distinct ordered prefix.",
        "",
        f"Independent: N_UMG={ind['n_umg']}, N_UNG={ind['n_ung']}, "
        f"N_prefix={ind['n_prefix']}.",
        f"Shared:      N_UMG={sh['n_umg']}, N_UNG={sh['n_ung']}, "
        f"N_prefix={sh['n_prefix']}.",
        f"N_prefix = {UMG_CNFETS}*N_UMG + {UNG_CNFETS}*N_UNG.",
        f"Sharing removes {row['delta_n_prefix']} prefix CNFETs ({row['reduction_percent']}%).",
        "",
        f"AND depth D = {ind['and_depth']}. Delay does not change with sharing:",
        f"T_C = (2*D + 1) * {TAU_NS} ns = {ind['delay_ns']} ns.",
        f"Prefix-plane area  a_C*N_prefix: {ind['prefix_area_um2']} µm² independent, "
        f"{sh['prefix_area_um2']} µm² shared.",
        f"Prefix-plane power p_C*N_prefix: {ind['prefix_power_mw']} mW independent, "
        f"{sh['prefix_power_mw']} mW shared.",
        f"a_C = {A_UMG_UM2}/{UMG_CNFETS} µm², p_C = {P_UMG_W}/{UMG_CNFETS} W.",
    ]
    if ind["n_other"] is not None:
        lines.extend(
            [
                "",
                f"misex1 EXOR plane and controls are the published N_other={ind['n_other']},",
                "identical for both realizations.",
                f"N_CNFET = N_prefix + N_other: {ind['n_cnfet']} independent, {sh['n_cnfet']} shared.",
                f"Full area:  {ind['area_um2']} µm² independent, {sh['area_um2']} µm² shared.",
                f"Full power: {ind['power_mw']} mW independent, {sh['power_mw']} mW shared.",
            ]
        )
    else:
        lines.extend(
            [
                "",
                "N_other (EXOR trees, polarity loads, bank enables, accumulators) is the",
                "same on both sides, so it cancels in the sharing reduction. The manuscript",
                "publishes that count for misex1 only; this cover reports the prefix plane.",
            ]
        )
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
    reductions = [row["reduction_percent"] for row in rows if row["independent"]["n_prefix"]]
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
