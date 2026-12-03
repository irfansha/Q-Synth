from abc import abstractmethod

from pysat.examples.rc2 import RC2
from pysat.formula import CNF, WCNF
from pysat.solvers import Solver

from qsynth.ReachabilitySolver.framework.reachability_encoding import ReachabilityEncoding
from qsynth.ReachabilitySolver.framework.reachability_solution import ReachabilitySolution
from qsynth.ReachabilitySolver.framework.search_strategy import SearchStrategy
from qsynth.ReachabilitySolver.strategies.utils import add_implication_to_cnf, AuxiliaryVariable, \
    get_action_var_ids_up_to_time_k, bound_number_of_action_variables_to_time_t, require_time_step_bound


class GoingUpTimeStepStrategy(SearchStrategy):
    """
    Solves a reachability problem using the IND encoding (see below). This strategy uses linear forward search for the
    minimal number of used time steps by only using the first k steps in iteration k.

    The IND encoding solves a reachability problem by defining it for every time step up to the time step bound. Each
    time step gets an assumption variable ('indicator variable', i^t) indicating whether the time step is used or not.
    Different strategies can then be employed to find the minimal number of time steps.
    """

    def solve(self, reachability_encoding):
        id_pool = reachability_encoding.id_pool
        v_id = id_pool.id
        time_step_bound = require_time_step_bound(reachability_encoding, self)
        cnf = make_ind_cnf(reachability_encoding)
        solution = None
        with Solver(name=self.solver_name) as solver:
            solver.append_formula(cnf)
            for k in range(time_step_bound + 1):
                assumptions = [v_id(i(t)) if t < k else -v_id(i(t)) for t in range(time_step_bound)]
                if solver.solve(assumptions=assumptions):
                    solution = make_ind_solution(solver.get_model(), id_pool, time_step_bound)
                    self.on_solution(solution)
                    break
        return solution


class SatToUnsatStrategy(SearchStrategy):
    """
    Abstract class for sat-to-unsat strategies minimizing the number of time steps. Implements the main search loop,
    and subclasses decide the assumptions (and optionally extra clauses) for each call to the SAT solver.
    """

    def __init__(self, solver_name, on_solution=None):
        super().__init__(solver_name, on_solution)
        # Set by solve for use in get_assumptions and get_extra_clauses
        self.time_step_bound = None

    def solve(self, reachability_encoding: ReachabilityEncoding):
        id_pool = reachability_encoding.id_pool
        time_step_bound = require_time_step_bound(reachability_encoding, self)
        self.time_step_bound = time_step_bound
        cnf = make_ind_cnf(reachability_encoding)
        best_so_far = time_step_bound + 1
        model = None
        satisfiable = True
        solution = None
        with Solver(name=self.solver_name) as solver:
            solver.append_formula(cnf)

            while satisfiable and best_so_far > 0:
                solver.append_formula(self.get_extra_clauses(model, id_pool, best_so_far))
                assumptions = self.get_assumptions(model, id_pool, best_so_far)
                if solver.solve(assumptions=assumptions):
                    model = solver.get_model()
                    solution = make_ind_solution(model, id_pool, time_step_bound)
                    best_so_far = solution.num_time_steps
                    self.on_solution(solution)
                else:
                    satisfiable = False
        return solution

    @abstractmethod
    def get_assumptions(self, model, id_pool, best_so_far) -> list[int]:
        """
        Gets called in each iteration of the search loop for the assumptions of the next call to the SAT solver.
        Args:
            model: The last satisfying assignment, or None in the first iteration.
            id_pool: The IDPool of the reachability encoding.
            best_so_far: The number of time steps of the best solution so far, or time_step_bound + 1 in the first
                iteration.

        Returns:
            A list of assumptions (literals as integers).
        """
        pass

    def get_extra_clauses(self, model, id_pool, best_so_far) -> list[list[int]]:
        """
        Gets called in each iteration of the search loop for clauses to add to the SAT solver before the next call. The
        clauses are kept for all later calls. Takes the same arguments as get_assumptions. By default, no clauses are
        added.
        """
        return []


class GoingDownTimeStepStrategy(SatToUnsatStrategy):
    """
    Solves a reachability problem using the IND encoding (see below). This strategy uses linear reverse search for the
    minimal number of used time steps. It always requires the first k steps to be used for a solution using k steps.

    The IND encoding solves a reachability problem by defining it for every time step up to the time step bound. Each
    time step gets an assumption variable ('indicator variable', i^t) indicating whether the time step is used or not.
    Different strategies can then be employed to find the minimal number of time steps.
    """

    def get_assumptions(self, model, id_pool, best_so_far):
        v_id = id_pool.id
        return [-v_id(i(t)) for t in range(best_so_far - 1, self.time_step_bound)]


class FromMiddleTimeStepStrategy(SatToUnsatStrategy):
    """
    Solves a reachability problem using the IND encoding (see below). This strategy uses linear reverse search for the
    minimal number of used time steps. It always requires the middle k steps to be used for a solution using k steps.

    The IND encoding solves a reachability problem by defining it for every time step up to the time step bound. Each
    time step gets an assumption variable ('indicator variable', i^t) indicating whether the time step is used or not.
    Different strategies can then be employed to find the minimal number of time steps.
    """

    def get_assumptions(self, model, id_pool, best_so_far):
        v_id = id_pool.id
        b = self.time_step_bound
        first_false_ind_var = (best_so_far - 1) // 2
        last_false_ind_var = b - 1 - (best_so_far // 2)
        return [-v_id(i(t)) for t in range(first_false_ind_var, last_false_ind_var + 1) if t < b]


class AtMostTimeStepStrategy(SatToUnsatStrategy):
    """
    Solves a reachability problem using the IND encoding (see below). This strategy uses ATLEAST-clauses to enforce
    that at least one more indicator variable must be false in the next iteration. It assumes indicator variables that
    were false in the last solution to also be false in the next iteration.

    The IND encoding solves a reachability problem by defining it for every time step up to the time step bound. Each
    time step gets an assumption variable ('indicator variable', i^t) indicating whether the time step is used or not.
    Different strategies can then be employed to find the minimal number of time steps.
    """

    def get_assumptions(self, model, id_pool, best_so_far):
        if model is None:
            return []
        # The time steps that were unused in the last solution stay unused
        used_time_steps = get_used_time_steps(model, id_pool, self.time_step_bound)
        return [-id_pool.id(i(t)) for t in range(self.time_step_bound) if t not in used_time_steps]

    def get_extra_clauses(self, model, id_pool, best_so_far):
        if model is None:
            return []
        # At least one of the time steps used in the last solution must be unused
        used_time_steps = get_used_time_steps(model, id_pool, self.time_step_bound)
        return [[-id_pool.id(i(t)) for t in used_time_steps]]


class BinaryTimeStepStrategy(SearchStrategy):
    """
    Solves a reachability problem using the IND encoding (see below). This strategy uses binary search to find the
    minimal number of time steps. It always requires the first k steps to be used for a solution using k steps.

    The IND encoding solves a reachability problem by defining it for every time step up to the time step bound. Each
    time step gets an assumption variable ('indicator variable', i^t) indicating whether the time step is used or not.
    Different strategies can then be employed to find the minimal number of time steps.
    """

    def solve(self, reachability_encoding):
        id_pool = reachability_encoding.id_pool
        v_id = id_pool.id
        time_step_bound = require_time_step_bound(reachability_encoding, self)
        cnf = make_ind_cnf(reachability_encoding, consecutive_time_steps=True)
        solution = None
        with Solver(name=self.solver_name) as solver:
            solver.append_formula(cnf)
            last_unsat = -1
            best_so_far = time_step_bound
            mid = best_so_far
            # The complex boolean condition is to handle the edge case of the time step bound being 0, in which case we
            # solve once
            while last_unsat < best_so_far - 1 or (solution is None and time_step_bound == 0 and last_unsat < 0):
                # Make first 'last_unsat' time steps true (we know these steps must be used in any solution)
                assumptions = [v_id(i(t)) for t in range(last_unsat + 1) ]
                # Only allow using the first 'mid' time steps; the rest should be false
                assumptions += [-v_id(i(t)) for t in range(time_step_bound) if t >= mid]
                if solver.solve(assumptions=assumptions):
                    best_so_far = mid
                    solution = make_ind_solution(solver.get_model(), id_pool, time_step_bound)
                    self.on_solution(solution)
                else:
                    last_unsat = mid
                mid = (last_unsat + best_so_far + 1) // 2

        return solution


class MaxSatStrategy(SearchStrategy):
    """
    Abstract class to contain shared logic for MaxSatTimeStepStrategy and MaxSatActionVarStrategy.
    """

    @abstractmethod
    def make_soft_clauses(self, reachability_encoding):
        pass

    def solve(self, reachability_encoding):
        id_pool = reachability_encoding.id_pool
        time_step_bound = require_time_step_bound(reachability_encoding, self)
        cnf = make_ind_cnf(reachability_encoding, consecutive_time_steps=True)

        weighted_cnf = self.make_soft_clauses(reachability_encoding)
        weighted_cnf.extend(cnf)

        rc2 = RC2(weighted_cnf, solver=self.solver_name)
        model = rc2.compute()

        if model is None:
            # No solution was found
            return None

        solution = make_ind_solution(model, id_pool, time_step_bound)
        self.on_solution(solution)
        return solution


class MaxSatTimeStepStrategy(MaxSatStrategy):
    """
    Solves a reachability problem using the IND encoding (see below). This strategy uses MaxSAT to find the minimal
    number of time steps. It adds each indicator variable negated as a soft clause. The MaxSAT solver will maximize
    the number of satisfied soft clauses <=> minimize the number of used time steps.

    The IND encoding solves a reachability problem by defining it for every time step up to the time step bound. Each
    time step gets an assumption variable ('indicator variable', i^t) indicating whether the time step is used or not.
    Different strategies can then be employed to find the minimal number of time steps.
    """
    def make_soft_clauses(self, reachability_encoding):
        weighted_cnf = WCNF()
        v_id = reachability_encoding.id_pool.id
        # Add soft clauses with false indicator variables
        for t in range(reachability_encoding.time_step_bound):
            weighted_cnf.append([-v_id(i(t))], weight=1)
        return weighted_cnf


class MaxSatActionVarStrategy(MaxSatStrategy):
    """
    Solves a reachability problem using the IND encoding (see below). This strategy uses MaxSAT to find the minimal
    number of action variables. It adds each action variable negated as a soft clause. The MaxSAT solver will maximize
    the number of satisfied soft clauses <=> minimize the number of true action variables.

    The IND encoding solves a reachability problem by defining it for every time step up to the time step bound. Each
    time step gets an assumption variable ('indicator variable', i^t) indicating whether the time step is used or not.
    Different strategies can then be employed to find the minimal number of time steps.
    """
    def make_soft_clauses(self, reachability_encoding):
        weighted_cnf = WCNF()
        # Add soft clauses with false action variables
        for action_var in get_action_var_ids_up_to_time_k(reachability_encoding, reachability_encoding.time_step_bound):
            weighted_cnf.append([-action_var], weight=1)
        return weighted_cnf


def make_ind_cnf(reachability_encoding, consecutive_time_steps=False) -> CNF:
    """
    Returns the IND encoding of the reachability problem for time_step_bound time steps:
    I(x^0) ∧ G(x^b) ∧ ⋀_t (i^t => T(x^t, x^t+1, a^t)) ∧ (¬i^t => x^t = x^t+1), plus AtMost(action_variable_bound) on the
    action variables if the encoding has an action variable bound.
    Args:
        reachability_encoding: The encoding, which must have a time step bound.
        consecutive_time_steps: If True, only the first time steps may be used: ¬i^t => ¬i^t+1.
    """
    id_pool = reachability_encoding.id_pool
    v_id = id_pool.id
    time_step_bound = reachability_encoding.time_step_bound
    cnf = CNF()
    # Add basic reachability constraints: I(x) ∧ G(x)
    cnf.extend(reachability_encoding.get_initial_state())
    cnf.extend(reachability_encoding.get_goal_state_for_time(time_step_bound))

    for t in range(time_step_bound):
        # If the indicator variable is true, the transition predicate is enforced
        # i^t => T(x,x',a)
        transition_cnf = reachability_encoding.get_transition_predicate_for_time(t)
        add_implication_to_cnf(v_id(i(t)), transition_cnf)
        cnf.extend(transition_cnf)
        # If the indicator variable is false, the state is propagated to the next time step
        # ¬i^t => x^t = x^{t+1}
        state_variables = reachability_encoding.get_state_variables_for_time(t)
        state_variables_next = reachability_encoding.get_state_variables_for_time(t + 1)
        for (x, x_next) in zip(state_variables, state_variables_next):
            # x = x_next <=> (x or not x_next) and (not x or x_next)
            cnf.append([v_id(i(t)), v_id(x), -v_id(x_next)])
            cnf.append([v_id(i(t)), -v_id(x), v_id(x_next)])

    if consecutive_time_steps:
        for t in range(time_step_bound - 1):
            # ¬i^t => ¬i^t+1
            cnf.append([v_id(i(t)), -v_id(i(t + 1))])

    if reachability_encoding.action_variable_bound is not None:
        cnf.extend(bound_number_of_action_variables_to_time_t(reachability_encoding, time_step_bound))

    return cnf


def get_used_time_steps(model, id_pool, time_step_bound) -> list[int]:
    """
    Returns the time steps with a true indicator variable in a satisfying assignment to the IND encoding.
    """
    true_literals = set(model)
    return [t for t in range(time_step_bound) if id_pool.id(i(t)) in true_literals]


def make_ind_solution(model, id_pool, time_step_bound) -> ReachabilitySolution:
    """
    Returns the solution in a satisfying assignment to the IND encoding. It is made up of the used time steps, followed
    by the time step of the goal state (time_step_bound).
    """
    time_steps = get_used_time_steps(model, id_pool, time_step_bound) + [time_step_bound]
    return ReachabilitySolution.from_model(model, id_pool, time_steps)


def i(t):
    return AuxiliaryVariable(f"i {t}")
