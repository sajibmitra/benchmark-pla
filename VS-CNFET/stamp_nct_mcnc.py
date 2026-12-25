"""Stamp the 20 MCNC proposed AND planes as Toffoli gates plus polarity inverters."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[0]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
CALC = Path("/mnt/HC_Volume_105482360/Data/eda/calculate-rpla-cost")
if str(CALC) not in sys.path:
    sys.path.insert(0, str(CALC))

from compare_misex1 import build_nct_shared, measure  # noqa: E402
from prefix_chain import cover_layout, parse_cover  # noqa: E402
from eda_hub.pages.post_cmos.cntfet_models import CntfetParams  # noqa: E402
from eda_hub.pages.post_cmos.cntfet_vscnfet import ensure_vscnfet_osdi  # noqa: E402

COVERS = [
    "alu4", "apex1", "apex3", "apla", "b2", "b3", "chkn", "cordic", "dk17", "duke2",
    "e64", "f51m", "ibm", "misex1", "misex3c", "pdc", "rd53", "ryy6", "table3", "table5",
]
CENSUS = HERE / "out" / "mcnc_nct_stamp_census.json"
METRICS = HERE / "out" / "mcnc_nct_metrics.json"


def stamp_all() -> dict:
    params = CntfetParams()
    census = {}
    for cover in COVERS:
        parsed = parse_cover(cover)
        deck = build_nct_shared(parsed)
        devices = deck.devices()
        layout = cover_layout(parsed["record"], devices, params)
        expected = parsed["record"]["shared"]["n_umg"] + parsed["record"]["shared"]["n_ung"]
        if deck.counts["toffoli"] != expected:
            raise SystemExit(
                f"{cover}: Toffoli count {deck.counts['toffoli']} != shared prefixes {expected}"
            )
        census[cover] = {
            "inputs": parsed["record"]["inputs"],
            "products": parsed["record"]["products_merged"],
            "counts": dict(deck.counts),
            "inverters": len(deck.inverted),
            "devices": devices,
            "products_stamped": len(deck.products),
            "area_um2": layout["area_um2"],
            "wirelength_um": layout["wirelength_um"],
        }
        print(
            f"{cover}: toffoli {deck.counts['toffoli']} inv {len(deck.inverted)} "
            f"devices {devices} area {layout['area_um2']:.2f} wl {layout['wirelength_um']:.2f}",
            flush=True,
        )
    CENSUS.parent.mkdir(parents=True, exist_ok=True)
    CENSUS.write_text(json.dumps(census, indent=2) + "\n", encoding="utf-8")
    return census


def run_cover(cover: str) -> dict:
    parsed = parse_cover(cover)
    deck = build_nct_shared(parsed)
    params = CntfetParams()
    osdi = ensure_vscnfet_osdi()
    started = time.time()
    metric = measure(deck, f"{cover}_nct_shared", osdi, params, parsed["record"])
    metric["elapsed_s"] = round(time.time() - started, 1)
    found = {}
    if METRICS.is_file():
        found = json.loads(METRICS.read_text(encoding="utf-8"))
    found[cover] = metric
    METRICS.write_text(json.dumps(found, indent=2) + "\n", encoding="utf-8")
    print(
        f"{cover} ok={metric['ok']} tPLH={metric['t_plh_ps']} tPHL={metric['t_phl_ps']} "
        f"pavg={metric['pavg_w']} devices={metric['devices']} elapsed={metric['elapsed_s']}",
        flush=True,
    )
    return metric


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stamp", action="store_true")
    parser.add_argument("--run", default="", help="One cover name to simulate.")
    args = parser.parse_args()
    if args.stamp or not args.run:
        stamp_all()
    if args.run:
        run_cover(args.run)


if __name__ == "__main__":
    main()
