"""Full Prefix Cube parse of every ESOP-PLA cover.

Algorithm 1 chooses the literal order. Algorithm 2 then inserts every
XOR-merged cube and records that cube's whole prefix chain: the depth-1
rail and every longer prefix, shared across cubes. A length-2 prefix of
two negative literals is a UNG site. Every other prefix of length at
least 2 is a UMG site. Names are a..z through 26 inputs and x0, x1, ...
after that. This parse does not call select_chain.

select_chain is used only by --run. It stamps one sample path for
ngspice-osdi. The 88/40 Tong inventory is not used.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eda_hub.pages.post_cmos.cntfet_esop_cost import (  # noqa: E402
    EsopCoverError,
    _count_sites,
    _cover_path,
    literal_order,
    load_esop_cover,
)
from eda_hub.pages.post_cmos.cntfet_models import CntfetParams  # noqa: E402
from eda_hub.pages.post_cmos.cntfet_vscnfet import (  # noqa: E402
    _pre_osdi,
    ensure_vscnfet_osdi,
    model_cards,
    run_osdi_netlist,
    subckt_library,
)
from eda_hub.shared.benchmark_paths import esop_pla_dir  # noqa: E402

HERE = Path(__file__).resolve().parent
DEFAULT_COVER = "misex1"
DWELL_NS = 20.0
EDGE_NS = 1.0
SAMPLE_NS = 15.0


@dataclass(frozen=True)
class Site:
    prefix: tuple[tuple[int, int], ...]
    kind: str
    left: str
    right: str
    out: str
    label: str
    boolean: str


def resolve_cover(spec: str | Path) -> Path:
    """A stem or a path whose file lives in benchmarks/esop-pla."""
    raw = str(spec).strip()
    path = Path(raw)
    root = esop_pla_dir().resolve()
    looks_like_path = path.suffix.lower() == ".esop" or path.is_absolute() or "/" in raw
    if not looks_like_path:
        return _cover_path(raw)
    candidate = path if path.is_absolute() else root / path.name
    if not candidate.is_file():
        candidate = root / path.name
    candidate = candidate.resolve()
    if candidate.parent != root or not candidate.is_file():
        raise EsopCoverError(f"ESOP cover {raw!r} is not in {root}.")
    return candidate


def spice_name(index: int, inputs: int) -> str:
    if inputs <= 26:
        return chr(ord("a") + index)
    return f"x{index}"


def ordered_product(cube: str, order: tuple[int, ...]) -> tuple[tuple[int, int], ...]:
    return tuple((index, int(cube[index])) for index in order if cube[index] != "-")


def _lit_text(var: int, pol: int, names: list[str]) -> str:
    return f"{names[var]}{'' if pol else chr(39)}"


def _prefix_text(prefix: tuple[tuple[int, int], ...], names: list[str]) -> str:
    return " ".join(_lit_text(var, pol, names) for var, pol in prefix)


def _rail(var: int, pol: int, names: list[str]) -> str:
    name = names[var]
    return name if pol else f"{name}_n"


def _node(prefix: tuple[tuple[int, int], ...], names: list[str]) -> str:
    # Keep the polarity digit in its own field so x1 polarity 0 is not x10.
    body = "_".join(f"{names[var]}_{pol}" for var, pol in prefix)
    return f"pre_{body}"


def _is_ung(prefix: tuple[tuple[int, int], ...]) -> bool:
    return len(prefix) == 2 and prefix[0][1] == 0 and prefix[1][1] == 0


def build_prefix_tree(
    products: dict[str, int], order: tuple[int, ...]
) -> dict[str, Any]:
    """Every ordered prefix of every XOR-merged cube, each shared prefix once."""
    fulls = [ordered_product(cube, order) for cube in products]
    nodes: set[tuple[tuple[int, int], ...]] = {()}
    children: dict[tuple[tuple[int, int], ...], set[tuple[int, int]]] = {}
    for full in fulls:
        prefix: tuple[tuple[int, int], ...] = ()
        for lit in full:
            nodes.add(prefix + (lit,))
            children.setdefault(prefix, set()).add(lit)
            prefix = prefix + (lit,)
    sites = [node for node in nodes if len(node) >= 2]
    ung = sum(1 for site in sites if _is_ung(site))
    return {
        "nodes": nodes,
        "children": children,
        "sites": sites,
        "n_umg": len(sites) - ung,
        "n_ung": ung,
        "and_depth": max((len(full) - 1 for full in fulls), default=0),
    }


def wire_site(prefix: tuple[tuple[int, int], ...], names: list[str]) -> Site:
    """Connect a trie node to the UNG/UMG pins used when the target is 0."""
    kind = "ung" if _is_ung(prefix) else "umg"
    if kind == "ung":
        left = names[prefix[0][0]]
        right = names[prefix[1][0]]
    elif len(prefix) == 2:
        left = _rail(prefix[0][0], prefix[0][1], names)
        right = _rail(prefix[1][0], prefix[1][1], names)
    else:
        left = _node(prefix[:-1], names)
        right = _rail(prefix[-1][0], prefix[-1][1], names)
    return Site(
        prefix=prefix,
        kind=kind,
        left=left,
        right=right,
        out=_node(prefix, names),
        label=_prefix_text(prefix, names),
        boolean=" AND ".join(_lit_text(var, pol, names) for var, pol in prefix),
    )


def _rank(prefix: tuple[tuple[int, int], ...], position: dict[int, int]) -> tuple[tuple[int, int], ...]:
    return tuple((position[var], pol) for var, pol in prefix)


def select_chain(
    tree: dict[str, Any], order: tuple[int, ...], names: list[str]
) -> list[Site]:
    """One path from the full trie. An empty trie yields no gates."""
    children: dict[tuple[tuple[int, int], ...], set[tuple[int, int]]] = tree["children"]
    position = {var: index for index, var in enumerate(order)}
    length2 = [site for site in tree["sites"] if len(site) == 2]
    both_neg = [site for site in length2 if _is_ung(site) and children.get(site)]
    with_child = [site for site in length2 if children.get(site)]
    pool = both_neg or with_child or list(tree["sites"])
    if not pool:
        return []
    head = min(pool, key=lambda site: _rank(site, position))
    chosen = [head]
    kids = children.get(head) or set()
    if kids:
        extension = min(kids, key=lambda lit: (position[lit[0]], lit[1]))
        chosen.append(head + (extension,))
    return [wire_site(prefix, names) for prefix in chosen]


def chain_variables(sites: list[Site]) -> list[int]:
    seen: list[int] = []
    for site in sites:
        for var, _pol in site.prefix:
            if var not in seen:
                seen.append(var)
    return seen


def prefix_holds(prefix: tuple[tuple[int, int], ...], assign: dict[int, int]) -> int:
    return int(all(assign[var] == pol for var, pol in prefix))


def patterns(variables: list[int]) -> list[dict[int, int]]:
    width = len(variables)
    rows = []
    for index in range(1 << width):
        rows.append(
            {
                var: (index >> (width - 1 - bit)) & 1
                for bit, var in enumerate(variables)
            }
        )
    return rows


def _output_bits(mask: int, outputs: int) -> str:
    return f"{mask:0{outputs}b}"


def _site_record(site: Site, children: set[tuple[int, int]], names: list[str]) -> dict[str, Any]:
    return {
        "prefix": site.label,
        "literals": [[var, pol] for var, pol in site.prefix],
        "kind": site.kind,
        "left": site.left,
        "right": site.right,
        "out": site.out,
        "boolean": site.boolean,
        "children": [_lit_text(var, pol, names) for var, pol in sorted(children)],
    }


def _chain_step(
    prefix: tuple[tuple[int, int], ...],
    names: list[str],
    children: dict[tuple[tuple[int, int], ...], set[tuple[int, int]]],
) -> dict[str, Any]:
    """One node of a product's prefix chain. Depth 1 is a rail; deeper nodes are gates."""
    var, pol = prefix[-1]
    if len(prefix) == 1:
        return {
            "depth": 1,
            "kind": "rail",
            "literal": _lit_text(var, pol, names),
            "node": _rail(var, pol, names),
        }
    site = wire_site(prefix, names)
    step = _site_record(site, children.get(prefix, set()), names)
    step["depth"] = len(prefix)
    step["node"] = site.out
    return step


def parse_cover(spec: str | Path) -> dict[str, Any]:
    """Read the whole cover and return the shared trie, not one path."""
    path = resolve_cover(spec)
    cover = load_esop_cover(path.read_text(encoding="utf-8", errors="replace"))
    products: dict[str, int] = cover["products"]
    inputs = int(cover["inputs"])
    outputs = int(cover["outputs"])
    order = literal_order(path.stem, inputs, products)
    names = [spice_name(index, inputs) for index in range(inputs)]
    tree = build_prefix_tree(products, order)
    shared = _count_sites(products, order, share=True)
    independent = _count_sites(products, order, share=False)
    if (tree["n_umg"], tree["n_ung"], tree["and_depth"]) != (
        shared["n_umg"],
        shared["n_ung"],
        shared["and_depth"],
    ):
        raise RuntimeError(
            f"{path.stem} trie census {tree['n_umg']}/{tree['n_ung']} "
            f"does not match the shared prefix count {shared['n_umg']}/{shared['n_ung']}."
        )
    children: dict[tuple[tuple[int, int], ...], set[tuple[int, int]]] = tree["children"]
    position = {var: index for index, var in enumerate(order)}
    all_sites = [
        wire_site(prefix, names)
        for prefix in sorted(tree["sites"], key=lambda site: (len(site), _rank(site, position)))
    ]
    rails = []
    for prefix in sorted(
        (node for node in tree["nodes"] if len(node) == 1),
        key=lambda site: _rank(site, position),
    ):
        var, pol = prefix[0]
        rails.append(
            {
                "literal": _lit_text(var, pol, names),
                "source": names[var],
                "node": _rail(var, pol, names),
            }
        )
    product_rows = []
    for cube, mask in sorted(products.items()):
        literals = ordered_product(cube, order)
        if not literals:
            terminal = "1"
        elif len(literals) == 1:
            terminal = _rail(literals[0][0], literals[0][1], names)
        else:
            terminal = _node(literals, names)
        bits = _output_bits(mask, outputs)
        chain = [
            _chain_step(literals[:length], names, children)
            for length in range(1, len(literals) + 1)
        ]
        if chain and chain[-1]["node"] != terminal:
            raise RuntimeError(f"{path.stem} chain for {cube} does not reach {terminal}.")
        if len(chain) != len(literals):
            raise RuntimeError(f"{path.stem} chain for {cube} dropped a prefix.")
        product_rows.append(
            {
                "cube": cube,
                "outputs": bits,
                "literals": [_lit_text(var, pol, names) for var, pol in literals],
                "terminal": terminal,
                "incidences": [index for index, bit in enumerate(bits) if bit == "1"],
                "chain": chain,
            }
        )
    record = {
        "cover": str(path),
        "benchmark": path.stem,
        "inputs": inputs,
        "outputs": outputs,
        "raw_rows": cover["raw_rows"],
        "products_merged": len(products),
        "input_labels": cover["labels"],
        "spice_names": names,
        "literal_order": [names[index] for index in order],
        "order_rule": (
            "published misex1 order (b, c, a, d, f, e, g, h)"
            if path.stem == "misex1" and inputs == 8
            else "occurrence frequency, ties broken by input index"
        ),
        "shared": {
            "n_umg": shared["n_umg"],
            "n_ung": shared["n_ung"],
            "sites": shared["sites"],
            "and_depth": shared["and_depth"],
        },
        "independent": {
            "n_umg": independent["n_umg"],
            "n_ung": independent["n_ung"],
            "sites": independent["sites"],
            "and_depth": independent["and_depth"],
        },
        "rails": rails,
        "sites": [
            _site_record(site, children.get(site.prefix, set()), names) for site in all_sites
        ],
        "products": product_rows,
        "chain_count": len(product_rows),
    }
    return {
        "path": path,
        "names": names,
        "order": order,
        "tree": tree,
        "record": record,
    }


def _pwl(levels: list[int], vdd: float) -> str:
    points: list[tuple[float, float]] = [(0.0, vdd if levels[0] else 0.0)]
    for index in range(1, len(levels)):
        previous = vdd if levels[index - 1] else 0.0
        level = vdd if levels[index] else 0.0
        points.append((index * DWELL_NS, previous))
        points.append((index * DWELL_NS + EDGE_NS, level))
    points.append((len(levels) * DWELL_NS, vdd if levels[-1] else 0.0))
    body = " ".join(f"{time:g}n {value:g}" for time, value in points)
    return f"PWL({body})"


def _cells() -> str:
    return """
* UMG(a,b,0) from the static-CMOS cell: y = a AND b. The target pin is vss.
.subckt umg_and a b y vdd vss
xvp a vp vdd vss buf2
xxq b vss vq vdd vss xor2
xinv_a a na vdd vss inv
xn_ac na vss acn vdd vss nand2
xinv_ac acn ac vdd vss inv
xn_ab a b abn vdd vss nand2
xinv_ab abn ab vdd vss inv
xxr ac ab y vdd vss xor2
.ends
* UNG cell with target vss. y = NOR(a,b), the length-2 double-negative prefix.
.subckt ung_nor a b y vdd vss
xvp a vp vdd vss buf2
xvq b vq vdd vss buf2
xina a na vdd vss inv
xinb b nb vdd vss inv
xn_or na nb orn vdd vss nand2
xinv_or orn vor vdd vss inv
xxr vss vor y vdd vss xor2
.ends
"""


def build_chain_netlist(
    stem: str,
    chain: list[Site],
    names: list[str],
    variables: list[int],
    rows: list[dict[int, int]],
    full_sites: int,
    params: CntfetParams,
    osdi: str,
) -> str:
    umg_neg = []
    for site in chain:
        if site.kind != "umg":
            continue
        for var, pol in site.prefix:
            if pol == 0 and _rail(var, 0, names) in {site.left, site.right}:
                umg_neg.append(var)
    inverted = sorted(set(umg_neg))
    chain_text = " -> ".join(site.label for site in chain) or "rails only"
    lines = [
        f"* {stem} prefix chain {chain_text}; full trie has {full_sites} sites. Stanford VS-CNFET 1.0.1",
        f".title {stem}_prefix_chain",
        _pre_osdi(osdi).rstrip(),
        model_cards(params, tunneling=False).rstrip(),
        subckt_library().rstrip(),
        _cells().rstrip(),
        f"Vsupply vdd 0 DC {params.vdd}",
    ]
    for var in variables:
        levels = [row[var] for row in rows]
        lines.append(f"V{names[var]} {names[var]} 0 {_pwl(levels, params.vdd)}")
    for var in inverted:
        lines.append(f"xinv_{names[var]} {names[var]} {_rail(var, 0, names)} vdd 0 inv")
    for index, site in enumerate(chain):
        cell = "ung_nor" if site.kind == "ung" else "umg_and"
        lines.append(f"x{site.kind}{index} {site.left} {site.right} {site.out} vdd 0 {cell}")
        lines.append(f"C{site.out} {site.out} 0 {params.cgate_ff}f")
    stop = max(len(rows), 1) * DWELL_NS
    lines.extend(
        [
            f".tran 5p {stop:g}n 0 5p",
            ".option reltol=1e-3 method=gear maxord=2 gmin=1e-12 cshunt=1e-15 rshunt=1e12 itl4=200",
            f".measure tran pavg AVG PAR('v(vdd)*abs(i(Vsupply))') FROM=4n TO={stop - 5:g}n",
            ".end",
            "",
        ]
    )
    return "\n".join(lines) + "\n"


def _critical_product(record: dict[str, Any]) -> dict[str, Any]:
    return max(record["products"], key=lambda product: (len(product["literals"]), product["cube"]))


def build_cover_netlist(
    record: dict[str, Any],
    params: CntfetParams,
    osdi: str,
    *,
    sites: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Stamp every shared site. Pulse the first literal so the edge crosses the whole product."""
    names: list[str] = record["spice_names"]
    name_set = set(names)
    chosen = record["sites"] if sites is None else sites
    product = _critical_product(record)
    last = product["chain"][-1]
    literals = last.get("literals") or []
    if not literals:
        raise RuntimeError(f"{record['benchmark']} has no gate on its longest product.")
    pulsed_var, pulsed_pol = literals[0]
    held = {var: pol for var, pol in literals[1:]}
    inverted = sorted(
        {
            pin[: -len("_n")]
            for site in chosen
            if site["kind"] == "umg"
            for pin in (site["left"], site["right"])
            if pin.endswith("_n") and pin[: -len("_n")] in name_set
        }
    )
    referenced = set(held) | {pulsed_var}
    for site in chosen:
        for pin in (site["left"], site["right"]):
            if pin in name_set:
                referenced.add(names.index(pin))
            elif pin.endswith("_n") and pin[: -len("_n")] in name_set:
                referenced.add(names.index(pin[: -len("_n")]))
    v_true = params.vdd if pulsed_pol else 0.0
    v_false = params.vdd - v_true
    lines = [
        (
            f"* {record['benchmark']} shared prefix trie, {len(chosen)} sites. "
            f"Longest product {product['boolean'] if 'boolean' in product else ' '.join(product['literals'])}."
        ),
        f".title {record['benchmark']}_prefix_trie",
        _pre_osdi(osdi).rstrip(),
        model_cards(params, tunneling=False).rstrip(),
        subckt_library().rstrip(),
        _cells().rstrip(),
        f"Vsupply vdd 0 DC {params.vdd}",
    ]
    for var in sorted(referenced):
        if var == pulsed_var:
            lines.append(
                f"V{names[var]} {names[var]} 0 PULSE({v_false:g} {v_true:g} 5n 1n 1n 15n 50n)"
            )
        else:
            level = params.vdd if held.get(var, 0) else 0.0
            lines.append(f"V{names[var]} {names[var]} 0 DC {level:g}")
    for var in inverted:
        lines.append(f"xinv_{var} {var} {var}_n vdd 0 inv")
    for index, site in enumerate(chosen):
        cell = "ung_nor" if site["kind"] == "ung" else "umg_and"
        lines.append(f"xsite{index} {site['left']} {site['right']} {site['out']} vdd 0 {cell}")
        lines.append(f"C{site['out']} {site['out']} 0 {params.cgate_ff}f")
    output = product["terminal"]
    probe = names[pulsed_var]
    vmid = params.vdd / 2.0
    lines.extend(
        [
            ".tran 5p 45n 0 5p",
            ".option reltol=1e-3 method=gear maxord=2 gmin=1e-12 cshunt=1e-15 rshunt=1e12 itl4=200",
            f".measure tran td_inv_r TRIG v({probe}) VAL={vmid} RISE=1 TARG v({output}) VAL={vmid} FALL=1",
            f".measure tran td_inv_f TRIG v({probe}) VAL={vmid} FALL=1 TARG v({output}) VAL={vmid} RISE=1",
            f".measure tran td_same_r TRIG v({probe}) VAL={vmid} RISE=1 TARG v({output}) VAL={vmid} RISE=1",
            f".measure tran td_same_f TRIG v({probe}) VAL={vmid} FALL=1 TARG v({output}) VAL={vmid} FALL=1",
            ".measure tran pavg AVG PAR('v(vdd)*abs(i(Vsupply))') FROM=4n TO=40n",
            ".end",
            "",
        ]
    )
    devices = 50 * sum(site["kind"] == "umg" for site in chosen)
    devices += 34 * sum(site["kind"] == "ung" for site in chosen)
    devices += 2 * len(inverted)
    return {
        "netlist": "\n".join(lines) + "\n",
        "product": product,
        "probe": probe,
        "output": output,
        "devices": devices,
        "sites": len(chosen),
    }


def cover_layout(record: dict[str, Any], channels: int, params: CntfetParams) -> dict[str, float | int]:
    """Same channel layout as the single-gate table, applied to the stamped trie."""
    from eda_hub.pages.post_cmos.architecture_cost import _cntfet_device_area_um2

    dev_um2 = _cntfet_device_area_um2(params.lch_nm, params.dcnt_nm)
    io_w = max(int(record["inputs"]), 1)
    row_height_um = max(4.0 * params.lch_nm / 1000.0, 0.04)
    devices_per_row = max(io_w * 2, 4)
    n_rows = max(1, math.ceil(channels / devices_per_row))
    core_um2 = channels * dev_um2 * 2.2
    routing_um2 = n_rows * row_height_um * io_w * 0.35
    pitch_um = math.sqrt(dev_um2) * 3.0
    wirelength_um = n_rows * pitch_um * io_w * 1.2 + channels * pitch_um * 0.25
    return {
        "area_um2": round(core_um2 + routing_um2, 4),
        "wirelength_um": round(wirelength_um, 4),
        "core_area_um2": round(core_um2, 4),
        "routing_area_um2": round(routing_um2, 4),
        "io_width": io_w,
        "channels": channels,
    }


def _metric_from_run(record: dict[str, Any], built: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    from eda_hub.pages.post_cmos.cntfet_vscnfet import _gate_edge_pair

    measures = result.get("measures") or {}
    pair = _gate_edge_pair(measures)
    pavg = measures.get("pavg")
    product = built["product"]
    return {
        "benchmark": record["benchmark"],
        "scope": (
            f"shared trie, {built['sites']} stamped sites, one transition of "
            + " ".join(product["literals"])
        ),
        "sites": built["sites"],
        "stamped_vscnfet_devices": built["devices"],
        "critical_literals": product["literals"],
        "critical_output": built["output"],
        "pulsed_input": built["probe"],
        "t_plh_ps": pair[0] * 1e12 if pair else None,
        "t_phl_ps": pair[1] * 1e12 if pair else None,
        "pavg_w": pavg,
        **cover_layout(record, built["devices"], CntfetParams()),
        "ok": bool(result.get("ok")) and pair is not None,
        "ngspice_ok": bool(result.get("ok")),
        "error": result.get("error"),
    }


def measure_cover(spec: str | Path = DEFAULT_COVER) -> dict[str, Any]:
    """Parse the cover, then simulate the shared trie with ngspice-osdi."""
    parsed = write_parse(spec)
    record = parsed["record"]
    params = CntfetParams()
    osdi = ensure_vscnfet_osdi()
    built = build_cover_netlist(record, params, osdi)
    if not built["netlist"].startswith("*"):
        raise RuntimeError("The deck title was discarded; the first line must be a comment.")
    deck_path = HERE / "decks" / f"{record['benchmark']}_trie.cir"
    deck_path.write_text(built["netlist"], encoding="utf-8")
    result = run_osdi_netlist(
        built["netlist"],
        label=f"{record['benchmark']}_prefix_trie",
        waveform_exprs=(f"v({built['probe']})", f"v({built['output']})"),
        waveform_columns=(built["probe"], built["output"]),
        timeout_s=900,
    )
    metric = _metric_from_run(record, built, result)
    metric["deck"] = str(deck_path)
    metric["full_parse"] = record["full_parse"]
    if not metric["ok"]:
        product = built["product"]
        wanted = {" ".join(product["literals"][:length]) for length in range(2, len(product["literals"]) + 1)}
        critical_sites = [site for site in record["sites"] if site["prefix"] in wanted]
        critical = build_cover_netlist(record, params, osdi, sites=critical_sites)
        critical_path = HERE / "decks" / f"{record['benchmark']}_critical.cir"
        critical_path.write_text(critical["netlist"], encoding="utf-8")
        critical_result = run_osdi_netlist(
            critical["netlist"],
            label=f"{record['benchmark']}_critical_chain",
            waveform_exprs=(f"v({critical['probe']})", f"v({critical['output']})"),
            waveform_columns=(critical["probe"], critical["output"]),
            timeout_s=900,
        )
        metric["full_trie"] = {
            "ok": False,
            "error": result.get("error"),
            "log_tail": result.get("log_tail"),
        }
        metric.update(_metric_from_run(record, critical, critical_result))
        metric["deck"] = str(critical_path)
        metric["full_trie_deck"] = str(deck_path)
        metric["scope"] = (
            "longest product chain after the full trie transient did not return both edges; "
            + metric["scope"]
        )
    out = HERE / "out" / f"{record['benchmark']}_metric.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    metric["log_tail"] = result.get("log_tail")
    out.write_text(json.dumps(metric, indent=2) + "\n", encoding="utf-8")
    metric["metric"] = str(out)
    return metric


def write_parse(spec: str | Path = DEFAULT_COVER) -> dict[str, Any]:
    """Write the full Algorithm 2 parse. select_chain is not called."""
    parsed = parse_cover(spec)
    path: Path = parsed["path"]
    full_path = HERE / "decks" / f"{path.stem}_full.json"
    full_path.parent.mkdir(parents=True, exist_ok=True)
    record: dict[str, Any] = parsed["record"]
    record["full_parse"] = str(full_path)
    full_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    parsed["full_path"] = full_path
    return parsed


def prepare(spec: str | Path = DEFAULT_COVER) -> dict[str, Any]:
    parsed = write_parse(spec)
    path: Path = parsed["path"]
    names: list[str] = parsed["names"]
    record: dict[str, Any] = parsed["record"]
    chain = select_chain(parsed["tree"], parsed["order"], names)
    variables = chain_variables(chain)
    rows = patterns(variables)
    params = CntfetParams()
    osdi = ensure_vscnfet_osdi()
    netlist = build_chain_netlist(
        path.stem,
        chain,
        names,
        variables,
        rows,
        record["shared"]["sites"],
        params,
        osdi,
    )
    if not netlist.startswith("*"):
        raise RuntimeError("The deck title was discarded; the first line must be a comment.")
    deck_path = HERE / "decks" / f"{path.stem}_prefix_chain.cir"
    deck_path.parent.mkdir(parents=True, exist_ok=True)
    deck_path.write_text(netlist, encoding="utf-8")
    record["spice_sample"] = {
        "deck": str(deck_path),
        "osdi": osdi,
        "stimuli": [names[var] for var in variables],
        "patterns": len(rows),
        "dwell_ns": DWELL_NS,
        "edge_ns": EDGE_NS,
        "prefixes": [site.label for site in chain],
        "scope": "one sample path; the cover parse is the product chains",
    }
    return {
        "record": record,
        "netlist": netlist,
        "sites": chain,
        "names": names,
        "variables": variables,
        "rows": rows,
        "params": params,
        "deck_path": deck_path,
        "result_path": HERE / "out" / f"{path.stem}_prefix_chain_result.json",
    }


def _settled(rows: list[list[float]], column: int, time_ns: float) -> float:
    target = time_ns * 1e-9
    return min(rows, key=lambda row: abs(row[0] - target))[column]


def simulate(prepared: dict[str, Any] | None = None) -> dict[str, Any]:
    prepared = prepared or prepare()
    sites: list[Site] = prepared["sites"]
    names: list[str] = prepared["names"]
    variables: list[int] = prepared["variables"]
    rows: list[dict[int, int]] = prepared["rows"]
    params: CntfetParams = prepared["params"]
    columns = [names[var] for var in variables] + [site.out for site in sites]
    result = run_osdi_netlist(
        prepared["netlist"],
        label=f"{prepared['record']['benchmark']}_prefix_chain",
        waveform_exprs=tuple(f"v({name})" for name in columns) or None,
        waveform_columns=tuple(columns) or None,
        timeout_s=600,
    )
    waveform = result.get("waveform") or {}
    samples = waveform.get("rows") or []
    checks = []
    mismatches = 0
    if sites and samples:
        for index, assign in enumerate(rows):
            time_ns = index * DWELL_NS + SAMPLE_NS
            observed = {
                name: _settled(samples, column + 1, time_ns)
                for column, name in enumerate(columns)
            }
            expected = {site.out: prefix_holds(site.prefix, assign) for site in sites}
            row_ok = True
            for site in sites:
                level = 1 if observed[site.out] >= params.vdd / 2 else 0
                if level != expected[site.out]:
                    row_ok = False
                    mismatches += 1
            checks.append(
                {
                    "pattern": "".join(str(assign[var]) for var in variables),
                    "time_ns": time_ns,
                    "expected": expected,
                    "volts": {name: round(value, 4) for name, value in observed.items()},
                    "ok": row_ok,
                }
            )
    report = {
        "benchmark": prepared["record"]["benchmark"],
        "ok": bool(result.get("ok")) and mismatches == 0 and (not sites or len(checks) == len(rows)),
        "ngspice_ok": bool(result.get("ok")),
        "mismatches": mismatches,
        "patterns_checked": len(checks),
        "pavg_w": (result.get("measures") or {}).get("pavg"),
        "error": result.get("error"),
        "checks": checks,
        "log_tail": result.get("log_tail"),
    }
    result_path: Path = prepared["result_path"]
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def parse_all() -> dict[str, Any]:
    """Run the full prefix-chain parse on every cover. The summary lists each one."""
    failures = []
    covers = []
    for path in sorted(esop_pla_dir().glob("*.esop"), key=lambda item: item.stem.lower()):
        try:
            record = parse_cover(path)["record"]
        except Exception as exc:
            failures.append({"cover": path.name, "error": f"{type(exc).__name__}: {exc}"})
            continue
        covers.append(
            {
                "benchmark": record["benchmark"],
                "inputs": record["inputs"],
                "outputs": record["outputs"],
                "raw_rows": record["raw_rows"],
                "products": record["products_merged"],
                "chains": record["chain_count"],
                "rails": len(record["rails"]),
                "shared_umg": record["shared"]["n_umg"],
                "shared_ung": record["shared"]["n_ung"],
                "shared_sites": record["shared"]["sites"],
                "and_depth": record["shared"]["and_depth"],
            }
        )
    summary = {
        "directory": str(esop_pla_dir()),
        "files": len(covers) + len(failures),
        "parsed": len(covers),
        "inputs_above_26": sum(1 for row in covers if row["inputs"] > 26),
        "failures": failures,
        "covers": covers,
    }
    out = HERE / "decks" / "all_covers.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    summary["summary"] = str(out)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Parse every product prefix chain of an esop-pla cover."
    )
    parser.add_argument("--cover", default=DEFAULT_COVER, help="Stem or path inside benchmarks/esop-pla.")
    parser.add_argument("--run", action="store_true", help="Also simulate one sample path with ngspice-osdi.")
    parser.add_argument(
        "--metric",
        action="store_true",
        help="Simulate the shared trie with ngspice-osdi and write delay and power.",
    )
    parser.add_argument("--all", action="store_true", help="Parse every cover and write decks/all_covers.json.")
    args = parser.parse_args()
    if args.all:
        summary = parse_all()
        print(
            f"parsed {summary['parsed']}/{summary['files']} covers "
            f"({summary['inputs_above_26']} with more than 26 inputs)"
        )
        print(f"summary {summary['summary']}")
        for failure in summary["failures"]:
            print(f"{failure['cover']}: {failure['error']}")
        raise SystemExit(0 if not summary["failures"] else 1)
    if args.metric:
        metric = measure_cover(args.cover)
        print(
            f"{metric['benchmark']}: sites {metric['sites']}, "
            f"devices {metric['stamped_vscnfet_devices']}, "
            f"area {metric['area_um2']} µm², WL {metric['wirelength_um']} µm, "
            f"tPLH {metric['t_plh_ps']} ps, tPHL {metric['t_phl_ps']} ps, "
            f"pavg {metric['pavg_w']} W, ok={metric['ok']}"
        )
        print(metric["scope"])
        print(f"metric {metric['metric']}")
        raise SystemExit(0 if metric["ok"] else 1)
    if args.run:
        prepared = prepare(args.cover)
        record = prepared["record"]
    else:
        parsed = write_parse(args.cover)
        record = parsed["record"]
        prepared = None
    print(
        f"{record['benchmark']}: {record['raw_rows']} cube lines, "
        f"{record['products_merged']} products, {record['chain_count']} prefix chains, "
        f"{record['shared']['n_umg']} UMG + {record['shared']['n_ung']} UNG"
    )
    print(f"full parse {record['full_parse']}")
    if args.run and prepared is not None:
        print(f"sample deck {prepared['deck_path']}")
        report = simulate(prepared)
        print(
            f"ngspice ok={report['ngspice_ok']} mismatches={report['mismatches']} "
            f"patterns={report['patterns_checked']}"
        )
        if report["error"]:
            print(report["error"])
        raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
