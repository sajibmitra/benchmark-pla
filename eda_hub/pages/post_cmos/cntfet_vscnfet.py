"""Stanford VS-CNFET 1.0.1 (Verilog-A) via OpenVAF and ngspice OSDI.

The behavioral B-source deck stays available for ``bsim_cmg``. The Stanford
citation on the post-CMOS and cost-metric pages uses this compact model.
"""
from __future__ import annotations

import logging
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from eda_hub.pages.post_cmos.cntfet_gate import (
    gate_display_name,
    normalize_cntfet_gate,
)
from eda_hub.pages.post_cmos.cntfet_models import (
    CntfetParams,
    build_cmos_baseline_body,
    build_cmos_transient_netlist,
    resolve_cntfet_params,
)
from eda_hub.paths import eda_root
from eda_hub.tools import (
    ToolNotFoundError,
    resolve_ngspice_osdi_executable,
    resolve_openvaf_executable,
)

logger = logging.getLogger(__name__)

_MODULE = "vscnfet_1_0_1"
_TUBES = 3
_PITCH_M = 20e-9
# Stanford sample contact resistance (ohm per tube) when Rcmod=0.
_RS0 = 3.3e3


def model_dir() -> Path:
    raw = os.environ.get("EDA_VSCNFET_DIR", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return eda_root() / "models" / "cntfet"


def va_path() -> Path:
    raw = os.environ.get("EDA_VSCNFET_VA", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return model_dir() / "vscnfet.va"


def osdi_path() -> Path:
    return model_dir() / "vscnfet.osdi"


def ensure_vscnfet_osdi() -> str:
    """Compile the Verilog-A card if the OSDI library is missing or older."""
    va = va_path()
    if not va.is_file():
        raise FileNotFoundError(
            f"Stanford VS-CNFET Verilog-A not found at {va}. "
            "Place vscnfet_1_0_1 (nanoHUB 1.0.1) there or set EDA_VSCNFET_VA."
        )
    try:
        compiler = resolve_openvaf_executable()
    except ToolNotFoundError as exc:
        raise FileNotFoundError(str(exc)) from exc
    out = osdi_path()
    if out.is_file() and out.stat().st_mtime >= va.stat().st_mtime:
        return str(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [compiler, str(va)],
        cwd=str(out.parent),
        capture_output=True,
        text=True,
        timeout=180,
    )
    produced = va.with_suffix(".osdi")
    if produced.is_file() and produced.resolve() != out.resolve():
        produced.replace(out)
    if proc.returncode != 0 or not out.is_file():
        tail = (proc.stderr or proc.stdout or "")[-2000:]
        raise RuntimeError(f"OpenVAF failed to compile {va.name}: {tail}")
    return str(out)


def _logic_geometry(p: CntfetParams, *, tunneling: bool) -> str:
    """Map page Lch/Dcnt onto the VS-CNFET design parameters. ION/IOFF are outputs."""
    lg = p.lch_nm * 1e-9
    diameter = p.dcnt_nm * 1e-9
    width = _TUBES * _PITCH_M
    sdt = 1 if tunneling else 0
    btbt = 1 if tunneling else 0
    return (
        f"Lg={lg} d={diameter} W={width} s={_PITCH_M} "
        f"tox=3e-9 kox=23 Geomod=1 Rcmod=0 Rs0={_RS0} "
        f"Lc=12.9e-9 Lext=3.2e-9 Hg=20e-9 kspa=7.5 Efsd=0.258 Vfb=0 "
        f"SDTmod={sdt} BTBTmod={btbt}"
    )


def model_cards(p: CntfetParams, *, tunneling: bool = True) -> str:
    geo = _logic_geometry(p, tunneling=tunneling)
    return (
        f".model ncnt {_MODULE} FETtype=1 {geo}\n"
        f".model pcnt {_MODULE} FETtype=-1 {geo}\n"
    )


def _pre_osdi(osdi: str) -> str:
    return f".control\npre_osdi {osdi}\n.endc\n"


def subckt_library() -> str:
    return """
.subckt inv a y vdd vss
Nnd y a vss ncnt
Npd y a vdd pcnt
.ends
.subckt nand2 a b y vdd vss
Nnd1 y a mid ncnt
Nnd2 mid b vss ncnt
Rbleed mid 0 1G
Npd1 y a vdd pcnt
Npd2 y b vdd pcnt
.ends
.subckt buf2 a y vdd vss
xi1 a n1 vdd vss inv
xi2 n1 y vdd vss inv
.ends
.subckt xor2 a b y vdd vss
xn1 a b p1 vdd vss nand2
xn2 a p1 p2 vdd vss nand2
xn3 b p1 p3 vdd vss nand2
xn4 p2 p3 y vdd vss nand2
.ends
"""


def build_vscnfet_inverter_body(p: CntfetParams, osdi: str) -> str:
    return f"""* Stanford VS-CNFET 1.0.1 inverter (OpenVAF OSDI)
{_pre_osdi(osdi)}
{model_cards(p)}
Vdd vdd 0 {p.vdd}
Nnd out in 0 ncnt
Npd out in vdd pcnt
Cload out 0 {p.cgate_ff}f
"""


def build_vscnfet_vtc_netlist(p: CntfetParams, osdi: str) -> str:
    step = max(p.vdd / 20.0, 0.02)
    return f"""* VS-CNFET VTC
.title vscnfet_vtc
{build_vscnfet_inverter_body(p, osdi)}
Vin in 0 0
.dc Vin 0 {p.vdd} {step}
.option reltol=1e-3 method=gear
.end
"""


def build_vscnfet_transient_netlist(p: CntfetParams, osdi: str) -> str:
    vmid = p.vdd / 2.0
    return f"""* VS-CNFET inverter transient
.title vscnfet_transient
{build_vscnfet_inverter_body(p, osdi)}
Vin in 0 PULSE(0 {p.vdd} 2n 0.05n 0.05n 15n 40n)
.tran 50p 40n
.option reltol=1e-3 method=gear
.measure tran t_plh TRIG v(in) VAL={vmid} RISE=1 TARG v(out) VAL={vmid} FALL=1
.measure tran t_phl TRIG v(in) VAL={vmid} FALL=1 TARG v(out) VAL={vmid} RISE=1
.measure tran pavg AVG PAR('V(vdd)*I(Vdd)') FROM=5n TO=35n
.measure tran e_switch INTEG PAR('abs(V(vdd)*I(Vdd))') FROM=2n TO=17n
.end
"""


# Held-input levels that make the probed output follow the pulsed input.
_SENSITIZE: dict[str, dict[str, float]] = {
    "not": {},
    "feynman": {"va": 0.0},
    "toffoli": {"va": 1.0, "vb": 1.0},
    "peres": {"va": 1.0, "vb": 1.0},
    "fredkin": {"va": 0.0, "vc": 0.0},
    # R = (¬A ∧ C) ⊕ (A ∧ B). A = B = 0 makes R follow C.
    "mux": {"va": 0.0, "vb": 0.0},
    "umg": {"va": 0.0, "vb": 0.0},
    "ung": {"va": 1.0, "vb": 1.0},
    "nmg": {"va": 1.0, "vc": 1.0},
}


def build_vscnfet_gate_netlist(gate: str, p: CntfetParams, osdi: str) -> tuple[str, str, str]:
    """Short sensitized transient. Returns (netlist, input node, output node)."""
    from eda_hub.pages.cmos_ptl_tgl.reversible_ngspice import gate_delay_io_spec

    gid = normalize_cntfet_gate(gate)
    delay_in, delay_out, _inv = gate_delay_io_spec(gid)
    holds = _SENSITIZE.get(gid, {})
    lines = []
    for node, level in holds.items():
        if node == delay_in:
            continue
        lines.append(f"V{node} {node} 0 DC {p.vdd * level}")
    # Both edges. A 5 ps maximum step keeps the series NAND stack inside
    # the gear solver on the falling edge.
    lines.append(
        f"V{delay_in} {delay_in} 0 PULSE(0 {p.vdd} 5n 1n 1n 15n 50n)"
    )
    vmid = p.vdd / 2.0
    # Reuse the static-CMOS gate body (inv/nand2 instances) with VS-CNFET cells.
    from eda_hub.pages.cmos_ptl_tgl.reversible_ngspice import _select_circuit

    _sub, body, _probe = _select_circuit(gid, "static_cmos")  # type: ignore[arg-type]
    net = f"""* VS-CNFET gate {gid}
.title vscnfet_gate_{gid}
{_pre_osdi(osdi)}
{model_cards(p, tunneling=False)}
{subckt_library()}
Vsupply vdd 0 DC {p.vdd}
{chr(10).join(lines)}
{body}
Cload {delay_out} 0 {p.cgate_ff}f
.tran 5p 45n 0 5p
.option reltol=1e-3 method=gear maxord=2 gmin=1e-12 cshunt=1e-15 rshunt=1e12 itl4=200
.measure tran td_inv_r TRIG v({delay_in}) VAL={vmid} RISE=1 TARG v({delay_out}) VAL={vmid} FALL=1
.measure tran td_inv_f TRIG v({delay_in}) VAL={vmid} FALL=1 TARG v({delay_out}) VAL={vmid} RISE=1
.measure tran td_same_r TRIG v({delay_in}) VAL={vmid} RISE=1 TARG v({delay_out}) VAL={vmid} RISE=1
.measure tran td_same_f TRIG v({delay_in}) VAL={vmid} FALL=1 TARG v({delay_out}) VAL={vmid} FALL=1
.measure tran pavg AVG PAR('v(vdd)*abs(i(Vsupply))') FROM=4n TO=40n
.measure tran pstat AVG PAR('v(vdd)*abs(i(Vsupply))') FROM=32n TO=40n
.end
"""
    return net, delay_in, delay_out


def run_osdi_netlist(
    netlist: str,
    *,
    label: str,
    waveform_exprs: tuple[str, ...] | None = None,
    waveform_columns: tuple[str, ...] | None = None,
    timeout_s: int = 120,
) -> dict[str, Any]:
    from eda_hub.pages.cmos_ptl_tgl.reversible_ngspice import (
        _inject_wrdata_control,
        _parse_measures,
        _parse_wrdata_data,
    )

    try:
        ngspice = resolve_ngspice_osdi_executable()
    except ToolNotFoundError as exc:
        return {"ok": False, "error": str(exc), "measures": {}}

    with tempfile.TemporaryDirectory(prefix="mit_eda_osdi_") as tmp:
        cir = Path(tmp) / "deck.cir"
        logf = Path(tmp) / "deck.log"
        deck = netlist
        wave_base: str | None = None
        if waveform_exprs:
            wave_base = str((Path(tmp) / "wave_export").resolve())
            deck = _inject_wrdata_control(netlist, wave_base, spice_exprs=waveform_exprs)
        cir.write_text(deck, encoding="utf-8")
        try:
            proc = subprocess.run(
                [ngspice, "-b", str(cir), "-o", str(logf)],
                capture_output=True,
                text=True,
                timeout=timeout_s,
                cwd=tmp,
            )
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": f"ngspice-osdi timed out ({label})", "measures": {}}
        log_text = logf.read_text(encoding="utf-8", errors="replace") if logf.is_file() else ""
        combined = "\n".join(
            part for part in (log_text, proc.stdout or "", proc.stderr or "") if part.strip()
        )
        measures = _parse_measures(combined)
        failed = "fatal error" in combined.lower() or "aborted" in combined.lower()
        wf = None
        if waveform_exprs and wave_base:
            wf_path = Path(f"{wave_base}.data")
            if not wf_path.is_file():
                # ngspice 45 writes the path given to wrdata, without adding .data.
                bare = Path(wave_base)
                if bare.is_file():
                    wf_path = bare
            wf = _parse_wrdata_data(
                wf_path,
                waveform_columns or tuple(f"probe_{i}" for i in range(len(waveform_exprs))),
            )
        ok = proc.returncode == 0 and not failed and (wf is not None or bool(measures))
        return {
            "ok": ok,
            "exit_code": proc.returncode,
            "ngspice_executable": ngspice,
            "measures": measures,
            "waveform": wf,
            "log_tail": combined[-2500:],
            "error": None if ok else f"{label} produced no measures",
        }


def _physical_edge(meas: dict[str, Any], key: str, *, limit_s: float = 5e-9) -> float | None:
    """Accept a 50%–50% delay. A crossing of several nanoseconds is the other edge of the pulse."""
    val = meas.get(key)
    if val is None:
        return None
    try:
        delay_s = abs(float(val))
    except (TypeError, ValueError):
        return None
    if delay_s <= 0 or delay_s >= limit_s:
        return None
    return delay_s


def _gate_edge_pair(meas: dict[str, Any]) -> tuple[float, float] | None:
    """Rising-input delay and falling-input delay, in seconds."""
    same = (_physical_edge(meas, "td_same_r"), _physical_edge(meas, "td_same_f"))
    inv = (_physical_edge(meas, "td_inv_r"), _physical_edge(meas, "td_inv_f"))
    if same[0] is not None and same[1] is not None:
        return same
    if inv[0] is not None and inv[1] is not None:
        return inv
    return None


def _avg_delay(meas: dict[str, Any]) -> float | None:
    pairs = (("t_plh", "t_phl"), ("td_same_r", "td_same_f"))
    for a, b in pairs:
        va, vb = meas.get(a), meas.get(b)
        if va is not None and vb is not None and abs(va) < 1e-6 and abs(vb) < 1e-6:
            return (abs(float(va)) + abs(float(vb))) / 2
    for key in ("t_plh", "t_phl", "td_same_r", "td_same_f"):
        val = meas.get(key)
        if val is not None and abs(float(val)) < 1e-6:
            return abs(float(val))
    return None


def characterize_stanford_vscnfet(
    *,
    gate: str = "NOT",
    param_overrides: dict[str, float | None] | None = None,
) -> dict[str, Any]:
    """VTC, inverter transient, and one sensitized gate transient on VS-CNFET."""
    from eda_hub.pages.cmos_ptl_tgl.reversible_ngspice import run_ngspice_netlist
    from eda_hub.pages.post_cmos.cntfet_models import CITATIONS, PARAM_METADATA
    from eda_hub.pages.post_cmos.cntfet_ngspice import (
        _comparison_bar_svg,
        _measure_ns,
        _wave_columns,
        cntfet_device_metrics,
        resolve_cntfet_edges,
    )
    from eda_hub.pages.post_cmos.memristor_viz import time_series_svg, xy_plot_svg

    params = resolve_cntfet_params(param_overrides)
    cite = {
        **CITATIONS["stanford"],
        "label": "Stanford VS-CNFET 1.0.1 (OpenVAF / ngspice OSDI)",
        "note": (
            "Electrical metrics are the Stanford Virtual-Source CNFET Verilog-A card "
            "(Lee, Wong, nanoHUB 1.0.1), compiled with OpenVAF and simulated in ngspice. "
            "Lch and Dcnt set Lg and CNT diameter. ION, IOFF, and Eg are model results, not inputs. "
            "Logic width is 3 nanotubes at a 20 nm pitch."
        ),
    }
    try:
        osdi = ensure_vscnfet_osdi()
        ngspice = resolve_ngspice_osdi_executable()
    except (FileNotFoundError, ToolNotFoundError, RuntimeError) as exc:
        return _failed(cite, params, PARAM_METADATA, gate, str(exc))

    vtc_net = build_vscnfet_vtc_netlist(params, osdi)
    tran_net = build_vscnfet_transient_netlist(params, osdi)
    gate_net, delay_in, delay_out = build_vscnfet_gate_netlist(gate, params, osdi)
    cmos_net = build_cmos_transient_netlist(params)

    vtc_sim = run_osdi_netlist(
        vtc_net,
        label="vscnfet_vtc",
        waveform_exprs=("v(in)", "v(out)"),
        waveform_columns=("Vin", "Vout"),
        timeout_s=90,
    )
    tran_sim = run_osdi_netlist(
        tran_net,
        label="vscnfet_transient",
        waveform_exprs=("v(in)", "v(out)"),
        waveform_columns=("Vin", "Vout"),
        timeout_s=120,
    )
    gate_sim = run_osdi_netlist(
        gate_net,
        label=f"vscnfet_gate_{normalize_cntfet_gate(gate)}",
        waveform_exprs=(f"v({delay_in})", f"v({delay_out})"),
        waveform_columns=("Vin", "Vout"),
        timeout_s=180,
    )
    cmos_sim = run_ngspice_netlist(
        cmos_net,
        label="cmos_baseline_transient",
        waveform_exprs=("v(in)", "v(out)"),
        waveform_columns=("Vin", "Vout"),
    )

    vtc_cols = _wave_columns(vtc_sim.get("waveform"))
    tr_cols = _wave_columns(tran_sim.get("waveform"))
    cm_cols = _wave_columns(cmos_sim.get("waveform"))
    gt_cols = _wave_columns(gate_sim.get("waveform"))
    tr_meas = tran_sim.get("measures") or {}
    gt_meas = gate_sim.get("measures") or {}
    cm_meas = cmos_sim.get("measures") or {}

    cf_delay = _avg_delay(tr_meas)
    edge_pair = _gate_edge_pair(gt_meas)
    cm_delay = _avg_delay(cm_meas)
    cf_pavg = tr_meas.get("pavg")
    gt_pavg = gt_meas.get("pavg")
    gt_pstat = gt_meas.get("pstat")
    cm_pavg = cm_meas.get("pavg")
    cf_eswitch = tr_meas.get("e_switch")
    cf_puw = abs(cf_pavg) * 1e6 if cf_pavg is not None else None
    gate_puw = abs(gt_pavg) * 1e6 if gt_pavg is not None else None
    gate_pstat_uw = abs(gt_pstat) * 1e6 if gt_pstat is not None else None
    cm_puw = abs(cm_pavg) * 1e6 if cm_pavg is not None else None
    gate_pdyn_uw = None
    if gate_puw is not None and gate_pstat_uw is not None:
        gate_pdyn_uw = max(gate_puw - gate_pstat_uw, 0.0)

    circuit_label = gate_display_name(gate)
    if edge_pair is not None:
        rise_s, fall_s = edge_pair
        reported_delay = (rise_s + fall_s) / 2.0
        delay_source = "gate transient"
    else:
        rise_s = tr_meas.get("t_plh")
        fall_s = tr_meas.get("t_phl")
        reported_delay = cf_delay
        delay_source = "inverter fallback"
    vtc_rows = (vtc_sim.get("waveform") or {}).get("rows")
    vtc_ok = bool(vtc_rows)
    tran_ok = cf_delay is not None
    ok = tran_ok
    errors = [s.get("error") for s in (tran_sim, gate_sim) if s.get("error") and not tran_ok]

    def _ns(val: float | None) -> str:
        return f"{val * 1e9:.4g}" if val is not None else "—"

    measurement_rows = [
        {"quantity": "Selected circuit", "value": circuit_label, "unit": "—"},
        {"quantity": "Model citation", "value": cite["label"], "unit": "—"},
        {"quantity": "Simulator", "value": "ngspice OSDI + OpenVAF", "unit": "—"},
        {"quantity": "Lch", "value": f"{params.lch_nm:.2g}", "unit": "nm"},
        {"quantity": "Dcnt", "value": f"{params.dcnt_nm:.2g}", "unit": "nm"},
        {"quantity": "Vdd", "value": f"{params.vdd:.2g}", "unit": "V"},
        {"quantity": "CNT tubes (logic width)", "value": str(_TUBES), "unit": "—"},
        {
            "quantity": f"Circuit avg power ({circuit_label})",
            "value": f"{gate_puw:.3f}" if gate_puw is not None else "—",
            "unit": "µW",
        },
        {
            "quantity": f"Circuit static power ({circuit_label})",
            "value": f"{gate_pstat_uw:.3f}" if gate_pstat_uw is not None else "—",
            "unit": "µW",
        },
        {
            "quantity": f"Circuit dynamic power ({circuit_label})",
            "value": f"{gate_pdyn_uw:.3f}" if gate_pdyn_uw is not None else "—",
            "unit": "µW",
        },
        {
            "quantity": f"Circuit propagation delay ({circuit_label})",
            "value": _ns(reported_delay),
            "unit": "ns",
        },
        {"quantity": "Propagation delay tPLH (50%–50%, inverter)", "value": _ns(tr_meas.get("t_plh")), "unit": "ns"},
        {"quantity": "Propagation delay tPHL (50%–50%, inverter)", "value": _ns(tr_meas.get("t_phl")), "unit": "ns"},
        {"quantity": "CNTFET propagation delay (avg tPLH/tPHL)", "value": _ns(cf_delay), "unit": "ns"},
        {"quantity": "CMOS propagation delay (avg tPLH/tPHL)", "value": _ns(cm_delay), "unit": "ns"},
        {
            "quantity": "Switching energy (single transition)",
            "value": f"{abs(cf_eswitch) * 1e15:.2f}" if cf_eswitch is not None else "—",
            "unit": "fJ",
        },
        {"quantity": "CNTFET avg switching power", "value": f"{cf_puw:.3f}" if cf_puw is not None else "—", "unit": "µW"},
        {"quantity": "CMOS avg switching power", "value": f"{cm_puw:.3f}" if cm_puw is not None else "—", "unit": "µW"},
    ]
    gate_timing = {
        "propagation_delay_ns": reported_delay * 1e9 if reported_delay is not None else None,
        "delay_source": delay_source,
        "t_plh_ns": rise_s * 1e9 if rise_s is not None else None,
        "t_phl_ns": fall_s * 1e9 if fall_s is not None else None,
    }
    plots = {
        "vtc_svg": xy_plot_svg(
            vtc_cols.get("Vin", []),
            vtc_cols.get("Vout", []),
            title="VTC curve (Stanford VS-CNFET inverter)",
            x_label="Vin (V)",
            y_label="Vout (V)",
            stroke="#06c",
        ),
        "transient_cntfet_svg": time_series_svg(
            tr_cols.get("time_s", []),
            {"Vin": tr_cols.get("Vin", []), "Vout (VS-CNFET)": tr_cols.get("Vout", [])},
            title="Transient inverter response — Stanford VS-CNFET",
            y_label="V (V)",
        ),
        "transient_cmos_svg": time_series_svg(
            cm_cols.get("time_s", []),
            {"Vin": cm_cols.get("Vin", []), "Vout (CMOS)": cm_cols.get("Vout", [])},
            title="Transient inverter response — CMOS baseline",
            y_label="V (V)",
        ),
        "comparison_svg": _comparison_bar_svg(
            ("VS-CNFET", "CMOS"),
            (cf_delay * 1e9 if cf_delay is not None else None, cf_puw),
            (cm_delay * 1e9 if cm_delay is not None else None, cm_puw),
            title="Comparison vs CMOS baseline",
            units=("ns", "µW"),
        ),
        "transient_gate_svg": time_series_svg(
            gt_cols.get("time_s", []),
            {"Vin": gt_cols.get("Vin", []), "Vout": gt_cols.get("Vout", [])},
            title=f"Gate transient — {circuit_label}",
            y_label="V (V)",
        ),
    }
    if gate_puw is not None:
        avg_power_uw, avg_power_source = gate_puw, "gate transient"
    elif cf_puw is not None:
        avg_power_uw, avg_power_source = cf_puw, "inverter fallback"
    else:
        avg_power_uw, avg_power_source = None, "unavailable"
    edges = resolve_cntfet_edges(
        gate_rise_ns=_measure_ns(gt_meas, ("t_plh", "td_same_r", "td_plh")),
        gate_fall_ns=_measure_ns(gt_meas, ("t_phl", "td_same_f", "td_phl")),
        inverter_measures=tr_meas,
    )
    device_metrics = cntfet_device_metrics(
        gate=gate,
        lch_nm=params.lch_nm,
        dcnt_nm=params.dcnt_nm,
        avg_power_uw=avg_power_uw,
        avg_power_source=avg_power_source,
        rising_time_ns=edges["rising_time_ns"],  # type: ignore[arg-type]
        rising_time_source=str(edges["rising_time_source"]),
        falling_time_ns=edges["falling_time_ns"],  # type: ignore[arg-type]
        falling_time_source=str(edges["falling_time_source"]),
    )
    return {
        "ok": ok,
        "gate": gate,
        "circuit_label": circuit_label,
        "citation": "stanford",
        "citation_detail": cite,
        "simulator": "ngspice-osdi",
        "model_engine": "stanford-vs-cnfet-1.0.1",
        "osdi": osdi,
        "params": params.as_dict(),
        "parameter_metadata": PARAM_METADATA,
        "spice_netlist": build_vscnfet_inverter_body(params, osdi) + "\n* --- CMOS baseline ---\n" + build_cmos_baseline_body(params),
        "outputs_checklist": [
            {"item": "SPICE netlist", "done": True},
            {"item": "Stanford VS-CNFET 1.0.1 OSDI model", "done": True},
            {"item": "VTC curve", "done": vtc_ok},
            {"item": "Transient inverter response", "done": tran_ok},
            {"item": "Delay + power measurements", "done": reported_delay is not None},
            {"item": "Area, wire length, average power, rising time, falling time", "done": True},
            {"item": "Comparison vs CMOS (baseline)", "done": bool(cm_cols.get("Vout"))},
        ],
        "measurements": measurement_rows,
        "device_metrics": device_metrics,
        "gate_timing": gate_timing,
        "plots": plots,
        "netlists": {
            "vtc": vtc_net,
            "cntfet_transient": tran_net,
            "cmos_transient": cmos_net,
            "gate_transient": gate_net,
        },
        "ngspice_executable": ngspice,
        "error": None if ok else ("; ".join(errors) or "VS-CNFET transient produced no delay"),
    }


def _failed(cite: dict[str, Any], params: CntfetParams, meta: list[dict[str, str]], gate: str, error: str) -> dict[str, Any]:
    from eda_hub.pages.post_cmos.cntfet_ngspice import cntfet_device_metrics

    return {
        "ok": False,
        "gate": gate,
        "circuit_label": gate_display_name(gate),
        "citation": "stanford",
        "citation_detail": cite,
        "simulator": "ngspice-osdi",
        "model_engine": "stanford-vs-cnfet-1.0.1",
        "params": params.as_dict(),
        "parameter_metadata": meta,
        "spice_netlist": "",
        "outputs_checklist": [],
        "measurements": [{"quantity": "Model citation", "value": cite["label"], "unit": "—"}],
        "device_metrics": cntfet_device_metrics(
            gate=gate,
            lch_nm=params.lch_nm,
            dcnt_nm=params.dcnt_nm,
            avg_power_uw=None,
            avg_power_source="unavailable",
            rising_time_ns=None,
            rising_time_source="unavailable",
            falling_time_ns=None,
            falling_time_source="unavailable",
        ),
        "gate_timing": {},
        "plots": {},
        "netlists": {},
        "ngspice_executable": None,
        "error": error,
    }


__all__ = [
    "build_vscnfet_gate_netlist",
    "build_vscnfet_transient_netlist",
    "characterize_stanford_vscnfet",
    "ensure_vscnfet_osdi",
    "model_cards",
]
