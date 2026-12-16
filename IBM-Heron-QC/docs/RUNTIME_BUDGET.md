# Open Plan runtime budget — Table XI two-product

## Hard limits

- **10 minutes** QPU Resource Units per 28-day window on Open Plan.
- Region: **us-east** (`open-instance`).
- **No Session mode** — job mode via `Sampler(mode=backend)` only.

## What we run on the QPU

Only **two-product** NCT and trie circuits (Table XI companion table), **one cover at a time**:

```bash
python scripts/run_ibm_hardware.py --benchmark misex1 --method both --shots 256
```

Full-cover Table XI widths (thousands of qubits for many covers) are **out of scope** for QPU jobs.

## Suggested order (small → large)

| Priority | Covers (approx. two-product Q) | Notes |
| --- | --- | --- |
| First | `rd53`, `misex1`, `f51m` | ~11–23 qubits |
| Next | `dk17`, `apla`, `apex3` | mid teens–20s |
| Later | `chkn`, `cordic`, `table5` | larger depth |
| Careful | `e64` | NCT ~194q — prefer `--transpile-only` or trie-only |

## Shot guidance

| Goal | Shots |
| --- | --- |
| Plumbing smoke test | 128–256 |
| Noisy majority vote | 256–512 |
| Stretch budget | keep shots low; `--method both` = two jobs |

## Free classical steps

```bash
python scripts/local_verify.py --benchmark rd53 --method both
python scripts/run_ibm_hardware.py --benchmark misex1 --method both --transpile-only
python scripts/export_study_summary.py
```

Queue wait is free; only locked QPU execution burns minutes.
