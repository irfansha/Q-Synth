from pysat.solvers import Solver, NoSuchSolverError

from qsynth.ReachabilitySolver.encodings.cnot_synthesis.metrics import get_minimization_target
from qsynth.ReachabilitySolver.strategies.registry import is_valid_strategy, STRATEGIES


def validate_optimization_and_bound_metric(optimization_metric, bound_metric):
    if optimization_metric not in ["cx-count", "cx-depth"]:
        raise ValueError(f"Invalid metric: {optimization_metric}")

    if bound_metric == optimization_metric:
        raise ValueError("Bound metric must be different from metric.")

    if bound_metric not in [None, "cx-count", "cx-depth"]:
        raise ValueError(f"Invalid bound metric: {bound_metric}")


def validate_reachability_search_strategy(search_strategy, metric, bound_metric):
    """
    Raises a ValueError if the search strategy is not a reachability search strategy for the combination of metric and
    bound metric in CNOT (and CNOT+Rz) synthesis. Minimizing cx-count while bounding cx-depth minimizes the number of
    action variables (CNOTs) instead of time steps, which only some strategies support.
    """
    minimize = get_minimization_target(metric, bound_metric)
    if not is_valid_strategy(search_strategy, minimize):
        bound_text = f" while bounding {bound_metric}" if bound_metric is not None else ""
        raise ValueError(f"{search_strategy} is not a valid search strategy for optimizing {metric}{bound_text}. "
                         f"Valid strategies are: {', '.join(STRATEGIES[minimize])}.")


def is_valid_pysat_solver(name: str) -> bool:
    try:
        with Solver(name=name):
            pass
        return True
    except NoSuchSolverError:
        return False
