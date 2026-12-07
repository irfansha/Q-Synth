from typing import Callable, Optional

from qsynth.ReachabilitySolver.framework.reachability_solution import ReachabilitySolution
from qsynth.ReachabilitySolver.framework.search_strategy import SearchStrategy
from qsynth.ReachabilitySolver.strategies.inc import IncTimeStepStrategy
from qsynth.ReachabilitySolver.strategies.ind import GoingUpTimeStepStrategy, GoingDownTimeStepStrategy, \
    FromMiddleTimeStepStrategy, AtMostTimeStepStrategy, BinaryTimeStepStrategy, MaxSatTimeStepStrategy, \
    MaxSatActionVarStrategy
from qsynth.ReachabilitySolver.strategies.k_step import KStepTimeStepStrategy
from qsynth.ReachabilitySolver.strategies.action_var import BackwardActionVarStrategy, \
    ForwardActionVarStrategy


# The strategies for each minimization target, by normalized name (see normalize_strategy_name). A strategy may have
# several names; the first one is its main name.
STRATEGIES: dict[str, dict[str, type[SearchStrategy]]] = {
    "time_steps": {
        "kstep": KStepTimeStepStrategy,
        "forward": KStepTimeStepStrategy,
        "inc": IncTimeStepStrategy,
        "goingup": GoingUpTimeStepStrategy,
        "goingdown": GoingDownTimeStepStrategy,
        "backward": GoingDownTimeStepStrategy,
        "frommiddle": FromMiddleTimeStepStrategy,
        "atmost": AtMostTimeStepStrategy,
        "binary": BinaryTimeStepStrategy,
        "maxsat": MaxSatTimeStepStrategy,
    },
    "action_vars": {
        "forward": ForwardActionVarStrategy,
        "backward": BackwardActionVarStrategy,
        "maxsat": MaxSatActionVarStrategy,
    },
}


def normalize_strategy_name(strategy: str) -> str:
    """
    Returns the strategy name without '-', '_' and spaces, e.g. "going-down" becomes "goingdown".
    """
    return strategy.translate(str.maketrans("", "", "-_ "))


def is_valid_strategy(strategy: str, minimize: str) -> bool:
    """
    Returns True if the strategy can minimize the given target, "time_steps" or "action_vars".
    """
    if minimize not in STRATEGIES:
        raise ValueError(f"Unknown minimization target: {minimize}")
    return normalize_strategy_name(strategy) in STRATEGIES[minimize]


def make_search_strategy(strategy: str, pysat_solver: str, minimize="time_steps",
                         on_solution: Optional[Callable[[ReachabilitySolution], None]] = None):
    """
    Returns a SearchStrategy instance for the given strategy name, using the chosen PySAT solver as backend.
    Args:
        strategy (str): The strategy to use.
        pysat_solver (str): PySAT solver to use.
        minimize (str): Either "time_steps" or "action_vars". Defaults to "time_steps".
        on_solution (optional): Called with every solution found during the search (see SearchStrategy).
    """
    if minimize not in STRATEGIES:
        raise ValueError(f"Unknown minimization target: {minimize}")
    strategy_class = STRATEGIES[minimize].get(normalize_strategy_name(strategy))
    if strategy_class is None:
        raise ValueError(f"Unknown solving strategy, {strategy}, for minimizing {minimize}")
    return strategy_class(pysat_solver, on_solution)
