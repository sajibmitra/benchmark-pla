"""Hypergraph template matching after Hong et al., DAC 2026.

The matcher builds the commutativity-aware hypergraph of an NCT circuit,
extends a partial match in the local neighborhood, and replaces a match
when the matched gates exceed half the template. Templates are the Qiskit
NCT identities with at most eight gates. Matching repeats until the gate
count stops falling.
"""

from __future__ import annotations

from collections import defaultdict


def fingerprint(gate, qubit):
    name, qubits = gate
    if name == "x":
        return "x"
    if qubit == qubits[-1]:
        return "x"
    return "z"


def commute(left, right):
    _, lq = left
    _, rq = right
    shared = set(lq) & set(rq)
    if not shared:
        return True
    return all(fingerprint(left, q) == fingerprint(right, q) for q in shared)


def gate_key(gate):
    name, qubits = gate
    if name == "ccx":
        controls = tuple(sorted(qubits[:2]))
        return (name, controls, qubits[2])
    return (name, qubits)


class Hypergraph:
    def __init__(self, gates, width):
        self.gates = gates
        self.width = width
        self.nodes = []  # dicts: qubit, fp, gates
        self.gate_nodes = [dict() for _ in gates]
        self.prev_on = [dict() for _ in gates]
        self.next_on = [dict() for _ in gates]
        last = [None] * width
        last_gate = [None] * width
        for index, gate in enumerate(gates):
            for qubit in gate[1]:
                fp = fingerprint(gate, qubit)
                previous = last[qubit]
                if previous is not None and self.nodes[previous]["fp"] == fp:
                    node_id = previous
                    self.nodes[node_id]["gates"].append(index)
                else:
                    node_id = len(self.nodes)
                    self.nodes.append({"qubit": qubit, "fp": fp, "gates": [index], "prev": previous})
                    last[qubit] = node_id
                self.gate_nodes[index][qubit] = node_id
                prior = last_gate[qubit]
                self.prev_on[index][qubit] = prior
                if prior is not None:
                    self.next_on[prior][qubit] = index
                last_gate[qubit] = index
        self.neighbors = []
        for index, gate in enumerate(gates):
            near = []
            for qubit in gate[1]:
                prev_gate = self.prev_on[index].get(qubit)
                next_gate = self.next_on[index].get(qubit)
                if prev_gate is not None:
                    near.append(prev_gate)
                if next_gate is not None:
                    near.append(next_gate)
            self.neighbors.append(near)
        self.by_node = [node["gates"] for node in self.nodes]
        self.by_name = {"x": [], "cx": [], "ccx": []}
        for index, gate in enumerate(gates):
            self.by_name[gate[0]].append(index)


def circuit_gates(operations):
    gates = []
    for item in operations:
        if len(item) == 1:
            gates.append(("x", (item[0],)))
        elif len(item) == 2:
            gates.append(("cx", (item[0], item[1])))
        elif len(item) == 3:
            gates.append(("ccx", (item[0], item[1], item[2])))
        else:
            raise ValueError(f"unsupported operation {item}")
    return gates


def gates_to_ops(gates):
    ops = []
    for name, qubits in gates:
        ops.append(tuple(qubits))
    return ops


def load_templates():
    from qiskit.circuit.library import templates as library

    names = [
        "template_nct_2a_1", "template_nct_2a_2", "template_nct_2a_3",
        "template_nct_4a_1", "template_nct_4a_2", "template_nct_4a_3",
        "template_nct_4b_1", "template_nct_4b_2",
        "template_nct_5a_1", "template_nct_5a_2", "template_nct_5a_3", "template_nct_5a_4",
        "template_nct_6a_1", "template_nct_6a_2", "template_nct_6a_3", "template_nct_6a_4",
        "template_nct_6b_1", "template_nct_6b_2", "template_nct_6c_1",
        "template_nct_7a_1", "template_nct_7b_1", "template_nct_7c_1",
        "template_nct_7d_1", "template_nct_7e_1",
    ]
    loaded = []
    for name in names:
        circuit = getattr(library, name)()
        gates = []
        for item in circuit.data:
            qubits = tuple(circuit.find_bit(bit).index for bit in item.qubits)
            gates.append((item.operation.name, qubits))
        if not identity(gates, circuit.num_qubits):
            raise ValueError(f"{name} is not an identity")
        loaded.append({
            "name": name,
            "gates": gates,
            "width": circuit.num_qubits,
            "size": len(gates),
            "hg": Hypergraph(gates, circuit.num_qubits),
        })
    if len(loaded) != 24:
        raise ValueError(f"expected 24 templates, got {len(loaded)}")
    return loaded


def apply_bits(gates, bits):
    state = list(bits)
    for name, qubits in gates:
        if name == "x":
            state[qubits[0]] ^= 1
        elif name == "cx":
            if state[qubits[0]]:
                state[qubits[1]] ^= 1
        else:
            if state[qubits[0]] and state[qubits[1]]:
                state[qubits[2]] ^= 1
    return state


def identity(gates, width):
    for basis in range(1 << width):
        bits = [(basis >> q) & 1 for q in range(width)]
        if apply_bits(gates, bits) != bits:
            return False
    return True


def same_action(left, right, width):
    for basis in range(1 << width):
        bits = [(basis >> q) & 1 for q in range(width)]
        if apply_bits(left, bits) != apply_bits(right, bits):
            return False
    return True


def local_width(gates):
    used = sorted({q for _, qubits in gates for q in qubits})
    return used, {q: i for i, q in enumerate(used)}


def restrict(gates, index):
    return [(name, tuple(index[q] for q in qubits)) for name, qubits in gates]


def adjacent(hg, gate_index, matched):
    """True when a matched gate is the immediate neighbor on a shared wire."""
    if not matched:
        return True
    for neighbor in hg.neighbors[gate_index]:
        if neighbor in matched:
            return True
    return False


def separated_from_match(hg, gate_index, matched):
    return not adjacent(hg, gate_index, matched)


class Match:
    def __init__(self):
        self.nodes = {}       # template node -> circuit node
        self.nodes_rev = {}
        self.qubits = {}      # template qubit -> circuit qubit
        self.qubits_rev = {}
        self.gates = {}       # template gate -> circuit gate
        self.gates_rev = {}

    def copy(self):
        other = Match()
        other.nodes = dict(self.nodes)
        other.nodes_rev = dict(self.nodes_rev)
        other.qubits = dict(self.qubits)
        other.qubits_rev = dict(self.qubits_rev)
        other.gates = dict(self.gates)
        other.gates_rev = dict(self.gates_rev)
        return other

    def bind_node(self, t_node, c_node, t_hg, c_hg):
        if t_node in self.nodes:
            return self.nodes[t_node] == c_node
        if c_node in self.nodes_rev:
            return False
        t_info = t_hg.nodes[t_node]
        c_info = c_hg.nodes[c_node]
        if t_info["fp"] != c_info["fp"]:
            return False
        t_qubit = t_info["qubit"]
        c_qubit = c_info["qubit"]
        if t_qubit in self.qubits and self.qubits[t_qubit] != c_qubit:
            return False
        if c_qubit in self.qubits_rev and self.qubits_rev[c_qubit] != t_qubit:
            return False
        self.nodes[t_node] = c_node
        self.nodes_rev[c_node] = t_node
        self.qubits[t_qubit] = c_qubit
        self.qubits_rev[c_qubit] = t_qubit
        return True


def role_maps(template_gate, circuit_gate):
    t_name, t_qubits = template_gate
    c_name, c_qubits = circuit_gate
    if t_name != c_name or len(t_qubits) != len(c_qubits):
        return []
    if t_name != "ccx":
        return [dict(zip(t_qubits, c_qubits))]
    # Toffoli controls are interchangeable.
    return [
        {t_qubits[0]: c_qubits[0], t_qubits[1]: c_qubits[1], t_qubits[2]: c_qubits[2]},
        {t_qubits[0]: c_qubits[1], t_qubits[1]: c_qubits[0], t_qubits[2]: c_qubits[2]},
    ]


def compatible_roles(match, roles):
    for t_qubit, c_qubit in roles.items():
        if t_qubit in match.qubits and match.qubits[t_qubit] != c_qubit:
            return False
        if c_qubit in match.qubits_rev and match.qubits_rev[c_qubit] != t_qubit:
            return False
    return True


def bind_gate(match, t_index, c_index, roles, t_hg, c_hg):
    if t_index in match.gates or c_index in match.gates_rev:
        return None
    if not compatible_roles(match, roles):
        return None
    trial = match.copy()
    for t_qubit, c_qubit in roles.items():
        t_node = t_hg.gate_nodes[t_index][t_qubit]
        c_node = c_hg.gate_nodes[c_index][c_qubit]
        if not trial.bind_node(t_node, c_node, t_hg, c_hg):
            return None
        if trial.qubits.get(t_qubit) != c_qubit:
            return None
    trial.gates[t_index] = c_index
    trial.gates_rev[c_index] = t_index
    return trial


def candidate_circuit_gates(c_hg, match, template_gate):
    name = template_gate[0]
    matched = match.gates_rev
    found = []
    seen = set()
    for c_index in matched:
        for neighbor in c_hg.neighbors[c_index]:
            if neighbor in seen or neighbor in matched:
                continue
            seen.add(neighbor)
            if c_hg.gates[neighbor][0] == name:
                found.append(neighbor)
    return found


def next_template_gates(t_hg, match):
    if not match.gates:
        return []
    matched_nodes = set(match.nodes)
    found = []
    for t_index, gate in enumerate(t_hg.gates):
        if t_index in match.gates:
            continue
        nodes = [t_hg.gate_nodes[t_index][q] for q in gate[1]]
        if any(node in matched_nodes for node in nodes) or any(q in match.qubits for q in gate[1]):
            found.append(t_index)
    return found


def gate_match(t_hg, c_hg, match, best):
    if len(match.gates) > len(best.gates):
        best = match
        if len(best.gates) == len(t_hg.gates):
            return best
    for t_index in next_template_gates(t_hg, match):
        template_gate = t_hg.gates[t_index]
        for c_index in candidate_circuit_gates(c_hg, match, template_gate):
            for roles in role_maps(template_gate, c_hg.gates[c_index]):
                grown = bind_gate(match, t_index, c_index, roles, t_hg, c_hg)
                if grown is None:
                    continue
                best = gate_match(t_hg, c_hg, grown, best)
    return best


def best_match_at(template, c_hg, c_node):
    t_hg = template["hg"]
    c_info = c_hg.nodes[c_node]
    best = Match()
    for t_node, t_info in enumerate(t_hg.nodes):
        if t_info["fp"] != c_info["fp"]:
            continue
        seed = Match()
        if not seed.bind_node(t_node, c_node, t_hg, c_hg):
            continue
        # Pair gates that sit in the two matched nodes, then extend locally.
        for t_index in t_hg.nodes[t_node]["gates"]:
            for c_index in c_hg.nodes[c_node]["gates"]:
                for roles in role_maps(t_hg.gates[t_index], c_hg.gates[c_index]):
                    grown = bind_gate(seed, t_index, c_index, roles, t_hg, c_hg)
                    if grown is None:
                        continue
                    best = gate_match(t_hg, c_hg, grown, best)
    return best


def dependency_sets(gates):
    pred = [set() for _ in gates]
    succ = [set() for _ in gates]
    for j in range(len(gates)):
        for i in range(j):
            if set(gates[i][1]) & set(gates[j][1]) and not commute(gates[i], gates[j]):
                pred[j].add(i)
                succ[i].add(j)
    # Transitive closure is unnecessary for the predecessor split used below;
    # direct non-commuting predecessors already separate front and back.
    changed = True
    while changed:
        changed = False
        for j in range(len(gates)):
            extra = set()
            for i in list(pred[j]):
                extra |= pred[i]
            if not extra <= pred[j]:
                pred[j] |= extra
                changed = True
    for j in range(len(gates)):
        for i in pred[j]:
            succ[i].add(j)
    return pred, succ


def inverse_remainder(template_gates, matched_template):
    pred, succ = dependency_sets(template_gates)
    matched = set(matched_template)
    complement = [i for i in range(len(template_gates)) if i not in matched]
    front = set()
    back = set()
    for index in matched:
        front |= pred[index]
        back |= succ[index]
    front -= matched
    back -= matched
    left = []
    right = []
    for index in complement:
        if index in front and index not in back:
            left.append(index)
        elif index in back and index not in front:
            right.append(index)
        elif index in front and index in back:
            return None
        else:
            right.append(index)
    left.sort()
    right.sort()
    left.reverse()
    right.reverse()
    order = left + right
    # NCT gates are involutions, so the inverse is the same gate.
    return [template_gates[index] for index in order]


def collect_block(gates, matched_ids):
    matched = set(matched_ids)
    lo = min(matched)
    hi = max(matched)
    span = list(range(lo, hi + 1))
    left = []
    middle = []
    right = []
    # An unmatched gate inside the span must commute out to one side.
    for index in span:
        if index in matched:
            middle.append(index)
            continue
        can_left = all(commute(gates[index], gates[other]) for other in matched if other < index)
        can_right = all(commute(gates[index], gates[other]) for other in matched if other > index)
        if can_left:
            left.append(index)
        elif can_right:
            right.append(index)
        else:
            return None
    rebuilt = gates[:lo] + [gates[i] for i in left] + [gates[i] for i in middle] + [gates[i] for i in right] + gates[hi + 1:]
    width_qubits = sorted({q for _, qs in gates for q in qs})
    # Equivalence is checked on the touched wires of the rewritten span plus a
    # bit-simulation of the whole touched set is expensive only when many wires
    # participate. The caller checks the local block; here we only return the
    # rewritten circuit and the block bounds.
    start = lo + len(left) - len([i for i in left if i < lo])
    # left gates were all inside the span, so the block starts after prefix+left.
    block_at = lo
    # After rewrite, prefix length is lo, then left, then middle.
    block_at = lo + len(left)
    return rebuilt, block_at, len(middle)


def map_template_gate(gate, qubits):
    name, t_qubits = gate
    return (name, tuple(qubits[q] for q in t_qubits))


def complete_mapping(template, match, block_gates):
    mapping = dict(match.qubits)
    missing = [q for q in range(template["width"]) if q not in mapping]
    if not missing:
        return [mapping]
    used = set(mapping.values())
    block_qubits = sorted({q for _, qs in block_gates for q in qs} - used)
    # A remainder wire must land on a wire already touched by the matched block,
    # otherwise the replacement would act outside that block.
    if len(block_qubits) < len(missing):
        return []
    choices = []

    def rec(position, current, free):
        if position == len(missing):
            choices.append(dict(current))
            return
        t_qubit = missing[position]
        for c_qubit in list(free):
            current[t_qubit] = c_qubit
            free.remove(c_qubit)
            rec(position + 1, current, free)
            free.add(c_qubit)
            del current[t_qubit]

    rec(0, mapping, set(block_qubits))
    return choices


def try_replace(gates, template, match):
    if len(match.gates) <= template["size"] / 2:
        return None
    matched_circuit = sorted(match.gates.values())
    collected = collect_block(gates, matched_circuit)
    if collected is None:
        return None
    rewritten, block_at, block_len = collected
    block = rewritten[block_at:block_at + block_len]
    remainder_t = inverse_remainder(template["gates"], match.gates)
    if remainder_t is None:
        return None
    for mapping in complete_mapping(template, match, block):
        if any(q not in mapping for gate in remainder_t for q in gate[1]):
            continue
        remainder = [map_template_gate(gate, mapping) for gate in remainder_t]
        used, index = local_width(block + remainder)
        if len(used) > 8:
            continue
        if not same_action(restrict(block, index), restrict(remainder, index), len(used)):
            continue
        replaced = rewritten[:block_at] + remainder + rewritten[block_at + block_len:]
        if len(replaced) >= len(gates):
            continue
        return replaced
    return None


def replacement_span(gates, template, match):
    """Return a verified replacement and the original index span it occupies."""
    if len(match.gates) <= template["size"] / 2:
        return None
    matched_circuit = sorted(match.gates.values())
    collected = collect_block(gates, matched_circuit)
    if collected is None:
        return None
    rewritten, block_at, block_len = collected
    block = rewritten[block_at:block_at + block_len]
    remainder_t = inverse_remainder(template["gates"], match.gates)
    if remainder_t is None:
        return None
    lo = min(matched_circuit)
    hi = max(matched_circuit)
    for mapping in complete_mapping(template, match, block):
        if any(q not in mapping for gate in remainder_t for q in gate[1]):
            continue
        remainder = [map_template_gate(gate, mapping) for gate in remainder_t]
        used, index = local_width(block + remainder)
        if len(used) > 8:
            continue
        if not same_action(restrict(block, index), restrict(remainder, index), len(used)):
            continue
        # Keep commuting gates that were moved to either side of the matched block.
        new_span = rewritten[lo:block_at] + remainder + rewritten[block_at + block_len:hi + 1]
        if len(new_span) >= hi - lo + 1:
            continue
        return lo, hi, new_span
    return None


def optimize_once(gates, width, template):
    hg = Hypergraph(gates, width)
    occupied = set()
    spans = []
    for node_id in range(len(hg.nodes)):
        match = best_match_at(template, hg, node_id)
        if len(match.gates) <= template["size"] / 2:
            continue
        circuit_ids = set(match.gates.values())
        if circuit_ids & occupied:
            continue
        found = replacement_span(gates, template, match)
        if found is None:
            continue
        lo, hi, remainder = found
        if any(not (hi < other_lo or lo > other_hi) for other_lo, other_hi, _ in spans):
            continue
        spans.append((lo, hi, remainder))
        occupied |= circuit_ids
    if not spans:
        return gates, 0
    spans.sort(key=lambda item: item[0], reverse=True)
    current = list(gates)
    for lo, hi, remainder in spans:
        current[lo:hi + 1] = remainder
    if len(current) >= len(gates):
        return gates, 0
    return current, len(spans)


def optimize(gates, width, templates, progress=None):
    current = list(gates)
    passes = 0
    while True:
        passes += 1
        start = len(current)
        for template in templates:
            while True:
                current, applied = optimize_once(current, width, template)
                if not applied:
                    break
                if progress:
                    progress(template["name"], len(current))
        if len(current) == start:
            return current, passes
        if passes > 64:
            raise RuntimeError("template matching did not stabilize")
