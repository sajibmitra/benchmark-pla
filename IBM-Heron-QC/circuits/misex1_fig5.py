"""Build the Fig. 5 misex1 Heron-basis circuits (manuscript fig:misex1_heron_registers).

Logical structure (Algorithm embed / compile_heron):
  inputs (8) | work prefixes (36) | outputs (7)  ->  51 qubits
  compute prefixes -> XOR into outputs -> uncompute

Unrouted Heron basis after transpile: {rz, sx, cz, x}.
Level 0 = basis translation only; level 2 = optimized (matches manuscript captions).
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path

from qiskit import QuantumCircuit, qpy, transpile
from qiskit.qasm2 import dumps as qasm2_dumps

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]  # benchmark-pla
HERON_DIR = REPO / "Algorithms" / "qiskit_realization"
COVER = REPO / "benchmarks" / "mcnc" / "Combinational" / "pla" / "All_PLAs" / "misex1.esop"
ORDER = (1, 2, 0, 3, 5, 4, 6, 7)  # b,c,a,d,f,e,g,h  (Algorithm 1 / manuscript)
BASIS = ("rz", "sx", "cz", "x")
INPUT_NAMES = tuple("abcdefgh")
OUTPUT_NAMES = tuple(f"f{i}" for i in range(1, 8))

sys.path.insert(0, str(HERON_DIR))
from heron import check, compile_heron, load_cover, plan  # noqa: E402


@dataclass(frozen=True)
class CircuitBundle:
    name: str
    description: str
    n_inputs: int
    n_work: int
    n_outputs: int
    optimization_level: int
    operations: int
    depth: int
    qubits: int
    gate_counts: dict
    esop_sha256: str
    input_names: tuple[str, ...]
    output_names: tuple[str, ...]
    manuscript_ref: str


def misex1_cover():
    data = COVER.read_bytes()
    n, m, raw, products = load_cover(data.decode())
    if (n, m) != (8, 7):
        raise ValueError(f"Unexpected misex1 size: n={n}, m={m}")
    return n, m, raw, products, sha256(data).hexdigest()


def build_logical_schedule(share: bool = True):
    n, m, raw, products, digest = misex1_cover()
    out, operations = plan(n, m, products, ORDER, share=share)
    checked = check(n, m, raw, out, operations)
    return {
        "n": n,
        "m": m,
        "out": out,
        "work": out - n,
        "operations": operations,
        "checks": checked,
        "esop_sha256": digest,
        "products": products,
        "raw": raw,
    }


def compile_fig5(optimization_level: int = 2, share: bool = True) -> tuple[QuantumCircuit, CircuitBundle]:
    sched = build_logical_schedule(share=share)
    circuit = compile_heron(sched["out"] + sched["m"], sched["operations"],
                            optimization_level=optimization_level)
    counts = {g: circuit.count_ops().get(g, 0) for g in BASIS}
    meta = CircuitBundle(
        name=f"misex1_fig5_heron_level{optimization_level}",
        description=("Full misex1 Prefix-Cube compute--XOR--uncompute in Heron basis "
                     f"(share={share}, opt={optimization_level})."),
        n_inputs=sched["n"],
        n_work=sched["work"],
        n_outputs=sched["m"],
        optimization_level=optimization_level,
        operations=circuit.size(),
        depth=circuit.depth(),
        qubits=circuit.num_qubits,
        gate_counts=counts,
        esop_sha256=sched["esop_sha256"],
        input_names=INPUT_NAMES,
        output_names=OUTPUT_NAMES,
        manuscript_ref="fig:misex1_heron_registers (Fig. 5 quantum circuit realization)",
    )
    circuit.metadata = asdict(meta)
    return circuit, meta


def two_product_subset():
    """Manuscript two-product sharing example: P5=b'c'ad, P11=b'c'a'd'g'."""
    n, m, _, products, digest = misex1_cover()
    selected = {cube: products[cube] for cube in ("1001----", "0000--0-")}
    active_ins = [i for i in ORDER if any(c[i] != "-" for c in selected)]
    active_outs = [i for i in range(m) if any(v & (1 << (m - 1 - i)) for v in selected.values())]
    reduced = {
        "".join(cube[i] for i in active_ins): sum(
            ((mask >> (m - 1 - i)) & 1) << (len(active_outs) - 1 - j)
            for j, i in enumerate(active_outs)
        )
        for cube, mask in selected.items()
    }
    n2, m2 = len(active_ins), len(active_outs)
    out, operations = plan(n2, m2, reduced, range(n2), share=True)
    check(n2, m2, list(reduced.items()), out, operations)
    return {
        "n": n2,
        "m": m2,
        "out": out,
        "operations": operations,
        "esop_sha256": digest,
        "input_names": tuple(INPUT_NAMES[i] for i in active_ins),
        "output_names": tuple(OUTPUT_NAMES[i] for i in active_outs),
        "selected_cubes": selected,
    }


def compile_two_product(optimization_level: int = 2) -> tuple[QuantumCircuit, CircuitBundle]:
    sched = two_product_subset()
    circuit = compile_heron(sched["out"] + sched["m"], sched["operations"],
                            optimization_level=optimization_level)
    counts = {g: circuit.count_ops().get(g, 0) for g in BASIS}
    meta = CircuitBundle(
        name=f"misex1_two_product_heron_level{optimization_level}",
        description=("Two-product misex1 subset (P5,P11) with shared b'c' UNG prefix; "
                     "budget-friendly Open Plan smoke circuit."),
        n_inputs=sched["n"],
        n_work=sched["out"] - sched["n"],
        n_outputs=sched["m"],
        optimization_level=optimization_level,
        operations=circuit.size(),
        depth=circuit.depth(),
        qubits=circuit.num_qubits,
        gate_counts=counts,
        esop_sha256=sched["esop_sha256"],
        input_names=sched["input_names"],
        output_names=sched["output_names"],
        manuscript_ref="Table qiskit_two_product / shared-prefix Heron illustration",
    )
    circuit.metadata = asdict(meta)
    return circuit, meta


def attach_input_and_measure(
    unitary: QuantumCircuit,
    *,
    n_inputs: int,
    n_outputs: int,
    input_bits: int,
    measure_work: bool = False,
) -> QuantumCircuit:
    """Wrap a unitary reversible circuit with classical input prep + output readout.

    input_bits uses little-endian qubit order: bit j of input_bits sets qubit j.
    Outputs occupy the highest-index qubits [width-m, width).
    """
    width = unitary.num_qubits
    out0 = width - n_outputs
    n_work = out0 - n_inputs
    n_clbits = n_outputs + (n_work if measure_work else 0)
    qc = QuantumCircuit(width, n_clbits, name=f"{unitary.name}_meas")
    for j in range(n_inputs):
        if (input_bits >> j) & 1:
            qc.x(j)
    qc.compose(unitary, inplace=True)
    for k in range(n_outputs):
        qc.measure(out0 + k, k)
    if measure_work:
        for w in range(n_work):
            qc.measure(n_inputs + w, n_outputs + w)
    qc.metadata = dict(unitary.metadata or {})
    qc.metadata.update({
        "input_bits": input_bits,
        "measure_work": measure_work,
        "n_inputs": n_inputs,
        "n_outputs": n_outputs,
    })
    return qc


def expected_outputs(products: dict[str, int], n: int, m: int, input_bits: int) -> int:
    """Classical ESOP evaluation; return m-bit little-endian mask for outputs f1..fm."""
    del n  # width is implied by cube strings
    result = 0
    for cube, mask in products.items():
        match = True
        for j, ch in enumerate(cube):
            if ch == "-":
                continue
            bit = (input_bits >> j) & 1
            if (ch == "1" and not bit) or (ch == "0" and bit):
                match = False
                break
        if match:
            result ^= mask
    # mask is big-endian f1..fm as integer; convert to little-endian clbit packing
    little = 0
    for k in range(m):
        if result & (1 << (m - 1 - k)):
            little |= 1 << k
    return little


def two_product_expected(input_bits_reduced: int) -> int:
    """Expected little-endian output mask for the reduced two-product circuit."""
    subset = two_product_subset()
    full = 0
    for local, name in enumerate(subset["input_names"]):
        if (input_bits_reduced >> local) & 1:
            full |= 1 << INPUT_NAMES.index(name)
    # Evaluate the two selected cubes on the full 8-bit assignment (idle inputs 0).
    m_full = 7
    result = 0
    for cube, mask in subset["selected_cubes"].items():
        match = True
        for j, ch in enumerate(cube):
            if ch == "-":
                continue
            bit = (full >> j) & 1
            if (ch == "1" and not bit) or (ch == "0" and bit):
                match = False
                break
        if match:
            result ^= mask
    little = 0
    for local, name in enumerate(subset["output_names"]):
        k = int(name[1:]) - 1
        if result & (1 << (m_full - 1 - k)):
            little |= 1 << local
    return little


def export_bundle(circuit: QuantumCircuit, meta: CircuitBundle, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = meta.name
    qpy_path = out_dir / f"{stem}.qpy"
    qasm_path = out_dir / f"{stem}.qasm"
    json_path = out_dir / f"{stem}.json"
    with qpy_path.open("wb") as stream:
        qpy.dump(circuit, stream)
    # OpenQASM 2 export for unrouted Heron-basis circuits (no custom gates beyond basis).
    try:
        qasm_path.write_text(qasm2_dumps(circuit))
    except Exception as exc:  # pragma: no cover - defensive
        qasm_path.write_text(f"// OpenQASM export failed: {exc}\n")
    payload = asdict(meta)
    payload["files"] = {"qpy": qpy_path.name, "qasm": qasm_path.name}
    json_path.write_text(json.dumps(payload, indent=2) + "\n")
    return payload


def export_all(out_dir: Path | None = None) -> list[dict]:
    out_dir = out_dir or HERE / "exported"
    reports = []
    for level in (0, 2):
        circuit, meta = compile_fig5(optimization_level=level)
        reports.append(export_bundle(circuit, meta, out_dir))
        print(f"{meta.name}: {meta.operations} ops / depth {meta.depth} / {meta.qubits}q  {meta.gate_counts}")
    circuit, meta = compile_two_product(optimization_level=2)
    reports.append(export_bundle(circuit, meta, out_dir))
    print(f"{meta.name}: {meta.operations} ops / depth {meta.depth} / {meta.qubits}q  {meta.gate_counts}")

    # Seeded hardware-ready measured wrappers for a few classical patterns.
    full, full_meta = compile_fig5(optimization_level=2)
    products = build_logical_schedule()["products"]
    patterns = {
        "all0": 0,
        "all1": (1 << full_meta.n_inputs) - 1,
        "sample_0xA5": 0xA5,
    }
    for label, bits in patterns.items():
        measured = attach_input_and_measure(
            full,
            n_inputs=full_meta.n_inputs,
            n_outputs=full_meta.n_outputs,
            input_bits=bits,
        )
        exp = expected_outputs(products, full_meta.n_inputs, full_meta.n_outputs, bits)
        stem = f"misex1_fig5_meas_{label}"
        with (out_dir / f"{stem}.qpy").open("wb") as stream:
            qpy.dump(measured, stream)
        note = {
            "name": stem,
            "parent": full_meta.name,
            "input_bits": bits,
            "input_bits_bin": format(bits, f"0{full_meta.n_inputs}b"),
            "expected_output_bits": exp,
            "expected_output_bin": format(exp, f"0{full_meta.n_outputs}b"),
            "shots_hint": 1024 if label != "all0" else 512,
            "files": {"qpy": f"{stem}.qpy"},
        }
        (out_dir / f"{stem}.json").write_text(json.dumps(note, indent=2) + "\n")
        reports.append(note)
        print(f"{stem}: expect y={note['expected_output_bin']} for x={note['input_bits_bin']}")

    index = {"manuscript_figure": "Fig. 5 / fig:misex1_heron_registers", "exports": reports}
    (out_dir / "index.json").write_text(json.dumps(index, indent=2) + "\n")
    return reports


def routed_preview(backend, circuit: QuantumCircuit, optimization_level: int = 2) -> QuantumCircuit:
    """Transpile onto a live or fake backend coupling map (ISA circuit)."""
    return transpile(
        circuit,
        backend=backend,
        optimization_level=optimization_level,
        seed_transpiler=42,
    )


if __name__ == "__main__":
    export_all()
