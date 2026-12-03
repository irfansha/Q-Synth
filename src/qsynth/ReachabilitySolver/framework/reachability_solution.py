from typing import Optional, Sequence

from pysat.formula import IDPool

from qsynth.ReachabilitySolver.framework.variable import Variable


class ReachabilitySolution:
    """
    A solution with k time steps to a reachability problem: the true variables at each time step 0, ..., k.
    Time step 0 holds the initial state and time step k the goal state, and the actions at time step t lead from state
    t to state t+1. Time steps are renumbered to be consecutive, so a solution looks the same whichever strategy found
    it.
    """

    def __init__(self, true_variables_by_time_step: list[list[Variable]]):
        """
        Args:
            true_variables_by_time_step: The true variables at each time step 0, ..., k. The time step of each variable
                should match its index in the list.
        """
        # Index each time step by variable name for the lookups in true_variables
        self._time_steps: list[dict[str, list[Variable]]] = []
        for variables in true_variables_by_time_step:
            variables_by_name = {}
            for var in variables:
                variables_by_name.setdefault(var.name, []).append(var)
            self._time_steps.append(variables_by_name)

    @classmethod
    def from_model(cls, model: list[int], id_pool: IDPool, time_steps: Sequence[int]) -> "ReachabilitySolution":
        """
        Makes a ReachabilitySolution from a satisfying assignment to a SAT encoding of a reachability problem.
        Args:
            model: The satisfying assignment.
            id_pool: The IDPool of the ReachabilityEncoding.
            time_steps: The time steps of the encoding that make up the solution, in increasing order. For example,
                range(k + 1) for a solution in k steps, or the used time steps followed by time_step_bound for the IND
                encoding. Variables at other time steps are left out, and variables at time_steps[j] get time step j.
        """
        new_time_step = {t: j for j, t in enumerate(time_steps)}
        true_variables_by_time_step = [[] for _ in time_steps]
        for lit in model:
            if lit < 0:
                continue
            var = id_pool.obj(lit)
            # Skip the auxiliary variables of the search strategy
            if not isinstance(var, Variable) or var.time_step not in new_time_step:
                continue
            j = new_time_step[var.time_step]
            true_variables_by_time_step[j].append(Variable(var.name, var.params, j))
        return cls(true_variables_by_time_step)

    @property
    def num_time_steps(self) -> int:
        """
        The number of time steps k, i.e., the number of transitions from the initial state to the goal state.
        """
        return len(self._time_steps) - 1

    def true_variables(self, t: int, name: Optional[str] = None) -> list[Variable]:
        """
        Returns the true variables at time step t, or only those named `name` if it is given. A negative t counts from
        the goal state, e.g., t=-1 gives the variables at the goal state.
        """
        variables_by_name = self._time_steps[t]
        if name is not None:
            return list(variables_by_name.get(name, []))
        return [var for variables in variables_by_name.values() for var in variables]
