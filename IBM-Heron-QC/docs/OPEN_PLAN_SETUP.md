# IBM Quantum Open Plan setup (`open-instance`, us-east)

Target platform: [https://quantum.cloud.ibm.com](https://quantum.cloud.ibm.com)

## Where to get the keys

| Credential | Where to copy it |
| --- | --- |
| **API key** (`IBM_QUANTUM_TOKEN`) | [IBM Quantum Dashboard](https://quantum.cloud.ibm.com/) — look for **API key** / account settings (also under Manage account). Generate/copy the token once and store it locally. |
| **Instance CRN** (`IBM_QUANTUM_CRN`) | [Instances](https://quantum.cloud.ibm.com/instances) — open **`open-instance`** (us-east) → hover the CRN → **Copy**. Prefer the full `crn:v1:bluemix:...` string over the display name. |

Docs reference: [Create and manage instances](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-platform/instances), [Hello world / save account](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/hello-world).

## 1. Create the free instance (if needed)

| Field | Value |
| --- | --- |
| Instance name | `open-instance` |
| Region | `us-east` |
| Plan | Open Plan |

~10 free minutes QPU runtime / 28 days. Prefer **`ibm_kingston`** (Heron r2) when listed.

## 2. Fill `.env`

```bash
cd IBM-Heron-QC
cp .env.example .env   # if needed; .env already exists as a template
```

Edit `.env`:

```env
IBM_QUANTUM_TOKEN=your-api-key-from-dashboard
IBM_QUANTUM_CRN=crn:v1:bluemix:...   # from Instances page
IBM_QUANTUM_INSTANCE_NAME=open-instance
IBM_QUANTUM_REGION=us-east
IBM_QUANTUM_BACKEND=ibm_kingston
```

`.env` is gitignored. Never commit real tokens.

## 3. Install + save account

```bash
python -m pip install -r requirements.txt
python scripts/save_account.py
```

This reads `.env` and stores credentials for Qiskit Runtime.

## 4. First comparative jobs

```bash
python scripts/local_verify.py --benchmark misex1 --method both

python scripts/run_ibm_hardware.py \
  --benchmark misex1 --method both --shots 256

python scripts/export_study_summary.py
```

`run_ibm_hardware.py` and `estimate_budget.py` also load `.env` for backend/instance defaults.
Results land in `results/jobs/`, `results/comparisons/`, and `results/study/`.
