"""Write the 20-cover VS-CNFET realization tables from the stamp census and finished transients."""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = Path(
    "/mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/"
    "IEEE-TCAS-1 Journal Submission/Source"
)
COVERS = [
    "alu4", "apex1", "apex3", "apla", "b2", "b3", "chkn", "cordic", "dk17", "duke2",
    "e64", "f51m", "ibm", "misex1", "misex3c", "pdc", "rd53", "ryy6", "table3", "table5",
]
DESIGNS = ["fazel", "mitra", "tara", "independent", "nct"]
DEVICES = {"umg": 50, "ung": 34, "toffoli": 30, "tb": 76, "f2g": 36, "inv": 2}


def _load_metrics() -> dict[tuple[str, str], dict]:
    found: dict[tuple[str, str], dict] = {}
    misex1 = json.loads((HERE / "out" / "misex1_compare.json").read_text())
    for design in ("fazel", "mitra", "tara", "independent"):
        row = misex1[design]
        found[("misex1", design)] = {
            "ok": True,
            "t_plh_ps": row["t_plh_ps"],
            "t_phl_ps": row["t_phl_ps"],
            "pavg_w": row["pavg_w"],
        }
    prior = json.loads((HERE / "out" / "mcnc_hw_compare.json").read_text())
    for cover, designs in prior.items():
        for design, row in designs.items():
            if design == "shared":
                continue
            if row.get("ok") and row.get("t_plh_ps") is not None and row.get("pavg_w") is not None:
                found[(cover, design)] = row
    extra_path = HERE / "out" / "mcnc_extra_metrics.json"
    if extra_path.is_file():
        extra = json.loads(extra_path.read_text())
        for cover, designs in extra.items():
            for design, row in designs.items():
                if design == "shared":
                    continue
                if row.get("ok") and row.get("t_plh_ps") is not None and row.get("pavg_w") is not None:
                    found[(cover, design)] = row
    nct_path = HERE / "out" / "mcnc_nct_metrics.json"
    if nct_path.is_file():
        nct = json.loads(nct_path.read_text())
        for cover, row in nct.items():
            if row.get("ok") and row.get("t_plh_ps") is not None and row.get("pavg_w") is not None:
                found[(cover, "nct")] = row
    return found


def _device_count(rec: dict) -> int:
    counts = rec["counts"]
    total = sum(DEVICES[key] * int(counts[key]) for key in ("umg", "ung", "toffoli", "tb", "f2g"))
    return total + DEVICES["inv"] * int(rec["inverters"])


def _and_cell(design: str, counts: dict) -> str:
    if design in {"fazel", "nct"}:
        return f"${counts['toffoli']}$"
    if design == "tara":
        return f"${counts['tb']}/{counts['f2g']}$"
    return f"${counts['umg']}/{counts['ung']}$"


def _timing_cell(metric: dict | None) -> str:
    if not metric or not metric.get("ok") or metric.get("t_plh_ps") is None or metric.get("pavg_w") is None:
        return ""
    return (
        r"\shortstack{"
        f"{metric['t_plh_ps']:.2f}"
        r"\\"
        f"{metric['t_phl_ps']:.2f}"
        r"\\"
        f"{metric['pavg_w'] * 1e6:.3f}"
        r"}"
    )


def _header() -> list[str]:
    return [
        r"\textbf{Benchmark} & \textbf{Fazel \emph{et al.}} & \textbf{Mitra \& Rahman} & \textbf{Tara \& Babu} & \textbf{Independent} & \textbf{Proposed} \\",
    ]


def _proposed_record(cover: str, census: dict, nct: dict) -> dict:
    rec = nct[cover]
    return {
        "counts": rec["counts"],
        "inverters": rec["inverters"],
        "devices": rec["devices"],
        "products_stamped": rec["products_stamped"],
        "area_um2": rec["area_um2"],
        "wirelength_um": rec["wirelength_um"],
    }


def write_tables() -> None:
    census = json.loads((HERE / "out" / "mcnc_stamp_census.json").read_text())
    nct = json.loads((HERE / "out" / "mcnc_nct_stamp_census.json").read_text())
    metrics = _load_metrics()
    measured = 0

    inv = [
        r"\begin{tabular}{@{}lrrrrrrrrrr@{}}",
        r"\toprule",
        r"\textbf{Benchmark} & \multicolumn{2}{c}{\textbf{Fazel \emph{et al.}}} & \multicolumn{2}{c}{\textbf{Mitra \& Rahman}} & \multicolumn{2}{c}{\textbf{Tara \& Babu}} & \multicolumn{2}{c}{\textbf{Independent}} & \multicolumn{2}{c}{\textbf{Proposed}} \\",
        r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}\cmidrule(lr){8-9}\cmidrule(lr){10-11}",
        r" & AND & Inv. & AND & Inv. & TB/F2G & Inv. & AND & Inv. & AND & Inv. \\",
        r"\midrule",
    ]
    devices = [
        r"\begin{tabular}{@{}lrrrrr@{}}",
        r"\toprule",
        *_header(),
        r"\midrule",
    ]
    timing = [
        r"\begin{tabular}{@{}lccccc@{}}",
        r"\toprule",
        *_header(),
        r"\midrule",
    ]
    area = [
        r"\begin{tabular}{@{}lrrrrr@{}}",
        r"\toprule",
        *_header(),
        r"\midrule",
    ]
    wire = [
        r"\begin{tabular}{@{}lrrrrr@{}}",
        r"\toprule",
        *_header(),
        r"\midrule",
    ]
    sites = [
        r"\begin{tabular}{@{}lrrrr@{}}",
        r"\toprule",
        r"\textbf{Benchmark} & \textbf{Independent Toffoli} & \textbf{Shared Toffoli} & $\Delta$ & $\overline{\Delta}$ (\%) \\",
        r"\midrule",
    ]
    ind_sum = shared_sum = 0
    red_sum = 0.0

    for cover in COVERS:
        designs = dict(census[cover]["designs"])
        designs["nct"] = _proposed_record(cover, census, nct)
        inv_row = [rf"\texttt{{{cover}}}"]
        dev_row = [rf"\texttt{{{cover}}}"]
        time_row = [rf"\texttt{{{cover}}}"]
        area_row = [rf"\texttt{{{cover}}}"]
        wire_row = [rf"\texttt{{{cover}}}"]
        for design in DESIGNS:
            rec = designs[design]
            expected = _device_count(rec)
            if expected != rec["devices"]:
                raise SystemExit(f"{cover} {design}: devices {rec['devices']} != stamp {expected}")
            if rec["products_stamped"] != census[cover]["products"]:
                raise SystemExit(f"{cover} {design}: stamped {rec['products_stamped']} products")
            inv_row.append(_and_cell(design, rec["counts"]))
            inv_row.append(str(rec["inverters"]))
            dev_row.append(str(rec["devices"]))
            metric = metrics.get((cover, design))
            if metric and metric.get("ok") and metric.get("t_plh_ps") is not None and metric.get("pavg_w") is not None:
                measured += 1
            time_row.append(_timing_cell(metric))
            area_row.append(f"{rec['area_um2']:.2f}")
            wire_row.append(f"{rec['wirelength_um']:.2f}")
        inv.append(" & ".join(inv_row) + r" \\")
        devices.append(" & ".join(dev_row) + r" \\")
        timing.append(" & ".join(time_row) + r" \\")
        area.append(" & ".join(area_row) + r" \\")
        wire.append(" & ".join(wire_row) + r" \\")

        independent = int(designs["fazel"]["counts"]["toffoli"])
        shared = int(designs["nct"]["counts"]["toffoli"])
        delta = independent - shared
        reduction = 100.0 * delta / independent if independent else 0.0
        ind_sum += independent
        shared_sum += shared
        red_sum += reduction
        sites.append(
            rf"\texttt{{{cover}}} & {independent} & {shared} & {delta} & {reduction:.1f} \\"
        )

    n = len(COVERS)
    sites.append(r"\midrule")
    sites.append(
        rf"Mean & {ind_sum / n:.1f} & {shared_sum / n:.1f} & {(ind_sum - shared_sum) / n:.1f} & {red_sum / n:.1f} \\"
    )

    for block in (inv, devices, timing, area, wire, sites):
        block.append(r"\bottomrule")
        block.append(r"\end{tabular}")

    outputs = {
        "table_mcnc_vs_inventory.tex": inv,
        "table_mcnc_vs_devices.tex": devices,
        "table_mcnc_vs_timing.tex": timing,
        "table_mcnc_vs_area.tex": area,
        "table_mcnc_vs_wire.tex": wire,
        "table_cnfet_alg5_mcnc.tex": sites,
    }
    for name, lines in outputs.items():
        (SOURCE / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"measured_rows={measured}")
    print(f"mean_toffoli {ind_sum / n:.1f} -> {shared_sum / n:.1f} mean_reduction {red_sum / n:.1f}")
    for key, metric in sorted(metrics.items()):
        print(
            f"{key[0]} {key[1]} "
            f"{metric['t_plh_ps']:.2f} {metric['t_phl_ps']:.2f} {metric['pavg_w'] * 1e6:.3f}"
        )


if __name__ == "__main__":
    write_tables()
