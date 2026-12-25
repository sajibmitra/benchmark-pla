"""Proposed NCT prefix-sharing RPLA cost model.

The AND plane is SelectPrefixOrder plus BuildPrefixCubeTree. Each distinct
prefix of length at least 2 is one Toffoli. The XOR plane is ConstructXORPlane.
Polarity NOT gates are restored on negative controls and are excluded from
GA and QC.
"""

from __future__ import annotations

from eda_hub.pages.benchmarks.nct_prefix_sharing import ledger_from_rpla


class OptimizedRPLACalculation:
    def __init__(self, rpla_snap, total_literals: int, quiet=False):
        self.rpla = rpla_snap
        self.functions = getattr(rpla_snap, "functions", [])
        self.products = getattr(rpla_snap, "products", [])
        self._opt_total_literals = int(total_literals or 0)
        self.quiet = quiet
        self.quantumCost = 0
        self.garbages = 0
        self.gates = 0
        self.delay = 0
        self.xorTDOT = 0
        self.ancilla_input_count = 0
        self.feynman_xor_plane_gates = 0
        self.toffoli_and_gates = 0
        self.polarity_not_gates = 0
        self.umg_template_gates = 0
        self.ung_template_gates = 0
        self.and_template_gate_total = 0
        self.ledger = None
        self._and_done = False
        self._xor_done = False

    def _cover_name(self) -> str:
        return str(getattr(self.rpla, "esopFileName", "") or "")

    def _ledger(self):
        if self.ledger is None:
            self.ledger = ledger_from_rpla(
                self.rpla,
                self._opt_total_literals,
                name=_stem(self._cover_name()),
            )
        return self.ledger

    def andPlane(self, plane_banner="Proposed NCT prefix sharing"):
        row = self._ledger()
        if not self._and_done:
            self.toffoli_and_gates = int(row["toffoli"])
            self.polarity_not_gates = int(row["polarity_not"])
            self.and_template_gate_total = int(row["toffoli"])
            self.gates += int(row["and"])
            self.ancilla_input_count += int(row["and"])
            self.quantumCost += 5 * int(row["and"])
            self.delay = int(row["and_depth"])
            self._and_done = True
        if not self.quiet:
            print("==========================================================")
            print(f"                {plane_banner}")
            print("==========================================================")
            print("Literal order:", " ".join(str(i) for i in row["order"]))
            print(f"Products after XOR merge : {row['products']}")
            print(f"Toffoli AND sites        : {row['toffoli']}")
            print(f"Polarity NOT rails       : {row['polarity_not']} (excluded from GA and QC)")
            print(f"Garbage, GB              : {row['and']}")
            print(f"Ancilla, AI              : {row['and']}")
            print(f"Quantum Cost             : {5 * row['and']}")
            print("==========================================================")

    def xorPlane(self):
        row = self._ledger()
        if not self._xor_done:
            self.xorTDOT = int(row["x_dot"])
            self.feynman_xor_plane_gates = int(row["g_xor"])
            self.gates += int(row["g_xor"])
            self.ancilla_input_count += int(row["ai_xor"])
            self.quantumCost += int(row["g_xor"])
            self._xor_done = True
        # Full-netlist garbage follows n + AI = m + GB after both planes.
        self.garbages = int(row["GB"])
        if not self.quiet:
            print("==========================================================")
            print("             Calculation of EX-OR Plane")
            print("==========================================================")
            print(f"Total EXOR Operations : {row['n_oplus']}")
            print(f"TDOT                  : {row['x_dot']}")
            print(f"Feynman Gate          : {row['g_xor']}")
            print(f"Ancilla, AI           : {row['ai_xor']}")
            print(f"Quantum Cost          : {row['g_xor']}")
            print("==========================================================")
            print(
                f"Full netlist GA={row['GA']} GB={row['GB']} "
                f"AI={row['AI']} QC={row['QC']}"
            )


def _stem(source: str) -> str:
    from eda_hub.pages.benchmarks.nct_prefix_sharing import cover_name

    return cover_name(source)
