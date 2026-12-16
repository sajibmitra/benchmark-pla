# Circuit notes — Table XI two-product NCT vs trie

## Manuscript mapping

| Paper object | This kit |
| --- | --- |
| Table XI full-cover Heron G/D/Q | Unrouted reference only (not QPU jobs) |
| Two-product companion table (`table_rep20_heron_two`) | `--benchmark … --method nct\|trie\|both` |
| `fig:misex1_heron_registers` (Fig. 5) | Legacy `--circuit fig5` (full 51q; expensive) |

## Two-product construction

For each of the 20 Table XI names:

1. Load ESOP (prefer `verified_covers/` overrides when present).
2. Select the product pair via `two_product.reduce_cover` (misex1 uses the published \(P_5,P_{11}\) pair; others use longest shared signed prefix).
3. Keep only active inputs/outputs.
4. Build **NCT** (`share=False`) and **trie** (`share=True`) with `heron.plan` + `compile_heron`.
5. Hardware wrapper: classical `X` prep on inputs → unitary → measure outputs.

## Register layout (two-product)

```
qubits [0 .. n-1]           active inputs (order preserved from full-cover σ)
qubits [n .. out-1]         work rails (one per instantiated AND)
qubits [out .. out+m-1]     active outputs
```

Heron basis (unrouted): \(\{R_z,\mathrm{SX},\mathrm{CZ},X\}\).

## Capacity filter (current Open Plan environment)

Heron targets `ibm_kingston` / `ibm_fez` provide **156** qubits. Export with:

```bash
python scripts/export_table_xi_circuits.py --max-qubits 156
```

Artifacts land in `circuits/exported/table_xi_two_product/` (`index.json`, `skipped.json`).
As of the Table XI two-product inventory, only **`e64` NCT (194q)** exceeds the limit; its trie (132q) is still exported. Paired NCT+trie hardware compares are available for the other **19** covers.

`run_ibm_hardware.py` refuses any realization wider than `IBM_QUANTUM_MAX_QUBITS` (default 156).

## Sources

- [`Algorithms/qiskit_realization/heron.py`](../../Algorithms/qiskit_realization/heron.py)
- [`Algorithms/qiskit_realization/two_product.py`](../../Algorithms/qiskit_realization/two_product.py)
- [`circuits/table_xi_two_product.py`](../circuits/table_xi_two_product.py)
- [`scripts/export_table_xi_circuits.py`](../scripts/export_table_xi_circuits.py)
