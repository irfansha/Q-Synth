from abc import abstractmethod
from typing import Optional

from qiskit import QuantumCircuit

from qsynth.Synthesizers.interfaces.circuit_synthesis_method import CircuitSynthesisMethod
from qsynth.Utilities.circuit_utils import get_used_qubits, is_valid_solution
from qsynth.Utilities.coupling_graph import CouplingGraph
from qsynth.Utilities.gate_sets import has_composite_gates
from qsynth.Utilities.print_utils import print_org_circuit, print_optimization_complete, print_result_and_stats, \
    print_no_plan_found
from qsynth.Utilities.result import MappingResult


class CnotMetricSynthesizer(CircuitSynthesisMethod):
    """
    Base class for synthesizers that minimize the CNOT count ("cx-count") or CNOT depth ("cx-depth") of a circuit,
    optionally while bounding the other of the two metrics (the bound metric).

    Subclasses implement the synthesis itself in `_synthesize`. This class implements the shared parts of `run`:
    resolving the bound, handling the case that no plan is found, and returning the input circuit if the synthesized
    circuit is not better.

    The configuration (`_config`) must provide `metric`, `bound_metric`, `output_qubit_permute`, `verbose` and
    `validate_timeout(timeout)`.
    """

    def __init__(self, config):
        self._config = config
        super().__init__(config.output_qubit_permute)

    def run(self, circuit: QuantumCircuit, coupling_graph: Optional[CouplingGraph] = None,
            timeout: Optional[int | float] = 600, bound_value: Optional[int] = None) -> MappingResult:
        """
        Synthesize the given circuit, using the configuration set at initialization.

        Args:
            circuit (QuantumCircuit): The input quantum circuit to be optimized. It may only contain gates that
                `gate_set_includes` accepts.
            coupling_graph (Optional[CouplingGraph], optional): The coupling graph representing the connectivity of
                the quantum hardware. If provided, the optimized circuit will be compatible with this graph.
                Defaults to None.
            timeout (Optional[int | float], optional): The maximum time (in seconds) allowed for the optimization
                process. If None, the synthesis runs without an enforced timeout, if supported by the configuration;
                otherwise a ValueError is raised. Defaults to 600 seconds.
            bound_value (Optional[int], optional): Upper bound on the configured bound metric (CNOT count or CNOT
                depth) of the optimized circuit. Requires a bound metric to be set at initialization. If None, the
                bound is the value of the bound metric in the input circuit. SWAP gates count as 3 CNOTs.
                Defaults to None.
        Returns:
            MappingResult: The result of the optimization, including the optimized circuit and final mapping. If no
                circuit satisfying the bound (and the coupling graph) is found, the input circuit is returned with
                `no_plan_found=True`, and with `timed_out=True` if the timeout was reached before finding one.
        Raises:
            ValueError: If the input circuit contains unsupported gates, if timeout=None is given for a configuration
                that cannot run without a timeout, or if the provided arguments are invalid or incompatible.
        """
        self._validate_input(circuit, coupling_graph)
        self._config.validate_timeout(timeout)
        bound_value = self._resolve_bound_value(circuit, bound_value)

        print_org_circuit(circuit, self._config.verbose)

        result = self._synthesize(circuit, coupling_graph, timeout, bound_value)

        if result.no_plan_found:
            print_no_plan_found(self._config.verbose)
            return MappingResult(circuit=circuit, timed_out=result.timed_out, no_plan_found=True)

        print_optimization_complete(self._config.verbose)

        # Return the input circuit if it is a solution and the synthesized circuit is not better
        input_is_solution = is_valid_solution(circuit, coupling_graph, self._config.bound_metric, bound_value)
        input_has_composites = has_composite_gates(circuit)
        input_quality = self.get_circuit_quality(circuit)
        output_quality = self.get_circuit_quality(result.circuit)


        # Decide, whether to return input circuit or synthesized variant
        # If input is not a valid solution, return output
        if not input_is_solution:
            pass

        # If input is strictly better, keep input
        elif input_quality < output_quality:
            result = MappingResult(circuit=circuit, timed_out=result.timed_out)

        # If quality is same, but input has no composites, keep input
        elif (input_quality == output_quality) and not input_has_composites:
            result = MappingResult(circuit=circuit, timed_out=result.timed_out)


        # Print and return the optimized result
        print_result_and_stats(circuit, result, self._config.verbose)
        return result

    @abstractmethod
    def _validate_input(self, circuit: QuantumCircuit, coupling_graph: Optional[CouplingGraph]):
        """
        Raises a ValueError if the circuit (or its combination with the coupling graph) is not supported.
        """
        pass

    @abstractmethod
    def _synthesize(self, circuit: QuantumCircuit, coupling_graph: Optional[CouplingGraph],
                    timeout: Optional[int | float], bound_value: Optional[int]) -> MappingResult:
        """
        Synthesizes the circuit. bound_value is the bound on the configured bound metric (None if no bound metric is
        configured). If no circuit satisfying the bound (and the coupling graph) is found, the input circuit must be
        returned with no_plan_found=True (and timed_out=True if the timeout was reached before finding one).
        """
        pass

    @abstractmethod
    def get_circuit_quality(self, circuit: QuantumCircuit) -> tuple:
        """
        Returns a tuple for comparing synthesized circuits lexicographically, where lower is better. The first entry
        is the configured metric.
        """
        pass

    @abstractmethod
    def _get_cx_metric(self, circuit: QuantumCircuit, metric: str, swaps_are_free: bool) -> int:
        pass

    def get_circuit_hardness(self, circuit: QuantumCircuit) -> tuple:
        """
        Returns the hardness of the circuit as a tuple to be compared lexicographically.
        The first entry is the number of used qubits. The second and third entry are
        cx-count/cx-depth, with cx-depth first if it is the metric or if a bound metric is configured. If
        output_qubit_permute is True, swaps are free when computing cx-count and -depth.
        """
        swaps_are_free = self._config.output_qubit_permute
        cx_count = self._get_cx_metric(circuit, "cx-count", swaps_are_free)
        cx_depth = self._get_cx_metric(circuit, "cx-depth", swaps_are_free)
        if self._config.bound_metric is not None or self._config.metric == "cx-depth":
            return len(get_used_qubits(circuit)), cx_depth, cx_count
        return len(get_used_qubits(circuit)), cx_count, cx_depth

    def get_bound_metric_value(self, circuit: QuantumCircuit) -> int:
        """
        Returns the value of the configured bound metric in the circuit, where SWAP gates count as 3 CNOTs.
        """
        return self._get_cx_metric(circuit, self._config.bound_metric, swaps_are_free=False)

    def _resolve_bound_value(self, circuit: QuantumCircuit, bound_value: Optional[int]) -> Optional[int]:
        """
        Validates the bound_value given to `run` and returns the bound to use for the synthesis: None if no bound
        metric is configured, the value of the bound metric in the input circuit if bound_value is None, and
        bound_value otherwise.
        """
        if bound_value is not None:
            if self._config.bound_metric is None:
                raise ValueError("bound_value requires a bound_metric to be set at initialization.")
            if isinstance(bound_value, bool) or not isinstance(bound_value, int):
                raise ValueError(f"bound_value must be an integer, got {bound_value!r}.")
            if bound_value < 0:
                raise ValueError(f"bound_value must be non-negative, got {bound_value}.")
            return bound_value
        if self._config.bound_metric is None:
            return None
        return self.get_bound_metric_value(circuit)
