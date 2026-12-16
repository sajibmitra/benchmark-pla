#!/usr/bin/env python3
"""Save IBM Quantum Platform credentials for the Open Plan instance.

Keys come from:
  API key  → https://quantum.cloud.ibm.com/
  CRN      → https://quantum.cloud.ibm.com/instances

Store them in benchmark-pla/IBM-Heron-QC/.env (see .env.example), then::

    python scripts/save_account.py
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from load_env import load_dotenv  # noqa: E402


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--token", default=os.environ.get("IBM_QUANTUM_TOKEN"),
                        help="IBM Quantum API key (IBM_QUANTUM_TOKEN in .env)")
    parser.add_argument(
        "--instance",
        default=os.environ.get("IBM_QUANTUM_CRN")
        or os.environ.get("IBM_QUANTUM_INSTANCE_NAME", "open-instance"),
        help="Instance CRN (preferred) or name such as open-instance",
    )
    parser.add_argument("--name", default="open-us-east",
                        help="local account nickname")
    args = parser.parse_args()
    if not args.token or args.token.startswith("paste-"):
        raise SystemExit(
            "Missing IBM_QUANTUM_TOKEN. Copy your API key from "
            "https://quantum.cloud.ibm.com/ into IBM-Heron-QC/.env (inside benchmark-pla)"
        )
    if not args.instance or str(args.instance).startswith("paste-"):
        raise SystemExit(
            "Missing IBM_QUANTUM_CRN. Copy the CRN of open-instance from "
            "https://quantum.cloud.ibm.com/instances into IBM-Heron-QC/.env (inside benchmark-pla)"
        )

    from qiskit_ibm_runtime import QiskitRuntimeService

    QiskitRuntimeService.save_account(
        token=args.token,
        instance=args.instance,
        name=args.name,
        channel="ibm_quantum_platform",
        set_as_default=True,
        overwrite=True,
    )
    service = QiskitRuntimeService(name=args.name)
    backends = [b.name for b in service.backends(simulator=False)]
    print(f"Saved account '{args.name}' with instance={args.instance}")
    print(f"Accessible QPUs ({len(backends)}): {', '.join(backends[:12])}"
          + (" ..." if len(backends) > 12 else ""))


if __name__ == "__main__":
    main()
