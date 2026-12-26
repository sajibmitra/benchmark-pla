"""Full-cover NCT vs Prefix-Cube Heron circuits for IBM Quantum hardware.

Each circuit uses every surviving product of one ESOP cover. The proposed
realization builds the ordered prefix set of BuildPrefixCubeTree(P, sigma):
one work qubit per distinct prefix of length at least 2. The NCT realization
builds an independent prefix chain for each product. Both reverse the compute
stage and restore the work qubits.

The literal order matches the manuscript audit: misex1 keeps
sigma=(b,c,a,d,f,e,g,h); every other cover uses Algorithm SelectPrefixOrder.
Input qubit j is cover variable j. sigma orders the literals inside each
product; it does not permute the input wires.
"""

from __future__ import annotations

import sys
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path

from qiskit import QuantumCircuit

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
HERON_DIR = REPO / "Algorithms" / "qiskit_realization"
COVERS = REPO / "benchmarks" / "esop-pla"
BASIS = ("rz", "sx", "cz", "x")
MISEX1_ORDER = (1, 2, 0, 3, 5, 4, 6, 7)
HERON_QUBITS = 156

sys.path.insert(0, str(HERON_DIR))
from heron import NAMES, check, compile_heron, load_cover, plan  # noqa: E402
from hypergraph_match import circuit_gates, gates_to_ops, load_templates, optimize  # noqa: E402

FULL_COVER_NAMES = tuple(NAMES)
METHODS = ("nct", "hong", "trie")
_TEMPLATES = None


def _templates():
    global _TEMPLATES
    if _TEMPLATES is None:
        _TEMPLATES = load_templates()
    return _TEMPLATES


@dataclass(frozen=True)
class FullCoverMeta:
    name: str
    benchmark: str
    method: str
    description: str
    n_inputs: int
    n_work: int
    n_outputs: int
    n_products: int
    order: tuple[int, ...]
    optimization_level: int
    operations: int
    depth: int
    qubits: int
    gate_counts: dict
    esop_sha256: str
    input_names: tuple[str, ...]
    output_names: tuple[str, ...]
    manuscript_ref: str
    fits_heron: bool


def cover_order(benchmark: str, n: int, products: dict) -> tuple[int, ...]:
    if benchmark == "misex1" and n == 8:
        return MISEX1_ORDER
    return tuple(sorted(range(n), key=lambda j: (-sum(cube[j] != "-" for cube in products), j)))


def load_full_cover(benchmark: str) -> dict:
    if benchmark not in FULL_COVER_NAMES:
        raise ValueError(f"Unknown cover: {benchmark}; choose from {FULL_COVER_NAMES}")
    path = COVERS / f"{benchmark}.esop"
    if not path.is_file():
        raise FileNotFoundError(f"ESOP cover not found: {path}")
    data = path.read_bytes()
    n, m, raw, products = load_cover(data.decode())
    order = cover_order(benchmark, n, products)
    return {
        "benchmark": benchmark,
        "esop_sha256": sha256(data).hexdigest(),
        "n": n,
        "m": m,
        "raw": raw,
        "products": products,
        "order": order,
    }


def expected_output(benchmark: str, input_bits: int) -> int:
    """Little-endian m-bit mask for outputs f1..fm of the full cover."""
    info = load_full_cover(benchmark)
    n, m = info["n"], info["m"]
    if input_bits < 0 or input_bits >= (1 << n):
        raise ValueError(f"input_bits {input_bits} out of range for {n} inputs")
    result = 0
    for cube, mask in info["products"].items():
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
    little = 0
    for k in range(m):
        if result & (1 << (m - 1 - k)):
            little |= 1 << k
    return little


def logical_width(benchmark: str, method: str) -> int:
    """Return the logical qubit count without Heron compilation."""
    if method not in METHODS:
        raise ValueError(f"method must be one of {METHODS}, got {method!r}")
    info = load_full_cover(benchmark)
    out, _ = plan(info["n"], info["m"], info["products"], info["order"], method == "trie")
    return out + info["m"]


def build_full_cover(
    benchmark: str,
    method: str,
    *,
    optimization_level: int = 2,
) -> tuple[QuantumCircuit, FullCoverMeta]:
    """Compile the full-cover NCT or Prefix-Cube Heron circuit."""
    if method not in METHODS:
        raise ValueError(f"method must be one of {METHODS}, got {method!r}")
    info = load_full_cover(benchmark)
    n, m = info["n"], info["m"]
    out, operations = plan(n, m, info["products"], info["order"], share=(method == "trie"))
    if method == "hong":
        gates, _passes = optimize(circuit_gates(operations), out + m, _templates())
        operations = gates_to_ops(gates)
    check(n, m, info["raw"], out, operations)
    circuit = compile_heron(out + m, operations, optimization_level=optimization_level)
    counts = {g: circuit.count_ops().get(g, 0) for g in BASIS}
    meta = FullCoverMeta(
        name=f"{benchmark}_full_cover_{method}_level{optimization_level}",
        benchmark=benchmark,
        method=method,
        description=(
            f"Full-cover {method} circuit for {benchmark}: "
            f"{len(info['products'])} products, order {info['order']}"
        ),
        n_inputs=n,
        n_work=out - n,
        n_outputs=m,
        n_products=len(info["products"]),
        order=tuple(info["order"]),
        optimization_level=optimization_level,
        operations=circuit.size(),
        depth=circuit.depth(),
        qubits=circuit.num_qubits,
        gate_counts=counts,
        esop_sha256=info["esop_sha256"],
        input_names=tuple(f"x{j}" for j in range(n)),
        output_names=tuple(f"f{k + 1}" for k in range(m)),
        manuscript_ref="Full-cover Prefix-Cube / NCT Heron circuit",
        fits_heron=circuit.num_qubits <= HERON_QUBITS,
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
    """Prepare a classical input, apply the unitary, and measure the outputs."""
    width = unitary.num_qubits
    out0 = width - n_outputs
    n_work = out0 - n_inputs
    n_clbits = n_outputs + (n_work if measure_work else 0)
    qc = QuantumCircuit(width, n_clbits, name=f"{unitary.name or 'qc'}_meas")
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


if __name__ == "__main__":
    for name in FULL_COVER_NAMES:
        for method in METHODS:
            width = logical_width(name, method)
            print(f"{name:8s} {method:4s} logical_q={width:5d} fits_heron={width <= HERON_QUBITS}")
