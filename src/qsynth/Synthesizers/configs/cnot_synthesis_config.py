from dataclasses import dataclass
from typing import Optional
from qsynth.Synthesizers.configs.config_utils import validate_optimization_and_bound_metric, \
    validate_reachability_search_strategy, is_valid_pysat_solver


@dataclass
class CnotSynthesisConfig:
    """Configuration object for CNOT synthesis parameters."""
    metric: str
    bound_metric: Optional[str]
    output_qubit_permute: bool

    search_strategy: str
    model: str
    solver: Optional[str]

    intermediate_files_path: str
    verbose: int

    def __post_init__(self):
        self._set_defaults()
        self._validate()

    def _set_defaults(self):
        # Set default solver
        if self.solver is None:
            if self.model == "planning":
                self.solver = "fd-ms"
            elif self.model == "qbf":
                self.solver = "caqe"
            elif self.model == "sat":
                self.solver = "cd30"

    def _validate(self):
        validate_optimization_and_bound_metric(self.metric, self.bound_metric)

        validate_reachability_search_strategy(self.search_strategy, self.metric, self.bound_metric)

        if self.model not in ["sat", "qbf", "planning"]:
            raise ValueError(f"Invalid model: {self.model}")

        if self.model == "sat":
            if not is_valid_pysat_solver(self.solver):
                raise ValueError(f"Solver {self.solver} is not a valid PySAT solver.")

        if self.model != "sat":
            if self.output_qubit_permute:
                raise ValueError("Qubit permutation is only available with SAT model.")
            if self.bound_metric is not None:
                raise ValueError("Bounding is only available with SAT model.")

        if self.model == "planning":
            if self.metric != "cx-count":
                raise ValueError(f"Use cx-count metric for model=planning.")
            if self.search_strategy != "forward":
                raise ValueError(f"Search strategy {self.search_strategy} is not compatible with model=planning. Use 'forward' strategy.")
            if self.solver not in ["fd-ms", "lama", "madagascar"]:
                raise ValueError(f"Invalid planning solver: {self.solver}")

        if self.model == "qbf":
            if self.search_strategy not in ["forward", "backward"]:
                raise ValueError(f"Search strategy {self.search_strategy} is not compatible with model=qbf.")
            if self.solver != "caqe":
                raise ValueError(f"Invalid qbf solver: {self.solver}. Use 'caqe' solver.")

    def validate_timeout(self, timeout):
        """Raises a ValueError if `timeout` is None but the configured model cannot run unbounded."""
        if timeout is None and self.model != "sat":
            raise ValueError(
                f"timeout=None is not supported for model='{self.model}': planning and QBF solving "
                f"always run through an external solver process that requires a fixed time budget. "
                f"Only model='sat' (the default) can run without a timeout."
            )

