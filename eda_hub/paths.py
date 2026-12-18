"""Repository and EDA root path helpers."""
from __future__ import annotations

import os
from pathlib import Path


def repo_root() -> Path:
    """Root of the benchmark-pla repository (contains eda_hub/)."""
    return Path(__file__).resolve().parents[1]


def eda_root() -> Path:
    """
    Data/eda tree that hosts tools (abc, yosys, ngspice, OpenROAD, …).

    Override with EDA_ROOT. This checkout may sit directly under Data/eda
    or at Data/eda/IEEEAccess2026-RPLA/benchmark-pla. Walk upward until the
    directory that contains the tool tree.
    """
    raw = os.environ.get("EDA_ROOT", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    here = repo_root()
    for candidate in here.parents:
        if (candidate / "bin").is_dir() and (
            (candidate / "ngspice").is_dir() or (candidate / "bin" / "ngspice").exists()
        ):
            return candidate.resolve()
    return here.parent.resolve()


def benchmarks_root() -> Path:
    """Benchmark circuit tree (MCNC / classic / EPFL)."""
    raw = os.environ.get("EDA_BENCHMARKS_ROOT", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    calc = os.environ.get("EDA_CALCULATE_RPLA_COST_ROOT", "").strip()
    if calc:
        return (Path(calc).expanduser() / "benchmarks").resolve()
    return (repo_root() / "benchmarks").resolve()


def python_compat_root() -> Path:
    """Legacy ``python/`` shim directory (kept for importlib compatibility)."""
    return repo_root() / "python"
