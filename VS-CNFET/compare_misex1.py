"""Stamp and measure the misex1 AND planes compared in the manuscript table.

The shared trie measurement stays in prefix_chain.py. This script adds the
independent UMG/UNG prefix and the Fazel, Mitra, and Tara AND planes, using
the same Stanford VS-CNFET static-CMOS stamp, pulse, and channel layout.
The XOR plane is not stamped.
"""
from __future__ import annotations

import argparse
import copy
import io
import json
import contextlib
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[0]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
CALC = Path("/mnt/HC_Volume_105482360/Data/eda/calculate-rpla-cost")
if str(CALC) not in sys.path:
    sys.path.insert(0, str(CALC))

from prefix_chain import (  # noqa: E402
    _cells,
    _node,
    cover_layout,
    parse_cover,
    spice_name,
)
from eda_hub.pages.post_cmos.cntfet_models import CntfetParams  # noqa: E402
from eda_hub.pages.post_cmos.cntfet_vscnfet import (  # noqa: E402
    _gate_edge_pair,
    _pre_osdi,
    ensure_vscnfet_osdi,
    model_cards,
    run_osdi_netlist,
    subckt_library,
)
from eda_hub.shared.function import Function  # noqa: E402
from eda_hub.shared.product import Product  # noqa: E402
from eda_hub.shared.rpla import RPLA  # noqa: E402
from eda_hub.pages.benchmarks.esop_cost import (  # noqa: E402
    _resolve_esop_file,
    _safe_load_rpla_from_esop,
)
from eda_hub.pages.benchmarks.mitra2016_calculation import Mitra2016Calculation  # noqa: E402
from eda_hub.pages.benchmarks.tara2016_calculation import Tara2016Calculation  # noqa: E402
from eda_hub.tools import resolve_ngspice_osdi_executable  # noqa: E402

COVER = "misex1"
CRITICAL_CUBE = "01000---"  # b c' a' d' e' in published order
DEVICES = {"umg": 50, "ung": 34, "toffoli": 30, "tb": 76, "f2g": 36, "inv": 2}


def _extra_cells() -> str:
    return """
* Toffoli with target 0: y = a AND b. P and Q pass the controls.
.subckt toffoli_and a b y vdd vss
xvp a vp vdd vss buf2
xvq b vq vdd vss buf2
xnab a b nab vdd vss nand2
xinv_ab nab vab vdd vss inv
xxr vss vab y vdd vss xor2
Cvp vp 0 2f
Cvq vq 0 2f
.ends
* TB/NMG: P=A^B, Q=B&!C ^ A&C, R=!B&C ^ A&!C.
.subckt tb_gate a b c p q r vdd vss
xxp a b p vdd vss xor2
xinv_b b nb vdd vss inv
xinv_c c nc vdd vss inv
xn_bnc b nc bncn vdd vss nand2
xinv_bnc bncn bnc vdd vss inv
xn_ac a c acn vdd vss nand2
xinv_ac acn ac vdd vss inv
xxq bnc ac q vdd vss xor2
xn_nbc nb c nbcn vdd vss nand2
xinv_nbc nbcn nbc vdd vss inv
xn_anc a nc ancn vdd vss nand2
xinv_anc ancn anc vdd vss inv
xxr nbc anc r vdd vss xor2
.ends
* Feynman double gate: P=A, Q=A^B, R=A^C.
.subckt f2g a b c p q r vdd vss
xbp a p vdd vss buf2
xxq a b q vdd vss xor2
xxr a c r vdd vss xor2
.ends
"""


def _load_rpla(cover: str = COVER):
    esop = _resolve_esop_file("esop-pla", "", cover, f"{cover}.esop")
    rpla = RPLA()
    rpla.functions = []
    rpla.products = []
    rpla.patternsOfProduct = []
    rpla.totalLiterals = 0
    rpla.totalProducts = 0
    rpla.totalOutputs = 0
    _safe_load_rpla_from_esop(
        esop_file=esop, rpla=rpla, RPLA=RPLA, Function=Function, Product=Product
    )
    return rpla


def _rail(names: list[str], var: int, pol: int) -> str:
    return names[var] if pol else f"{names[var]}_n"


class Deck:
    def __init__(self, names: list[str]):
        self.names = names
        self.lines: list[str] = []
        self.inverted: set[int] = set()
        self.counts = {key: 0 for key in DEVICES}
        self.products: list[dict[str, Any]] = []
        self.serial = 0

    def need_rail(self, var: int, pol: int) -> str:
        if pol == 0:
            self.inverted.add(var)
        return _rail(self.names, var, pol)

    def add(self, line: str) -> None:
        self.lines.append(line)

    def load(self, node: str) -> None:
        self.add(f"C{node} {node} 0 2f")

    def stamp_umg(self, left: str, right: str, out: str) -> None:
        self.counts["umg"] += 1
        self.add(f"x{out} {left} {right} {out} vdd 0 umg_and")
        self.load(out)

    def stamp_ung(self, left: str, right: str, out: str) -> None:
        self.counts["ung"] += 1
        self.add(f"x{out} {left} {right} {out} vdd 0 ung_nor")
        self.load(out)

    def stamp_toffoli(self, left: str, right: str, out: str) -> None:
        self.counts["toffoli"] += 1
        self.add(f"x{out} {left} {right} {out} vdd 0 toffoli_and")
        self.load(out)

    def stamp_tb(self, a: str, b: str, c: str) -> tuple[str, str, str]:
        self.serial += 1
        tag = f"tb{self.serial}"
        p, q, r = f"{tag}p", f"{tag}q", f"{tag}r"
        self.counts["tb"] += 1
        self.add(f"x{tag} {a} {b} {c} {p} {q} {r} vdd 0 tb_gate")
        self.load(p)
        self.load(q)
        self.load(r)
        return p, q, r

    def stamp_f2g(self, a: str) -> str:
        self.serial += 1
        tag = f"f2g{self.serial}"
        p, q, r = f"{tag}p", f"{tag}q", f"{tag}r"
        self.counts["f2g"] += 1
        self.add(f"x{tag} {a} 0 0 {p} {q} {r} vdd 0 f2g")
        self.load(p)
        self.load(q)
        self.load(r)
        return q

    def devices(self) -> int:
        total = sum(DEVICES[key] * self.counts[key] for key in ("umg", "ung", "toffoli", "tb", "f2g"))
        total += DEVICES["inv"] * len(self.inverted)
        return total


def _ordered_literals(cube: str, order: tuple[int, ...]) -> list[tuple[int, int]]:
    return [(var, int(cube[var])) for var in order if cube[var] != "-"]


def build_independent(parsed: dict[str, Any]) -> Deck:
    record = parsed["record"]
    names = parsed["names"]
    order = parsed["order"]
    deck = Deck(names)
    for index, product in enumerate(record["products"]):
        cube = product["cube"]
        lits = _ordered_literals(cube, order)
        node = None
        for length in range(2, len(lits) + 1):
            prefix = lits[:length]
            out = f"ind{index}_{length}"
            if length == 2 and prefix[0][1] == 0 and prefix[1][1] == 0:
                deck.stamp_ung(names[prefix[0][0]], names[prefix[1][0]], out)
            elif length == 2:
                deck.stamp_umg(
                    deck.need_rail(prefix[0][0], prefix[0][1]),
                    deck.need_rail(prefix[1][0], prefix[1][1]),
                    out,
                )
            else:
                deck.stamp_umg(node, deck.need_rail(prefix[-1][0], prefix[-1][1]), out)
            node = out
        deck.products.append({"cube": cube, "node": node, "literals": lits})
    return deck


def build_shared(parsed: dict[str, Any]) -> Deck:
    record = parsed["record"]
    names = parsed["names"]
    deck = Deck(names)
    for site in record["sites"]:
        if site["kind"] == "ung":
            deck.stamp_ung(site["left"], site["right"], site["out"])
        else:
            for pin in (site["left"], site["right"]):
                if pin.endswith("_n") and pin[:-2] in names:
                    deck.inverted.add(names.index(pin[:-2]))
            deck.stamp_umg(site["left"], site["right"], site["out"])
    order = tuple(names.index(name) for name in record["literal_order"])
    for product in record["products"]:
        deck.products.append(
            {
                "cube": product["cube"],
                "node": product["terminal"],
                "literals": _ordered_literals(product["cube"], order),
            }
        )
    return deck


def build_nct_shared(parsed: dict[str, Any]) -> Deck:
    """One Toffoli per shared prefix. A negative literal uses its polarity rail."""
    record = parsed["record"]
    names = parsed["names"]
    deck = Deck(names)
    for site in record["sites"]:
        literals = [(int(var), int(pol)) for var, pol in site["literals"]]
        if len(literals) < 2:
            continue
        if len(literals) == 2:
            left = deck.need_rail(literals[0][0], literals[0][1])
        else:
            left = _node(tuple(literals[:-1]), names)
        right = deck.need_rail(literals[-1][0], literals[-1][1])
        deck.stamp_toffoli(left, right, site["out"])
    order = tuple(names.index(name) for name in record["literal_order"])
    for product in record["products"]:
        deck.products.append(
            {
                "cube": product["cube"],
                "node": product["terminal"],
                "literals": _ordered_literals(product["cube"], order),
            }
        )
    return deck


def build_fazel(parsed: dict[str, Any]) -> Deck:
    record = parsed["record"]
    names = parsed["names"]
    order = parsed["order"]
    deck = Deck(names)
    for index, product in enumerate(record["products"]):
        cube = product["cube"]
        lits = _ordered_literals(cube, order)
        node = None
        for length in range(2, len(lits) + 1):
            prefix = lits[:length]
            out = f"faz{index}_{length}"
            left = deck.need_rail(prefix[0][0], prefix[0][1]) if length == 2 else node
            right = deck.need_rail(prefix[-1][0], prefix[-1][1])
            deck.stamp_toffoli(left, right, out)
            node = out
        deck.products.append({"cube": cube, "node": node, "literals": lits})
    return deck


def build_mitra(rpla) -> tuple[Deck, Mitra2016Calculation]:
    snap = SimpleNamespace(
        functions=copy.deepcopy(rpla.functions),
        products=copy.deepcopy(rpla.products),
    )
    mitra = Mitra2016Calculation(snap, rpla.totalLiterals, quiet=True)
    with contextlib.redirect_stdout(io.StringIO()):
        mitra.ordering_products_alg3()
    names = [spice_name(i, rpla.totalLiterals) for i in range(rpla.totalLiterals)]
    deck = Deck(names)
    stored: dict[str, str] = {}
    skipped: set[int] = set()
    n_lit = mitra._opt_total_literals
    serial = 0

    def fresh() -> str:
        nonlocal serial
        serial += 1
        return f"mit{serial}"

    for g in range(n_lit - 1):
        for h in range(g + 1, n_lit):
            swap = 0
            for i in range(len(mitra.products)):
                if i in skipped:
                    continue
                if mitra._product_contains_literals(i, [g, h]):
                    swap += 1
            if swap <= 0:
                continue
            for i in range(len(mitra.products)):
                size = mitra.products[i].getSize()
                if size <= 1:
                    if i in skipped:
                        continue
                    if mitra._product_contains_literal(i, h) or mitra._product_contains_literal(i, g):
                        skipped.add(i)
                        cube = mitra.products[i].bitPattern
                        lits = _ordered_literals(cube, tuple(range(n_lit)))
                        node = "0" if not lits else deck.need_rail(lits[0][0], lits[0][1])
                        deck.products.append({"cube": cube, "node": node, "literals": lits})
                    continue
                if i in skipped:
                    continue
                bp = mitra._canonical_bit_pattern(mitra.products[i].bitPattern)
                if bp in stored:
                    node = stored.pop(bp)
                    skipped.add(i)
                    deck.products.append(
                        {
                            "cube": mitra.products[i].bitPattern,
                            "node": node,
                            "literals": _ordered_literals(mitra.products[i].bitPattern, tuple(range(n_lit))),
                        }
                    )
                    continue
                if not mitra._product_contains_literals(i, [g, h]):
                    continue
                swap -= 1
                la = mitra._signed_literal_from_product(i, g)
                lb = mitra._signed_literal_from_product(i, h)
                pivot, _template = mitra._op_and(la, lb, swap)
                out = fresh()
                both_neg = la < 0 and lb < 0
                if both_neg:
                    deck.stamp_ung(names[abs(la) - 1], names[abs(lb) - 1], out)
                else:
                    deck.stamp_umg(
                        deck.need_rail(abs(la) - 1, 1 if la > 0 else 0),
                        deck.need_rail(abs(lb) - 1, 1 if lb > 0 else 0),
                        out,
                    )
                node = out
                if size > 2:
                    prefix_node = node
                    prefix_pat = pivot
                    for j in range(h + 1, n_lit):
                        if not mitra._product_contains_literal(i, j):
                            continue
                        prefix_node = node
                        prefix_pat = pivot
                        lj = mitra._signed_literal_from_product(i, j)
                        pivot, _template = mitra._op_and_garbage(pivot or "", lj, swap_flag=1)
                        out = fresh()
                        deck.stamp_umg(node, deck.need_rail(abs(lj) - 1, 1 if lj > 0 else 0), out)
                        node = out
                    if prefix_pat is not None:
                        stored[mitra._canonical_bit_pattern(prefix_pat)] = prefix_node
                    skipped.add(i)
                else:
                    if pivot is not None:
                        stored[mitra._canonical_bit_pattern(pivot)] = node
                    skipped.add(i)
                deck.products.append(
                    {
                        "cube": mitra.products[i].bitPattern,
                        "node": node,
                        "literals": _ordered_literals(mitra.products[i].bitPattern, tuple(range(n_lit))),
                    }
                )
    if len(deck.products) != len(mitra.products):
        seen = {product["cube"] for product in deck.products}
        for product in mitra.products:
            if product.bitPattern in seen:
                continue
            cube = product.bitPattern
            lits = _ordered_literals(cube, tuple(range(n_lit)))
            node = "0" if not lits else deck.need_rail(lits[0][0], lits[0][1])
            deck.products.append({"cube": cube, "node": node, "literals": lits})
    if len(deck.products) != len(mitra.products):
        raise RuntimeError(
            f"Mitra stamp covered {len(deck.products)} products, expected {len(mitra.products)}."
        )
    return deck, mitra


def _tara_pair(deck: Deck, left: str, right: str, pol_l: int, pol_r: int) -> tuple[str, str | None]:
    """Return the product node and, for a mixed pair, the dual node."""
    if pol_l == 1 and pol_r == 1:
        _p, q, _r = deck.stamp_tb(left, "0", right)
        return q, None
    if pol_l == 1 and pol_r == 0:
        _p, q, r = deck.stamp_tb("0", left, right)
        return q, r
    if pol_l == 0 and pol_r == 1:
        _p, q, r = deck.stamp_tb("0", left, right)
        return r, q
    _p, _q, summed = deck.stamp_tb(left, "0", right)
    inv, _q2, _r2 = deck.stamp_tb(summed, "vdd", "vdd")
    return inv, None


def build_tara(rpla) -> tuple[Deck, Tara2016Calculation]:
    snap = SimpleNamespace(
        functions=copy.deepcopy(rpla.functions),
        products=copy.deepcopy(rpla.products),
    )
    tara = Tara2016Calculation(snap, rpla.totalLiterals, quiet=True)
    with contextlib.redirect_stdout(io.StringIO()):
        tara.andPlane()
    names = [spice_name(i, rpla.totalLiterals) for i in range(rpla.totalLiterals)]
    deck = Deck(names)
    signed_uses: dict[tuple[int, str], int] = {}
    for prod in tara.products:
        for var, bit in tara._product_lits(prod):
            signed_uses[(var, bit)] = signed_uses.get((var, bit), 0) + 1
    primary_used: set[tuple[int, str]] = set()
    produced: dict[tuple[int, int, int, int], str] = {}
    for index, prod in enumerate(tara.products):
        lits = [(var, int(bit)) for var, bit in tara._product_lits(prod)]
        if not lits:
            continue
        first_var, first_pol = lits[0]
        first_key = (first_var, str(first_pol))
        if signed_uses.get(first_key, 0) <= 1 or first_key not in primary_used:
            primary_used.add(first_key)
            first_node = names[first_var]
        else:
            first_node = deck.stamp_f2g(names[first_var])
        if len(lits) < 2:
            deck.products.append({"cube": prod.bitPattern, "node": first_node, "literals": lits})
            continue
        second_var, second_pol = lits[1]
        key = (first_var, first_pol, second_var, second_pol)
        if key in produced:
            node = produced[key]
        else:
            node, dual = _tara_pair(deck, first_node, names[second_var], first_pol, second_pol)
            produced[key] = node
            if dual is not None:
                produced[(first_var, 1 - first_pol, second_var, 1 - second_pol)] = dual
        for var, pol in lits[2:]:
            if pol == 1:
                _p, q, _r = deck.stamp_tb(node, "0", names[var])
                node = q
            else:
                _p, q, _r = deck.stamp_tb("0", node, names[var])
                node = q
        deck.products.append({"cube": prod.bitPattern, "node": node, "literals": lits})
    return deck, tara


def _critical(deck: Deck) -> dict[str, Any]:
    usable = [product for product in deck.products if len(product["literals"]) >= 2]
    if not usable:
        raise RuntimeError("No product has two literals.")
    if deck.names[:8] == list("abcdefgh"):
        for product in usable:
            if product["cube"] == CRITICAL_CUBE:
                return product
    return max(usable, key=lambda product: (len(product["literals"]), product["cube"]))


def render(deck: Deck, title: str, osdi: str, params: CntfetParams, *, tran: bool) -> dict[str, Any]:
    product = _critical(deck)
    lits = product["literals"]
    pulsed_var, pulsed_pol = lits[0]
    held = {var: pol for var, pol in lits[1:]}
    v_true = params.vdd if pulsed_pol else 0.0
    v_false = params.vdd - v_true
    lines = [
        f"* {title}",
        f".title {title}",
        _pre_osdi(osdi).rstrip(),
        model_cards(params, tunneling=False).rstrip(),
        subckt_library().rstrip(),
        _cells().rstrip(),
        _extra_cells().rstrip(),
        f"Vsupply vdd 0 DC {params.vdd}",
    ]
    for var, name in enumerate(deck.names):
        if tran and var == pulsed_var:
            lines.append(f"V{name} {name} 0 PULSE({v_false:g} {v_true:g} 5n 1n 1n 15n 50n)")
        else:
            level = params.vdd if held.get(var, 0) else 0.0
            lines.append(f"V{name} {name} 0 DC {level:g}")
    for var in sorted(deck.inverted):
        name = deck.names[var]
        lines.append(f"xinv_{name} {name} {name}_n vdd 0 inv")
    lines.extend(deck.lines)
    output = product["node"]
    probe = deck.names[pulsed_var]
    vmid = params.vdd / 2.0
    if tran:
        lines.extend(
            [
                ".tran 5p 45n 0 5p",
                ".option reltol=1e-3 method=gear maxord=2 gmin=1e-12 cshunt=1e-15 rshunt=1e12 itl4=200",
                f".measure tran td_inv_r TRIG v({probe}) VAL={vmid} RISE=1 TARG v({output}) VAL={vmid} FALL=1",
                f".measure tran td_inv_f TRIG v({probe}) VAL={vmid} FALL=1 TARG v({output}) VAL={vmid} RISE=1",
                f".measure tran td_same_r TRIG v({probe}) VAL={vmid} RISE=1 TARG v({output}) VAL={vmid} RISE=1",
                f".measure tran td_same_f TRIG v({probe}) VAL={vmid} FALL=1 TARG v({output}) VAL={vmid} FALL=1",
                ".measure tran pavg AVG PAR('v(vdd)*abs(i(Vsupply))') FROM=4n TO=40n",
            ]
        )
    else:
        lines.append(".op")
        lines.append(".option reltol=1e-3 method=gear maxord=2 gmin=1e-12 rshunt=1e12")
    lines.append(".end")
    lines.append("")
    return {
        "netlist": "\n".join(lines) + "\n",
        "product": product,
        "probe": probe,
        "output": output,
        "devices": deck.devices(),
        "counts": dict(deck.counts),
        "inverters": len(deck.inverted),
    }


def _product_true(cube: str, assign: dict[int, int]) -> int:
    return int(all(cube[var] == "-" or int(cube[var]) == assign[var] for var in range(len(cube))))


def boolean_check(deck: Deck, title: str, osdi: str, params: CntfetParams) -> dict[str, Any]:
    """Settle a spread of input patterns and compare every product node."""
    patterns = []
    for mask in (0, 255, 0b01000111, 0b10111000, 0b11110000, 0b00001111, 0b10101010, 0b01010101):
        patterns.append({var: (mask >> var) & 1 for var in range(8)})
    mismatches = []
    checked = 0
    ngspice = resolve_ngspice_osdi_executable()
    for assign in patterns:
        lines = [
            f"* {title} boolean check",
            f".title {title}_check",
            _pre_osdi(osdi).rstrip(),
            model_cards(params, tunneling=False).rstrip(),
            subckt_library().rstrip(),
            _cells().rstrip(),
            _extra_cells().rstrip(),
            f"Vsupply vdd 0 DC {params.vdd}",
        ]
        for var, name in enumerate(deck.names):
            level = params.vdd if assign[var] else 0.0
            lines.append(f"V{name} {name} 0 DC {level:g}")
        for var in sorted(deck.inverted):
            name = deck.names[var]
            lines.append(f"xinv_{name} {name} {name}_n vdd 0 inv")
        lines.extend(deck.lines)
        lines.append(".tran 20p 8n 0 20p")
        lines.append(".option reltol=1e-3 method=gear maxord=2 gmin=1e-12 cshunt=1e-15 rshunt=1e12 itl4=200")
        prints = " ".join(f"v({product['node']})" for product in deck.products)
        lines.append(".control")
        lines.append("run")
        lines.append(f"wrdata check {prints}")
        lines.append(".endc")
        lines.append(".end")
        lines.append("")
        with tempfile.TemporaryDirectory(prefix="misex1_cmp_") as tmp:
            cir = Path(tmp) / "deck.cir"
            logf = Path(tmp) / "deck.log"
            cir.write_text("\n".join(lines) + "\n", encoding="utf-8")
            proc = subprocess.run(
                [ngspice, "-b", "-o", str(logf), str(cir)],
                cwd=tmp,
                capture_output=True,
                text=True,
                timeout=300,
            )
            data = Path(tmp) / "check"
            if not data.is_file():
                data = Path(tmp) / "check.data"
            if proc.returncode != 0 or not data.is_file():
                tail = logf.read_text(encoding="utf-8", errors="replace")[-800:] if logf.is_file() else proc.stderr[-800:]
                return {"ok": False, "error": tail, "patterns": len(patterns)}
            rows = []
            for raw in data.read_text(encoding="utf-8", errors="replace").splitlines():
                parts = raw.split()
                if len(parts) >= 2:
                    rows.append([float(tok) for tok in parts])
            if not rows:
                return {"ok": False, "error": "empty check trace", "patterns": len(patterns)}
            last = rows[-1]
            # wrdata writes time, value, and a repeated time before each later vector.
            values = [last[1]]
            cursor = 3
            while cursor < len(last):
                values.append(last[cursor])
                cursor += 2
            if len(values) != len(deck.products):
                return {
                    "ok": False,
                    "error": f"expected {len(deck.products)} product voltages, got {len(values)}",
                    "patterns": len(patterns),
                }
            for product, voltage in zip(deck.products, values):
                checked += 1
                expect = _product_true(product["cube"], assign)
                got = 1 if voltage >= params.vdd / 2.0 else 0
                if got != expect:
                    mismatches.append(
                        {
                            "cube": product["cube"],
                            "assign": assign,
                            "voltage": voltage,
                            "expect": expect,
                        }
                    )
    return {
        "ok": not mismatches,
        "patterns": len(patterns),
        "checked": checked,
        "mismatches": mismatches[:8],
        "mismatch_count": len(mismatches),
    }


def measure(deck: Deck, title: str, osdi: str, params: CntfetParams, record: dict[str, Any]) -> dict[str, Any]:
    built = render(deck, title, osdi, params, tran=True)
    deck_path = HERE / "decks" / f"{title}.cir"
    deck_path.write_text(built["netlist"], encoding="utf-8")
    result = run_osdi_netlist(
        built["netlist"],
        label=title,
        waveform_exprs=(f"v({built['probe']})", f"v({built['output']})"),
        waveform_columns=(built["probe"], built["output"]),
        timeout_s=1200,
    )
    pair = _gate_edge_pair(result.get("measures") or {})
    pavg = (result.get("measures") or {}).get("pavg")
    layout = cover_layout(record, built["devices"], params)
    product = built["product"]
    return {
        "title": title,
        "cube": product["cube"],
        "literals": product["literals"],
        "pulsed": built["probe"],
        "output": built["output"],
        "counts": built["counts"],
        "inverters": built["inverters"],
        "devices": built["devices"],
        "t_plh_ps": None if pair is None else pair[0] * 1e12,
        "t_phl_ps": None if pair is None else pair[1] * 1e12,
        "pavg_w": pavg,
        "area_um2": layout["area_um2"],
        "wirelength_um": layout["wirelength_um"],
        "ok": bool(result.get("ok")) and pair is not None and pavg is not None,
        "error": result.get("error"),
        "measures": result.get("measures"),
        "deck": str(deck_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--only", default="", help="Comma-separated design names.")
    parser.add_argument("--cover", default=COVER)
    args = parser.parse_args()
    parsed = parse_cover(args.cover)
    rpla = _load_rpla(args.cover)
    designs = {
        "independent": build_independent(parsed),
        "fazel": build_fazel(parsed),
        "nct": build_nct_shared(parsed),
    }
    mitra_deck, mitra = build_mitra(rpla)
    tara_deck, tara = build_tara(rpla)
    designs["mitra"] = mitra_deck
    designs["tara"] = tara_deck
    wanted = [name.strip() for name in args.only.split(",") if name.strip()] or list(designs)
    summary = {
        "mitra_and": mitra.and_template_gate_total,
        "tara_tb": tara.tb_gates,
        "tara_f2g": tara.f2g_gates,
        "designs": {},
    }
    params = CntfetParams()
    osdi = ensure_vscnfet_osdi() if (args.check or args.run) else ""
    for name in wanted:
        deck = designs[name]
        row = {
            "counts": deck.counts,
            "inverters": len(deck.inverted),
            "devices": deck.devices(),
            "products": len(deck.products),
            "critical": _critical(deck)["cube"],
        }
        print(
            f"{name}: products {row['products']} devices {row['devices']} "
            f"counts {row['counts']} inv {row['inverters']} critical {row['critical']}",
            flush=True,
        )
        if args.check:
            checked = boolean_check(deck, f"misex1_{name}", osdi, params)
            row["boolean"] = checked
            print(
                f"{name} boolean ok={checked['ok']} mismatches={checked.get('mismatch_count')} "
                f"error={checked.get('error')}",
                flush=True,
            )
            if not checked["ok"]:
                summary["designs"][name] = row
                out = HERE / "out" / f"{args.cover}_compare.json"
                out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
                raise SystemExit(1)
        if args.run:
            metric = measure(deck, f"misex1_{name}", osdi, params, parsed["record"])
            row["metric"] = metric
            print(
                f"{name} metric ok={metric['ok']} tPLH={metric['t_plh_ps']} "
                f"tPHL={metric['t_phl_ps']} pavg={metric['pavg_w']} "
                f"area={metric['area_um2']} wl={metric['wirelength_um']}",
                flush=True,
            )
            if not metric["ok"]:
                summary["designs"][name] = row
                out = HERE / "out" / f"{args.cover}_compare.json"
                out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
                raise SystemExit(1)
        summary["designs"][name] = row
    out = HERE / "out" / f"{args.cover}_compare.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
