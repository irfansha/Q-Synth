from typing import Optional

from mqt.core import load
from mqt.qcec import verify
from mqt.qcec.pyqcec import Configuration, EquivalenceCriterion
from qiskit import QuantumCircuit, QuantumRegister
from qiskit.circuit import Gate
from qiskit.quantum_info import Clifford

from qsynth.LayoutSynthesis.CountOptimal.circuit_utils import gate_get_qubit, gate_set_qubit, gate_set_qubits
from qsynth.Utilities.coupling_graph import CouplingGraph, is_compatible_with_coupling_graph
from qsynth.Wrappers.mappingresult import QubitLocation


def get_cx_metric(circuit: QuantumCircuit, metric: str, swaps_are_free: bool = False, cz_are_two_cx: bool = False) -> int:
    """
    Returns the CNOT count or CNOT depth of the circuit.

    CY and CZ gates count as CNOT gates, since they are CNOT gates up to 1-qubit gates. All other gates are ignored.
    SWAP gates count as 3 CNOT gates, unless swaps_are_free is True. Then they are removed by relabeling the qubits
    of the subsequent gates (see remove_zero_cost_swaps), which is valid when the synthesized circuit may permute the
    qubits.

    Args:
        circuit (QuantumCircuit): The circuit to measure.
        metric (str): Either "cx-count" or "cx-depth".
        swaps_are_free (bool, optional): Whether SWAP gates are free (True) or count as 3 CNOT gates (False).
            Defaults to False.
        cz_are_two_cx (bool, optional): Whether CZ gates are decomposed as H-CX-H (Clifford) or using 2 CX gates (phase polynomial).
            Defaults to False.
    Returns:
        int: The CNOT count or CNOT depth of the circuit.
    """
    cx_circuit = QuantumCircuit(circuit.num_qubits)
    for instr in circuit.data:
        qubits = [circuit.find_bit(q).index for q in instr.qubits]
        if instr.operation.name in ["cx", "cy"]:
            cx_circuit.cx(*qubits)
        elif instr.operation.name == "cz":
            if cz_are_two_cx:
                cx_circuit.cx(qubits[0], qubits[1])
                cx_circuit.cx(qubits[0], qubits[1])
            else:
                cx_circuit.cx(qubits[0], qubits[1])

        elif instr.operation.name == "swap":
            if swaps_are_free:
                cx_circuit.swap(*qubits)
            else:
                cx_circuit.cx(qubits[0], qubits[1])
                cx_circuit.cx(qubits[1], qubits[0])
                cx_circuit.cx(qubits[0], qubits[1])
    if swaps_are_free:
        cx_circuit, _ = remove_zero_cost_swaps(cx_circuit, circuit.num_qubits)

    if metric == "cx-count":
        return cx_circuit.size()
    elif metric == "cx-depth":
        return cx_circuit.depth()
    raise ValueError(f"Unknown metric: {metric}")


def is_valid_solution(circuit: QuantumCircuit, coupling_graph: Optional[CouplingGraph], bound_metric: Optional[str],
                      bound_value: Optional[int], swaps_are_free: bool = False) -> bool:
    """
    Returns True if the circuit is a valid solution of a synthesis problem, i.e., if it is compatible with the coupling
    graph and, if a bound metric is given, its value of the bound metric is at most bound_value.

    Args:
        circuit (QuantumCircuit): The circuit to check.
        coupling_graph (Optional[CouplingGraph]): The coupling graph, or None if all qubits are connected.
        bound_metric (Optional[str]): The bound metric ("cx-count" or "cx-depth"), or None if there is no bound.
        bound_value (Optional[int]): The bound on the bound metric. Required if a bound metric is given.
        swaps_are_free (bool, optional): Whether SWAP gates are free when computing the value of the bound metric
            (see get_cx_metric). Defaults to False.
    """
    if not is_compatible_with_coupling_graph(circuit, coupling_graph):
        return False
    if bound_metric is None:
        return True
    if bound_value is None:
        raise ValueError("A bound metric requires a bound value.")
    return get_cx_metric(circuit, bound_metric, swaps_are_free) <= bound_value


def remove_zero_cost_swaps(circuit: QuantumCircuit, num_qubits: int) -> tuple[QuantumCircuit, dict[int, int]]:
    """
    Removes all swap gates from the circuit by relabeling the qubits of the subsequent gates instead, i.e., the swaps
    are moved to the end of the circuit as a final qubit permutation. This is useful when the synthesized circuit is
    allowed to permute the qubits, since the swaps then have no cost.

    The circuit may contain 1- and 2-qubit gates, but no measurements.

    Args:
        circuit (QuantumCircuit): The circuit to remove the swaps from.
        num_qubits (int): The number of qubits of the returned circuit.
    Returns:
        tuple[QuantumCircuit, dict[int, int]]: The swap-free circuit and the final mapping. The final mapping maps each
        qubit q of the input circuit to the qubit of the swap-free circuit that holds the state of qubit q at the end
        of the input circuit.
    """
    no_swaps_circuit = QuantumCircuit(num_qubits)
    # default initial mapping:
    mapping = {}
    for i in range(num_qubits):
        mapping[i] = i

    for gate in circuit:
        if gate.operation.name == "swap":
            q1 = gate_get_qubit(gate, 0)
            q2 = gate_get_qubit(gate, 1)

            tmp = mapping[q1]
            mapping[q1] = mapping[q2]
            mapping[q2] = tmp
        elif gate.operation.name == "cx":
            q1 = gate_get_qubit(gate, 0)
            q2 = gate_get_qubit(gate, 1)
            # we update the qubit in the gate:
            newq1 = mapping[q1]
            newq2 = mapping[q2]
            no_swaps_circuit.cx(newq1, newq2)
        elif len(gate.qubits) == 1:
            # we update the qubit in the gate:
            q = gate_get_qubit(gate, 0)
            newq = mapping[q]
            newgate = gate_set_qubit(gate, newq, num_qubits)
            no_swaps_circuit.append(newgate)
        else:
            # we update the qubit in the gate:
            assert len(gate.qubits) == 2
            q0 = gate_get_qubit(gate, 0)
            q1 = gate_get_qubit(gate, 1)
            newgate = gate_set_qubits(gate, mapping[q0], mapping[q1], num_qubits)
            no_swaps_circuit.append(newgate)

    return no_swaps_circuit, mapping


def replace_swaps_with_3cx(circuit: QuantumCircuit):
    swap_free_circuit = QuantumCircuit(circuit.qubits, circuit.clbits)
    for instr in circuit.data:
        if instr.operation.name == "swap":
            q0, q1 = instr.qubits
            swap_free_circuit.cx(q0, q1)
            swap_free_circuit.cx(q1, q0)
            swap_free_circuit.cx(q0, q1)
        else:
            swap_free_circuit.append(instr.operation, instr.qubits, instr.clbits)
    return swap_free_circuit


def get_depth_swaps_as_3cx(circuit: QuantumCircuit):
    swap_free_circuit = replace_swaps_with_3cx(circuit)
    return swap_free_circuit.depth()


# def get_cx_depth_swaps_as_3cx(circuit: QuantumCircuit) -> int:
#     swap_free_circuit = replace_swaps_with_3cx(circuit)
#     return get_cx_depth_without_swaps(swap_free_circuit)


def get_1q_gate_count(circuit: QuantumCircuit) -> int:
    one_q_gate_count = circuit.size(
        lambda instr: isinstance(instr.operation, Gate)
        and instr.operation.num_qubits == 1
    )
    return one_q_gate_count


def get_swap_count(circuit: QuantumCircuit) -> int:
    return circuit.count_ops().get("swap", 0)


def get_rz_count(circuit: QuantumCircuit) -> int:

    '''
    Returns the equivalent number of Z-basis single-qubit gates
    required to implement the given circuit.
    CZ gates count as 3 S/Sdg -gates, according to their decomposition.
    '''

    counts = circuit.count_ops()
    total_count = 0
    total_count += counts.get("rz", 0)
    total_count += counts.get("z", 0)
    total_count += counts.get("t", 0)
    total_count += counts.get("tdg", 0)
    total_count += counts.get("s", 0)
    total_count += counts.get("sdg", 0)
    total_count += counts.get("cz", 0) * 3

    return total_count


def get_used_qubits(circuit: QuantumCircuit) -> set[int]:
    """
    Returns a set of all qubits used as input to a gate in the given circuit.
    """
    used_qubits = set()
    for gate in circuit.data:
        if gate.name == "barrier":
            continue
        indices = [ circuit.find_bit(q).index for q in gate.qubits ]
        for index in indices:
            used_qubits.add(index)
    return used_qubits


def add_trailing_swaps(circuit: QuantumCircuit, final_mapping: dict[int, int]):
    """
    Append the minimal number of SWAP gates to the input circuit changing the final mapping of qubit indices to
    a 1:1 mapping. The circuit is mutated, the mapping is not.
    """
    swaps = []
    mapping = final_mapping.copy()
    for i in range(circuit.num_qubits):
        while mapping[i] != i:
            j = mapping[i]
            mapping[i] = mapping[j]
            mapping[j] = j
            swaps.append((i, j))
    for i, j in reversed(swaps):
        circuit.swap(i, j)


def are_equivalent_clifford_circuits(org_circuit: QuantumCircuit,
                                     opt_circuit: QuantumCircuit,
                                     qubit_mapping: dict[int, int]) -> bool:
    """
    Assumes both input circuits are Clifford circuits. Returns whether their Clifford matrices are equal while
    considering the given qubit map from qubits in org_circuit to qubits in opt_circuit.
    """
    opt_circuit_copy = opt_circuit.copy()
    add_trailing_swaps(opt_circuit_copy, qubit_mapping)
    org_clifford_matrix = Clifford(org_circuit)
    opt_clifford_matrix = Clifford(opt_circuit_copy)
    return org_clifford_matrix == opt_clifford_matrix


def are_equivalent_arbitrary_circuits(org_circuit: QuantumCircuit,
                                      opt_circuit: QuantumCircuit,
                                      final_mapping: dict[int, int],
                                      initial_mapping: dict[int, int] = None) -> bool:
    """
    Returns whether opt_circuit implements the same unitary as org_circuit up to global phase, while considering
    the given initial and final mappings from qubits in org_circuit to qubits in opt_circuit. Without an initial
    mapping, qubit i of org_circuit starts on qubit i of opt_circuit. The other used qubits of opt_circuit are ancillas,
    which must end up in their starting state.
    Equivalence is checked with QCEC. Only its alternating checker runs, which is exact and deterministic.
    Raises:
        ValueError: if a mapping is not a 1:1 map from all qubits in org_circuit to qubits in opt_circuit.
        RuntimeError: if QCEC cannot decide equivalence.
    """
    num_logical_qubits = org_circuit.num_qubits
    if initial_mapping is None:
        initial_mapping = {i: i for i in range(num_logical_qubits)}
    for mapping in (initial_mapping, final_mapping):
        if (sorted(mapping) != list(range(num_logical_qubits)) or len(set(mapping.values())) != len(mapping)
                or not all(0 <= q < opt_circuit.num_qubits for q in mapping.values())):
            raise ValueError(f"Qubit mapping {mapping} is not a 1:1 map from all qubits in the original circuit to "
                             f"qubits in the optimized circuit")

    org_circuit = _strip_classical_registers(org_circuit)
    opt_circuit = _strip_classical_registers(opt_circuit)

    # Relabel opt_circuit so that logical qubit i starts on qubit i, followed by the ancillas. Unused qubits that are
    # not mapped are removed.
    physical_to_relabeled = {physical: logical for logical, physical in initial_mapping.items()}
    used_qubits = get_used_qubits(opt_circuit) | set(final_mapping.values())
    for qubit in sorted(used_qubits - set(physical_to_relabeled)):
        physical_to_relabeled[qubit] = len(physical_to_relabeled)
    num_qubits = len(physical_to_relabeled)
    opt_circuit = get_relabeled_quantum_circuit(opt_circuit, physical_to_relabeled)

    # Move logical qubit i to qubit i at the end, and the ancillas to the remaining qubits in any order
    output_mapping = {logical: physical_to_relabeled[physical] for logical, physical in final_mapping.items()}
    ancilla_outputs = sorted(set(range(num_qubits)) - set(output_mapping.values()))
    output_mapping.update(zip(range(num_logical_qubits, num_qubits), ancilla_outputs))
    add_trailing_swaps(opt_circuit, output_mapping)

    # Both circuits act on the logical qubits followed by the ancillas, which org_circuit leaves idle
    extended_org_circuit = QuantumCircuit(num_qubits)
    extended_org_circuit.compose(org_circuit, qubits=range(num_logical_qubits), inplace=True)

    configuration = get_deterministic_exact_qcec_configuration()

    equivalence = verify(extended_org_circuit, opt_circuit, configuration=configuration).equivalence

    if equivalence == EquivalenceCriterion.not_equivalent:
        return False
    if equivalence not in (EquivalenceCriterion.equivalent,
                           EquivalenceCriterion.equivalent_up_to_global_phase):
        raise RuntimeError(f"QCEC could not decide equivalence of the circuits, its result was {equivalence}")
    return True



def get_global_index_mapping(org_circuit: QuantumCircuit,
                             opt_circuit: QuantumCircuit,
                             mapping: dict[QubitLocation, QubitLocation]) -> dict[int, int]:
    """
    Converts a mapping from QubitLocations of org_circuit to QubitLocations of opt_circuit into a mapping between the
    global qubit indices of the two circuits. Entries whose key lies in a register that org_circuit does not have
    (such as the AncillaRegister added by RegisterSupport) describe ancillas and are left out.
    Raises:
        ValueError: if a mapping refers to a qubit location that does not exist.
    """
    num_org_registers = len(org_circuit.qregs)
    return {
        get_global_qubit_index(org_circuit, org_location): get_global_qubit_index(opt_circuit, opt_location)
        for org_location, opt_location in mapping.items()
        if org_location.register < num_org_registers
    }


def get_global_qubit_index(circuit: QuantumCircuit, location: QubitLocation) -> int:
    """
    Returns the global index in circuit of the qubit at the given QubitLocation.
    Raises:
        ValueError: if circuit has no qubit at that location.
    """
    if not (0 <= location.register < len(circuit.qregs) and 0 <= location.index < circuit.qregs[location.register].size):
        raise ValueError(f"{location} is not a qubit location of a circuit with registers {circuit.qregs}")
    return circuit.find_bit(circuit.qregs[location.register][location.index]).index


def get_relabeled_quantum_circuit(circuit, initial_mapping):
    """
    Relabels all gates according to the initial mapping dictionary. Assumes the initial mapping contains a mapping for
    every used qubit in the circuit. The relabeled circuit will only include the qubits present in the initial_mapping.
    """
    number_of_used_qubits = len(initial_mapping)
    relabeled_circuit = QuantumCircuit(QuantumRegister(number_of_used_qubits), *circuit.cregs)
    for instr in circuit.data:
        if instr.operation.name == "barrier":
            relabeled_circuit.barrier()
            continue
        qubits = [circuit.find_bit(q).index for q in instr.qubits]
        classical_bits = [circuit.find_bit(c).index for c in instr.clbits]
        relabeled_qubits = [initial_mapping[q] for q in qubits]
        relabeled_circuit.append(instr.operation, relabeled_qubits, classical_bits)
    return relabeled_circuit


def _strip_classical_registers(circuit: QuantumCircuit) -> QuantumCircuit:
    """
    Returns a new circuit with all classical registers and bits removed,
    keeping only the quantum registers and gates intact.
    """
    # Build a new circuit with only the quantum registers
    new_circuit = QuantumCircuit(*circuit.qregs)
    for instruction in circuit.data:
        # Skip any instruction that references classical bits (e.g. measure, if_else)
        if instruction.clbits:
            continue
        new_circuit.append(instruction)
    return new_circuit



def get_deterministic_exact_qcec_configuration():
    configuration = Configuration()
    configuration.execution.run_alternating_checker = True
    configuration.execution.run_construction_checker = False
    configuration.execution.run_simulation_checker = False
    configuration.execution.run_zx_checker = False
    configuration.execution.parallel = False
    return configuration
