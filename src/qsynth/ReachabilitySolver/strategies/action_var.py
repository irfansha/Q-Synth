from typing import Optional

from pysat.card import ITotalizer, CardEnc
from pysat.formula import CNF
from pysat.solvers import Solver

from qsynth.ReachabilitySolver.framework.reachability_encoding import ReachabilityEncoding
from qsynth.ReachabilitySolver.framework.reachability_solution import ReachabilitySolution
from qsynth.ReachabilitySolver.framework.search_strategy import SearchStrategy
from qsynth.ReachabilitySolver.strategies.ind import make_ind_cnf, make_ind_solution, i
from qsynth.ReachabilitySolver.strategies.k_step import make_k_step_cnf
from qsynth.ReachabilitySolver.strategies.utils import get_action_var_ids_up_to_time_k, require_time_step_bound


class ForwardActionVarStrategy(SearchStrategy):
    """
    Solves a reachability problem using the IND encoding (see below). This strategy uses linear forward search for the
    minimal number of true action variables by enforcing an AtMost(k) constraint in iteration k on the action variables.
    The search stops after k = action_variable_bound, if the encoding has one.

    The IND encoding solves a reachability problem by defining it for every time step up to the time step bound. Each
    time step gets an assumption variable ('indicator variable', i^t) indicating whether the time step is used or not.
    Different strategies can then be employed to find the minimal number of time steps or action variables.
    """

    def solve(self, reachability_encoding: ReachabilityEncoding) -> Optional[ReachabilitySolution]:
        id_pool = reachability_encoding.id_pool
        time_step_bound = require_time_step_bound(reachability_encoding, self)
        action_var_ids = get_action_var_ids_up_to_time_k(reachability_encoding, time_step_bound)
        # A solution never needs more than all action variables, and must respect the action variable bound (if any)
        max_k = len(action_var_ids)
        if reachability_encoding.action_variable_bound is not None:
            max_k = min(max_k, reachability_encoding.action_variable_bound)
        model = None
        satisfiable = False
        k = 0
        while (not satisfiable) and k <= max_k:
            cnf = make_cnf_with_bound_k(reachability_encoding, k)
            with Solver(name=self.solver_name) as solver:
                solver.append_formula(cnf)
                satisfiable = solver.solve()
                if satisfiable:
                    model = solver.get_model()
                else:
                    k += 1

        if model is None:
            # No solution exists within the time step bound
            return None

        # The CNF with bound k has min(k, time_step_bound) time steps (see make_cnf_with_bound_k)
        solution = ReachabilitySolution.from_model(model, id_pool, range(min(k, time_step_bound) + 1))
        self.on_solution(solution)
        return solution


class BackwardActionVarStrategy(SearchStrategy):
    """
    Solves a reachability problem using the IND encoding (see below). This strategy uses linear reverse search for the
    minimal number of true action variables by iteratively lowering the bound, k, of an AtMost(k) constraint on the
    action variables. To speed up solving, the search for at most k action variables only uses the first k time steps.

    The IND encoding solves a reachability problem by defining it for every time step up to the time step bound. Each
    time step gets an assumption variable ('indicator variable', i^t) indicating whether the time step is used or not.
    Different strategies can then be employed to find the minimal number of time steps or action variables.
    """

    def solve(self, reachability_encoding: ReachabilityEncoding) -> Optional[ReachabilitySolution]:
        id_pool = reachability_encoding.id_pool
        v_id = id_pool.id
        time_step_bound = require_time_step_bound(reachability_encoding, self)
        cnf = make_ind_cnf(reachability_encoding)
        # Make action variables false for unused time steps
        cnf.extend(false_action_vars_in_unused_time_steps(reachability_encoding))
        action_var_ids = get_action_var_ids_up_to_time_k(reachability_encoding, time_step_bound)
        with Solver(name=self.solver_name) as solver:
            solver.append_formula(cnf)
            # Get initial satisfiable solution
            if not solver.solve():
                # No solution exists within the time step bound
                return None
            model = solver.get_model()
            best_so_far = count_action_variables(model, action_var_ids)
            solution = make_ind_solution(model, id_pool, time_step_bound)
            self.on_solution(solution)
            with ITotalizer(lits=action_var_ids, ubound=best_so_far, top_id=id_pool.top) as totalizer:
                solver.append_formula(totalizer.cnf)
                while best_so_far > 0:
                    k = best_so_far - 1
                    # AtMost(k) action variables, using only the first k time steps
                    assumptions = [-totalizer.rhs[k]] + [-v_id(i(t)) for t in range(k, time_step_bound)]
                    if not solver.solve(assumptions=assumptions):
                        break
                    model = solver.get_model()
                    best_so_far = count_action_variables(model, action_var_ids)
                    solution = make_ind_solution(model, id_pool, time_step_bound)
                    self.on_solution(solution)

        return solution


def make_cnf_with_bound_k(reachability_encoding, k) -> CNF:
    reachability_encoding.id_pool.restart()
    # We make a K-STEP CNF with min{k, time_step_bound} time steps, since a solution with at most k action variables
    # needs at most k time steps.
    number_of_time_steps = min(k, reachability_encoding.time_step_bound)
    cnf = make_k_step_cnf(number_of_time_steps, reachability_encoding)

    action_var_ids = get_action_var_ids_up_to_time_k(reachability_encoding, number_of_time_steps)
    atmost = CardEnc.atmost(lits=action_var_ids, bound=k, vpool=reachability_encoding.id_pool)
    cnf.extend(atmost)

    return cnf


def count_action_variables(model, action_var_ids):
    return len([var for var in model if var > 0 and var in action_var_ids])


def false_action_vars_in_unused_time_steps(reachability_encoding):
    cnf = CNF()
    v_id = reachability_encoding.id_pool.id
    for t in range(reachability_encoding.time_step_bound):
        action_variables = reachability_encoding.get_action_variables_for_time(t)
        for a in action_variables:
            # ¬i_t => ¬a  ∀a ∈ action_variables
            cnf.append([v_id(i(t)), -v_id(a)])
    return cnf