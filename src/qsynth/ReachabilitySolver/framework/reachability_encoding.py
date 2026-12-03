from abc import ABC, abstractmethod
from typing import Optional

from pysat.formula import IDPool, CNF

from qsynth.ReachabilitySolver.framework.reachability_solution import ReachabilitySolution
from qsynth.ReachabilitySolver.framework.variable import Variable


class ReachabilityEncoding(ABC):
    """
    Interface for reachability encodings. Variables must be of class Variable as the name and time step of variables
    are used to construct the ReachabilitySolution returned from a SearchStrategy. Variables should be translated
    into ID's using the encoding's IDPool, as a SearchStrategy may add additional variables.
    """
    def __init__(self, time_step_bound: Optional[int], action_variable_bound: Optional[int]=None):
        """
        Args:
            time_step_bound: The upper bound on the number of time steps for the reachability encoding. If set to None,
                forward search is unbounded, and strategies may raise an error.
            action_variable_bound: The upper bound on the number of action variables for the reachability encoding.
                If set to None, strategies may raise an error.
        """
        self.id_pool = IDPool(start_from=1)
        self.time_step_bound = time_step_bound
        self.action_variable_bound = action_variable_bound

    @abstractmethod
    def get_initial_state(self) -> CNF:
        """
        Returns a CNF formula specifying the initial state, at time step 0.
        """
        pass

    @abstractmethod
    def get_goal_state_for_time(self, t) -> CNF:
        """
        Returns a CNF formula specifying the goal state for time t.
        """
        pass

    @abstractmethod
    def get_transition_predicate_for_time(self, t) -> CNF:
        """
        Returns a CNF formula specifying the allowed state transitions from time t to t+1.
        """
        pass

    @abstractmethod
    def get_state_variables_for_time(self, t) -> list[Variable]:
        """
        Returns a list of all state variables for time t.
        """
        pass

    @abstractmethod
    def get_action_variables_for_time(self, t) -> list[Variable]:
        """
        Returns a list of all action variables for time t.
        """
        pass

    @abstractmethod
    def decode_reachability_solution(self, reachability_solution: ReachabilitySolution):
        """
        Takes a solution to the reachability problem encoded in this class and decodes it.
        Args:
            reachability_solution: A ReachabilitySolution instance containing a satisfying assignment.
        """
        pass
