from typing import Optional

from qiskit import QuantumCircuit

CouplingGraph = list[list[int]]



def is_compatible_with_coupling_graph(circuit: QuantumCircuit, coupling_graph: Optional[CouplingGraph]) -> bool:
    """
    Returns whether every two-qubit gate of the circuit acts on a pair of qubits that is an edge of the coupling graph.
    Edges are directed, so a gate on qubits (q0, q1) requires the edge [q0, q1].

    Args:
        circuit (QuantumCircuit): The circuit to check.
        coupling_graph (Optional[CouplingGraph]): The coupling graph as a list of edges [q0, q1] between global qubit
            indices. If None, every circuit is compatible.
    Returns:
        bool: True if coupling_graph is None or the circuit is compatible with it, False otherwise.
    """
    if coupling_graph is None:
        return True
    for instr in circuit.data:
        if len(instr.qubits) != 2:
            continue
        q0, q1 = (circuit.find_bit(q).index for q in instr.qubits)
        if [q0, q1] not in coupling_graph:
            return False
    return True