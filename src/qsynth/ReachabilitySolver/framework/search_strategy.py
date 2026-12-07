from abc import abstractmethod, ABC
from typing import Callable, Optional

from qsynth.ReachabilitySolver.framework.reachability_encoding import ReachabilityEncoding
from qsynth.ReachabilitySolver.framework.reachability_solution import ReachabilitySolution


class SearchStrategy(ABC):
    """
    Interface for search strategies, which solve a reachability problem using a PySAT solver as backend.
    """

    def __init__(self, solver_name: str, on_solution: Optional[Callable[[ReachabilitySolution], None]] = None):
        """
        Args:
            solver_name: The PySAT solver to use as backend.
            on_solution (optional): Called with every solution that the strategy finds, in improving order, so that
                the best solution so far is not lost if the search is stopped. The last call is with the solution that
                solve returns.
        """
        self.solver_name = solver_name
        self.on_solution = on_solution if on_solution is not None else lambda solution: None

    @abstractmethod
    def solve(self, reachability_encoding: ReachabilityEncoding) -> Optional[ReachabilitySolution]:
        """
        Solves a specified reachability problem by encoding it to SAT using the class' solving strategy.
        Args:
            reachability_encoding: A ReachabilityEncoding instance specifying the problem to be solved. The encoding
            contains predicates in CNF for the initial state, state transitions, and for the goal state.

        Returns:
            None if no solution is found else a ReachabilitySolution containing the solution.
        """
        pass
