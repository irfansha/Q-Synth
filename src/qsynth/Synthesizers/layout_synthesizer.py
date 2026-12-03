import time
from typing import Optional

from qiskit import QuantumCircuit

from qsynth.ReachabilitySolver.encodings.layout_synthesis.layout_synthesis_reachability import layout_synthesis_using_reachability
from qsynth.LayoutSynthesis.DepthOptimal.depthoptimal import depth_optimal_mapping
from qsynth.LayoutSynthesis.CountOptimal.layout_synthesis import count_optimal_layout_synthesis
from qsynth.Synthesizers.configs.layout_synthesis_config import LayoutSynthesisConfig
from qsynth.Synthesizers.interfaces.layout_synthesis_method import LayoutSynthesisMethod
from qsynth.Utilities.circuit_utils import get_depth_swaps_as_3cx, get_swap_count, get_cx_metric
from qsynth.Utilities.coupling_graph import CouplingGraph
from qsynth.Utilities.print_utils import print_org_circuit, print_optimization_complete, print_result_and_stats
from qsynth.Utilities.result import MappingResult


class LayoutSynthesizer(LayoutSynthesisMethod):
    """
    Synthesizer that finds a mapping from logical to physical qubits for a given circuit and
    coupling graph, inserting SWAP gates (and optionally bridge gates) so that the resulting
    circuit is compatible with the coupling graph.

    The circuit_synthesis_method is configured once via `__init__` and can then be reused across multiple
    calls to `run` with different circuits, coupling graphs, or timeouts.
    """

    _config: LayoutSynthesisConfig

    def __init__(
            self,
            metric: str = "cx-count",
            secondary_metric: Optional[str] = None,
            parallel_swaps: bool = False,
            allow_ancillary_qubits: bool = False,
            search_strategy: str = "forward",
            swap_upper_bound: Optional[int] = None,
            relaxed_dependencies: bool = False,
            cancel_cnots: bool = False,
            allow_bridges: bool = False,
            model: str = "sat",
            solver: Optional[str] = None,
            intermediate_files_path: str = "./intermediate_files",
            verbose: int = -1,
    ):
        """
        Configure a layout circuit_synthesis_method.

        Args:
            metric (str, optional): The optimization metric to use. Options are "cx-count"
                (number of CNOT gates), "cx-depth" (depth of CNOT gates), and "depth" (total
                circuit depth). The output circuit will be optimal considering this metric.
                Defaults to "cx-count".
            secondary_metric (Optional[str], optional): If provided, a second optimization run
                will optimize this metric while bounding the optimal value of the primary metric.
                Note that "depth" and "cx-depth" cannot be combined as primary/secondary metrics.
                Options are "cx-count" and "cx-depth". Defaults to None.
            parallel_swaps (bool, optional): If True, applies parallel swaps optimizing swap
                makespan. If False, applies sequential swaps optimizing swap count. Only
                compatible with metric="cx-count", model="sat", search_strategy="forward" and
                allow_bridges=False. Defaults to False.
            allow_ancillary_qubits (bool, optional): If True, allows placing SWAP gates on
                ancillary qubits. If False, the output circuit is only optimal among the
                circuits without ancillary qubits. Defaults to False.
            search_strategy (str, optional): The search strategy to use, either "forward" or
                "backward". Defaults to "forward".
            swap_upper_bound (Optional[int], optional): The upper bound on the number of swaps for
                the "backward" search strategy. Must be specified if using "backward". Defaults to
                None.
            relaxed_dependencies (bool, optional): If True, uses relaxed dependencies. Defaults to
                False.
            cancel_cnots (bool, optional): If True, allows CNOT gates to be canceled. Defaults to
                False.
            allow_bridges (bool, optional): If True, allows bridge gates in the mapped circuit.
                Requires model='sat'. Defaults to False.
            model (str, optional): The model to use for solving the optimization problem. Basic
                options are "sat" and "planning" (default planner for the chosen metric). For
                planning-based cx-count optimization, options are "local" (default), "global", and
                "lifted". For planning-based (cx-)depth optimization, options are "cond_cost_opt"
                (default), "cost_opt", and "lc_incr". Defaults to "sat".
            solver (Optional[str], optional): The name of the solver to use. For planning models,
                choose a planner-tool combination. Options are "fd-bjolp" (default), "fd-ms",
                "madagascar", "fd-lmcut", "fdss-sat", "fdss-opt", or "fdss-opt-2". Note that you
                must have the chosen planner installed and accessible from your PATH. For the SAT
                model, choose a PySAT solver name (defaults to "cd30"). See all PySAT
                solvers at
                https://pysathq.github.io/docs/html/api/solvers.html#pysat.solvers.SolverNames.
            intermediate_files_path (str, optional): The path in which to place intermediate
                files. Defaults to "./intermediate_files".
            verbose (int, optional): The verbosity level for logging. Higher values produce more
                detailed output. Options are -1 to 3 (included). Defaults to -1 (silent).
        """
        super().__init__(allow_ancillary_qubits)
        self._config = LayoutSynthesisConfig(
            metric=metric,
            secondary_metric=secondary_metric,
            parallel_swaps=parallel_swaps,
            allow_ancillary_qubits=allow_ancillary_qubits,
            search_strategy=search_strategy,
            swap_upper_bound=swap_upper_bound,
            relaxed_dependencies=relaxed_dependencies,
            cancel_cnots=cancel_cnots,
            allow_bridges=allow_bridges,
            model=model,
            solver=solver,
            intermediate_files_path=intermediate_files_path,
            verbose=verbose,
        )

    def run(
            self,
            circuit: QuantumCircuit,
            coupling_graph: CouplingGraph,
            timeout: Optional[int | float] = 600,
            initial_mapping: dict[int, int] | None = None,
    ) -> MappingResult:
        """
        Perform layout synthesis on the given circuit and coupling graph, using the configuration
        set at initialization.

        Args:
            circuit (QuantumCircuit): The input quantum circuit to be synthesized, expressed over
                logical qubits.
            coupling_graph (CouplingGraph): The coupling graph representing the connectivity of
                the quantum hardware.
            timeout (Optional[int | float], optional): The maximum time (in seconds) allowed for
                the synthesis process. If None, the synthesis runs without an enforced timeout;
                this is only supported for model='sat'. Defaults to 600 seconds.
            initial_mapping (Optional[dict[int, int]], optional): A predefined initial mapping of
                qubits, mapping every logical qubit of the circuit to a distinct physical qubit. If
                provided, direct synthesis mapping is performed, so subarchitecture mapping must be
                disabled. Giving an initial mapping is only compatible with metric="cx-count",
                model="sat", and without bridges. If ancillary qubits are not allowed, only the
                physical qubits in the initial mapping are used. Defaults to None.
        Returns:
            MappingResult: The result of the layout synthesis, including the optimized circuit and
                final mapping.
        Raises:
            ValueError: If the coupling graph has fewer physical qubits than the circuit has
                logical qubits, if timeout=None is given for a configuration that cannot run
                unbounded, if the initial mapping is invalid, or if the configured parameters are
                incompatible with each other.
        """
        self._config.validate_timeout(timeout)

        num_physical_qubits = max(max(qi, qj) for qi, qj in coupling_graph) + 1
        if num_physical_qubits < circuit.num_qubits:
            raise ValueError(f"The number of physical qubits must be ≥ than the number of logical qubits.\n"
                             f"Got {num_physical_qubits} physical qubits and {circuit.num_qubits} logical qubits.")

        if initial_mapping is not None:
            if self._config.search_strategy not in ["forward", "backward"]:
                raise ValueError(
                    f"Enforcing an initial mapping is not supported for search strategy {self._config.search_strategy}.")
            if self._config.metric != "cx-count" or self._config.secondary_metric is not None:
                raise ValueError("Enforcing an initial mapping is only compatible with optimizing for cx-count.")
            if self._config.model != "sat":
                raise ValueError("Enforcing an initial mapping is only compatible with model='sat'.")
            if self._config.allow_bridges:
                raise ValueError("Enforcing an initial mapping is not compatible with allowing bridges.")
            if (sorted(initial_mapping) != list(range(circuit.num_qubits))
                    or len(set(initial_mapping.values())) != len(initial_mapping)
                    or not all(0 <= p < num_physical_qubits for p in initial_mapping.values())):
                raise ValueError("The initial mapping must map every logical qubit of the circuit to a distinct "
                                 "physical qubit of the coupling graph.")

        print_org_circuit(circuit, self._config.verbose)

        if self._config.metric == "cx-count":
            start_time = time.perf_counter()
            is_reachability_strategy = self._config.search_strategy not in ["forward", "backward", "unbounded-forward"]

            if is_reachability_strategy:
                result = layout_synthesis_using_reachability(
                    circuit=circuit,
                    swap_upper_bound=self._config.swap_upper_bound,
                    coupling_graph=coupling_graph,
                    strategy=self._config.search_strategy,
                    allow_ancillas=self._config.allow_ancillary_qubits,
                    intermediate_files_path=self._config.intermediate_files_path,
                    timeout=timeout
                )
            else:
                if self._config.search_strategy == "forward":
                    start = 0
                    end = self._config.swap_upper_bound
                else:
                    assert self._config.search_strategy == "backward"
                    start = self._config.swap_upper_bound
                    end = 0
                result = count_optimal_layout_synthesis(
                    circuit_in=circuit,
                    circuit_out=None,
                    platform=None,
                    model=self._config.model,
                    solver=self._config.solver,
                    solver_time=timeout,
                    allow_ancillas=self._config.allow_ancillary_qubits,
                    relaxed=self._config.relaxed_dependencies,
                    bidirectional=1,
                    bridge=self._config.allow_bridges,
                    start=start,
                    step=1,
                    end=end,
                    check=0,
                    verbose=self._config.verbose,
                    cnot_cancel=self._config.cancel_cnots,
                    cardinality=1, #seqcounter
                    parallel_swaps=self._config.parallel_swaps,
                    aux_files=self._config.intermediate_files_path,
                    coupling_graph=coupling_graph,
                    initial_mapping=initial_mapping,
                    search_strategy=self._config.search_strategy
                )
            time_elapsed = time.perf_counter() - start_time
            if self._config.secondary_metric == "cx-depth":
                if result.timed_out or result.no_plan_found:
                    return result
                # Use the optimal SWAP count as bound for cx-depth synthesis:
                optimal_swap_count = get_swap_count(result.circuit)
                cx_depth = get_cx_metric(result.circuit, "cx-depth", swaps_are_free=False)
                result = depth_optimal_mapping(
                    circuit_in=circuit,
                    circuit_out=None,
                    output_initial=None,
                    platform_name=None,
                    coupling_graph=coupling_graph,
                    model=self._config.model,
                    solver_name=self._config.solver,
                    solver_time=None if timeout is None else timeout - time_elapsed,
                    cx_optimal=self._config.secondary_metric == "cx-depth",
                    swap_optimal=False,
                    allow_ancillas=self._config.allow_ancillary_qubits,
                    verbose=self._config.verbose,
                    swap_bound=optimal_swap_count,
                    depth_bound=cx_depth,
                )
        else:
            assert self._config.metric in ["depth", "cx-depth"]
            return depth_optimal_mapping(
                circuit_in=circuit,
                circuit_out=None,
                output_initial=None,
                platform_name=None,
                coupling_graph=coupling_graph,
                model=self._config.model,
                solver_name=self._config.solver,
                solver_time=timeout,
                cx_optimal=self._config.metric == "cx-depth",
                swap_optimal=self._config.secondary_metric == "cx-count",
                allow_ancillas=self._config.allow_ancillary_qubits,
                verbose=self._config.verbose,
                swap_bound=None,  # Do not use swap-bound in favor of depth-bound
                depth_bound=None,
            )

        if result.no_plan_found:
            return result

        print_optimization_complete(self._config.verbose)

        print_result_and_stats(circuit, result, self._config.verbose)

        return result

    def get_circuit_cost(self, circuit: QuantumCircuit) -> tuple[int, ...]:
        """
        Based on the configured metric, returns a tuple of int's to lexicographically compare the cost of
        circuits mapped with this circuit_synthesis_method (lower is better). The tuple contains the primary metric as
        the first entry and the secondary metric as the second entry.
        """
        cx_count = get_cx_metric(circuit, "cx-count", swaps_are_free=False)
        cx_depth = get_cx_metric(circuit, "cx-depth", swaps_are_free=False)
        depth = get_depth_swaps_as_3cx(circuit)
        if self._config.metric == "cx-count":
            if self._config.secondary_metric is None:
                return (cx_count,)
            else:
                assert self._config.secondary_metric == "cx-depth"
                return cx_count, cx_depth
        elif self._config.metric == "cx-depth":
            if self._config.secondary_metric is None:
                return (cx_depth,)
            else:
                assert self._config.secondary_metric == "cx-count"
                return cx_depth, cx_count
        else:
            assert self._config.metric == "depth"
            if self._config.secondary_metric is None:
                return depth,
            else:
                assert self._config.secondary_metric == "cx-count"
                return depth, cx_count
