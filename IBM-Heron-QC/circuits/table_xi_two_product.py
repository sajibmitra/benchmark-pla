"""Two-product NCT vs Prefix-Cube trie circuits for IBM Heron / Open Plan.

Each cover keeps one product pair: the published ``misex1`` pair, otherwise
the longest shared signed prefix under the full-cover order. Unused inputs
and outputs are dropped. Pair selection is ``two_product.reduce_cover``.
These circuits are the Table XII hardware realization. Full-cover circuits
are built separately by ``full_cover.py``.
"""

from __future__ import annotations

import sys
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path

from qiskit import QuantumCircuit

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]  # benchmark-pla
HERON_DIR = REPO / "Algorithms" / "qiskit_realization"
COVERS = REPO / "benchmarks" / "esop-pla"
BASIS = ("rz", "sx", "cz", "x")

sys.path.insert(0, str(HERON_DIR))
from heron import NAMES, check, compile_heron, load_cover, plan  # noqa: E402
from hypergraph_match import circuit_gates, gates_to_ops, load_templates, optimize  # noqa: E402
from two_product import reduce_cover  # noqa: E402

TABLE_XI_NAMES = tuple(NAMES)
TWO_PRODUCT_NAMES = TABLE_XI_NAMES
METHODS = ("nct", "hong", "trie")
HERON_QUBITS = 156
_TEMPLATES = None


def _templates():
    global _TEMPLATES
    if _TEMPLATES is None:
        _TEMPLATES = load_templates()
    return _TEMPLATES


@dataclass(frozen=True)
class TwoProductMeta:
    name: str
    benchmark: str
    method: str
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
    active_input_indices: tuple[int, ...]
    active_output_indices: tuple[int, ...]
    rank_1: int
    rank_2: int
    pattern_1: str
    pattern_2: str
    shared_prefix: int
    manuscript_ref: str
    fits_heron: bool


def _cover_bytes(benchmark: str) -> bytes:
    if benchmark not in TABLE_XI_NAMES:
        raise ValueError(f"Unknown Table XI cover: {benchmark}; choose from {TABLE_XI_NAMES}")
    path = COVERS / f"{benchmark}.esop"
    if not path.is_file():
        raise FileNotFoundError(f"ESOP cover not found: {path}")
    return path.read_bytes()


def load_two_product(benchmark: str) -> dict:
    """Load cover, select the published/longest-shared pair, return reduced schedule inputs."""
    data = _cover_bytes(benchmark)
    n, m, _, products = load_cover(data.decode())
    pair, ids, inputs, outputs, common, reduced = reduce_cover(benchmark, n, m, products)
    return {
        "benchmark": benchmark,
        "esop_sha256": sha256(data).hexdigest(),
        "full_n": n,
        "full_m": m,
        "pair": pair,
        "rank_1": ids[0],
        "rank_2": ids[1],
        "inputs": tuple(inputs),
        "outputs": tuple(outputs),
        "shared_prefix": common,
        "reduced": reduced,
        "n": len(inputs),
        "m": len(outputs),
        "input_names": tuple(chr(97 + i) for i in inputs),
        "output_names": tuple(f"f{i + 1}" for i in outputs),
    }


def logical_width(benchmark: str, method: str) -> int:
    """Return the two-product logical qubit count without Heron compilation."""
    if method not in METHODS:
        raise ValueError(f"method must be one of {METHODS}, got {method!r}")
    info = load_two_product(benchmark)
    out, _ = plan(info["n"], info["m"], info["reduced"], range(info["n"]), method == "trie")
    return out + info["m"]


def expected_output(benchmark: str, input_bits: int) -> int:
    """Little-endian m-bit mask for the reduced two-product ESOP."""
    info = load_two_product(benchmark)
    n, m = info["n"], info["m"]
    if input_bits < 0 or input_bits >= (1 << n):
        raise ValueError(f"input_bits {input_bits} out of range for {n} inputs")
    result = 0
    for cube, mask in info["reduced"].items():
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
    # reduced mask is already big-endian over the active outputs only
    little = 0
    for k in range(m):
        if result & (1 << (m - 1 - k)):
            little |= 1 << k
    return little


def build_two_product(
    benchmark: str,
    method: str,
    *,
    optimization_level: int = 2,
) -> tuple[QuantumCircuit, TwoProductMeta]:
    """Compile the two-product NCT or trie Heron circuit for one cover."""
    if method not in METHODS:
        raise ValueError(f"method must be one of {METHODS}, got {method!r}")
    info = load_two_product(benchmark)
    n, m = info["n"], info["m"]
    out, operations = plan(n, m, info["reduced"], range(n), share=(method == "trie"))
    if method == "hong":
        gates, _passes = optimize(circuit_gates(operations), out + m, _templates())
        operations = gates_to_ops(gates)
    check(n, m, list(info["reduced"].items()), out, operations)
    circuit = compile_heron(out + m, operations, optimization_level=optimization_level)
    counts = {g: circuit.count_ops().get(g, 0) for g in BASIS}
    meta = TwoProductMeta(
        name=f"{benchmark}_two_product_{method}_level{optimization_level}",
        benchmark=benchmark,
        method=method,
        description=(
            f"Two-product {method} for {benchmark}: "
            f"ranks {info['rank_1']},{info['rank_2']}, shared_prefix={info['shared_prefix']}"
        ),
        n_inputs=n,
        n_work=out - n,
        n_outputs=m,
        optimization_level=optimization_level,
        operations=circuit.size(),
        depth=circuit.depth(),
        qubits=circuit.num_qubits,
        gate_counts=counts,
        esop_sha256=info["esop_sha256"],
        input_names=info["input_names"],
        output_names=info["output_names"],
        active_input_indices=info["inputs"],
        active_output_indices=info["outputs"],
        rank_1=info["rank_1"],
        rank_2=info["rank_2"],
        pattern_1=info["pair"][0],
        pattern_2=info["pair"][1],
        shared_prefix=info["shared_prefix"],
        manuscript_ref="Table XII two-product Heron hardware realization",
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
    """Wrap a unitary reversible circuit with classical input prep + output readout."""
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


def meta_to_dict(meta: TwoProductMeta) -> dict:
    return asdict(meta)


if __name__ == "__main__":
    for name in TWO_PRODUCT_NAMES:
        for method in METHODS:
            width = logical_width(name, method)
            print(f"{name:8s} {method:4s} logical_q={width:5d} fits_heron={width <= HERON_QUBITS}")
