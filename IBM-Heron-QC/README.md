# IBM Heron QC — full-cover NCT vs Prefix Cube

Run **one MCNC cover at a time** on a real IBM Quantum backend, comparing
the full-cover **NCT chain** with the full-cover **Prefix-Cube trie**.
The default scope uses every surviving product of the cover and the same
literal order as the manuscript audit.

A circuit is submitted only when its logical width fits the backend.
On a 156-qubit Heron processor the matched full-cover pair currently fits
only `misex1` and `rd53`. The trie alone also fits `dk17` (109 qubits) and
`apla` (155 qubits). Every other cover exceeds 156 qubits for both methods.

The earlier two-product Table XI circuits remain available with
`--scope two_product`. Those subset circuits are not full-cover runs.

## Layout

```
IBM-Heron-QC/
  circuits/
    full_cover.py             # full-cover NCT/trie builders
    table_xi_two_product.py   # legacy two-product builders
    misex1_fig5.py            # full misex1 Fig. 5 helpers
  scripts/
    run_ibm_hardware.py       # real-backend submit / transpile-only
    local_verify.py
    export_study_summary.py
    study_io.py
    save_account.py
    estimate_budget.py
  results/
```

## Quick start

```bash
cd IBM-Heron-QC
python -m pip install -r requirements.txt

# Which full-cover circuits fit 156 qubits (0 QPU minutes)
python scripts/run_ibm_hardware.py --list-capacity

# Local classical check (0 QPU minutes)
python scripts/local_verify.py --benchmark misex1 --method both

# Fill .env with API key + CRN (see docs/OPEN_PLAN_SETUP.md)
python scripts/save_account.py

# Route on the backend and write ISA metrics; do not submit
python scripts/run_ibm_hardware.py \
  --benchmark misex1 --method both --transpile-only --backend ibm_kingston

# Submit one full-cover job
python scripts/run_ibm_hardware.py \
  --benchmark misex1 --method both --shots 256 --backend ibm_kingston
```

### CLI options

| Flag | Meaning |
| --- | --- |
| `--benchmark {alu4…table5}` | MCNC cover |
| `--scope {full,two_product}` | Default `full` |
| `--method {nct,trie,both}` | Realization(s); oversized methods are skipped |
| `--list-capacity` | Print full-cover logical widths and exit |
| `--shots` | Default 256 |
| `--transpile-only` | Route + metrics only (no QPU charge) |
| `--dry-run` | Sampler dry_run when supported |

## Result files

| Path | Content |
| --- | --- |
| `results/jobs/job_<id>.json` | Full job record |
| `results/comparisons/full_cover_<benchmark>_<stamp>.json` | Side-by-side NCT vs trie |
| `results/study/full_cover_study.csv` | One row per full-cover method/job |
| `results/study/full_cover_pairs.csv` | Paired full-cover deltas |

Two-product runs still write `table_xi_two_product_*.csv`.

## Honest limits

Queue wait is free; only QPU execution burns Resource Units. A full-cover
circuit that fits 156 qubits can still be too deep for a reliable noisy
readout. A matching majority bitstring on the all-zero input is a single
pattern check, not a proof of the full ESOP function on hardware.
