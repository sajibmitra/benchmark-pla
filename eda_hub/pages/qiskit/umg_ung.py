"""Proposed NCT prefix-sharing cost: shared Toffoli AND plane and Feynman XOR."""
from __future__ import annotations

import contextlib
import io
from typing import Any

from eda_hub.pages.benchmarks.optimized_rpla_calculation import OptimizedRPLACalculation

from ._util import snapshot_rpla


def calculate_umg_ung_cost(
    rpla: Any,
    *,
    total_literals: int | None = None,
    quiet: bool = True,
) -> dict[str, Any]:
    """
    Proposed realization: NCT prefix sharing.

    Quantum cost = Feynman ×1 + Toffoli ×5. Polarity NOT gates are excluded.
    """
    snap = snapshot_rpla(rpla, include_total_literals=True)
    n_lit = int(total_literals if total_literals is not None else getattr(rpla, "totalLiterals", 0) or 0)
    report = io.StringIO()
    with contextlib.redirect_stdout(report):
        calc = OptimizedRPLACalculation(snap, n_lit, quiet=quiet)
        calc.andPlane()
        calc.xorPlane()

    n_toffoli = int(getattr(calc, "toffoli_and_gates", 0))
    n_cnot = int(getattr(calc, "feynman_xor_plane_gates", 0))
    n_polarity = int(getattr(calc, "polarity_not_gates", 0))

    return {
        "framework_id": "nct_prefix_sharing",
        "label": "NCT prefix sharing",
        "gates": int(calc.gates),
        "garbages": int(calc.garbages),
        "ancilla_inputs": int(calc.ancilla_input_count),
        "quantum_cost": int(calc.quantumCost),
        "gate_mix": {
            "toffoli_gates": n_toffoli,
            "cnot_gates": n_cnot,
            "polarity_not_gates": n_polarity,
            "umg_templates": 0,
            "ung_templates": 0,
            "note": (
                "One Toffoli per distinct prefix of length at least 2, plus the "
                "Feynman XOR plane. Quantum cost = CNOT ×1 + Toffoli ×5. "
                "Polarity NOT gates are excluded."
            ),
        },
        "calculation_report": report.getvalue().strip(),
    }
