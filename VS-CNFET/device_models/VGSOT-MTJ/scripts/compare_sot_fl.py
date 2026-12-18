#!/usr/bin/env python3
"""Controlled R_SOT_FL_DL comparison on the Zhang card.

Experiment A uses 0, matching MATLAB Sw.m and the manual CDF default.
Experiment B uses 0.83, matching original/veriloga.va.
Every other parameter and stimulus is identical. This is not a Tong 2025 run.
"""
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_zhang_device import ROOT, TB, RES, OSDI, NG, metrics, load, svg_traces

CASES = [
    # name, pap, v1, v3, success_sign, note
    ("main1_ap2p", 1, 1.0, 0.1, 1, "MATLAB Main_1 voltage write, AP to P"),
    ("main2_ap2p", 1, 0.05282, 0.10564, 1, "MATLAB Main_2 current write, AP to P"),
    ("p2ap_v3neg", 0, 1.0, -0.1, -1, "voltage write, P to AP"),
    ("ap2p_v3neg", 1, 1.0, -0.1, 1, "opposite polarity from PAP=1, should not switch"),
]


def write_deck(name, pap, v1, v3, ratio):
    deck = TB / f"{name}.sp"
    deck.write_text(
        f"""* {name} R_SOT_FL_DL={ratio}
.control
pre_osdi {OSDI}
.endc
.model mtj KEYWORD_model PAP={pap} TMR=1 RA=650e-12 RV=0 NON=0 ESOT=1 ESTT=0 VNV=1 ENE=1 sim_step=1p R_SOT_FL_DL={ratio}
V1 t1 0 PULSE(0 {v1} 0 1p 1p 2n 40n)
V2 t2 0 DC 0
V3 t3 0 PULSE(0 {v3} 0 1p 1p 2n 40n)
Nmtj t1 t2 t3 tmz mtj
Rtmz tmz 0 1e12
.option rshunt=1e12 method=gear maxord=2
.tran 1p 8n 0 1p
.control
run
wrdata {RES / (name + '.dat')} v(tmz) v(t1) v(t2) v(t3) i(v1) i(v2) i(v3) v(nmtj#Tx) v(nmtj#Ttheta) v(nmtj#Tphi)
.endc
.end
"""
    )
    log = RES / f"{name}.log"
    with open(log, "w") as fh:
        proc = subprocess.run(
            ["timeout", "180", NG, "-b", str(deck)],
            stdout=fh,
            stderr=subprocess.STDOUT,
        )
    if proc.returncode != 0:
        raise SystemExit(f"ngspice failed {deck} exit {proc.returncode}")
    rows = load(RES / f"{name}.dat")
    if not rows or len(rows[0]) < 20:
        raise SystemExit(f"unexpected wrdata columns in {name}: {0 if not rows else len(rows[0])}")
    return rows


def max_dmz(rows_a, rows_b):
    n = min(len(rows_a), len(rows_b))
    worst = 0.0
    t_worst = 0.0
    for i in range(n):
        d = abs(rows_a[i][1] - rows_b[i][1])
        if d > worst:
            worst = d
            t_worst = rows_a[i][0]
    return worst, t_worst


def fmt_t(t):
    return "none" if t is None else f"{t * 1e9:.4f}"


def main():
    RES.mkdir(exist_ok=True)
    lines = []
    lines.append("R_SOT_FL_DL comparison on the Zhang default card.")
    lines.append("A: R_SOT_FL_DL=0, MATLAB Sw.m and manual CDF default.")
    lines.append("B: R_SOT_FL_DL=0.83, original Verilog-A assignment.")
    lines.append("Stimulus, PAP, TMR, RA, step and stop time are otherwise identical.")
    lines.append("Not a Tong 2025 reproduction. E_macro is not defined for this device run.")
    lines.append("continuous: first |mz|>=0.99 after the 2 ns pulse, and every later sample stays past that threshold.")
    lines.append("excursion: mz left the +/-0.99 band after the first crossing.")
    lines.append("stable_retention: mz stays past +/-0.99 from t_stable through the end, and t_stable is after the pulse.")
    lines.append("Pre-correction frozen-current baseline is results/pre_correction_baseline/.")
    lines.append("")
    header = (
        "case  exp  R  mz2  mz4  mz5  mz8  t99_ns  continuous  excursion  t_stable_ns  "
        "stable_retention  zero_bias  mz_last  mz_extreme_after  E_source_fJ  E_strip_fJ  E_MTJ_branch_fJ"
    )
    lines.append(header)
    print(header)
    traces = {}
    for case, pap, v1, v3, sign, note in CASES:
        pair = {}
        for exp, ratio in (("A", 0.0), ("B", 0.83)):
            name = f"fl_{exp}_{case}"
            rows = write_deck(name, pap, v1, v3, ratio)
            m = metrics(rows, settle=8e-9, success_sign=sign)
            pair[exp] = (rows, m)
            traces[name] = rows
            emtj = "nan" if m["e_mtj"] is None else f"{m['e_mtj'] * 1e15:.4f}"
            line = (
                f"{case}  {exp}  {ratio:.2f}  {m['mz_2n']:+.6f}  {m['mz_4n']:+.6f}  "
                f"{m['mz_5n']:+.6f}  {m['mz_8n']:+.6f}  {fmt_t(m['t_99'])}  "
                f"{m['continuous']}  {m['excursion']}  {fmt_t(m['t_stable'])}  "
                f"{m['stable_retention']}  {m['zero_bias']}  {m['mz_last']:+.6f}  "
                f"{m['mz_extreme_after']}  "
                f"{m['e_source'] * 1e15:.4f}  {m['e_strip'] * 1e15:.4f}  {emtj}"
            )
            lines.append(line)
            print(line, flush=True)
        dmax, tw = max_dmz(pair["A"][0], pair["B"][0])
        diff = f"{case}  max|mz_A-mz_B|={dmax:.6e} at {tw * 1e9:.4f} ns  ({note})"
        lines.append(diff)
        print(diff, flush=True)
        svg_traces(
            RES / f"fl_{case}_mz.svg",
            [
                (f"A R=0 {case}", pair["A"][0], "#0050b0"),
                (f"B R=0.83 {case}", pair["B"][0], "#b00020"),
            ],
            "mz",
            f"R_SOT_FL_DL comparison, {case}",
        )
    report = RES / "sot_fl_comparison.txt"
    report.write_text("\n".join(lines) + "\n")
    print("wrote", report)


if __name__ == "__main__":
    main()
