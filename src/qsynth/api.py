# Helper functions for coupling graphs and equivalence checking that are exposed in the public API.
from qsynth.LayoutSynthesis.CountOptimal.architecture import platform
from qsynth.Utilities.circuit_utils import are_equivalent_clifford_circuits, \
    are_equivalent_arbitrary_circuits, get_global_index_mapping
from qsynth.Wrappers.mappingresult import ExtendedMappingResult
from qsynth.Utilities.coupling_graph import CouplingGraph
from qsynth.Utilities.gate_sets import is_clifford_circuit
from qsynth.Utilities.result import MappingResult
from qiskit.circuit.quantumcircuit import QuantumCircuit


def get_coupling_graph(
        platform_name: str,
        bidirectional: bool = True
) -> CouplingGraph:
    """
    Return a coupling graph based on the specified platform.
    Parameters:
        platform (str): The name of the platform from which to retrieve the coupling graph.
        bidirectional (bool, optional): If True, the coupling graph is made bidirectional, otherwise it is unidirectional. Defaults to True.

    Returns:
        list[list[int]]: The resulting coupling graph retrieved from the platform.

    Raises:
        ValueError: If `platform` is not a known platform.
    """
    coupling_graph = platform(
        platform=platform_name,
        bidirectional=bidirectional,
        coupling_graph=None
    )[1]
    return coupling_graph


def make_bidirectional_graph(coupling_graph: CouplingGraph) -> CouplingGraph:
    """
    Takes a coupling graph as input and returns its bidirectional equivalent.
    """
    # Remove duplicates while preserving order
    bidirectional_graph = list(dict.fromkeys((x,y) for x,y in coupling_graph))
    # Add reverse direction
    bidirectional_graph += [(y, x) for x, y in bidirectional_graph if (y, x) not in bidirectional_graph]
    return sorted([x,y] for x,y in bidirectional_graph)


def is_equivalent(
        org_circuit: QuantumCircuit,
        result: MappingResult | ExtendedMappingResult
) -> bool:
    """
    Returns whether org_circuit is equivalent to result.circuit as unitaries up to global phase, while considering the
    result's initial and final mappings from qubits in org_circuit to qubits in result.circuit. Other used qubits of
    result.circuit are ancillas, which must end up in their starting state.

    The mappings of a MappingResult are between global qubit indices, and must map exactly the qubits of org_circuit.
    Those of an ExtendedMappingResult are between QubitLocations (register index, index within register), and are
    converted to global qubit indices. Their entries for a register that org_circuit does not have (such as the
    AncillaRegister added by RegisterSupport) describe ancillas and are left out.

    If both circuits are Clifford circuits of the same width and the initial mapping is the identity, their Clifford
    tableaus are compared. Otherwise, the check uses QCEC.

    Args:
        org_circuit (QuantumCircuit): The original circuit.
        result (MappingResult | ExtendedMappingResult): The synthesis result, whose circuit is checked.
    Returns:
        bool: True if org_circuit is equivalent to result.circuit (qubit mappings considered), False otherwise.
    Raises:
        TypeError: if result is not a MappingResult or an ExtendedMappingResult.
        ValueError: if a mapping refers to a qubit location that does not exist, or is not a 1:1 map from all qubits
            in org_circuit to qubits in result.circuit.
        RuntimeError: if QCEC cannot decide equivalence.
    """
    match result:
        case ExtendedMappingResult():
            opt_circuit = result.circuit
            initial_mapping = get_global_index_mapping(org_circuit, opt_circuit, result.initial_mapping)
            final_mapping = get_global_index_mapping(org_circuit, opt_circuit, result.final_mapping)
        case MappingResult():
            opt_circuit = result.circuit
            initial_mapping = result.initial_mapping
            final_mapping = result.final_mapping
        case _:
            raise TypeError(f"Expected a MappingResult or an ExtendedMappingResult, got {type(result).__name__}")

    initial_mapping_is_identity = all(initial_mapping.get(i) == i for i in range(org_circuit.num_qubits))
    if (initial_mapping_is_identity and org_circuit.num_qubits == opt_circuit.num_qubits
            and is_clifford_circuit(org_circuit) and is_clifford_circuit(opt_circuit)):
        return are_equivalent_clifford_circuits(org_circuit, opt_circuit, final_mapping)
    return are_equivalent_arbitrary_circuits(org_circuit, opt_circuit, final_mapping, initial_mapping)
