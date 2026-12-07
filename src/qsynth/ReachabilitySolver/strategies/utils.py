from pysat.card import CardEnc
from pysat.formula import CNF


def get_action_var_ids_up_to_time_k(reachability_encoding, k):
    """
    Returns a set containing the id's of all action variables for all time steps from 0 (inclusive) to k (exclusive).
    """
    id_pool = reachability_encoding.id_pool
    action_vars = set()
    for t in range(k):
        action_vars = action_vars.union(set(reachability_encoding.get_action_variables_for_time(t)))
    action_var_ids = set(id_pool.id(var) for var in action_vars)
    return action_var_ids


def bound_number_of_action_variables_to_time_t(reachability_encoding, t):
    """
    Returns an AtMost(k) clause on the number of action variables across all time steps up to time t, k being the
    action variable bound specified in the reachability encoding.
    """
    bound = reachability_encoding.action_variable_bound
    id_pool = reachability_encoding.id_pool
    action_var_ids = get_action_var_ids_up_to_time_k(reachability_encoding, t)
    atmost_clause = CardEnc.atmost(lits=action_var_ids, bound=bound, vpool=id_pool)
    return atmost_clause


def require_time_step_bound(reachability_encoding, strategy) -> int:
    """
    Returns the time step bound of the reachability encoding, or raises a ValueError if it is None.
    """
    if reachability_encoding.time_step_bound is None:
        raise ValueError(f"Strategy {type(strategy).__name__} requires an upper bound on the number of time steps.")
    return reachability_encoding.time_step_bound


def add_implication_to_cnf(assumption_var_id: int, cnf: CNF):
    for clause in cnf.clauses:
        clause += [-assumption_var_id]


class AuxiliaryVariable:
    """
    Unique class for auxiliary variables to avoid clashing with encoding variables
    """
    def __init__(self, string):
        self.string = string

    def __eq__(self, other):
        if isinstance(other, AuxiliaryVariable):
            return self.string == other.string
        return False

    def __hash__(self):
        return hash(self.string)
