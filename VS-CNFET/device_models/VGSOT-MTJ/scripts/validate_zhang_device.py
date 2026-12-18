#!/usr/bin/env python3
"""Zhang-card validation: DC parameter map, convergence, both write directions."""
import math
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TB = ROOT / "testbench"
RES = ROOT / "results"
OSDI = ROOT / "osdi" / "vgsot_mtj.osdi"
NG = "/home/mitpanel/eda/bin/ngspice-osdi"
RW = 1112.0
PULSE_END = 2e-9
ZERO_BIAS_V = 1e-4


def run(deck, log, timeout=120):
    with open(log, "w") as fh:
        proc = subprocess.run(
            ["timeout", str(timeout), NG, "-b", str(deck)],
            stdout=fh,
            stderr=subprocess.STDOUT,
        )
    if proc.returncode != 0:
        raise SystemExit(f"ngspice failed {deck} exit {proc.returncode}")


def load(path):
    rows = []
    for line in Path(path).read_text().splitlines():
        parts = line.split()
        try:
            vals = [float(x) for x in parts]
        except ValueError:
            continue
        if len(vals) >= 2:
            rows.append(vals)
    return rows


def nearest(rows, t):
    return min(rows, key=lambda r: abs(r[0] - t))


def write_dc(name, pap, v1, v3, tmr, ra):
    deck = TB / f"{name}.sp"
    deck.write_text(
        f"""* DC {name}
.control
pre_osdi {OSDI}
.endc
.model mtj KEYWORD_model PAP={pap} TMR={tmr} RA={ra} RV=0 NON=0 ESOT=1 ESTT=0 VNV=1 ENE=1
V1 t1 0 DC {v1}
V2 t2 0 DC 0
V3 t3 0 DC {v3}
Nmtj t1 t2 t3 tmz mtj
Rtmz tmz 0 1e12
.option rshunt=1e12
.op
.control
run
print v(tmz)
.endc
.end
"""
    )
    log = RES / f"{name}.log"
    run(deck, log, timeout=20)
    for line in log.read_text().splitlines():
        if line.strip().startswith("v(tmz)"):
            return float(line.split("=")[1])
    raise SystemExit(f"no v(tmz) in {log}")


def write_tran(name, pap, v1, v3, stop, step, tmr=1, ra="650e-12"):
    deck = TB / f"{name}.sp"
    deck.write_text(
        f"""* {name}
.control
pre_osdi {OSDI}
.endc
.model mtj KEYWORD_model PAP={pap} TMR={tmr} RA={ra} RV=0 NON=0 ESOT=1 ESTT=0 VNV=1 ENE=1 sim_step={step}
V1 t1 0 PULSE(0 {v1} 0 1p 1p 2n 40n)
V2 t2 0 DC 0
V3 t3 0 PULSE(0 {v3} 0 1p 1p 2n 40n)
Nmtj t1 t2 t3 tmz mtj
Rtmz tmz 0 1e12
.option rshunt=1e12 method=gear maxord=2
.tran {step} {stop} 0 {step}
.control
run
wrdata {RES / (name + '.dat')} v(tmz) v(t1) v(t2) v(t3) i(v1) i(v2) i(v3) v(nmtj#Tx) v(nmtj#Ttheta) v(nmtj#Tphi)
.endc
.end
"""
    )
    run(deck, RES / f"{name}.log", timeout=180)
    return load(RES / f"{name}.dat")


def _sample(row):
    """Return terminal and angle samples from old or new wrdata rows.

    Old rows: mz, v1, v3, iv1, iv3, theta, phi. V2 is then the deck DC value 0.
    New rows: mz, v1, v2, v3, iv1, iv2, iv3, vtx, theta, phi.
    """
    if len(row) >= 20:
        return {
            "t": row[0],
            "mz": row[1],
            "v1": row[3],
            "v2": row[5],
            "v3": row[7],
            "iv1": row[9],
            "iv2": row[11],
            "iv3": row[13],
            "vtx": row[15],
            "theta": row[17],
            "phi": row[19],
        }
    return {
        "t": row[0],
        "mz": row[1],
        "v1": row[3],
        "v2": 0.0,
        "v3": row[5],
        "iv1": row[7],
        "iv2": None,
        "iv3": row[9],
        "vtx": None,
        "theta": row[11] if len(row) > 11 else None,
        "phi": row[13] if len(row) > 13 else None,
    }


def metrics(rows, settle=5e-9, success_sign=1, pulse_end=PULSE_END):
    samples = [_sample(r) for r in rows]
    t_zero = None
    t_cross = None
    for s in samples:
        mz = s["mz"]
        if t_zero is None and ((success_sign > 0 and mz >= 0) or (success_sign < 0 and mz <= 0)):
            t_zero = s["t"]
        if t_cross is None and ((success_sign > 0 and mz >= 0.99) or (success_sign < 0 and mz <= -0.99)):
            t_cross = s["t"]

    def at(t):
        return min(samples, key=lambda s: abs(s["t"] - t))

    def trap(tmax):
        e_src = e_strip = e_mtj = 0.0
        last = None
        have_mtj = samples[0]["vtx"] is not None
        for s in samples:
            if s["t"] > tmax + 1e-18:
                break
            # ngspice i(Vx) is positive from the source + terminal through the
            # source to the - terminal, so power delivered into the circuit is
            # v * (-i).
            p_src = s["v1"] * (-s["iv1"]) + s["v3"] * (-s["iv3"])
            if s["iv2"] is not None:
                p_src += s["v2"] * (-s["iv2"])
            p_strip = (s["v2"] - s["v3"]) ** 2 / RW
            p_mtj = None
            if have_mtj:
                # Current into T1 is -i(V1). MTJ branch voltage is V(T1)-V(Tx).
                p_mtj = (s["v1"] - s["vtx"]) * (-s["iv1"])
            if last is not None:
                dt = s["t"] - last["t"]
                e_src += 0.5 * (p_src + last["p_src"]) * dt
                e_strip += 0.5 * (p_strip + last["p_strip"]) * dt
                if have_mtj:
                    e_mtj += 0.5 * (p_mtj + last["p_mtj"]) * dt
            last = {"t": s["t"], "p_src": p_src, "p_strip": p_strip, "p_mtj": p_mtj}
        return e_src, e_strip, (e_mtj if have_mtj else None)

    e_src, e_strip, e_mtj = trap(pulse_end)
    mz_end = at(settle)["mz"]
    mz_last = samples[-1]["mz"]
    held = (mz_end >= 0.99) if success_sign > 0 else (mz_end <= -0.99)

    # Continuous retention: the first crossing of +/-0.99 must occur after the
    # write pulse, and every later sample must stay past that threshold.
    after = [s for s in samples if t_cross is not None and s["t"] >= t_cross]
    if success_sign > 0:
        retained = bool(after) and all(s["mz"] >= 0.99 for s in after)
        mz_extreme_after = min((s["mz"] for s in after), default=None)
    else:
        retained = bool(after) and all(s["mz"] <= -0.99 for s in after)
        mz_extreme_after = max((s["mz"] for s in after), default=None)
    continuous = t_cross is not None and t_cross >= pulse_end and retained
    excursion = t_cross is not None and not retained

    # Eventual stable retention: the latest time from which mz stays past the
    # threshold through the end of the trace. A brief dip is reported separately.
    t_stable = None
    if success_sign > 0:
        if samples and samples[-1]["mz"] >= 0.99:
            t_stable = samples[-1]["t"]
            for s in reversed(samples):
                if s["mz"] >= 0.99:
                    t_stable = s["t"]
                else:
                    break
    else:
        if samples and samples[-1]["mz"] <= -0.99:
            t_stable = samples[-1]["t"]
            for s in reversed(samples):
                if s["mz"] <= -0.99:
                    t_stable = s["t"]
                else:
                    break
    stable_retention = t_stable is not None and t_stable >= pulse_end
    successful = continuous

    hold = [s for s in samples if s["t"] >= pulse_end + 2e-12]
    zero_bias = bool(hold) and all(
        abs(s["v1"]) <= ZERO_BIAS_V and abs(s["v2"]) <= ZERO_BIAS_V and abs(s["v3"]) <= ZERO_BIAS_V
        for s in hold
    )
    return {
        "t_zero": t_zero,
        "t_99": t_cross,
        "mz_2n": at(2e-9)["mz"],
        "mz_4n": at(4e-9)["mz"],
        "mz_5n": at(5e-9)["mz"],
        "mz_8n": at(8e-9)["mz"] if samples[-1]["t"] >= 8e-9 - 1e-15 else None,
        "mz_settle": mz_end,
        "mz_last": mz_last,
        "e_source": e_src,
        "e_strip": e_strip,
        "e_mtj": e_mtj,
        "e_pulse": e_src,
        "held": held,
        "retained": retained,
        "continuous": continuous,
        "excursion": excursion,
        "t_stable": t_stable,
        "stable_retention": stable_retention,
        "mz_extreme_after": mz_extreme_after,
        "successful": successful,
        "zero_bias": zero_bias,
        "stable": stable_retention,
        "theta0": samples[0]["theta"],
        "phi0": samples[0]["phi"],
    }


def svg_traces(path, series, ylabel, title):
    # series: list of (label, rows, color)
    width, height = 720, 360
    left, right, top, bottom = 64, 16, 28, 42
    xs = [r[0] for _, rows, _ in series for r in rows]
    ys = [r[1] for _, rows, _ in series for r in rows]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    if ymax - ymin < 1e-6:
        ymax += 1
        ymin -= 1
    pad = 0.08 * (ymax - ymin)
    ymin -= pad
    ymax += pad

    def X(t):
        return left + (t - xmin) / (xmax - xmin) * (width - left - right)

    def Y(v):
        return top + (ymax - v) / (ymax - ymin) * (height - top - bottom)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
        f'<rect width="100%" height="100%" fill="white"/>',
        f'<text x="{width/2}" y="18" text-anchor="middle" font-size="14">{title}</text>',
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{height-bottom}" stroke="black"/>',
        f'<line x1="{left}" y1="{height-bottom}" x2="{width-right}" y2="{height-bottom}" stroke="black"/>',
        f'<text x="{width/2}" y="{height-8}" text-anchor="middle" font-size="12">time (ns)</text>',
        f'<text x="16" y="{height/2}" text-anchor="middle" font-size="12" transform="rotate(-90 16 {height/2})">{ylabel}</text>',
    ]
    for tick in range(6):
        t = xmin + (xmax - xmin) * tick / 5
        parts.append(f'<text x="{X(t)}" y="{height-bottom+16}" text-anchor="middle" font-size="10">{t*1e9:.1f}</text>')
    for tick in range(5):
        v = ymin + (ymax - ymin) * tick / 4
        parts.append(f'<text x="{left-6}" y="{Y(v)+4}" text-anchor="end" font-size="10">{v:.2f}</text>')
    for i, (label, rows, color) in enumerate(series):
        step = max(1, len(rows) // 800)
        pts = " ".join(f"{X(r[0]):.1f},{Y(r[1]):.1f}" for r in rows[::step])
        parts.append(f'<polyline fill="none" stroke="{color}" stroke-width="1.5" points="{pts}"/>')
        parts.append(f'<text x="{left+8}" y="{top+14+14*i}" font-size="11" fill="{color}">{label}</text>')
    parts.append("</svg>")
    Path(path).write_text("\n".join(parts))


def main():
    RES.mkdir(exist_ok=True)
    area = math.pi * 50e-9 * 50e-9 / 4
    ra_336 = 336e3 * area
    cards = [
        ("zhang", 1.0, 650e-12),
        ("tmr2", 2.0, 650e-12),
        ("ra336", 1.0, ra_336),
        ("ra336_tmr195", 992 / 336 - 1, ra_336),
        ("ra336_tmr2", 2.0, ra_336),
    ]
    print("DC parameter map")
    print("card  Vread  R_low_ohm  R_high_ohm  TMR_ratio")
    dc_lines = []
    for card, tmr, ra in cards:
        for vread, v3low in ((0.01, -0.02), (0.05, -0.02)):
            rlow = write_dc(f"dcmap_{card}_low_{vread:.2f}", 0, vread, v3low, tmr, ra)
            rhigh = write_dc(f"dcmap_{card}_high_{vread:.2f}", 1, vread, 0.0, tmr, ra)
            ratio = (rhigh - rlow) / rlow
            line = f"{card}  {vread:.2f}  {rlow:.6e}  {rhigh:.6e}  {ratio:.6f}"
            print(line)
            dc_lines.append(line)

    print("\nConvergence, Main_1 AP to P")
    conv = {}
    for step, tag in (("10p", "10ps"), ("2p", "2ps"), ("1p", "1ps"), ("0.5p", "0p5ps")):
        rows = write_tran(f"conv_main1_{tag}", 1, 1.0, 0.1, "5n", step)
        conv[tag] = (rows, metrics(rows, success_sign=1))
        m = conv[tag][1]
        print(
            f"{tag} t_zero={m['t_zero']} t99={m['t_99']} mz2={m['mz_2n']:+.6f} "
            f"mz5={m['mz_settle']:+.6f} E_source={m['e_source']:.6e} "
            f"held={m['held']} successful={m['successful']} zero_bias={m['zero_bias']}"
        )

    print("\nBoth directions, 8 ns, 1 ps")
    directions = [
        ("ap2p_main1", 1, 1.0, 0.1, 1),
        ("ap2p_v3neg", 1, 1.0, -0.1, 1),
        ("p2ap_v3pos", 0, 1.0, 0.1, -1),
        ("p2ap_v3neg", 0, 1.0, -0.1, -1),
        ("p2ap_isot_pos", 0, 0.05282, -0.10564, -1),
        ("ap2p_isot_neg", 1, 0.05282, 0.10564, 1),
    ]
    dir_rows = {}
    for name, pap, v1, v3, sign in directions:
        rows = write_tran(name, pap, v1, v3, "8n", "1p")
        m = metrics(rows, settle=8e-9, success_sign=sign)
        dir_rows[name] = (rows, m, sign)
        print(
            f"{name} t_zero={m['t_zero']} t99={m['t_99']} mz2={m['mz_2n']:+.6f} "
            f"mz8={m['mz_settle']:+.6f} E_source={m['e_source']:.6e} "
            f"held={m['held']} successful={m['successful']} zero_bias={m['zero_bias']}"
        )

    svg_traces(
        RES / "main1_main2_mz.svg",
        [
            ("Main_1 AP to P", load(RES / "main1_ap2p.dat"), "#b00020"),
            ("Main_2 AP to P", load(RES / "main2_ap2p.dat"), "#0050b0"),
        ],
        "mz",
        "Zhang card Main_1 and Main_2",
    )
    svg_traces(
        RES / "conv_main1_mz.svg",
        [
            ("10 ps", conv["10ps"][0], "#888888"),
            ("2 ps", conv["2ps"][0], "#b00020"),
            ("1 ps", conv["1ps"][0], "#0050b0"),
            ("0.5 ps", conv["0p5ps"][0], "#008040"),
        ],
        "mz",
        "Main_1 timestep convergence",
    )
    # opposite direction plot if the successful P-to-AP trace exists
    p2ap = None
    for name in ("p2ap_v3neg", "p2ap_v3pos", "p2ap_isot_pos"):
        if dir_rows[name][1]["held"]:
            p2ap = dir_rows[name][0]
            break
    if p2ap is not None:
        svg_traces(
            RES / "both_directions_mz.svg",
            [
                ("AP to P", dir_rows["ap2p_main1"][0], "#b00020"),
                ("P to AP", p2ap, "#0050b0"),
            ],
            "mz",
            "Both write directions, 8 ns",
        )

    report = RES / "validation_zhang.txt"
    with report.open("w") as fh:
        fh.write("Zhang default-card validation. Not a Tong 2025 reproduction.\n")
        fh.write("successful: first |mz|>=0.99 occurs after the 2 ns pulse, and mz stays past that threshold through the end of the trace.\n")
        fh.write("held is the final magnetization only. A zero crossing alone is not a completed write.\n")
        fh.write("zero_bias: V1, V2 and V3 stay within 0.1 mV of 0 after the pulse.\n")
        fh.write("E_source, E_strip and E_MTJ are separate device integrals over 0 to 2 ns.\n")
        fh.write("E_macro is undefined until a macro netlist exists.\n\n")
        fh.write("DC parameter map\n")
        fh.write("RP in this Brinkman card equals RA/Area. Area=pi*50nm*50nm/4.\n")
        fh.write("TMR parameter sets the high/low ratio. Bias reduces the measured ratio.\n")
        fh.write("card  Vread  R_low_ohm  R_high_ohm  TMR_ratio\n")
        fh.write("\n".join(dc_lines) + "\n\n")
        fh.write("Tong printed targets, not fitted here as a reproduction: RL 336 kOhm, RH 992 kOhm, TMR 200%.\n")
        fh.write("(992-336)/336 = 195.2%.\n\n")
        fh.write("Convergence Main_1\n")
        for tag in ("10ps", "2ps", "1ps", "0p5ps"):
            m = conv[tag][1]
            fh.write(
                f"{tag} t_zero={m['t_zero']} t99={m['t_99']} mz2={m['mz_2n']} "
                f"mz5={m['mz_settle']} E_source={m['e_source']} E_strip={m['e_strip']} "
                f"held={m['held']} successful={m['successful']} zero_bias={m['zero_bias']}\n"
            )
        fh.write("\nDirections, settle at 8 ns\n")
        for name, (_rows, m, _sign) in dir_rows.items():
            fh.write(
                f"{name} t_zero={m['t_zero']} t99={m['t_99']} mz2={m['mz_2n']} "
                f"mz8={m['mz_settle']} E_source={m['e_source']} E_strip={m['e_strip']} "
                f"E_MTJ={m['e_mtj']} held={m['held']} successful={m['successful']} "
                f"zero_bias={m['zero_bias']}\n"
            )
        fh.write("\nEnergy boundary: E_source is the three-terminal source integral during the 2 ns pulse.\n")
        fh.write("E_strip is (V2-V3)^2/R_W over the same window, R_W=1112 ohm.\n")
        fh.write("E_MTJ is the MTJ branch integral (V(T1)-V(Tx))*I_MTJ.\n")
        fh.write("Tong 22.2 pJ is the 4-bit MAC energy over 2.1 ns at 0.6 V, not one MTJ write.\n")
    print("wrote", report)


if __name__ == "__main__":
    main()
