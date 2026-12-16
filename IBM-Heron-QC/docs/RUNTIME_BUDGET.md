# Open Plan runtime budget — two-product and full cover

## Hard limits

- **10 minutes** QPU Resource Units per 28-day window on Open Plan.
- Region: **us-east** (`open-instance`).
- **No Session mode** — job mode via `Sampler(mode=backend)` only.

## What we run on the QPU

Default runs are **two-product** NCT and trie circuits, **one cover at a time**.
That is the Table XII realization, and every cover has both methods:

```bash
python scripts/run_ibm_hardware.py --benchmark misex1 --method both --shots 256
```

Full-cover runs use `--scope full`. Most full covers exceed 156 qubits. Matched
full-cover pairs currently fit only `misex1` and `rd53`. Table XII is not
replaced by a later full-cover job.

## Suggested order (small → large)

| Priority | Covers (approx. two-product Q) | Notes |
| --- | --- | --- |
| First | `rd53`, `misex1`, `f51m` | ~11–23 qubits |
| Next | `dk17`, `apla`, `apex3` | mid teens–20s |
| Later | `chkn`, `cordic`, `table5` | larger depth |
| Careful | `e64` | NCT ~194q — trie only, or `--transpile-only` |

## Shot guidance

| Goal | Shots |
| --- | --- |
| Plumbing smoke test | 128–256 |
| Noisy majority vote | 256–512 |
| Stretch budget | keep shots low; `--method both` = two jobs |

## Free classical steps

```bash
python scripts/run_ibm_hardware.py --list-capacity
python scripts/local_verify.py --benchmark rd53 --method both
python scripts/run_ibm_hardware.py --benchmark misex1 --method both --transpile-only
python scripts/export_study_summary.py
```

`export_study_summary.py` rebuilds local study CSVs from saved job JSON. It does
not edit manuscript Table XII.

Queue wait is free; only locked QPU execution burns minutes.
