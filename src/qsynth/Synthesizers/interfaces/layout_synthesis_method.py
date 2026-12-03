from abc import ABC, abstractmethod
from typing import Optional

from qiskit import QuantumCircuit

from qsynth.Utilities.coupling_graph import CouplingGraph
from qsynth.Utilities.result import MappingResult


class LayoutSynthesisMethod(ABC):
    """
    Interface for algorithms that map a logical quantum circuit onto a coupling graph representing
    a physical quantum platform, by inserting SWAP gates (and optionally bridge gates) as needed
    so the resulting circuit is compatible with the graph's connectivity.

    This interface is the extension point for plugging alternative layout algorithms into higher-level
    synthesizers (e.g. SubarchitectureSynthesizer that partitions a coupling graph into subarchitectures).

    Implementations are expected to be configured once via `__init__` and then reused across
    multiple calls to `run` with different circuits, coupling graphs, or timeouts.

    Attributes:
        allow_ancillary_qubits (bool): Whether the method may use ancillary qubits (physical qubits that
            do not hold a logical qubit of the circuit), as set during initialization.
    """

    def __init__(self, allow_ancillary_qubits: bool):
        """
        Args:
            allow_ancillary_qubits (bool): If True, the method may use ancillary qubits.
        """
        self.allow_ancillary_qubits = allow_ancillary_qubits

    @abstractmethod
    def run(self, circuit: QuantumCircuit, coupling_graph: CouplingGraph, timeout: Optional[int | float], initial_mapping: Optional[dict[int, int]] = None) -> MappingResult:
        """
        Map the given circuit onto the given coupling graph, using the configuration set at initialization.

        Args:
            circuit (QuantumCircuit): The input quantum circuit to be synthesized.
            coupling_graph (CouplingGraph): The coupling graph representing the connectivity of the quantum hardware.
            timeout (Optional[int | float], optional): The maximum time (in seconds) allowed for
                the synthesis process. If None, the synthesis runs without an enforced timeout,
                where supported by the implementation. Defaults to 600.
            initial_mapping (Optional[dict[int, int]], optional): The initial mapping between logical
                and physical qubits. Defaults to None.
        Returns:
            MappingResult: The result of the layout synthesis, including the synthesized
            circuit, initial mapping, and final mapping.
        Raises:
            ValueError: If the parameters are invalid or incompatible, including timeout=None
                where unsupported by the implementation.
        """
        pass

    @abstractmethod
    def get_circuit_cost(self, circuit: QuantumCircuit) -> tuple[int, ...]:
        """
        Return a sortable key for ranking a result circuit produced by this method's `run`,
        where lower is better and keys are compared lexicographically.

        Only meaningful for mapped results produced by this same method instance; comparing keys
        from two different LayoutSynthesisMethod configurations is undefined.
        """
