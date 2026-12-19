#!/usr/bin/env python3
"""Hybrid Zhang VGSOT-MTJ plus Stanford VS-CNFET 1.0.1 cell.

This is a local ngspice-osdi cell. It is not Tong 2025 GAA-CNTFET silicon
and it does not retune the Zhang card.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DECKS = ROOT / "decks"
RES = ROOT / "results"
MTJ_OSDI = ROOT.parent / "osdi" / "vgsot_mtj.osdi"
CNT_OSDI = Path("/mnt/HC_Volume_105482360/Data/eda/models/cntfet/vscnfet.osdi")
NG = "/home/mitpanel/eda/bin/ngspice-osdi"
RW = 1112.0
HOLD_V = 1e-6
ZERO_BIAS_V = 1e-4

# Subsection A width: 3 tubes. Strip access is wider so the 1112 ohm
# SOT strip can carry the write current. Gate 1.4 V lets the n-CNTFET
# pass the 1.0 V T1 write bias.
NRD = (
    "vscnfet_1_0_1 FETtype=1 Lg=1e-08 d=1.2e-09 W=6e-08 s=2e-08 "
    "tox=3e-9 kox=23 Geomod=1 Rcmod=0 Rs0=3300.0 Lc=12.9e-9 Lext=3.2e-9 "
    "Hg=20e-9 kspa=7.5 Efsd=0.258 Vfb=0 SDTmod=0 BTBTmod=0"
)
NWR = (
    "vscnfet_1_0_1 FETtype=1 Lg=1e-08 d=1.2e-09 W=6e-07 s=2e-08 "
    "tox=3e-9 kox=23 Geomod=1 Rcmod=0 Rs0=3300.0 Lc=12.9e-9 Lext=3.2e-9 "
    "Hg=20e-9 kspa=7.5 Efsd=0.258 Vfb=0 SDTmod=0 BTBTmod=0"
)


def run(deck: Path, log: Path, timeout: int = 180) -> None:
    with open(log, "w") as fh:
        proc = subprocess.run(
            ["timeout", str(timeout), NG, "-b", str(deck)],
            stdout=fh,
            stderr=subprocess.STDOUT,
        )
    text = log.read_text(errors="replace")
    if proc.returncode != 0 or "aborted" in text or "Timestep too small" in text:
        raise SystemExit(f"ngspice failed {deck.name} exit {proc.returncode}")


def load(path: Path):
    rows = []
    for line in path.read_text().splitlines():
        parts = line.split()
        try:
            vals = [float(x) for x in parts]
        except ValueError:
            continue
        if len(vals) >= 2:
            rows.append(vals)
    if not rows:
        raise SystemExit(f"empty trace {path}")
    return rows


def col(row, i):
    return row[2 * i + 1]


def nearest(rows, t):
    return min(rows, key=lambda r: abs(r[0] - t))


def trap(rows, t0, t1, power_fn):
    energy = 0.0
    last = None
    for row in rows:
        t = row[0]
        if t < t0 - 1e-18:
            continue
        if t > t1 + 1e-18:
            break
        p = power_fn(row)
        if last is not None:
            energy += 0.5 * (p + last[1]) * (t - last[0])
        last = (t, p)
    return energy


def header():
    return f"""* hybrid Zhang VGSOT-MTJ + Stanford VS-CNFET 1.0.1
.control
pre_osdi {MTJ_OSDI}
pre_osdi {CNT_OSDI}
.endc
.model nrd {NRD}
.model nwr {NWR}
"""


def write_dc(name: str, pap: int, vw3: float) -> Path:
    deck = DECKS / f"{name}.sp"
    deck.write_text(
        header()
        + f""".model mtj KEYWORD_model PAP={pap} TMR=1 RA=650e-12 RV=0 NON=0 ESOT=1 ESTT=0 VNV=1 ENE=1 R_SOT_FL_DL=0.83
Vread vread 0 DC 0.05
Vrg read_g 0 DC 1.4
Vhold hold23 0 DC 1.4
Vw3 vw3 0 DC {vw3}
Nrd t1 read_g vread nrd
Nhold2 t2 hold23 0 nwr
Nhold3 t3 hold23 vw3 nwr
Nmtj t1 t2 t3 tmz mtj
Rtmz tmz 0 1e12
.option rshunt=1e12
.op
.control
run
print v(t1) v(t2) v(t3) v(tmz) i(vread)
.endc
.end
"""
    )
    return deck


def write_tran(name: str, pap: int, vw3: float, stop: str = "12n") -> Path:
    deck = DECKS / f"{name}.sp"
    # Write window: sources rise 0.20-0.25 ns, plateau to 2.25 ns, fall to
    # 2.75 ns. Hold uses 1 uV because an exact 0 V source aborted this
    # n-CNTFET/MTJ transient on ngspice-45. Strip hold access stays on
    # after write_g falls so T2/T3 remain biased during the read.
    deck.write_text(
        header()
        + f""".model mtj KEYWORD_model PAP={pap} TMR=1 RA=650e-12 RV=0 NON=0 ESOT=1 ESTT=0 VNV=1 ENE=1 sim_step=1p R_SOT_FL_DL=0.83
Vw1 vw1 0 PWL(0 0 0.20n 0 0.25n 1.0 2.25n 1.0 2.75n {HOLD_V} {stop} {HOLD_V})
Vw3 vw3 0 PWL(0 0 0.20n 0 0.25n {vw3} 2.25n {vw3} 2.75n {HOLD_V} {stop} {HOLD_V})
Vwg write_g 0 PWL(0 0 0.20n 0 0.25n 1.4 8.20n 1.4 8.30n 0 {stop} 0)
Vdis1 dis1 0 PWL(0 1.0 0.10n 1.0 0.15n 0 {stop} 0)
Vdis23 dis23 0 PWL(0 1.0 0.10n 1.0 0.15n 0 {stop} 0)
Vhold hold23 0 PWL(0 0 8.15n 0 8.20n 1.4 {stop} 1.4)
Vread vread 0 PWL(0 {HOLD_V} 8.40n {HOLD_V} 8.50n 0.05 10.50n 0.05 10.60n {HOLD_V} {stop} {HOLD_V})
Vrg read_g 0 PWL(0 0 8.40n 0 8.50n 1.4 10.50n 1.4 10.60n 0 {stop} 0)
Nwr1 t1 write_g vw1 nrd
Ndis1 t1 dis1 0 nrd
Nrd t1 read_g vread nrd
Nwr2 t2 write_g 0 nwr
Ndis2 t2 dis23 0 nwr
Nhold2 t2 hold23 0 nwr
Nwr3 t3 write_g vw3 nwr
Ndis3 t3 dis23 0 nwr
Nhold3 t3 hold23 vw3 nwr
Nmtj t1 t2 t3 tmz mtj
Rtmz tmz 0 1e12
.option rshunt=1e12 method=gear maxord=2
.tran 1p {stop} 0 1p
.control
run
wrdata {RES / (name + '.dat')} v(tmz) v(t1) v(t2) v(t3) v(vw1) v(vw3) i(vw1) i(vw3) v(vread) i(vread) v(nmtj#Tx) v(write_g) v(read_g)
.endc
.end
"""
    )
    return deck


def parse_print(log: Path):
    vals = {}
    for line in log.read_text(errors="replace").splitlines():
        if "=" in line and line.strip().startswith(("v(", "i(")):
            key, raw = line.split("=", 1)
            vals[key.strip()] = float(raw)
    return vals


def retention(rows, success_sign, pulse_end):
    samples = [(r[0], col(r, 0), col(r, 1), col(r, 2), col(r, 3)) for r in rows]
    t99 = None
    for t, mz, *_ in samples:
        if t < pulse_end:
            continue
        if success_sign > 0 and mz >= 0.99:
            t99 = t
            break
        if success_sign < 0 and mz <= -0.99:
            t99 = t
            break
    after = [s for s in samples if t99 is not None and s[0] >= t99]
    if success_sign > 0:
        continuous = bool(after) and all(s[1] >= 0.99 for s in after)
        extreme = min((s[1] for s in after), default=None)
    else:
        continuous = bool(after) and all(s[1] <= -0.99 for s in after)
        extreme = max((s[1] for s in after), default=None)
    t_stable = None
    last_ok = samples and (
        samples[-1][1] >= 0.99 if success_sign > 0 else samples[-1][1] <= -0.99
    )
    if last_ok:
        t_stable = samples[-1][0]
        for s in reversed(samples):
            ok = s[1] >= 0.99 if success_sign > 0 else s[1] <= -0.99
            if not ok:
                break
            t_stable = s[0]
    hold = [s for s in samples if pulse_end + 0.05e-9 <= s[0] <= 8.10e-9]
    zero_bias = bool(hold) and all(
        abs(s[2]) <= ZERO_BIAS_V and abs(s[3]) <= ZERO_BIAS_V and abs(s[4]) <= ZERO_BIAS_V
        for s in hold
    )
    return {
        "t99": t99,
        "t_stable": t_stable,
        "continuous": continuous,
        "excursion": t99 is not None and not continuous,
        "extreme_after": extreme,
        "mz_end_hold": nearest(rows, 8.0e-9)[1],
        "zero_bias": zero_bias,
        "max_hold_v": max(
            (max(abs(s[2]), abs(s[3]), abs(s[4])) for s in hold), default=None
        ),
    }


def energies(rows):
    # Write interval includes the 50 ps rise and 500 ps fall.
    t0, t1 = 0.20e-9, 2.75e-9

    def p_src(row):
        return col(row, 4) * (-col(row, 6)) + col(row, 5) * (-col(row, 7))

    def p_strip(row):
        return (col(row, 2) - col(row, 3)) ** 2 / RW

    def p_branch(row):
        # Current into T1 during the write is the Vw1 source current.
        return (col(row, 1) - col(row, 10)) * (-col(row, 6))

    return {
        "E_source": trap(rows, t0, t1, p_src),
        "E_strip": trap(rows, t0, t1, p_strip),
        "E_MTJ_branch": trap(rows, t0, t1, p_branch),
    }


def read_point(rows, t=9.5e-9):
    row = nearest(rows, t)
    v_t1 = col(row, 1)
    i_read = -col(row, 9)
    r = v_t1 / i_read if abs(i_read) > 1e-18 else None
    return {
        "t": row[0],
        "mz": col(row, 0),
        "v_t1": v_t1,
        "v_read": col(row, 8),
        "i_read": i_read,
        "R_ohm": r,
    }


def svg_mz(path: Path, traces):
    width, height = 720, 280
    pad_l, pad_r, pad_t, pad_b = 48, 16, 16, 36
    t_max = max(rows[-1][0] for _, rows, _ in traces)
    def x_of(t):
        return pad_l + (width - pad_l - pad_r) * (t / t_max)
    def y_of(mz):
        return pad_t + (height - pad_t - pad_b) * (1 - (mz + 1.05) / 2.10)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        f'<line x1="{pad_l}" y1="{y_of(0)}" x2="{width-pad_r}" y2="{y_of(0)}" stroke="#bbb"/>',
        f'<text x="8" y="{y_of(1)+4}" font-size="11">+1</text>',
        f'<text x="8" y="{y_of(-1)+4}" font-size="11">-1</text>',
        f'<text x="{width/2-20}" y="{height-8}" font-size="11">time</text>',
    ]
    for label, rows, color in traces:
        pts = " ".join(f"{x_of(r[0]):.1f},{y_of(col(r,0)):.1f}" for r in rows[::4])
        parts.append(f'<polyline fill="none" stroke="{color}" stroke-width="1.5" points="{pts}"/>')
        parts.append(f'<text x="{pad_l+8}" y="{pad_t+14+16*traces.index((label, rows, color))}" font-size="12" fill="{color}">{label}</text>')
    parts.append("</svg>")
    path.write_text("\n".join(parts) + "\n")


def fmt_ns(t):
    return "none" if t is None else f"{t*1e9:.4f} ns"


def fmt_fj(e):
    return f"{e*1e15:.3f} fJ"


def main():
    DECKS.mkdir(parents=True, exist_ok=True)
    RES.mkdir(parents=True, exist_ok=True)
    if not MTJ_OSDI.is_file() or not CNT_OSDI.is_file():
        raise SystemExit("missing OSDI library")

    dc = {}
    # DC low-R on this card needs PAP=0 and a small negative V3.
    # PAP=0 with V3 near 0 reads the high-R DC path.
    for name, pap, vw3 in (
        ("dc_read_low", 0, -0.02),
        ("dc_read_high", 1, HOLD_V),
    ):
        deck = write_dc(name, pap, vw3)
        log = RES / f"{name}.log"
        run(deck, log, timeout=30)
        vals = parse_print(log)
        i_read = -vals["i(vread)"]
        dc[name] = {
            "v_t1": vals["v(t1)"],
            "i_read": i_read,
            "R_ohm": vals["v(t1)"] / i_read,
            "R_tmz": vals["v(tmz)"],
            "v_t2": vals["v(t2)"],
            "v_t3": vals["v(t3)"],
        }

    cases = [
        ("ap2p", 1, 0.147, +1),
        ("p2ap", 0, -0.147, -1),
        ("pap1_neg_strip", 1, -0.147, -1),
        ("pap0_pos_strip", 0, 0.147, +1),
    ]
    trans = {}
    traces = []
    colors = {
        "ap2p": "#1f4e79",
        "p2ap": "#8c2f2f",
        "pap1_neg_strip": "#3d6b4f",
        "pap0_pos_strip": "#8a5a00",
    }
    for name, pap, vw3, sign in cases:
        deck = write_tran(name, pap, vw3)
        run(deck, RES / f"{name}.log", timeout=180)
        rows = load(RES / f"{name}.dat")
        trans[name] = {
            "rows": rows,
            "ret": retention(rows, sign, 2.75e-9),
            "energy": energies(rows),
            "read": read_point(rows),
            "write": {
                "v_t1": col(nearest(rows, 1.0e-9), 1),
                "v_t2": col(nearest(rows, 1.0e-9), 2),
                "v_t3": col(nearest(rows, 1.0e-9), 3),
                "mz": col(nearest(rows, 1.0e-9), 0),
            },
        }
        traces.append((name, rows, colors[name]))

    svg_mz(RES / "hybrid_mz.svg", traces)

    lines = []
    lines.append("Hybrid VGSOT-MTJ / Stanford VS-CNFET 1.0.1 cell")
    lines.append("Simulator: ngspice-osdi 45.2, both OSDI libraries loaded")
    lines.append(f"MTJ OSDI: {MTJ_OSDI}")
    lines.append(f"CNTFET OSDI: {CNT_OSDI}")
    lines.append("MTJ card: Zhang OpenVAF adaptation, TMR=1, RA=650e-12, a=b=50 nm, R_SOT_FL_DL=0.83")
    lines.append("CNTFET card: Stanford VS-CNFET 1.0.1, Geomod=1, Lg=10 nm, d=1.2 nm, Rs0=3300")
    lines.append("T1 write/read access: n-type, W=60 nm, s=20 nm, 3 tubes, gate 1.4 V")
    lines.append("T2/T3 strip access: n-type, W=600 nm, s=20 nm, 30 tubes, gate 1.4 V")
    lines.append("p-CNTFET access is unused: attaching it to the MTJ aborted the transient on this host")
    lines.append("Hold bias is 1 uV. Exact 0 V on the n-CNTFET sources aborted the transient.")
    lines.append("This run is not Tong 2025 336/992 kohm, 252 ps, 22.2 pJ, or 84.8 um^2.")
    lines.append("")
    lines.append("DC read, 50 mV through the T1 access device")
    lines.append("  Low-R DC uses PAP=0 and Vw3=-20 mV, matching the Zhang DC map.")
    lines.append("  High-R DC uses PAP=1 and Vw3=1 uV. Tmz is the DC R_MTJ.")
    lines.append("  V(T1)/I_read equals R_MTJ only when the strip terminals are near 0.")
    for name, pap, vw3 in (
        ("dc_read_low", 0, -0.02),
        ("dc_read_high", 1, HOLD_V),
    ):
        d = dc[name]
        lines.append(
            f"  {name} PAP={pap} Vw3={vw3} V(T1)={d['v_t1']:.6f} V "
            f"V(T3)={d['v_t3']:.6f} V I_read={d['i_read']*1e6:.6f} uA "
            f"V(T1)/I={d['R_ohm']/1e3:.3f} kohm Tmz={d['R_tmz']/1e3:.3f} kohm"
        )
    lines.append("")
    for name, pap, vw3, sign in cases:
        item = trans[name]
        w = item["write"]
        r = item["ret"]
        e = item["energy"]
        rd = item["read"]
        lines.append(f"{name} PAP={pap} Vw3={vw3} V")
        lines.append(
            f"  write 1 ns: mz={w['mz']:+.6f} V(T1)={w['v_t1']:.6f} "
            f"V(T2)={w['v_t2']:.6f} V(T3)={w['v_t3']:.6f} "
            f"Vstrip={w['v_t3']-w['v_t2']:.6f}"
        )
        lines.append(
            f"  t99={fmt_ns(r['t99'])} t_stable={fmt_ns(r['t_stable'])} "
            f"continuous={r['continuous']} excursion={r['excursion']} "
            f"extreme_after_t99={r['extreme_after']} mz(8 ns)={r['mz_end_hold']:+.6f}"
        )
        lines.append(
            f"  zero_bias={r['zero_bias']} max|Vterm| hold={r['max_hold_v']:.3e} V"
        )
        lines.append(
            f"  E_source={fmt_fj(e['E_source'])} E_strip={fmt_fj(e['E_strip'])} "
            f"E_MTJ_branch={fmt_fj(e['E_MTJ_branch'])}"
        )
        lines.append(
            f"  read 9.5 ns: mz={rd['mz']:+.6f} V(T1)={rd['v_t1']:.6f} V "
            f"I_read={rd['i_read']*1e6:.6f} uA R_loaded="
            + ("none" if rd["R_ohm"] is None else f"{rd['R_ohm']/1e3:.3f} kohm")
        )
        lines.append("")
    lines.append("Energy window is 0.20 ns to 2.75 ns, the hybrid write including edges.")
    lines.append("E_source uses Vw1 and Vw3. E_strip uses the MTJ terminal voltages and R_W=1112 ohm.")
    lines.append("E_MTJ_branch uses (V(T1)-V(Tx))*I(T1). Constitutive V_MTJ is not a pin voltage.")
    lines.append("Zhang ideal-source Main_1 B baseline remains t99=4.415 ns, E_source=22.917 fJ.")
    report = RES / "hybrid_report.txt"
    report.write_text("\n".join(lines) + "\n")
    print(report.read_text())


if __name__ == "__main__":
    main()
