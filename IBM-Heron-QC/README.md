# IBM Heron QC — Table XI two-product NCT vs trie

Run **one Table XI MCNC cover at a time** in **two-product** mode, comparing
**NCT chain** vs **UMG/UNG prefix trie**, on IBM Quantum Open Plan
(`open-instance`, us-east, ~10 free minutes/month).

Full-cover Fig. 5 / Table XI widths are **not** used for QPU jobs here (most
exceed Heron capacity). Pair selection matches
`table_rep20_heron_two.tex` / `two_product.reduce_cover`.

## Layout

```
IBM-Heron-QC/
  circuits/
    table_xi_two_product.py   # NCT/trie builders for all 20 covers
    misex1_fig5.py            # full Fig. 5 helpers (legacy / caption check)
  scripts/
    run_ibm_hardware.py       # --benchmark / --method both
    local_verify.py
    export_study_summary.py
    study_io.py
    save_account.py
    estimate_budget.py
  results/
    jobs/                     # per-job JSON
    comparisons/              # paired NCT vs trie JSON
    study/                    # append-only CSVs + summary Markdown
  docs/
```

This package lives in the public repository
[https://github.com/sajibmitra/benchmark-pla](https://github.com/sajibmitra/benchmark-pla)
as `IBM-Heron-QC/`. The `ibm_kingston` Sampler job identifiers, routed ISA
metrics, and per-shot counts for manuscript Table XII are stored at
[https://github.com/sajibmitra/benchmark-pla/tree/main/IBM-Heron-QC/results](https://github.com/sajibmitra/benchmark-pla/tree/main/IBM-Heron-QC/results)
(`results/jobs/`, `results/comparisons/`, and `results/study/`).

## Quick start

```bash
cd IBM-Heron-QC
python -m pip install -r requirements.txt

# Export all Table XI two-product NCT/trie circuits that fit Heron (≤156q)
# Skips oversized realizations (currently e64/nct = 194q)
python scripts/export_table_xi_circuits.py

# Local check (0 QPU minutes)
python scripts/local_verify.py --benchmark misex1 --method both

# Fill .env with API key + CRN (see docs/OPEN_PLAN_SETUP.md)
#   API key → https://quantum.cloud.ibm.com/
#   CRN     → https://quantum.cloud.ibm.com/instances
python scripts/save_account.py

# One cover, both realizations
python scripts/run_ibm_hardware.py \
  --benchmark misex1 --method both --shots 256 --backend ibm_kingston

python scripts/run_ibm_hardware.py \
  --benchmark rd53 --method both --shots 256 --backend ibm_kingston

# Rebuild study tables from saved jobs (0 QPU minutes)
python scripts/export_study_summary.py
```

### CLI options

| Flag | Meaning |
| --- | --- |
| `--benchmark {alu4…table5}` | Table XI cover (two-product) |
| `--method {nct,trie,both}` | Realization(s); default `both` when benchmarking |
| `--shots` | Default 256 |
| `--transpile-only` | Route + metrics only (no QPU charge) |
| `--dry-run` | Sampler dry_run when supported |
| `--circuit fig5` | Deprecated: full misex1 Fig. 5 (expensive) |

## Result files for comparative study

| Path | Content |
| --- | --- |
| `results/jobs/job_<id>.json` | Full job record |
| `results/comparisons/<benchmark>_<stamp>.json` | Side-by-side NCT vs trie |
| `results/study/table_xi_two_product_study.csv` | One row per method/job |
| `results/study/table_xi_two_product_pairs.csv` | Paired ΔG/ΔD/ΔQ + accuracy |
| `results/study/table_xi_two_product_summary.md` | From `export_study_summary.py` |

## Budget tip

Start with `rd53`, `misex1`, `f51m` at 256 shots before larger pairs (`chkn`, `e64`).
Queue wait is free; only QPU execution burns Resource Units. See `docs/RUNTIME_BUDGET.md`.
