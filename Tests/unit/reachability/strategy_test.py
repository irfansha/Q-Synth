import pytest
from pysat.card import CardEnc
from pysat.formula import CNF

from qsynth.ReachabilitySolver.framework.reachability_encoding import ReachabilityEncoding
from qsynth.ReachabilitySolver.framework.variable import Variable
from qsynth.ReachabilitySolver.strategies.registry import make_search_strategy, STRATEGIES


def b(i, t):
    return Variable(name="b", params=[i], time_step=t)


def flip(i, t):
    return Variable(name="flip", params=[i], time_step=t)


class BitFlipEncoding(ReachabilityEncoding):
    """
    Toy encoding for tests.
    
    Flips n bits from all 0 to all 1, flipping at most one bit per time step. The optimal solution has n time steps
    and n true action variables, but non-optimal solutions may leave time steps empty or flip a bit several times.
    """

    def __init__(self, n, time_step_bound):
        super().__init__(time_step_bound)
        self.n = n

    def get_initial_state(self):
        return CNF(from_clauses=[[-self.id_pool.id(b(i, 0))] for i in range(self.n)])

    def get_goal_state_for_time(self, t):
        return CNF(from_clauses=[[self.id_pool.id(b(i, t))] for i in range(self.n)])

    def get_transition_predicate_for_time(self, t):
        v_id = self.id_pool.id
        cnf = CNF()
        cnf.extend(CardEnc.atmost(lits=[v_id(flip(i, t)) for i in range(self.n)], bound=1, vpool=self.id_pool))
        for i in range(self.n):
            # flip_i => (b_i != b'_i)
            cnf.append([-v_id(flip(i, t)), v_id(b(i, t)), v_id(b(i, t + 1))])
            cnf.append([-v_id(flip(i, t)), -v_id(b(i, t)), -v_id(b(i, t + 1))])
            # ¬flip_i => (b_i = b'_i)
            cnf.append([v_id(flip(i, t)), v_id(b(i, t)), -v_id(b(i, t + 1))])
            cnf.append([v_id(flip(i, t)), -v_id(b(i, t)), v_id(b(i, t + 1))])
        return cnf

    def get_state_variables_for_time(self, t):
        return [b(i, t) for i in range(self.n)]

    def get_action_variables_for_time(self, t):
        return [flip(i, t) for i in range(self.n)]

    def decode_reachability_solution(self, reachability_solution):
        return reachability_solution


def cost(solution, minimize):
    if minimize == "time_steps":
        return solution.num_time_steps
    return sum(len(solution.true_variables(t, "flip")) for t in range(solution.num_time_steps))


ALL_STRATEGIES = [(minimize, strategy) for minimize, strategies in STRATEGIES.items() for strategy in strategies]


@pytest.mark.parametrize("minimize, strategy", ALL_STRATEGIES)
def test_on_solution_is_called_with_every_solution(minimize, strategy):
    # The solutions passed to on_solution should improve, and the last one should be the optimal solution returned
    reported = []
    search_strategy = make_search_strategy(strategy, "cd30", minimize=minimize, on_solution=reported.append)
    solution = search_strategy.solve(BitFlipEncoding(n=4, time_step_bound=8))

    assert cost(solution, minimize) == 4
    assert len(reported) > 0
    assert reported[-1] is solution
    costs = [cost(s, minimize) for s in reported]
    assert all(earlier > later for earlier, later in zip(costs, costs[1:]))


@pytest.mark.parametrize("minimize, strategy", ALL_STRATEGIES)
def test_on_solution_is_not_called_without_solution(minimize, strategy):
    # 4 bits cannot be flipped in 3 time steps
    reported = []
    search_strategy = make_search_strategy(strategy, "cd30", minimize=minimize, on_solution=reported.append)

    assert search_strategy.solve(BitFlipEncoding(n=4, time_step_bound=3)) is None
    assert reported == []
