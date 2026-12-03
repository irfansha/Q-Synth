from abc import ABC, abstractmethod

from pysat.card import CardEnc
from pysat.formula import CNF, IDPool

from qsynth.ReachabilitySolver.encodings.cnot_synthesis.variables import m, ctrl, trg, cnot, extr
from qsynth.ReachabilitySolver.framework.reachability_solution import ReachabilitySolution
from qsynth.ReachabilitySolver.framework.variable import Variable


class Transitions(ABC):
    """
    The transitions of the CNOT encoding: which CNOTs a time step applies, and how they change the parity matrix.
    """

    def __init__(self, num_qubits: int, id_pool: IDPool, coupling_graph: list[list[int]]):
        self.num_qubits = num_qubits
        self.id_pool = id_pool
        self.coupling_graph = coupling_graph

    @abstractmethod
    def get_transition_predicate_for_time(self, t) -> CNF:
        pass

    def get_state_variables_for_time(self, t) -> list[Variable]:
        """
        Returns the state variables that the transitions add besides the parity matrix. By default, there are none.
        """
        return []

    @abstractmethod
    def get_action_variables_for_time(self, t) -> list[Variable]:
        pass

    @abstractmethod
    def get_cx_sequence(self, reachability_solution: ReachabilitySolution) -> list[list[tuple[int, int]]]:
        """
        Given a ReachabilitySolution with k time steps, compute a list of lists of CNOT gates as (ctrl, trg) pairs for
        each time step 0, ..., k-1.
        """
        pass


class SingleCnotTransitions(Transitions):
    """
    One CNOT per time step, given by the variables ctrl(i, t) and trg(j, t). Used for cx-count without a bound metric.
    """

    def __init__(self, num_qubits: int, id_pool: IDPool, coupling_graph: list[list[int]], column_addition: str):
        """
        Args:
            column_addition: "quadratic" for QuadraticColumnAddition, and otherwise ("qubic") CubicColumnAddition.
        """
        super().__init__(num_qubits, id_pool, coupling_graph)
        column_addition_class = QuadraticColumnAddition if column_addition == "quadratic" else CubicColumnAddition
        self.column_addition = column_addition_class(num_qubits, id_pool, coupling_graph)

    def get_transition_predicate_for_time(self, t):
        v_id = self.id_pool.id
        n = self.num_qubits
        cnf = CNF()

        # Exactly one ctrl and trg
        cnf.extend(CardEnc.equals(lits=[v_id(ctrl(i, t)) for i in range(n)], bound=1, vpool=self.id_pool))
        cnf.extend(CardEnc.equals(lits=[v_id(trg(i, t)) for i in range(n)], bound=1, vpool=self.id_pool))

        # Only CNOT on connected qubit pairs
        for i in range(n):
            for j in range(n):
                if [i, j] not in self.coupling_graph:
                    cnf.append([-v_id(ctrl(i, t)), -v_id(trg(j, t))])

        # Column addition
        cnf.extend(self.column_addition.get_column_addition_for_time(t).clauses)

        return cnf

    def get_action_variables_for_time(self, t):
        action_variables = []

        for i in range(self.num_qubits):
            action_variables.append(ctrl(i, t))
            action_variables.append(trg(i, t))

        action_variables += self.column_addition.get_action_variables_for_time(t)

        return action_variables

    def get_cx_sequence(self, reachability_solution):
        cx_sequence = []
        for t in range(reachability_solution.num_time_steps):
            # There is exactly one ctrl and one trg variable at each time step
            [ctrl_var] = reachability_solution.true_variables(t, "ctrl")
            [trg_var] = reachability_solution.true_variables(t, "trg")
            cx_sequence.append([(ctrl_var.params[0], trg_var.params[0])])
        return cx_sequence


class CnotLayerTransitions(Transitions):
    """
    One layer of CNOTs on disjoint qubits per time step, given by the variables cnot(i, j, t). Used for cx-depth, and
    whenever there is a bound metric.
    """

    def get_transition_predicate_for_time(self, t):
        v_id = self.id_pool.id
        n = self.num_qubits
        cnf = CNF()

        # No CNOT gates on unconnected qubit pairs
        for i in range(n):
            for j in range(n):
                if [i, j] not in self.coupling_graph:
                    cnf.append([-v_id(cnot(i, j, t))])

        # At most one CNOT gate per qubit
        for q in range(n):
            cnot_gates_including_q = [v_id(cnot(i, j, t)) for i, j in self.coupling_graph if i == q or j == q]
            at_most_one_cnot = CardEnc.atmost(lits=cnot_gates_including_q, bound=1, vpool=self.id_pool)
            cnf.extend(at_most_one_cnot)

        # At least one CNOT gate per time step (for efficiency)
        at_least_one_cnot_gate = [v_id(cnot(i, j, t)) for i, j in self.coupling_graph]
        cnf.append(at_least_one_cnot_gate)

        # trg_j is true <=> some cnot_{i,j} is true
        for j in range(n):
            # trg_j => (cnot_{0,j} ∨ ... ∨ cnot_{n-1,j})
            cnf.append([-v_id(trg(j, t))] + [v_id(cnot(i, j, t)) for i in range(n)])
            # (cnot_{0,j} ∨ ... ∨ cnot_{n-1,j}) => trg_j
            # (¬cnot_{0,j} ∧ ... ∧ ¬cnot_{n-1,j}) ∨ trg_j
            for i in range(n):
                cnf.append([-v_id(cnot(i, j, t)), v_id(trg(j, t))])

        # Do column addition
        for i, j in self.coupling_graph:
            for r in range(n):
                # (cnot_{i,j} ∧ m_r,i) => (m_r,j ≠ m'_r,j)
                cnf.append([-v_id(cnot(i, j, t)), v_id(m(r, i, t)),
                            v_id(m(r, j, t)), -v_id(m(r, j, t + 1))])
                cnf.append([-v_id(cnot(i, j, t)), v_id(m(r, i, t)),
                            -v_id(m(r, j, t)), v_id(m(r, j, t + 1))])

                # (cnot_{i,j} ∧ ¬m_r,i) => (m_r,j = m'_r,j)
                cnf.append([-v_id(cnot(i, j, t)), -v_id(m(r, i, t)),
                            -v_id(m(r, j, t)), -v_id(m(r, j, t + 1))])
                cnf.append([-v_id(cnot(i, j, t)), -v_id(m(r, i, t)),
                            v_id(m(r, j, t)), v_id(m(r, j, t + 1))])

        # Propagate all columns ≠ trg
        cnf.extend(make_column_propagation_for_time(t, n, self.id_pool))

        return cnf

    def get_state_variables_for_time(self, t):
        return [trg(i, t) for i in range(self.num_qubits)]

    def get_action_variables_for_time(self, t):
        action_variables = []
        n = self.num_qubits

        for i in range(n):
            for j in range(n):
                if i == j: continue
                action_variables.append(cnot(i, j, t))

        return action_variables

    def get_cx_sequence(self, reachability_solution):
        cx_sequence = []
        for t in range(reachability_solution.num_time_steps):
            cx_sequence.append([tuple(var.params) for var in reachability_solution.true_variables(t, "cnot")])
        return cx_sequence


class ColumnAddition(ABC):
    """
    How SingleCnotTransitions encode adding the control column to the target column of the parity matrix.
    """

    def __init__(self, num_qubits: int, id_pool: IDPool, coupling_graph: list[list[int]]):
        self.num_qubits = num_qubits
        self.id_pool = id_pool
        self.coupling_graph = coupling_graph

    @abstractmethod
    def get_column_addition_for_time(self, t) -> CNF:
        pass

    @abstractmethod
    def get_action_variables_for_time(self, t) -> list[Variable]:
        pass


class CubicColumnAddition(ColumnAddition):
    """
    The column addition of the thesis, with clauses over ctrl, trg and the matrix entries (cubic in the number of
    qubits).
    """

    def get_column_addition_for_time(self, t):
        v_id = self.id_pool.id
        n = self.num_qubits
        cnf = CNF()

        # Do column addition
        for i, j in self.coupling_graph:
            for r in range(n):
                # (ctrl_i ∧ trg_j ∧ m_r,i) => (m_r,j ≠ m'_r,j)
                cnf.append([-v_id(ctrl(i, t)), -v_id(trg(j, t)), v_id(m(r, i, t)),
                            v_id(m(r, j, t)), -v_id(m(r, j, t + 1))])
                cnf.append([-v_id(ctrl(i, t)), -v_id(trg(j, t)), v_id(m(r, i, t)),
                            -v_id(m(r, j, t)), v_id(m(r, j, t + 1))])

                # (ctrl_i ∧ trg_j ∧ ¬m_r,i) => (m_r,j = m'_r,j)
                cnf.append([-v_id(ctrl(i, t)), -v_id(trg(j, t)), -v_id(m(r, i, t)),
                            -v_id(m(r, j, t)), -v_id(m(r, j, t + 1))])
                cnf.append([-v_id(ctrl(i, t)), -v_id(trg(j, t)), -v_id(m(r, i, t)),
                            v_id(m(r, j, t)), v_id(m(r, j, t + 1))])

        # Propagate all columns ≠ trg
        cnf.extend(make_column_propagation_for_time(t, n, self.id_pool))

        return cnf

    def get_action_variables_for_time(self, t):
        return []


class QuadraticColumnAddition(ColumnAddition):
    """
    Copies the control column to the variables extr(r, t) and adds them to the target column (quadratic in the number
    of qubits).
    """

    def get_column_addition_for_time(self, t):
        v_id = self.id_pool.id
        n = self.num_qubits
        cnf = CNF()

        # Copy ctrl to extr
        for c in range(n):
            for r in range(n):
                # ctrl_c => extr_r = m_r,c
                cnf.append([-v_id(ctrl(c, t)),
                            v_id(extr(r, t)), -v_id(m(r, c, t))])
                cnf.append([-v_id(ctrl(c, t)),
                            -v_id(extr(r, t)), v_id(m(r, c, t))])

        # Add extr to trg
        for c in range(n):
            for r in range(n):
                # (trg_c ∧ extr_r) => (m_r,c ≠ m'_r,c)
                cnf.append([-v_id(trg(c, t)), -v_id(extr(r, t)),
                            v_id(m(r, c, t)), v_id(m(r, c, t + 1))])
                cnf.append([-v_id(trg(c, t)), -v_id(extr(r, t)),
                            -v_id(m(r, c, t)), -v_id(m(r, c, t + 1))])

                # (¬trg_c v ¬extr_r) => (m_r,c = m'_r,c)
                cnf.append([v_id(trg(c, t)),
                            v_id(m(r, c, t)), -v_id(m(r, c, t + 1))])
                cnf.append([v_id(trg(c, t)),
                            -v_id(m(r, c, t)), v_id(m(r, c, t + 1))])
                cnf.append([v_id(extr(r, t)),
                            v_id(m(r, c, t)), -v_id(m(r, c, t + 1))])
                cnf.append([v_id(extr(r, t)),
                            -v_id(m(r, c, t)), v_id(m(r, c, t + 1))])

        return cnf

    def get_action_variables_for_time(self, t):
        return [extr(i, t) for i in range(self.num_qubits)]


def make_column_propagation_for_time(t, num_qubits, id_pool):
    """
    Returns the clauses that copy every column of the parity matrix that is not a CNOT target from time t to t+1.
    """
    v_id = id_pool.id
    n = num_qubits
    cnf = CNF()

    # Propagate all columns ≠ trg
    for i in range(n):
        for r in range(n):
            # ¬trg_i => (m_r,i = m'_r,i)
            cnf.append([v_id(trg(i, t)), v_id(m(r, i, t)), -v_id(m(r, i, t + 1))])
            cnf.append([v_id(trg(i, t)), -v_id(m(r, i, t)), v_id(m(r, i, t + 1))])

    return cnf
