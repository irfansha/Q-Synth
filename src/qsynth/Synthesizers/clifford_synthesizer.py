from typing import Optional
import time as clock

from qiskit import QuantumCircuit

from qsynth.CliffordSynthesis.clifford_1q_resynthesis import clifford_1q_optimization_greedy
from qsynth.CliffordSynthesis.clifford_synthesis_planning import clifford_optimization as clifford_optimization_planning
from qsynth.CliffordSynthesis.clifford_synthesis_sat import clifford_optimization as clifford_optimization_sat
from qsynth.Utilities.gate_sets import is_clifford_circuit, is_multiple_of_piby2
from qsynth.Synthesizers.cnot_metric_synthesizer import CnotMetricSynthesizer
from qsynth.Synthesizers.configs.clifford_synthesis_config import CliffordSynthesisConfig
from qsynth.Utilities.circuit_utils import get_1q_gate_count, get_cx_metric
from qsynth.Utilities.coupling_graph import CouplingGraph
from qsynth.Utilities.get_search_strategy import get_forward_search_strategy
from qsynth.Utilities.result import MappingResult


class CliffordSynthesizer(CnotMetricSynthesizer):
    """
    Synthesizer for CNOT (count/depth) optimization of Clifford quantum circuits.

    The circuit_synthesis_method is configured once via `__init__` and can then be reused across multiple
    calls to `run` with different circuits, coupling graphs, timeouts, or bound values. If
    `postprocess_1q_gates="rigid"` is set, any time remaining after the main optimization is used for the
    1-qubit gate post-processing step. Running without a timeout (timeout=None) is only supported for
    model='sat' with `postprocess_1q_gates` not set to "rigid".
    """

    _config: CliffordSynthesisConfig

    def __init__(
            self,
            metric: str = "cx-depth",
            bound_metric: Optional[str] = None,
            output_qubit_permute: bool = False,
            postprocess_1q_gates: Optional[str] = "greedy",
            gate_ordering: bool = True,
            simple_path_restrictions: bool = False,
            cycle_bound: int = 3,
            search_strategy: str = "forward",
            model: Optional[str] = "sat",
            solver: Optional[str] = None,
            intermediate_files_path: str = "./intermediate_files",
            verbose: int = -1,
    ):
        """
        Configure a Clifford circuit_synthesis_method.

        Args:
            metric (str, optional): The optimization metric to use. For SAT, options are
                "cx-depth" (depth of CNOT gates) and "cx-count" (number of CNOT gates). For
                planning, options are "cx-count" or "cx-count_1q-count" (minimizing 1-qubit gate
                count while guaranteeing optimal number of CNOT gates). Defaults to "cx-depth".
            bound_metric (Optional[str], optional): If specified, the optimization will be bounded
                by this metric. For instance bounding "cx-count" while optimizing for "cx-depth"
                will return a circuit with the minimal CNOT depth among the circuits with at most
                `bound_value` CNOTs (see `run`; by default, the CNOT count of the input circuit).
                Options are "cx-count" and "cx-depth". This option requires that the model is SAT.
                Defaults to None.
            output_qubit_permute (bool, optional): If True, allows final qubit permutation in the
                output circuit. Defaults to False.
            postprocess_1q_gates (Optional[str], optional): Post-processing mode for 1-qubit
                gates. Options are "greedy" (rewrite rules, linear time), "rigid" (planning-based
                with fixed CNOT structure, uses remaining timeout; incompatible with
                `run(timeout=None)`), or None (no post-processing). Defaults to "greedy".
            gate_ordering (bool, optional): If True, parallel gate ordering is fixed. SAT-only.
                Not compatible with 'backward' search strategy. Defaults to True.
            simple_path_restrictions (bool, optional): If True, only simple paths across layers
                are allowed. SAT-only. Defaults to False.
            cycle_bound (int, optional): Number of layers to break cycles with simple path
                restrictions. SAT-only. Defaults to 3.
            search_strategy (str, optional): The optimization strategy to use. SAT-only. Options
                are "forward" and "backward". Defaults to "forward".
            model (str, optional): The optimization model to use, either "sat" or "planning".
                Defaults to "sat".
            solver (Optional[str], optional): The solver to use. For SAT: any PySAT solver
                (defaults to "cd30"). For planning, options are 'fd-ms' (default), 'lama', 'scorpion',
                'symk', and 'madagascar'.
            intermediate_files_path (str, optional): Path for intermediate files. SAT-only.
                Defaults to "./intermediate_files".
            verbose (int, optional): Verbosity level. -1 for silent. Defaults to -1.
        """
        super().__init__(CliffordSynthesisConfig(
            metric=metric,
            bound_metric=bound_metric,
            output_qubit_permute=output_qubit_permute,
            postprocess_1q_gates=postprocess_1q_gates,
            gate_ordering=gate_ordering,
            simple_path_restrictions=simple_path_restrictions,
            cycle_bound=cycle_bound,
            search_strategy=search_strategy,
            model=model,
            solver=solver,
            intermediate_files_path=intermediate_files_path,
            verbose=verbose,
        ))


    def _validate_input(self, circuit: QuantumCircuit, coupling_graph: Optional[CouplingGraph]):
        if not is_clifford_circuit(circuit):
            raise ValueError(f"The input circuit may only contain Clifford gates.")

    def _synthesize(self, circuit: QuantumCircuit, coupling_graph: Optional[CouplingGraph],
                    timeout: Optional[int | float], bound_value: Optional[int]) -> MappingResult:
        start_time = clock.perf_counter()
        if self._config.model == "planning":
            result = clifford_optimization_planning(
                circuit=circuit,
                encoding=self._config.encoding,
                planner=self._config.solver,
                metric=self._config.metric,
                timeout=timeout,
                verbose=self._config.verbose,
                coupling_graph=coupling_graph,
                intermediate_files_path=self._config.intermediate_files_path,
            )
        else:
            if self._config.bound_metric is None:
                metric = self._config.metric
            elif self._config.bound_metric == "cx-count":
                metric = "bounded_cx-count_local_cx-depth"
            else: #self._config.bound_metric is "cx-depth"
                metric = "bounded_cx-depth_local_cx-count"

            search_strategy = self._config.search_strategy
            if search_strategy == "forward":
                search_strategy = get_forward_search_strategy(circuit, coupling_graph)
            result = clifford_optimization_sat(
                circuit=circuit,
                solver=f"pysat-{self._config.solver}",
                minimization=metric,
                time=timeout,
                bound_value=bound_value,
                coupling_graph=coupling_graph,
                verbose=self._config.verbose,
                search_strategy=search_strategy,
                gate_ordering=self._config.gate_ordering,
                simple_path_restrictions=self._config.simple_path_restrictions,
                cycle_bound=self._config.cycle_bound,
                qubit_permute=self._config.output_qubit_permute,
                intermediate_files_path=self._config.intermediate_files_path,
                check=0,
            )

        # Post-process 1q gates, unless no solution exists and the input circuit is returned unchanged
        if result.no_plan_found:
            return result
        if self._config.postprocess_1q_gates == "greedy":
            result.circuit = clifford_1q_optimization_greedy(result.circuit)
        elif self._config.postprocess_1q_gates == "rigid":
            remaining_time = timeout - (clock.perf_counter() - start_time)
            if remaining_time > 0:
                rigid_result = clifford_optimization_planning(
                    circuit=result.circuit, encoding="rigidcnot", planner="fd-ms",
                    metric="cx-count", timeout=remaining_time, verbose=self._config.verbose, coupling_graph=None,
                    intermediate_files_path=self._config.intermediate_files_path,
                )
                if not rigid_result.no_plan_found:
                    result.circuit = rigid_result.circuit
        return result

    def _get_cx_metric(self, circuit: QuantumCircuit, metric: str, swaps_are_free: bool) -> int:
        return get_cx_metric(
            circuit=circuit,
            metric=metric,
            swaps_are_free=swaps_are_free,
            cz_are_two_cx=False
        )

    def gate_set_includes(self, gate) -> bool:
        """
        Returns True if the gate is a valid Clifford gate, and False otherwise.

        Valid Clifford gates are all gates with gate.name in ["x", "y", "z", "cx", "h", "s", "sdg", "x", "sx",
        "sxdg", "swap", "cz", "cy" ], and all gates with gate.name in ["u", "u1", "u2", "u3", "rx", "ry", "rz"],
        if all parameters are multiples of pi/2.
        """
        clifford_gates = [
            "x",
            "y",
            "z",
            "cx",
            "h",
            "s",
            "sdg",
            "x",
            "sx",
            "sxdg",
            "swap",
            "cz",
            "cy",
        ]
        if gate.name in clifford_gates:
            return True
        elif gate.name in ["u", "u1", "u2", "u3", "rx", "ry", "rz"]:
            for param in gate.params:
                # check if param is a multiple of pi/2:
                if not is_multiple_of_piby2(param=param):
                    return False
            return True
        else:
            return False

    def get_circuit_quality(self, circuit: QuantumCircuit) -> tuple:
        cx_count = get_cx_metric(circuit, "cx-count", swaps_are_free=False, cz_are_two_cx=False)
        cx_depth = get_cx_metric(circuit, "cx-depth", swaps_are_free=False, cz_are_two_cx=False)
        one_qubit_count = get_1q_gate_count(circuit)
        if self._config.metric == "cx-count":
            return cx_count, cx_depth, one_qubit_count
        elif self._config.metric == "cx-depth":
            return cx_depth, cx_count, one_qubit_count
        elif self._config.metric == "cx-count_1q-count":
            return cx_count, one_qubit_count, cx_depth
        else:
            raise ValueError(f"Unknown metric: {self._config.metric}")
