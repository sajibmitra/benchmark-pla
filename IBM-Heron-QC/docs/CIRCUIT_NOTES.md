# Circuit notes — two-product and full-cover NCT vs trie

## Manuscript mapping

| Paper object | This kit |
| --- | --- |
| Table XI full-cover Heron G/D/Q | Unrouted full-cover reference (`--scope full`); not a QPU table |
| Table XII routed Kingston readout | Two-product pairs (`--scope two_product`, the default) |
| `fig:misex1_heron_registers` (Fig. 5) | Full `misex1` trie, 51 qubits; `--circuit fig5` |

Table XII stays the 15 December 2026 two-product `ibm_kingston` record. Rebuilding
or re-running these circuits does not change that table.

## Two-product construction

For each of the 20 covers:

1. Load ESOP from `benchmarks/esop-pla`.
2. Select the product pair via `two_product.reduce_cover` (`misex1` uses the published \(P_5,P_{11}\) pair; others use longest shared signed prefix).
3. Keep only active inputs/outputs.
4. Build **NCT** (`share=False`) and **trie** (`share=True`) with `heron.plan` + `compile_heron`.
5. Hardware wrapper: classical `X` prep on inputs → unitary → measure outputs.

## Full-cover construction

For each of the 20 covers, keep every surviving product, every input, and every
output. `misex1` uses \(\sigma=(b,c,a,d,f,e,g,h)\); every other cover uses
`SelectPrefixOrder`. The trie allocates one work qubit per distinct prefix of
length at least 2. The NCT circuit builds an independent chain for each product.
Both reverse the compute stage.

## Register layout

```
qubits [0 .. n-1]           inputs (two-product: active inputs in full-cover order)
qubits [n .. out-1]         work rails (one per instantiated AND)
qubits [out .. out+m-1]     outputs (two-product: active outputs only)
```

Heron basis (unrouted): \(\{R_z,\mathrm{SX},\mathrm{CZ},X\}\).

## Capacity filter (current Open Plan environment)

Heron targets `ibm_kingston` / `ibm_fez` provide **156** qubits.

```bash
python scripts/run_ibm_hardware.py --list-capacity
python scripts/export_table_xi_circuits.py --scope both --max-qubits 156
```

Two-product artifacts land in `circuits/exported/table_xi_two_product/`.
Full-cover artifacts land in `circuits/exported/full_cover/`.
Only **`e64` NCT (194q)** exceeds the two-product limit; its trie (132q) still
fits. Paired two-product hardware compares are available for the other **19**
covers. Matched full-cover pairs fit only `misex1` and `rd53`.

`run_ibm_hardware.py` refuses any realization wider than `IBM_QUANTUM_MAX_QUBITS` (default 156).

Unrouted `ops`, `depth`, and `qubits` are the logical circuit. Routed `ops` and `depth` are the submitted ISA circuit. Routed `qubits` counts physical wires with operations. The mapped circuit keeps the 156-wire backend register, so `circuit.num_qubits` is 156 even when the IBM circuit view ends at a lower wire label.

## Sources

- [`Algorithms/qiskit_realization/heron.py`](../../Algorithms/qiskit_realization/heron.py)
- [`Algorithms/qiskit_realization/two_product.py`](../../Algorithms/qiskit_realization/two_product.py)
- [`circuits/table_xi_two_product.py`](../circuits/table_xi_two_product.py)
- [`circuits/full_cover.py`](../circuits/full_cover.py)
- [`scripts/export_table_xi_circuits.py`](../scripts/export_table_xi_circuits.py)
