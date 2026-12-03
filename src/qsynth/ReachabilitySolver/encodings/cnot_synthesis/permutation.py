from abc import ABC, abstractmethod

import numpy as np
from pysat.card import CardEnc
from pysat.formula import CNF, IDPool
from qiskit import QuantumCircuit

from qsynth.ReachabilitySolver.encodings.cnot_synthesis.utils import \
    get_initial_state_matrix_from_variables
from qsynth.ReachabilitySolver.encodings.cnot_synthesis.variables import m, p
from qsynth.ReachabilitySolver.framework.reachability_solution import ReachabilitySolution
from qsynth.ReachabilitySolver.framework.variable import Variable
from qsynth.Utilities.result import MappingResult


class QubitPermutation(ABC):
    """
    Where the CNOT encoding lets the output qubits be permuted: nowhere (S), in the initial state (W), or in the goal
    state (W+R). Decides the initial state, the goal state, and how a solution is decoded into a circuit and a qubit
    mapping. By default, the initial state is the identity matrix and the goal state is the goal matrix.
    """

    def __init__(self, num_qubits: int, id_pool: IDPool, goal_matrix: np.ndarray):
        self.num_qubits = num_qubits
        self.id_pool = id_pool
        self.goal_matrix = goal_matrix

    def get_initial_state(self) -> CNF:
        v_id = self.id_pool.id
        cnf = CNF()

        # Exactly one 1 in each row
        for r in range(self.num_qubits):
            exactly_one = CardEnc.equals(lits=[v_id(m(r, c, 0)) for c in range(self.num_qubits)], bound=1,
                                         vpool=self.id_pool)
            cnf.extend(exactly_one)

        # 1's in the diagonal
        for q in range(self.num_qubits):
            cnf.append([v_id(m(q, q, 0))])

        return cnf

    def get_goal_state_for_time(self, t) -> CNF:
        v_id = self.id_pool.id
        cnf = CNF()

        # The state matrix should correspond to the goal matrix
        for i in range(self.num_qubits):
            for j in range(self.num_qubits):
                if self.goal_matrix[i][j] == 1:
                    cnf.append([v_id(m(i, j, t))])
                else:
                    cnf.append([-v_id(m(i, j, t))])
        return cnf

    def get_state_variables_for_time(self, t) -> list[Variable]:
        """
        Returns the state variables that the permutation adds besides the parity matrix. By default, there are none.
        """
        return []

    @abstractmethod
    def decode(self, cx_sequence: list[list[tuple[int, int]]],
               reachability_solution: ReachabilitySolution) -> MappingResult:
        """
        Returns the circuit of the CNOTs in cx_sequence, together with the qubit mapping of the solution.
        """
        pass


class NoPermutation(QubitPermutation):
    """
    S (and S+R): the output qubits are not permuted.
    """

    def decode(self, cx_sequence, reachability_solution):
        circuit = QuantumCircuit(self.num_qubits)
        # Apply all CNOT gates
        for cnots in cx_sequence:
            for control, target in cnots:
                circuit.cx(control, target)
        return MappingResult(circuit)


class InitialPermutation(QubitPermutation):
    """
    W: the initial state is any permutation matrix, so the output qubits can be permuted freely. Only used without a
    coupling graph.
    """

    def get_initial_state(self):
        v_id = self.id_pool.id
        cnf = CNF()

        # Initial state should be a permutation of the identity matrix
        for r in range(self.num_qubits):
            # Exactly one 1 in each row
            exactly_one_in_row = CardEnc.equals(lits=[v_id(m(r, c, 0)) for c in range(self.num_qubits)], bound=1,
                                                vpool=self.id_pool)
            cnf.extend(exactly_one_in_row)
        for c in range(self.num_qubits):
            # Exactly one 1 in each column
            exactly_one_in_column = CardEnc.equals(lits=[v_id(m(r, c, 0)) for r in range(self.num_qubits)], bound=1,
                                                   vpool=self.id_pool)
            cnf.extend(exactly_one_in_column)

        return cnf

    def decode(self, cx_sequence, reachability_solution):
        circuit = QuantumCircuit(self.num_qubits)
        mapping = {}

        # Get permutation of initial matrix as pairs of qubits
        # E.g. [ (0,4), (4,0) ] means that column 0 refers to qubit 4 and vice versa
        initial_state_matrix = get_initial_state_matrix_from_variables(self.num_qubits, reachability_solution)
        permutation = np.argwhere(initial_state_matrix == 1)

        for qi, qj in permutation:
            # If entry (i,j) is 1 in initial state matrix then qubit j will map to qubit i
            mapping[qj] = qi

        for cnots in cx_sequence:
            for control, target in cnots:
                # Apply all CNOT gates while considering the mapping of the initial state
                circuit.cx(mapping[control], mapping[target])

        return MappingResult(circuit, final_mapping=mapping)


class GoalPermutation(QubitPermutation):
    """
    W+R: the goal state is the goal matrix with its columns permuted, as given by the variables p(j, k, t). Used with a
    coupling graph, where the initial state must be the identity matrix.
    """

    def get_goal_state_for_time(self, t):
        v_id = self.id_pool.id
        n = self.num_qubits
        cnf = CNF()

        # We need to handle permutation of the goal matrix.
        # The permutation is a 1:1 mapping between columns j in the state matrix and columns k in the goal matrix
        for j in range(n):
            for k in range(n):
                for i in range(n):
                    if self.goal_matrix[i, k] == 1:
                        # If entry (i,k) is true in the goal matrix and column j in the state matrix maps
                        # to column k in the goal matrix, then (i,j) should be true in the state matrix.
                        cnf.append([-v_id(p(j, k, t)), v_id(m(i, j, t))])
                    else:
                        # Vice versa
                        cnf.append([-v_id(p(j, k, t)), -v_id(m(i, j, t))])

        for j in range(n):
            # Each column in the state matrix maps to exactly one column in the goal matrix
            exactly_one_column_in_goal_matrix = CardEnc.equals(
                lits=[v_id(p(j, k, t)) for k in range(n)],
                bound=1,
                vpool=self.id_pool)
            cnf.extend(exactly_one_column_in_goal_matrix)

        for k in range(n):
            # Each column in the goal matrix maps to exactly one column in the state matrix
            exactly_one_column_in_state_matrix = CardEnc.equals(
                lits=[v_id(p(j, k, t)) for j in range(n)],
                bound=1,
                vpool=self.id_pool)
            cnf.extend(exactly_one_column_in_state_matrix)

        return cnf

    def get_state_variables_for_time(self, t):
        n = self.num_qubits
        return [p(i, j, t) for i in range(n) for j in range(n)]

    def decode(self, cx_sequence, reachability_solution):
        circuit = QuantumCircuit(self.num_qubits)
        mapping = {}

        for cnots in cx_sequence:
            for control, target in cnots:
                # Apply all CNOT gates
                circuit.cx(control, target)

        for var in reachability_solution.true_variables(-1, "p"):
            # Permutation variables p_{j,k,t} in the goal state
            j, k = var.params
            mapping[k] = j

        # Add mapping for unpermuted qubits
        for qi in range(self.num_qubits):
            if qi not in mapping:
                mapping[qi] = qi

        return MappingResult(circuit, final_mapping=mapping)
