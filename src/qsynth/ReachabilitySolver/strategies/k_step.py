from typing import Optional

from pysat.formula import CNF
from pysat.solvers import Solver

from qsynth.ReachabilitySolver.framework.reachability_encoding import ReachabilityEncoding
from qsynth.ReachabilitySolver.framework.reachability_solution import ReachabilitySolution
from qsynth.ReachabilitySolver.framework.search_strategy import SearchStrategy
from qsynth.ReachabilitySolver.strategies.utils import bound_number_of_action_variables_to_time_t


def make_k_step_cnf(k: int, reachability_encoding: ReachabilityEncoding) -> CNF:
    cnf = CNF()

    cnf.extend(reachability_encoding.get_initial_state())
    cnf.extend(reachability_encoding.get_goal_state_for_time(k))
    for t in range(k):
        cnf.extend(reachability_encoding.get_transition_predicate_for_time(t))

    return cnf


class KStepTimeStepStrategy(SearchStrategy):
    """
    Solves a reachability problem by iteratively checking if it can be solved in k steps for increasing values of k.
    The search is unbounded unless the ReachabilityEncoding has a time_step_bound.
    """

    def solve(self, reachability_encoding: ReachabilityEncoding) -> Optional[ReachabilitySolution]:
        time_step_bound = reachability_encoding.time_step_bound
        k = 0
        satisfied = False
        solution = None
        while not satisfied:
            if time_step_bound is not None and k > time_step_bound:
                break
            cnf = make_k_step_cnf(k, reachability_encoding)
            if reachability_encoding.action_variable_bound is not None:
                cnf.extend(bound_number_of_action_variables_to_time_t(reachability_encoding, k))
            with Solver(name=self.solver_name) as solver:
                solver.append_formula(cnf)
                if solver.solve():
                    satisfied = True
                    model = solver.get_model()
                    solution = ReachabilitySolution.from_model(model, reachability_encoding.id_pool, range(k + 1))
                    self.on_solution(solution)
                else:
                    k += 1
            reachability_encoding.id_pool.restart()
        return solution

