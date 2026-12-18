#!/usr/bin/env python3
"""Characterize the OpenVAF adaptation of the Spinlib VGSOT-MTJ compact model.

This is the 2019/2020 Zhang compact model, not Tong 2025 SP-CIM silicon.
Tong printed targets RL=336 kOhm, RH=992 kOhm, TMR=200% are recorded for
comparison only and are not written back into the model.
"""
from __future__ import annotations

import csv
import math
import subprocess
from pathlib import Path

ROOT = Path("/home/mitpanel/device_models/VGSOT-MTJ")
OSDI = ROOT / "osdi" / "vgsot_mtj.osdi"
TB = ROOT / "testbench"
RES = ROOT / "results"
NGSPICE = Path("/home/mitpanel/eda/bin/ngspice-osdi")

# Tong et al., IEEE TCAS-I, Nov 2025, printed device card. Not simulation outputs.
TONG_RL = 336e3
TONG_RH = 992e3
TONG_TMR_PERCENT = 200.0


def run_deck(deck: Path, log: Path) -> None:
    proc = subprocess.run(
        [str(NGSPICE), "-b", str(deck)],
        capture_output=True,
        text=True,
        timeout=180,
    )
    log.write_text(proc.stdout + "\n" + proc.stderr)
    if proc.returncode != 0:
        raise RuntimeError(f"{deck.name} failed, see {log}")


def write_dc(path: Path, pap: int, v1: float, v3: float, tmr: float = 1.0) -> None:
    path.write_text(
        f"""* DC read PAP={pap} V1={v1} V3={v3} TMR={tmr}
.control
pre_osdi {OSDI}
.endc
.model mtj KEYWORD_model PAP={pap} TMR={tmr} RV=0 NON=0 ESOT=1 ESTT=0 VNV=1 ENE=1
V1 t1 0 DC {v1}
V2 t2 0 DC 0
V3 t3 0 DC {v3}
Nmtj t1 t2 t3 tmz mtj
Rtmz tmz 0 1e12
.option rshunt=1e12
.op
.control
run
print v(tmz) i(v1) i(v3)
.endc
.end
"""
    )


def parse_print(log: Path, name: str) -> float:
    key = name.lower()
    for line in log.read_text().splitlines():
        s = line.strip().lower()
        if s.startswith(key):
            return float(s.split("=")[1])
    raise RuntimeError(f"{name} not found in {log}")


def write_tran(
    path: Path,
    dat: Path,
    *,
    pap: int,
    v1: float,
    v3_pulse: float,
    width_ns: float = 3.0,
    stop_ns: float = 6.0,
    tmr: float = 1.0,
) -> None:
    path.write_text(
        f"""* transient PAP={pap} V1={v1} V3pulse={v3_pulse}
.control
pre_osdi {OSDI}
.endc
.model mtj KEYWORD_model PAP={pap} TMR={tmr} RV=0 NON=0 ESOT=1 ESTT=0 VNV=1 ENE=1
V1 t1 0 DC {v1}
V2 t2 0 DC 0
V3 t3 0 PULSE(0 {v3_pulse} 0.2n 10p 10p {width_ns}n {stop_ns + 2}n)
Nmtj t1 t2 t3 tmz mtj
Rtmz tmz 0 1e12
.option rshunt=1e12 method=gear maxord=2
.tran 1p {stop_ns}n 0 1p
.control
run
wrdata {dat} v(tmz) v(t1) v(t2) v(t3) i(v1) i(v2) i(v3)
.endc
.end
"""
    )


def read_wrdata(path: Path) -> list[dict[str, float]]:
    rows = []
    for line in path.read_text().splitlines():
        p = line.split()
        if len(p) < 14:
            continue
        rows.append(
            {
                "t": float(p[0]),
                "mz": float(p[1]),
                "v1": float(p[3]),
                "v2": float(p[5]),
                "v3": float(p[7]),
                "i1": float(p[9]),
                "i2": float(p[11]),
                "i3": float(p[13]),
            }
        )
    if not rows:
        raise RuntimeError(f"no waveform rows in {path}")
    return rows


# Default strip resistance: rho*l/(d*w) = 278e-8 * 60e-9 / (3e-9 * 50e-9).
R_W = 1112.0


def moving_average(rows: list[dict[str, float]], window_s: float = 100e-12) -> list[tuple[float, float]]:
    """Average mz over a sliding window. Instantaneous mz precesses between about -1 and +1."""
    out = []
    j0 = 0
    acc = 0.0
    for i, row in enumerate(rows):
        acc += row["mz"]
        while rows[j0]["t"] < row["t"] - window_s:
            acc -= rows[j0]["mz"]
            j0 += 1
        out.append((row["t"], acc / (i - j0 + 1)))
    return out


def first_average_event(avg: list[tuple[float, float]], t_min: float, predicate) -> float | None:
    for t, mz in avg:
        if t >= t_min and predicate(mz):
            return t
    return None


def window_average(avg: list[tuple[float, float]], t0: float, t1: float) -> float:
    vals = [mz for t, mz in avg if t0 <= t <= t1]
    if not vals:
        raise RuntimeError(f"no average samples in [{t0}, {t1}]")
    return sum(vals) / len(vals)


def integrate_energy(rows: list[dict[str, float]], t0: float, t1: float) -> dict[str, float]:
    """Delivered source energy and strip Joule energy, joules."""
    e_tot = 0.0
    e_sot = 0.0
    prev = None
    for row in rows:
        if prev is not None and row["t"] >= t0 and prev["t"] <= t1:
            dt = row["t"] - prev["t"]

            def pwr(r):
                # ngspice i(Vx) is negative when the source delivers power.
                return -(r["v1"] * r["i1"] + r["v2"] * r["i2"] + r["v3"] * r["i3"])

            def psot(r):
                dv = r["v2"] - r["v3"]
                return dv * dv / R_W

            e_tot += 0.5 * (pwr(prev) + pwr(row)) * dt
            e_sot += 0.5 * (psot(prev) + psot(row)) * dt
        prev = row
    return {"e_total_j": e_tot, "e_sot_j": e_sot}


def main() -> None:
    TB.mkdir(parents=True, exist_ok=True)
    RES.mkdir(parents=True, exist_ok=True)

    # Low-R read: PAP=0 and a small negative V3 that stays above the DC write threshold.
    # High-R read with bias dependence: PAP=1, V3=0. The model applies
    # R = Rp*(1+TMR/(1+V^2/Vh^2)) on that branch.
    high_deck = TB / "dc_high.sp"
    low_deck = TB / "dc_low.sp"
    write_dc(high_deck, pap=1, v1=0.05, v3=0.0)
    write_dc(low_deck, pap=0, v1=0.05, v3=-0.02)
    run_deck(high_deck, RES / "dc_high.log")
    run_deck(low_deck, RES / "dc_low.log")
    r_high = parse_print(RES / "dc_high.log", "v(tmz)")
    r_low = parse_print(RES / "dc_low.log", "v(tmz)")
    tmr = (r_high - r_low) / r_low

    bias_rows = []
    for v1 in (0.01, 0.05, 0.10, 0.20, 0.40, 0.60, 0.80):
        d_h = TB / f"dc_bias_high_{v1:.2f}.sp"
        d_l = TB / f"dc_bias_low_{v1:.2f}.sp"
        write_dc(d_h, pap=1, v1=v1, v3=0.0)
        write_dc(d_l, pap=0, v1=v1, v3=-0.02)
        run_deck(d_h, RES / f"dc_bias_high_{v1:.2f}.log")
        run_deck(d_l, RES / f"dc_bias_low_{v1:.2f}.log")
        rh = parse_print(RES / f"dc_bias_high_{v1:.2f}.log", "v(tmz)")
        rl = parse_print(RES / f"dc_bias_low_{v1:.2f}.log", "v(tmz)")
        bias_rows.append((v1, rl, rh, (rh - rl) / rl))

    switches = []
    # P->AP used V3=-0.4 V. AP->P uses the opposite strip polarity.
    cases = [
        ("p_to_ap", 0, -0.40),
        ("ap_to_p", 1, 0.40),
    ]
    v1_sweep = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)
    for name, pap, vpulse in cases:
        for v1 in v1_sweep:
            deck = TB / f"tran_{name}_v1_{v1:.1f}.sp"
            dat = RES / f"tran_{name}_v1_{v1:.1f}.dat"
            write_tran(deck, dat, pap=pap, v1=v1, v3_pulse=vpulse)
            run_deck(deck, RES / f"tran_{name}_v1_{v1:.1f}.log")
            rows = read_wrdata(dat)
            avg = moving_average(rows)
            target = -1.0 if name == "p_to_ap" else 1.0
            t_cross = first_average_event(
                avg, 0.25e-9, (lambda m: m <= 0.0) if target < 0 else (lambda m: m >= 0.0)
            )
            t_set = first_average_event(
                avg, 0.25e-9, (lambda m: m <= -0.9) if target < 0 else (lambda m: m >= 0.9)
            )
            # Pulse is high from 0.21 ns to 3.20 ns. Judge the switch on the last 200 ps of the pulse.
            mz_pulse = window_average(avg, 3.00e-9, 3.20e-9)
            mz_hold = window_average(avg, 4.00e-9, 4.20e-9)
            energy = integrate_energy(rows, 0.2e-9, 3.2e-9)
            switched = (mz_pulse * target) >= 0.5
            switches.append(
                {
                    "case": name,
                    "v1": v1,
                    "v3_pulse": vpulse,
                    "mz0": rows[0]["mz"],
                    "mz_final": mz_pulse,
                    "mz_hold": mz_hold,
                    "switched": switched,
                    "t_cross_s": t_cross,
                    "t_settle_s": t_set,
                    **energy,
                }
            )

    # Write the numeric summary.
    summary = RES / "characterization.txt"
    lines = []
    lines.append("Spinlib VGSOT-MTJ compact model, OpenVAF/ngspice-osdi characterization")
    lines.append("Source: Zhang et al., IEEE Access 2020; Verilog-A Beta.1.0, 25 April 2019")
    lines.append("This is not Tong et al. 2025 SP-CIM silicon and not the 252 ps / 22.2 pJ / 84.8 um^2 macro.")
    lines.append("Default card: TMR=1 (100%), tox=1.4 nm, r=25 nm, RA=650 Ohm um^2, RV=0, NON=0.")
    lines.append("RP is the low-R DC Tmz reading. RAP is the high-R DC Tmz reading.")
    lines.append("Terminal V/I is not R_MTJ because of the three-terminal strip.")
    lines.append("In this model PAP=0 starts at mz=+1, which is the high-R state, and PAP=1 starts at mz=-1, the low-R state.")
    lines.append("")
    lines.append(f"R_low_ohm  {r_low:.6e}")
    lines.append(f"R_high_ohm {r_high:.6e}")
    lines.append(f"TMR_ratio  {tmr:.6f}")
    lines.append(f"TMR_percent {100.0 * tmr:.4f}")
    lines.append("")
    lines.append("Tong 2025 printed card, preserved, not used as a fit target:")
    lines.append(f"  RL {TONG_RL:.6e} ohm")
    lines.append(f"  RH {TONG_RH:.6e} ohm")
    lines.append(f"  TMR {TONG_TMR_PERCENT:.1f} percent")
    lines.append(f"  (RH-RL)/RL = {(TONG_RH - TONG_RL) / TONG_RL:.6f}  ({100.0 * (TONG_RH - TONG_RL) / TONG_RL:.2f} percent)")
    lines.append("  Printed TMR 200% and (992-336)/336=195.2% are both left unchanged.")
    lines.append("")
    lines.append("Bias dependence: PAP=1 V3=0 high-R read, PAP=0 V3=-20 mV low-R read:")
    lines.append("V1_V  R_low_ohm  R_high_ohm  TMR_ratio")
    for v1, rl, rh, tr in bias_rows:
        lines.append(f"{v1:.2f}  {rl:.6e}  {rh:.6e}  {tr:.6f}")
    lines.append("")
    lines.append("Switching, 3 ns strip pulse starting at 0.2 ns, ESTT=0 ESOT=1 VNV=1 ENE=1 NON=0.")
    lines.append("Instantaneous mz precesses between about -1 and +1. Times and decisions use a 100 ps moving average.")
    lines.append("mz_pulse is the average over the last 200 ps of the pulse. mz_hold is the average 0.8-1.0 ns after the pulse.")
    lines.append("case  V1  switched  mz_pulse  mz_hold  t_avg0_ns  t_avg90_ns  E_total_fJ  E_sot_fJ")
    for s in switches:
        tc = "" if s["t_cross_s"] is None else f"{s['t_cross_s'] * 1e9:.4f}"
        ts = "" if s["t_settle_s"] is None else f"{s['t_settle_s'] * 1e9:.4f}"
        lines.append(
            f"{s['case']}  {s['v1']:.1f}  {int(s['switched'])}  {s['mz_final']:.5f}  {s['mz_hold']:.5f}  "
            f"{tc}  {ts}  {s['e_total_j'] * 1e15:.4f}  {s['e_sot_j'] * 1e15:.4f}"
        )
    lines.append("")
    lines.append("Stochastic reliability: not measured. OpenVAF on this host does not implement")
    lines.append("$rdist_normal or $rdist_uniform, so NON=1 and RV=1/2 cannot run.")
    summary.write_text("\n".join(lines) + "\n")

    with (RES / "switching.csv").open("w", newline="") as fh:
        w = csv.DictWriter(
            fh,
            fieldnames=[
                "case",
                "v1",
                "v3_pulse",
                "mz0",
                "mz_final",
                "mz_hold",
                "switched",
                "t_cross_s",
                "t_settle_s",
                "e_total_j",
                "e_sot_j",
            ],
        )
        w.writeheader()
        for s in switches:
            w.writerow(s)

    print(summary.read_text())


if __name__ == "__main__":
    main()
