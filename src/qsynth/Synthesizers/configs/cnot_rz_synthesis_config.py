from dataclasses import dataclass
from typing import Optional
from qsynth.Synthesizers.configs.config_utils import validate_optimization_and_bound_metric, \
    validate_reachability_search_strategy, is_valid_pysat_solver


@dataclass
class CnotRzSynthesisConfig:
    """Configuration object for CNOT+Rz synthesis parameters."""
    metric: str
    bound_metric: Optional[str]
    output_qubit_permute: bool

    search_strategy: str
    solver: str

    intermediate_files_path: str
    verbose: int

    def __post_init__(self):
        self._set_defaults()
        self._validate()

    def _set_defaults(self):
        # Do nothing
        pass

    def _validate(self):
        validate_optimization_and_bound_metric(self.metric, self.bound_metric)

        validate_reachability_search_strategy(self.search_strategy, self.metric, self.bound_metric)

        if not is_valid_pysat_solver(self.solver):
            raise ValueError(f"Solver {self.solver} is not a valid PySAT solver.")

    def validate_timeout(self, timeout):
        """CNOT+Rz synthesis is always reachability-based, so timeout=None is always supported."""
        pass




