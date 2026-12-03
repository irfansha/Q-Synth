from typing import Optional

from qiskit import QuantumCircuit

from qsynth.PeepholeSlicing.circuit_utils import project_circuit, project_coupling_graph
from qsynth.Synthesizers.interfaces.circuit_synthesis_method import CircuitSynthesisMethod
from qsynth.Utilities.circuit_utils import get_used_qubits
from qsynth.Utilities.coupling_graph import CouplingGraph
from qsynth.Utilities.result import MappingResult


class UnusedQubitsDisabled(CircuitSynthesisMethod):
    def __init__(self, circuit_synthesis_method: CircuitSynthesisMethod):
        super().__init__(circuit_synthesis_method.output_qubit_permute)
        self.circuit_synthesis_method = circuit_synthesis_method

    def run(self, circuit: QuantumCircuit, coupling_graph: Optional[CouplingGraph] = None,
            timeout: Optional[int | float] = 600, bound_value: Optional[int] = None) -> MappingResult:
        """
        Projects the circuit and coupling graph to disable unused qubits before calling the run method of the
        circuit_synthesis_method given at construction time.

        Args:
            circuit (QuantumCircuit): The input quantum circuit to be optimized.
            coupling_graph (Optional[CouplingGraph]): The coupling graph representing the
                connectivity of the quantum hardware. If provided, the optimized circuit will be
                compatible with this graph. Defaults to None.
            timeout (Optional[int | float], optional): The maximum time (in seconds) allowed for
                the optimization process, forwarded unchanged to the wrapped circuit_synthesis_method.
                Defaults to 600 seconds.
            bound_value (Optional[int], optional): Upper bound on the configured metric of the inner
                circuit_synthesis_method. Forwarded unchanged.
        Returns:
            MappingResult: The result of the optimization, including the optimized circuit and final mapping.
        Raises:
            ValueError: If the provided arguments are invalid or incompatible.
        """
        projection_map = {old_index: new_index
                          for new_index, old_index
                          in enumerate(sorted(get_used_qubits(circuit)))}
        projected_circuit = project_circuit(circuit, projection_map, len(projection_map))
        projected_coupling_graph = project_coupling_graph(coupling_graph, projection_map) if coupling_graph is not None else None

        result = self.circuit_synthesis_method.run(
            projected_circuit,
            projected_coupling_graph,
            timeout,
            bound_value
        )

        reverse_projection_map = {new_index: old_index for old_index, new_index in projection_map.items()}
        result.circuit = project_circuit(result.circuit, reverse_projection_map, circuit.num_qubits)
        result.initial_mapping = {reverse_projection_map.get(k, k): reverse_projection_map.get(v, v)
                                  for k, v in result.initial_mapping.items()}
        result.final_mapping = {reverse_projection_map.get(k, k): reverse_projection_map.get(v, v)
                                for k, v in result.final_mapping.items()}
        for i in range(circuit.num_qubits):
            result.initial_mapping.setdefault(i, i)
            result.final_mapping.setdefault(i, i)
        return result

    def gate_set_includes(self, gate) -> bool:
        """
        Call is propagated to the circuit synthesis method.
        """
        return self.circuit_synthesis_method.gate_set_includes(gate)

    def get_circuit_hardness(self, circuit: QuantumCircuit) -> tuple:
        """
        Call is propagated to the circuit synthesis method.
        """
        return self.circuit_synthesis_method.get_circuit_hardness(circuit)

