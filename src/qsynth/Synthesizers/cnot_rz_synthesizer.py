from typing import Optional

from qiskit import QuantumCircuit

from qsynth.Utilities.gate_sets import is_cnot_rz_cz_circuit
from qsynth.ReachabilitySolver.encodings.cnot_rz_synthesis.cnot_rz_synthesis_reachability import \
    optimize_cnot_rz_circuit_with_reachability_encoding
from qsynth.Synthesizers.cnot_metric_synthesizer import CnotMetricSynthesizer
from qsynth.Synthesizers.configs.cnot_rz_synthesis_config import CnotRzSynthesisConfig
from qsynth.Utilities.circuit_utils import get_cx_metric, get_rz_count
from qsynth.Utilities.coupling_graph import CouplingGraph, is_compatible_with_coupling_graph
from qsynth.Utilities.result import MappingResult


class CnotRzSynthesizer(CnotMetricSynthesizer):
    """
    Synthesizer for CNOT (count/depth) optimization of quantum circuits containing only
    {CNOT, SWAP, Rz, Z, T, S, Tdg, Sdg} gates.

    The circuit_synthesis_method is configured once via `__init__` and can then be reused across multiple
    calls to `run` with different circuits, coupling graphs, timeouts, or bound values. Unless the search
    strategy is "forward", the input circuit passed to `run` must be compatible with the coupling graph.
    """

    _config: CnotRzSynthesisConfig

    def __init__(
            self,
            metric: str = "cx-depth",
            bound_metric: Optional[str] = None,
            output_qubit_permute: bool = False,
            search_strategy: str = "forward",
            solver: str = "cd30",
            intermediate_files_path: str = "./intermediate_files",
            verbose: int = -1
    ):
        """
        Configure a CNOT+Rz circuit_synthesis_method.

        Args:
            metric (str, optional): The optimization metric to use. Options are "cx-depth" (depth
                of CNOT gates) and "cx-count" (number of CNOT gates). Defaults to "cx-depth".
            bound_metric (Optional[str], optional): If specified, the optimization will be bounded
                by this metric. For instance, bounding "cx-count" while optimizing for "cx-depth"
                will return a circuit with the minimal CNOT depth among the circuits with at most
                `bound_value` CNOTs (see `run`; by default, the CNOT count of the input circuit).
                Options are "cx-count" and "cx-depth". Defaults to None.
            output_qubit_permute (bool, optional): If True, allows final qubit permutation in the
                output circuit. Defaults to False.
            search_strategy (str, optional): The optimization strategy to use. Options are
                "forward", "backward", "binary", and "maxsat". Defaults to "forward".
            solver (str, optional): The PySAT solver to use for optimization. Defaults to "cd30".
            intermediate_files_path (str, optional): The path in which to place intermediate files.
                Defaults to "./intermediate_files".
            verbose (int, optional): The verbosity level for logging. -1 for silent. Higher values
                produce more detailed output. Defaults to -1.
        Notes:
            - If `output_qubit_permute` is enabled, zero-cost swaps are removed from the optimized
              circuit produced by `run`.
        """
        super().__init__(CnotRzSynthesisConfig(
            metric=metric,
            bound_metric=bound_metric,
            output_qubit_permute=output_qubit_permute,
            search_strategy=search_strategy,
            solver=solver,
            intermediate_files_path=intermediate_files_path,
            verbose=verbose,
        ))

    def _validate_input(self, circuit: QuantumCircuit, coupling_graph: Optional[CouplingGraph]):
        if not is_cnot_rz_cz_circuit(circuit):
            raise ValueError("The input circuit may only contain CNOT, Rz or CZ gates: {CNOT, SWAP, Rz, CZ, Z, T, S, Tdg, Sdg}.")

        if not is_compatible_with_coupling_graph(circuit, coupling_graph) and self._config.search_strategy != "forward":
            raise ValueError(f"The input circuit must be compatible with the provided coupling graph when using search "
                             f"strategy {self._config.search_strategy}. Use 'forward' strategy instead.")

    def _synthesize(self, circuit: QuantumCircuit, coupling_graph: Optional[CouplingGraph],
                    timeout: Optional[int | float], bound_value: Optional[int]) -> MappingResult:
        return optimize_cnot_rz_circuit_with_reachability_encoding(
            circuit=circuit,
            coupling_graph=coupling_graph,
            qubit_permutation=self._config.output_qubit_permute,
            metric=self._config.metric,
            strategy=self._config.search_strategy,
            pysat_solver=self._config.solver,
            timeout=timeout,
            intermediate_files_path=self._config.intermediate_files_path,
            bound_metric=self._config.bound_metric,
            bound_value=bound_value,
        )

    def _get_cx_metric(self, circuit: QuantumCircuit, metric: str, swaps_are_free: bool):
        return get_cx_metric(
            circuit=circuit,
            metric=metric,
            swaps_are_free=swaps_are_free,
            cz_are_two_cx=True
        )

    def gate_set_includes(self, gate) -> bool:
        """
        Returns True iff gate.name is "cx", "swap", "rz", "z", "s", "sdg", "t", "tdg" or "cz".
        """
        return gate.name in ["cx", "swap", "rz", "z", "s", "sdg", "t", "tdg", "cz"]

    def get_circuit_quality(self, circuit: QuantumCircuit) -> tuple:
        cx_count = get_cx_metric(circuit, "cx-count", swaps_are_free=False, cz_are_two_cx=True)
        cx_depth = get_cx_metric(circuit, "cx-depth", swaps_are_free=False, cz_are_two_cx=True)
        rz_count = get_rz_count(circuit)

        if self._config.metric == "cx-count":
            return cx_count, rz_count, cx_depth
        else: #self._config.metric == "cx-depth"
            return cx_depth, rz_count, cx_count
