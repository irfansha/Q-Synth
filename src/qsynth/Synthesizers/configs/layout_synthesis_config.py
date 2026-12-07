from typing import Optional

from qsynth.ReachabilitySolver.strategies.registry import is_valid_strategy


# SOLVERS
DEPTH_OPTIMAL_SOLVERS = {
    "fd-ms",
    "fd-bjolp",
    "cd15",
    "cd19",
    "cd30",
    "g42",
    "mcm",
    "mcb",
    "m22",
}

SWAP_OPTIMAL_SOLVERS = {
    "fd-bjolp",
    "fd-ms",
    "fd-lmcut",
    "fdss-sat",
    "fdss-opt",
    "fdss-opt-2",
    "madagascar",
    "cd",
    "cd15",
    "cd19",
    "cd30",
    "gc3",
    "gc4",
    "g3",
    "g4",
    "g42",
    "lgl",
    "mcb",
    "mcm",
    "mpl",
    "mg3",
    "mc",
    "m22",
    "mgh",
}

PLANNING_SOLVERS = {
    "fd-bjolp",
    "fd-ms",
    "fd-lmcut",
    "fdss-sat",
    "fdss-opt",
    "fdss-opt-2",
    "madagascar",
}

SAT_SOLVERS = {
    "cd",
    "cd15",
    "cd19",
    "cd30",
    "gc3",
    "gc4",
    "g3",
    "g4",
    "g42",
    "lgl",
    "mcb",
    "mcm",
    "mpl",
    "mg3",
    "mc",
    "m22",
    "mgh",
}

LAYOUT_SOLVERS = PLANNING_SOLVERS.union(SAT_SOLVERS)

# METRICS
DEPTH_OPTIMAL_METRICS = {"depth", "cx-depth"}

SWAP_OPTIMAL_METRICS = {"cx-count"}

LAYOUT_METRICS = DEPTH_OPTIMAL_METRICS.union(SWAP_OPTIMAL_METRICS)

# MODELS
DEPTH_OPTIMAL_PLANNERS = {"cost_opt", "cond_cost_opt", "lc_incr"}

SWAP_OPTIMAL_PLANNERS = {"local", "global", "lifted"}

SAT_MODELS = {"sat"}

DEPTH_OPTIMAL_MODELS = DEPTH_OPTIMAL_PLANNERS.union(SAT_MODELS)

SWAP_OPTIMAL_MODELS = SWAP_OPTIMAL_PLANNERS.union(SAT_MODELS)

PLANNING_MODELS = DEPTH_OPTIMAL_PLANNERS.union(SWAP_OPTIMAL_PLANNERS)

# planning will be expanded later to a default planner, depending on the metric
LAYOUT_MODELS = PLANNING_MODELS | SAT_MODELS | {"planning"}

CONDITIONAL_PLANNERS = {"fd-ms"}

CONDITIONAL_MODELS = {"cond_cost_opt"}


class LayoutSynthesisConfig:
    """Configuration object for layout synthesis parameters."""
    def __init__(
        self,
        # Optimization
        metric: str,
        secondary_metric: Optional[str],
        parallel_swaps: bool,
        allow_ancillary_qubits: bool,

        # Solver options
        search_strategy: str,
        swap_upper_bound: Optional[int],
        model: str,
        solver: Optional[str],

        # Circuit options
        relaxed_dependencies: bool,
        cancel_cnots: bool,
        allow_bridges: bool,

        # Execution
        intermediate_files_path: str,
        verbose: int
    ):
        self.metric = metric
        self.secondary_metric = secondary_metric
        self.parallel_swaps = parallel_swaps
        self.allow_ancillary_qubits = allow_ancillary_qubits
        self.search_strategy = search_strategy
        self.swap_upper_bound = swap_upper_bound
        self._set_model(model)
        self._set_solver(solver)
        self.relaxed_dependencies = relaxed_dependencies
        self.cancel_cnots = cancel_cnots
        self.allow_bridges = allow_bridges
        self.intermediate_files_path = intermediate_files_path
        self.verbose = verbose

        self._validate()

    def _set_solver(self, solver):
        if solver is not None:
            self.solver = solver
        else:
            match self.model:
                case "sat":
                    self.solver = "cd30"
                case "global" | "local" | "lifted" | "cost_opt" | "lc_incr":
                    self.solver = "fd-bjolp"
                case "cond_cost_opt":
                    self.solver = "fd-ms"
                case _:
                    raise ValueError(f"Invalid model: {self.model}.")

    def _set_model(self, model):
        self.model = model
        # Set planning model from metric
        if model == "planning":
            if self.metric == "cx-count":
                self.model = "local"
            else:
                self.model = "cond_cost_opt"


    def _validate(self):
        # Basic sanity checks
        if self.metric not in ["cx-count", "cx-depth", "depth"]:
            raise ValueError(f"{self.metric} is not a valid primary metric.")

        if self.secondary_metric not in [None, "cx-count", "cx-depth"]:
            raise ValueError(f"{self.secondary_metric} is not a valid secondary metric.")

        # Layout synthesis with the reachability framework minimizes the number of time steps (SWAPs)
        if self.search_strategy not in ["forward", "backward"] and not is_valid_strategy(self.search_strategy,
                                                                                         "time_steps"):
            raise ValueError(f"{self.search_strategy} is not a valid search strategy.")

        if self.swap_upper_bound is not None and self.swap_upper_bound < 0:
            raise ValueError(f"swap_upper_bound must be non-negative. Got bound of {self.swap_upper_bound}.")

        if self.model not in ["sat", "global", "local", "lifted", "cost_opt", "lc_incr", "cond_cost_opt"]:
            raise ValueError(f"{self.model} is not a valid model.")

        _check_model_solver_metric(self.model, self.solver, self.metric)

        # Check secondary metric
        if self.secondary_metric is not None:
            if self.secondary_metric == self.metric:
                raise ValueError("Secondary metric should be different from primary metric.")
            elif self.secondary_metric == "cx-depth" and self.metric != "cx-count":
                raise ValueError("Having cx-depth as secondary metric is only supported for cx-count as primary metric.")

        # Parallel swaps requires optimizing cx-count.
        if self.parallel_swaps and self.metric != "cx-count":
            raise ValueError("Parallel swaps is only compatible with optimizing for cx-count.")

        # Parallel swaps are only implemented in the forward SAT encoding without bridges.
        if self.parallel_swaps and (self.model != "sat" or self.search_strategy != "forward" or self.allow_bridges):
            raise ValueError("Parallel swaps are only supported for model='sat' with search_strategy='forward' and "
                             "without bridges.")

        # Check options for reachability strategies
        if self.search_strategy not in ["forward", "backward"]:
            if self.model != "sat":
                raise ValueError(f"Search strategy {self.search_strategy} is not supported for model={self.model}. Use model='sat' instead.")
            if self.relaxed_dependencies:
                raise ValueError(f"Relaxed dependencies are not supported for search strategy {self.search_strategy}.")
            if self.cancel_cnots:
                raise ValueError(f"CNOT cancellations are not supported for search strategy {self.search_strategy}.")
            if self.allow_bridges:
                raise ValueError(f"Bridges are not supported for search strategy {self.search_strategy}.")

        # Check options for backward strategy
        if self.search_strategy == "backward" and self.swap_upper_bound is None:
            raise ValueError("A swap_upper_bound must be provided when the search_strategy is 'backward'.")

        # Common checks for backward and reachability strategies
        if self.search_strategy != "forward":
            if self.metric != "cx-count" or self.secondary_metric is not None:
                raise ValueError(
                    f"Search strategy {self.search_strategy} can only be used for optimizing cx-count. Use 'forward' instead.")
            if self.model != "sat":
                raise ValueError(f"Search strategy {self.search_strategy} is not supported for model={self.model}. Use model='sat' instead.")
            if self.allow_bridges:
                raise ValueError(f"Bridges are not supported for search strategy {self.search_strategy}.")

        # If running with bridges and model is not sat, assert that model is lifted, and that ancillas and relaxed dependencies are not allowed
        if self.model != "sat" and self.allow_bridges:
            if self.model != "lifted":
                raise ValueError(f"Bridges are not supported for model {self.model}. Use model='sat' or model='lifted'.")
            if self.allow_ancillary_qubits:
                raise ValueError(f"Allowing ancillary qubits are not supported for running 'lifted' model with bridges.")
            if self.relaxed_dependencies:
                raise ValueError(f"Relaxed dependencies are not supported for running 'lifted' model with bridges.")


    def validate_timeout(self, timeout):
        """Raises a ValueError if `timeout` is None but this configuration cannot run unbounded."""
        if timeout is None and self.model != "sat":
            raise ValueError(
                f"timeout=None is not supported for model='{self.model}': planning always runs "
                f"through an external solver process that requires a fixed time budget. "
                f"Only model='sat' can run without a timeout."
            )


def _check_model_solver_metric(model: str, solver: str, metric: str):
    # Check compatibility of metric and model
    if metric in DEPTH_OPTIMAL_METRICS and model not in DEPTH_OPTIMAL_MODELS:
        raise ValueError(
            f"Model '{model}' is not supported for depth-metric '{metric}'.\n"
            f" Please use different metric or a model in {DEPTH_OPTIMAL_MODELS}"
        )

    if metric in SWAP_OPTIMAL_METRICS and model not in SWAP_OPTIMAL_MODELS:
        raise ValueError(
            f"Model '{model}' is not supported for count-metric '{metric}'.\n"
            f" Please use different metric or a model in {SWAP_OPTIMAL_MODELS}"
        )

    # Check compatibility of metric and solver
    if metric in SWAP_OPTIMAL_METRICS and solver not in SWAP_OPTIMAL_SOLVERS:
        raise ValueError(
            f"Solver '{solver}' is not supported for count-metric '{metric}'.\n"
            f" Please use one of the following solvers: {SWAP_OPTIMAL_SOLVERS}"
        )

    if metric in DEPTH_OPTIMAL_METRICS and solver not in DEPTH_OPTIMAL_SOLVERS:
        raise ValueError(
            f"Solver '{solver}' is not supported for depth-metric '{metric}'.\n"
            f" Please use one of the following solvers: {DEPTH_OPTIMAL_SOLVERS}"
        )

    # Check compatibility of model and solver (planning vs sat)
    if model in PLANNING_MODELS and solver not in PLANNING_SOLVERS:
        raise ValueError(
            f"Solver '{solver}' is not supported for planning model '{model}'.\n"
            f" Please use one of the following solvers: {PLANNING_SOLVERS}"
            "(the valid planners also depend on the choice of metric)"
        )

    if model in SAT_MODELS and solver not in SAT_SOLVERS:
        raise ValueError(
            f"Solver '{solver}' is not supported for 'sat'-based solving.\n"
            f" Please use one of the following solvers: {SAT_SOLVERS}"
        )

    # Check compatibility of conditional planning models and solvers
    if model in CONDITIONAL_MODELS and solver not in CONDITIONAL_PLANNERS:
        raise ValueError(
            f"Model '{model}' uses conditional effects, but Solver '{solver}' doesn't support it.\n"
            f" Please use one of the conditional planning solvers: {CONDITIONAL_PLANNERS}"
        )
