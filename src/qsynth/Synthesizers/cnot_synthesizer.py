from typing import Optional

from qiskit import QuantumCircuit

from qsynth.CnotSynthesis.cnot_synthesis import cnot_optimization as cnot_optimization_planning
from qsynth.CnotSynthesis.cnot_synthesis_sat_qbf import cnot_optimization as cnot_optimization_sat_qbf
from qsynth.Utilities.gate_sets import is_cnot_circuit
from qsynth.ReachabilitySolver.encodings.cnot_synthesis.cnot_synthesis_reachability import \
    optimize_cnot_circuit_with_reachability_encoding
from qsynth.Synthesizers.cnot_metric_synthesizer import CnotMetricSynthesizer
from qsynth.Synthesizers.configs.cnot_synthesis_config import CnotSynthesisConfig
from qsynth.Utilities.circuit_utils import get_cx_metric
from qsynth.Utilities.coupling_graph import CouplingGraph
from qsynth.Utilities.get_search_strategy import get_forward_search_strategy
from qsynth.Utilities.result import MappingResult


class CnotSynthesizer(CnotMetricSynthesizer):
    """
    Synthesizer for CNOT (count/depth) optimization of quantum circuits consisting only of CNOT
    and SWAP gates.

    The circuit_synthesis_method is configured once via `__init__` and can then be reused across multiple
    calls to `run` with different circuits, coupling graphs, timeouts, or bound values. Running without
    a timeout (`timeout=None`) is only supported for `model='sat'`.
    """

    _config: CnotSynthesisConfig

    def __init__(
            self,
            metric: str = "cx-depth",
            bound_metric: Optional[str] = None,
            output_qubit_permute: bool = False,
            search_strategy: str = "forward",
            model: str = "sat",
            solver: Optional[str] = None,
            intermediate_files_path: str = "./intermediate_files",
            verbose: int = -1,
    ):
        """
        Configure a CNOT circuit_synthesis_method.

        Args:
            metric (str, optional): The optimization metric to use. Options are "cx-depth" (depth
                of CNOT gates) and "cx-count" (number of CNOT gates). Defaults to "cx-depth".
            bound_metric (Optional[str], optional): If specified, the optimization will be bounded
                by this metric. For instance bounding "cx-count" while optimizing for "cx-depth"
                will return a circuit with the minimal CNOT depth among the circuits with at most
                `bound_value` CNOTs (see `run`; by default, the CNOT count of the input circuit).
                Options are None, "cx-count" and "cx-depth". Setting a bound metric requires using
                model='sat'. Defaults to None.
            output_qubit_permute (bool, optional): If True, allows final qubit permutation in the
                optimized circuit. Defaults to False.
            search_strategy (str, optional): The optimization strategy to use. Basic options are
                "forward" and "backward". Other options are reachability-based strategies:
                "k-step", "inc", "going-up", "going-down", "binary", and "maxsat". Defaults to
                "forward".
            model (str, optional): The model to use for optimization. Options are "planning",
                "qbf", and "sat". Defaults to "sat".
            solver (Optional[str], optional): The solver to use for optimization. For model="sat"
                choose any PySAT solver. Defaults to "cd30" for SAT solving. For
                model="planning" options are "fd-ms" (FastDownward using merge-and-shrink,
                default), "lama" or "madagascar". For model="qbf" the only option is "caqe" which
                uses the CAQE solver with the Bloqqer preprocessor.
            intermediate_files_path (str, optional): The path in which to place intermediate
                files. Defaults to "./intermediate_files".
            verbose (int, optional): The verbosity level for logging. -1 for silent. Higher values
                produce more detailed output. Defaults to -1.
        Notes:
            - If `output_qubit_permute` is enabled, zero-cost swaps are removed from the optimized
              circuit produced by `run`. The result will contain the final mapping of the logical
              qubits.
        """
        super().__init__(CnotSynthesisConfig(
            metric=metric,
            bound_metric=bound_metric,
            output_qubit_permute=output_qubit_permute,
            search_strategy=search_strategy,
            model=model,
            solver=solver,
            intermediate_files_path=intermediate_files_path,
            verbose=verbose
        ))

    def _validate_input(self, circuit: QuantumCircuit, coupling_graph: Optional[CouplingGraph]):
        if not is_cnot_circuit(circuit):
            raise ValueError(f"The input circuit may only contain CNOT and SWAP gates.")

    def _synthesize(self, circuit: QuantumCircuit, coupling_graph: Optional[CouplingGraph],
                    timeout: Optional[int | float], bound_value: Optional[int]) -> MappingResult:
        if self._config.model == "planning":
            return cnot_optimization_planning(
                circuit=circuit,
                planner=self._config.solver,
                time=timeout,
                minimization=self._config.metric,
                verbose=self._config.verbose,
                coupling_graph=coupling_graph,
                intermediate_files_path=self._config.intermediate_files_path
            )
        elif self._config.model == "qbf":
            search_strategy = self._config.search_strategy
            if search_strategy == "forward":
                search_strategy = get_forward_search_strategy(circuit, coupling_graph)
            return cnot_optimization_sat_qbf(
                circuit=circuit,
                minimization=self._config.metric,
                qubit_permute=self._config.output_qubit_permute,
                search_strategy=search_strategy,
                solver=self._config.solver,
                time=timeout,
                coupling_graph=coupling_graph,
                intermediate_files_path=self._config.intermediate_files_path,
                verbose=self._config.verbose,
            )
        else:
            assert self._config.model == "sat"
            return optimize_cnot_circuit_with_reachability_encoding(
                circuit=circuit,
                qubit_permutation=self._config.output_qubit_permute,
                coupling_graph=coupling_graph,
                metric=self._config.metric,
                strategy=self._config.search_strategy,
                timeout=timeout,
                intermediate_files_path=self._config.intermediate_files_path,
                pysat_solver=self._config.solver,
                bound_metric=self._config.bound_metric,
                bound_value=bound_value,
            )

    def _get_cx_metric(self, circuit: QuantumCircuit, metric: str, swaps_are_free: bool) -> int:
        return get_cx_metric(
            circuit=circuit,
            metric=metric,
            swaps_are_free=swaps_are_free,
            cz_are_two_cx=False
        )

    def gate_set_includes(self, gate) -> bool:
        """
        Returns True if gate.name is "cx" or "swap", otherwise False.
        """
        return gate.name in ["cx", "swap"]

    def get_circuit_quality(self, circuit: QuantumCircuit) -> tuple:
        cx_count = get_cx_metric(circuit, "cx-count", swaps_are_free=False, cz_are_two_cx=False)
        cx_depth = get_cx_metric(circuit, "cx-depth", swaps_are_free=False, cz_are_two_cx=False)
        if self._config.metric == "cx-count":
            return cx_count, cx_depth
        else:  # self._config.metric == "cx-depth"
            return cx_depth, cx_count
