from abc import ABC, abstractmethod
from typing import Optional

from qiskit import QuantumCircuit

from qsynth.Utilities.coupling_graph import CouplingGraph
from qsynth.Utilities.result import MappingResult


class CircuitSynthesisMethod(ABC):
    """
    Interface for algorithms that optimize a quantum circuit restricted to a specific gate set,
    optionally respecting a coupling graph.

    This interface is the extension point for plugging synthesizers into `PeepholeSynthesizer`,
    which slices an arbitrary circuit into subcircuits matching a circuit_synthesis_method's gate set,
    optimizes each slice individually, and recomposes the results. `gate_set_includes` and
    `get_circuit_hardness` exist specifically to support that slicing and scheduling.

    Implementations are expected to be configured once via `__init__` and then reused across
    multiple calls to `run` with different circuits, coupling graphs, or timeouts.

    Attributes:
        output_qubit_permute (bool): Whether the circuit_synthesis_method is allowed to return a circuit with a
            permuted final qubit mapping, as set during initialization.
    """

    def __init__(self, output_qubit_permute: bool):
        """
        Args:
            output_qubit_permute (bool): If True, allows the synthesized circuit to have a
                permuted final qubit mapping. If False, the final mapping is the identity.
        """
        self.output_qubit_permute = output_qubit_permute

    @abstractmethod
    def run(
            self,
            circuit: QuantumCircuit,
            coupling_graph: Optional[CouplingGraph],
            timeout: Optional[int | float],
            bound_value: Optional[int]
    ) -> MappingResult:
        """
        Perform circuit synthesis on the given circuit, using the configuration set at
        initialization.

        Args:
            circuit (QuantumCircuit): The input quantum circuit to be synthesized.
            coupling_graph (Optional[CouplingGraph], optional): The coupling graph representing the
                connectivity of the quantum hardware. If provided, the synthesized circuit will be
                compatible with this graph.
            timeout (Optional[int | float], optional): The maximum time (in seconds) allowed for
                the synthesis process. If None, the synthesis runs without an enforced timeout,
                where supported by the implementation.
            bound_value (Optional[int], optional): Upper bound on the configured bound metric of the optimized circuit.
        Returns:
            MappingResult: The result of the circuit synthesis, including the synthesized
            circuit and final mapping.
        Raises:
            ValueError: If the input circuit contains unsupported gates, if timeout=None where
                unsupported by the implementation, or if the configured parameters are invalid or
                incompatible.
        """
        pass

    @abstractmethod
    def gate_set_includes(self, gate) -> bool:
        """
        Given a gate, returns True if the circuit_synthesis_method supports it, else False. The gate must have `name` and `params` attributes.
        """
        pass

    @abstractmethod
    def get_circuit_hardness(self, circuit: QuantumCircuit) -> tuple[int, ...]:
        """
        Given a circuit, returns a tuple for comparing the hardness of optimizing the circuit with this circuit_synthesis_method
        relative to other circuits. The entries of tuples are compared lexicographically in python.
        Assumes that higher numbers are harder.
        """
        pass