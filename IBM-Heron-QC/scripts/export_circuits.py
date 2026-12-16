#!/usr/bin/env python3
"""Export Fig. 5 misex1 Heron circuits (QPY / OpenQASM / JSON metadata)."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "circuits"))

from misex1_fig5 import export_all  # noqa: E402


def main():
    out = ROOT / "circuits" / "exported"
    reports = export_all(out)
    print(f"\nWrote {len(reports)} artifacts under {out}")


if __name__ == "__main__":
    main()
