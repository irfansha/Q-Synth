from dataclasses import dataclass
from typing import Optional
from qsynth.Synthesizers.configs.config_utils import validate_optimization_and_bound_metric, is_valid_pysat_solver


@dataclass
class CliffordSynthesisConfig:
    """Configuration object for Clifford synthesis parameters."""
    metric: str
    bound_metric: Optional[str]
    output_qubit_permute: bool
    postprocess_1q_gates: Optional[str]

    gate_ordering: bool
    simple_path_restrictions: bool
    cycle_bound: int

    search_strategy: str
    model: Optional[str]
    solver: Optional[str]

    intermediate_files_path: str
    verbose: int

    def __post_init__(self):
        self._set_defaults()
        self._validate()

    def _set_defaults(self):
        if self.model == "planning":
            # Auto-derive encoding from metric
            if self.metric == "cx-count":
                self.encoding = "normalform"
            elif self.metric == "cx-count_1q-count":
                self.encoding = "costbased"
            else:
                raise ValueError(f"Invalid metric for planning model: {self.metric}")

            if self.solver is None:
                self.solver = "fd-ms"

        elif self.model == "sat":
            self.encoding = None
            if self.solver is None:
                self.solver = "cd30"

    def _validate(self):
        if self.model == "planning":
            if self.bound_metric is not None:
                raise ValueError(f"Specifying a bound metric requires using model='sat'.")

            if self.solver not in ["madagascar", "fd-ms", "lama", "scorpion", "symk"]:
                raise ValueError(f"Invalid solver for planning-based Clifford synthesis: {self.solver}")

            if self.output_qubit_permute:
                raise ValueError(f"Qubit permutation requires using model='sat'.")

            if self.search_strategy != "forward":
                raise ValueError(f"Search strategy {self.search_strategy} is not valid for model='planning'.")

        elif self.model == "sat":
            validate_optimization_and_bound_metric(self.metric, self.bound_metric)
            if not is_valid_pysat_solver(self.solver):
                raise ValueError(f"Solver {self.solver} is not a valid PySAT solver.")
        else:
            raise ValueError(f"Invalid model: {self.model}")

        if self.search_strategy not in ["forward", "backward"]:
            raise ValueError(f"{self.search_strategy} is not a valid search strategy.")

        if self.postprocess_1q_gates not in [None, "greedy", "rigid"]:
            raise ValueError(f"Invalid 1-qubit postprocessing strategy: {self.postprocess_1q_gates}. Use either None, 'greedy' or 'rigid'.")

    def supports_no_timeout(self) -> bool:
        """
        Whether this configuration can run with timeout=None. model='sat' always runs the main
        optimization through a subprocess whose own timeout is enforced by the caller (not by a
        numeric CLI flag), so it works with an unbounded timeout. model='planning' always embeds
        a numeric time budget directly into the external planner's own command line and has no
        "unbounded" option. postprocess_1q_gates='rigid' always makes a second, separate
        model='planning' call for 1-qubit gate post-processing, regardless of the primary model,
        so it is never supported either.
        """
        return self.model == "sat" and self.postprocess_1q_gates != "rigid"

    def validate_timeout(self, timeout):
        """Raises a ValueError if `timeout` is None but this configuration cannot run unbounded."""
        if timeout is None and not self.supports_no_timeout():
            if self.postprocess_1q_gates == "rigid":
                raise ValueError(
                    "timeout=None is not supported when postprocess_1q_gates='rigid': the "
                    "1-qubit gate post-processing step always makes a separate model='planning' "
                    "call, which requires a fixed time budget. Use postprocess_1q_gates='greedy' "
                    "or None instead."
                )
            raise ValueError(
                f"timeout=None is not supported for model='{self.model}': planning always runs "
                f"through an external solver process that requires a fixed time budget. "
                f"Only model='sat' can run without a timeout."
            )


