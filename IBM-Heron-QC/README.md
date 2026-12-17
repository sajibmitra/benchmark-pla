# IBM Heron QC — two-product and full-cover NCT vs Prefix Cube

Run **one MCNC cover at a time** on a real IBM Quantum backend. The kit builds
two realizations of every cover:

- **Two-product** (default): one product pair, unused inputs and outputs dropped.
  This is the Table XII hardware realization. All 20 covers have an NCT circuit
  and a Prefix-Cube trie.
- **Full cover** (`--scope full`): every surviving product, with the same literal
  order as the manuscript audit.

A circuit is submitted only when its logical width fits the backend. On a
156-qubit Heron processor, 19 of the 20 two-product pairs fit for both methods.
`e64` NCT needs 194 logical qubits, so that cover is omitted from the paired
Table XII comparison; the `e64` trie is 132 qubits. Matched full-cover pairs
currently fit only `misex1` and `rd53`. The full-cover trie alone also fits
`dk17` (109 qubits) and `apla` (155 qubits).

The existing Table XII numbers are the 15 December 2026 `ibm_kingston`
two-product jobs. This kit does not rewrite that table.

## Layout

```
IBM-Heron-QC/
  circuits/
    table_xi_two_product.py   # two-product NCT/trie builders for all covers
    full_cover.py             # full-cover NCT/trie builders
    misex1_fig5.py            # full misex1 Fig. 5 helpers
  scripts/
    run_ibm_hardware.py       # real-backend submit / transpile-only
    local_verify.py
    export_study_summary.py
    export_table_xi_circuits.py
    study_io.py
    save_account.py
    estimate_budget.py
  results/
```

## Quick start

```bash
cd IBM-Heron-QC
python -m pip install -r requirements.txt

# Which two-product and full-cover circuits fit 156 qubits (0 QPU minutes)
python scripts/run_ibm_hardware.py --list-capacity

# Local classical check (0 QPU minutes)
python scripts/local_verify.py --benchmark misex1 --method both

# Fill .env with API key + CRN (see docs/OPEN_PLAN_SETUP.md)
python scripts/save_account.py

# Route the two-product pair and write ISA metrics; do not submit
python scripts/run_ibm_hardware.py \
  --benchmark misex1 --method both --transpile-only --backend ibm_kingston

# Submit one two-product job pair (Table XII realization)
python scripts/run_ibm_hardware.py \
  --benchmark misex1 --method both --shots 256 --backend ibm_kingston

# Full-cover run, only when the logical width fits
python scripts/run_ibm_hardware.py \
  --scope full --benchmark misex1 --method both --transpile-only --backend ibm_kingston
```

### CLI options

| Flag | Meaning |
| --- | --- |
| `--benchmark {alu4…table5}` | MCNC cover |
| `--scope {two_product,full}` | Default `two_product` |
| `--method {nct,trie,both}` | Realization(s); oversized methods are skipped |
| `--list-capacity` | Print two-product and full-cover logical widths and exit |
| `--shots` | Default 256 |
| `--transpile-only` | Route + metrics only (no QPU charge) |

Logical `Q` is the unrouted circuit width. After routing, `qubits` is the number of physical wires that carry operations. `max_physical_qubit` is the highest wire label on that mapped circuit. The backend register width, 156 on Heron, is not the circuit width.
| `--dry-run` | Sampler dry_run when supported |

## Result files

| Path | Content |
| --- | --- |
| `results/jobs/job_<id>.json` | Full job record |
| `results/comparisons/table_xi_two_product_<benchmark>_<stamp>.json` | Two-product NCT vs trie |
| `results/comparisons/full_cover_<benchmark>_<stamp>.json` | Full-cover NCT vs trie |
| `results/study/table_xi_two_product_study.csv` | One row per two-product method/job |
| `results/study/table_xi_two_product_pairs.csv` | Paired two-product deltas |
| `results/study/full_cover_study.csv` | One row per full-cover method/job |
| `results/study/full_cover_pairs.csv` | Paired full-cover deltas |

## Honest limits

Queue wait is free; only QPU execution burns Resource Units. A circuit that
fits 156 qubits can still be too deep for a reliable noisy readout. A matching
majority bitstring on the all-zero input is a single pattern check, not a proof
of the full ESOP function on hardware. Table XII remains the recorded
two-product Kingston experiment; a later full-cover job is a separate record.
