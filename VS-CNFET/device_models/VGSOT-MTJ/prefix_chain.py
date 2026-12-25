"""Store one Prefix Cube sample chain on the Zhang VGSOT-MTJ card.

The shared trie comes from the same parse as VS-CNFET/prefix_chain.py.
Each prefix of length at least 2 is one Zhang junction. The junction does
not compute the prefix Boolean. The prefix bit selects the stimulus:
bit 1 is the Main_1 AP-to-P write, and bit 0 holds the AP state at zero
bias. A later 50 mV DC read checks the stored state.

This run reports junction resistance, retention, and write energy. It does
not report gate area, gate wire length, gate average power, or gate delay.
The card is the adapted Zhang model, not a Tong reproduction.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
VS_DIR = HERE.parents[1]
VS_PREFIX = VS_DIR / "prefix_chain.py"
OSDI = HERE / "osdi" / "vgsot_mtj.osdi"
NGSPICE = "/home/mitpanel/eda/bin/ngspice-osdi"
OUT = HERE / "prefix_chain"
RW = 1112.0
PULSE_END = 2e-9
STOP = 8e-9
STEP = "1p"
R_LOW_MAX = 495e3


def _load_vs_prefix():
    spec = importlib.util.spec_from_file_location("vs_prefix_chain", VS_PREFIX)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {VS_PREFIX}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["vs_prefix_chain"] = module
    spec.loader.exec_module(module)
    return module


vs = _load_vs_prefix()


def _deck_header(title: str) -> str:
    return (
        f"* {title}\n"
        ".control\n"
        f"pre_osdi {OSDI}\n"
        ".endc\n"
        ".model mtj KEYWORD_model PAP={pap} TMR=1 RA=650e-12 RV=0 NON=0 "
        "ESOT=1 ESTT=0 VNV=1 ENE=1 sim_step=1p R_SOT_FL_DL=0.83\n"
    )


def write_tran_deck(path: Path, name: str, bit: int, dat: Path) -> None:
    """Bit 1 writes AP to P. Bit 0 holds the AP pole at zero bias."""
    if bit:
        sources = (
            "V1 t1 0 PULSE(0 1.0 0 1p 1p 2n 40n)\n"
            "V2 t2 0 DC 0\n"
            "V3 t3 0 PULSE(0 0.1 0 1p 1p 2n 40n)\n"
        )
    else:
        sources = "V1 t1 0 DC 0\nV2 t2 0 DC 0\nV3 t3 0 DC 0\n"
    path.write_text(
        _deck_header(name).format(pap=1)
        + sources
        + "Nmtj t1 t2 t3 tmz mtj\n"
        + "Rtmz tmz 0 1e12\n"
        + ".option rshunt=1e12 method=gear maxord=2\n"
        + f".tran {STEP} 8n 0 {STEP}\n"
        + ".control\n"
        + "run\n"
        + f"wrdata {dat} v(tmz) v(t1) v(t2) v(t3) i(v1) i(v2) i(v3) "
        + "v(nmtj#Tx) v(nmtj#Ttheta) v(nmtj#Tphi)\n"
        + ".endc\n"
        + ".end\n",
        encoding="utf-8",
    )


def write_dc_deck(path: Path, name: str, low: bool) -> None:
    pap = 0 if low else 1
    v3 = -0.02 if low else 0.0
    path.write_text(
        f"* {name}\n"
        ".control\n"
        f"pre_osdi {OSDI}\n"
        ".endc\n"
        f".model mtj KEYWORD_model PAP={pap} TMR=1 RA=650e-12 RV=0 NON=0 "
        "ESOT=1 ESTT=0 VNV=1 ENE=1 R_SOT_FL_DL=0.83\n"
        "V1 t1 0 DC 0.05\n"
        "V2 t2 0 DC 0\n"
        f"V3 t3 0 DC {v3}\n"
        "Nmtj t1 t2 t3 tmz mtj\n"
        "Rtmz tmz 0 1e12\n"
        ".option rshunt=1e12\n"
        ".op\n"
        ".control\n"
        "run\n"
        "print v(tmz)\n"
        ".endc\n"
        ".end\n",
        encoding="utf-8",
    )


def run_deck(deck: Path, log: Path, timeout: int) -> None:
    with log.open("w", encoding="utf-8") as handle:
        proc = subprocess.run(
            ["timeout", str(timeout), NGSPICE, "-b", str(deck)],
            stdout=handle,
            stderr=subprocess.STDOUT,
            check=False,
        )
    text = log.read_text(encoding="utf-8", errors="replace")
    if proc.returncode != 0 or "fatal error" in text.lower() or "aborted" in text.lower():
        raise RuntimeError(f"ngspice-osdi failed for {deck.name}: exit {proc.returncode}")


def load_tran(path: Path) -> list[dict[str, float]]:
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split()
        try:
            vals = [float(item) for item in parts]
        except ValueError:
            continue
        if len(vals) < 16:
            continue
        rows.append(
            {
                "t": vals[0],
                "mz": vals[1],
                "v1": vals[3],
                "v2": vals[5],
                "v3": vals[7],
                "iv1": vals[9],
                "iv2": vals[11],
                "iv3": vals[13],
                "vtx": vals[15],
            }
        )
    if not rows:
        raise RuntimeError(f"No transient samples in {path}")
    return rows


def _at(rows: list[dict[str, float]], time_s: float) -> dict[str, float]:
    return min(rows, key=lambda row: abs(row["t"] - time_s))


def write_metrics(rows: list[dict[str, float]], bit: int) -> dict[str, Any]:
    sign = 1 if bit else -1
    t_cross = None
    t_stable = None
    for row in rows:
        past = row["mz"] >= 0.99 if sign > 0 else row["mz"] <= -0.99
        if t_cross is None and row["t"] >= PULSE_END and past:
            t_cross = row["t"]
    if t_cross is not None:
        later = [row for row in rows if row["t"] >= t_cross]
        if later and all(
            (row["mz"] >= 0.99 if sign > 0 else row["mz"] <= -0.99) for row in later
        ):
            t_stable = t_cross
        else:
            for index, row in enumerate(later):
                tail = later[index:]
                if all(
                    (item["mz"] >= 0.99 if sign > 0 else item["mz"] <= -0.99)
                    for item in tail
                ):
                    t_stable = row["t"]
                    break
    energy_src = energy_strip = energy_branch = 0.0
    previous = None
    for row in rows:
        if row["t"] > PULSE_END + 1e-18:
            break
        p_src = (
            row["v1"] * (-row["iv1"])
            + row["v2"] * (-row["iv2"])
            + row["v3"] * (-row["iv3"])
        )
        p_strip = (row["v2"] - row["v3"]) ** 2 / RW
        p_branch = (row["v1"] - row["vtx"]) * (-row["iv1"])
        if previous is not None:
            dt = row["t"] - previous["t"]
            energy_src += 0.5 * (p_src + previous["p_src"]) * dt
            energy_strip += 0.5 * (p_strip + previous["p_strip"]) * dt
            energy_branch += 0.5 * (p_branch + previous["p_branch"]) * dt
        previous = {
            "t": row["t"],
            "p_src": p_src,
            "p_strip": p_strip,
            "p_branch": p_branch,
        }
    mz_end = _at(rows, STOP)["mz"]
    held = mz_end >= 0.99 if sign > 0 else mz_end <= -0.99
    return {
        "mz_8ns": mz_end,
        "t99_ns": None if t_cross is None else t_cross * 1e9,
        "t_stable_ns": None if t_stable is None else t_stable * 1e9,
        "held": held,
        "e_source_fj": energy_src * 1e15,
        "e_strip_fj": energy_strip * 1e15,
        "e_mtj_branch_fj": energy_branch * 1e15,
    }


def dc_resistance(log: Path) -> float:
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().startswith("v(tmz)"):
            return float(line.split("=")[1])
    raise RuntimeError(f"No v(tmz) in {log}")


def parse_sample(cover: str) -> dict[str, Any]:
    parsed = vs.parse_cover(cover)
    chain = vs.select_chain(parsed["tree"], parsed["order"], parsed["names"])
    variables = vs.chain_variables(chain)
    rows = vs.patterns(variables)
    return {
        "parsed": parsed,
        "chain": chain,
        "variables": variables,
        "rows": rows,
    }


def write_parse(cover: str) -> dict[str, Any]:
    sample = parse_sample(cover)
    record = sample["parsed"]["record"]
    sites = []
    for site in sample["parsed"]["record"]["sites"]:
        sites.append(
            {
                "prefix": site["prefix"],
                "kind": site["kind"],
                "boolean": site["boolean"],
                "junction": f"mtj_{site['out']}",
                "stored_bit": "prefix Boolean, evaluated before the write",
            }
        )
    payload = {
        "benchmark": record["benchmark"],
        "shared_sites": record["shared"]["sites"],
        "n_umg": record["shared"]["n_umg"],
        "n_ung": record["shared"]["n_ung"],
        "sample_prefixes": [site.label for site in sample["chain"]],
        "junctions": sites,
        "model": "Zhang VGSOT-MTJ, one junction per prefix site",
        "computes_prefix": False,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{record['benchmark']}_zhang_prefix_parse.json"
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    payload["parse"] = str(path)
    return payload


def simulate(cover: str) -> dict[str, Any]:
    if not OSDI.is_file():
        raise RuntimeError(f"Missing {OSDI}")
    sample = parse_sample(cover)
    record = sample["parsed"]["record"]
    deck_dir = OUT / "decks"
    result_dir = OUT / "results"
    deck_dir.mkdir(parents=True, exist_ok=True)
    result_dir.mkdir(parents=True, exist_ok=True)
    checks = []
    mismatches = 0
    for pattern_index, assign in enumerate(sample["rows"]):
        pattern = "".join(str(assign[var]) for var in sample["variables"])
        for site_index, site in enumerate(sample["chain"]):
            bit = vs.prefix_holds(site.prefix, assign)
            stem = f"{record['benchmark']}_{pattern}_{site_index}"
            dat = result_dir / f"{stem}.dat"
            tran_deck = deck_dir / f"{stem}.sp"
            tran_log = result_dir / f"{stem}.log"
            write_tran_deck(tran_deck, stem, bit, dat)
            run_deck(tran_deck, tran_log, timeout=180)
            metrics = write_metrics(load_tran(dat), bit)
            low = bit == 1
            dc_deck = deck_dir / f"{stem}_dc.sp"
            dc_log = result_dir / f"{stem}_dc.log"
            write_dc_deck(dc_deck, f"{stem}_dc", low=low)
            run_deck(dc_deck, dc_log, timeout=30)
            resistance = dc_resistance(dc_log)
            read_low = resistance < R_LOW_MAX
            ok = bool(metrics["held"]) and read_low == low
            if not ok:
                mismatches += 1
            checks.append(
                {
                    "pattern": pattern,
                    "prefix": site.label,
                    "bit": bit,
                    "stimulus": "AP-to-P write" if bit else "AP hold",
                    "mz_8ns": metrics["mz_8ns"],
                    "t99_ns": metrics["t99_ns"],
                    "t_stable_ns": metrics["t_stable_ns"],
                    "e_source_fj": metrics["e_source_fj"] if bit else None,
                    "e_strip_fj": metrics["e_strip_fj"] if bit else None,
                    "e_mtj_branch_fj": metrics["e_mtj_branch_fj"] if bit else None,
                    "r_ohm": resistance,
                    "ok": ok,
                }
            )
            print(
                f"{pattern} {site.label} bit={bit} mz={metrics['mz_8ns']:.6f} "
                f"R={resistance:.3f} ok={ok}",
                flush=True,
            )
    report = {
        "benchmark": record["benchmark"],
        "ok": mismatches == 0 and len(checks) == len(sample["rows"]) * len(sample["chain"]),
        "mismatches": mismatches,
        "patterns_checked": len(sample["rows"]),
        "sites": [site.label for site in sample["chain"]],
        "shared_sites": record["shared"]["sites"],
        "scope": (
            "sample prefix chain; each site is one Zhang junction; "
            "the prefix bit is evaluated before the write"
        ),
        "computes_prefix": False,
        "card": {
            "TMR": 1,
            "RA": "650e-12",
            "a_nm": 50,
            "b_nm": 50,
            "R_SOT_FL_DL": 0.83,
            "step": "1 ps",
        },
        "checks": checks,
    }
    path = OUT / f"{record['benchmark']}_zhang_prefix_chain.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    report["result"] = str(path)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Store one Prefix Cube sample chain on the Zhang VGSOT-MTJ card."
    )
    parser.add_argument("--cover", default="misex1")
    parser.add_argument(
        "--run",
        action="store_true",
        help="Simulate the sample chain with ngspice-osdi.",
    )
    args = parser.parse_args()
    parsed = write_parse(args.cover)
    print(
        f"{parsed['benchmark']}: {parsed['n_umg']} UMG + {parsed['n_ung']} UNG, "
        f"{parsed['shared_sites']} shared sites"
    )
    print(f"sample {' -> '.join(parsed['sample_prefixes'])}")
    print(f"parse {parsed['parse']}")
    if not args.run:
        return
    report = simulate(args.cover)
    print(
        f"mismatches={report['mismatches']} patterns={report['patterns_checked']} "
        f"ok={report['ok']}"
    )
    print(f"result {report['result']}")
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
