from typing import Optional

from qiskit import QuantumCircuit

from qsynth.ReachabilitySolver.encodings.cnot_synthesis.utils import \
    get_goal_matrix_from_cnot_circuit
from qsynth.ReachabilitySolver.encodings.cnot_synthesis.metrics import uses_single_cnot_transitions, \
    compute_time_step_and_action_variable_bounds
from qsynth.ReachabilitySolver.encodings.cnot_synthesis.permutation import NoPermutation, InitialPermutation, \
    GoalPermutation
from qsynth.ReachabilitySolver.encodings.cnot_synthesis.transitions import SingleCnotTransitions, \
    CnotLayerTransitions
from qsynth.ReachabilitySolver.encodings.cnot_synthesis.variables import m
from qsynth.ReachabilitySolver.framework.reachability_encoding import ReachabilityEncoding


class CnotReachabilityEncoding(ReachabilityEncoding):
    """
    Reachability encoding of CNOT synthesis. The state is the parity matrix m(r, c, t), which goes from the identity
    matrix to the parity matrix of the input circuit. The encoding is assembled from two parts:
    - the transitions (transitions.py): one CNOT (SingleCnotTransitions) or one layer of CNOTs (CnotLayerTransitions)
      per time step, chosen by the metric and bound metric,
    - the qubit permutation (permutation.py): none (S, and S+R with a coupling graph), in the initial state (W), or in
      the goal state (W+R).
    """

    def __init__(
            self,
            circuit: QuantumCircuit,
            qubit_permutation: bool,
            coupling_graph: Optional[list[list[int]]],
            metric: str,
            transition_encoding_for_count: str,
            bound_metric: Optional[str] = None,
            bound_value: Optional[int] = None,
    ):
        """
        Args:
            circuit: The CNOT circuit to synthesize.
            qubit_permutation: Whether the output qubits may be permuted.
            coupling_graph: The allowed (control, target) pairs, or None if all pairs are allowed.
            metric: The metric to optimize ("cx-count" or "cx-depth").
            transition_encoding_for_count: The column addition for single-CNOT transitions ("qubic" or "quadratic").
            bound_metric: Optionally, the metric to bound ("cx-count" or "cx-depth", different from metric).
            bound_value: The bound on the bound metric (required if bound_metric is given).
        """
        time_step_bound, action_variable_bound = compute_time_step_and_action_variable_bounds(
            circuit, metric, bound_metric, bound_value, coupling_graph, qubit_permutation)
        super().__init__(time_step_bound, action_variable_bound)

        self.circuit = circuit
        num_qubits = circuit.num_qubits

        if coupling_graph is None:
            # Let coupling graph include all qubit pairs
            self.coupling_graph = [[qi, qj] for qi in range(num_qubits) for qj in range(num_qubits) if qi != qj]
        else:
            self.coupling_graph = coupling_graph

        if uses_single_cnot_transitions(metric, bound_metric):
            self.transitions = SingleCnotTransitions(num_qubits, self.id_pool, self.coupling_graph,
                                                     transition_encoding_for_count)
        else:
            self.transitions = CnotLayerTransitions(num_qubits, self.id_pool, self.coupling_graph)

        goal_matrix = get_goal_matrix_from_cnot_circuit(circuit)
        if not qubit_permutation:
            self.permutation = NoPermutation(num_qubits, self.id_pool, goal_matrix)
        elif coupling_graph is None:
            self.permutation = InitialPermutation(num_qubits, self.id_pool, goal_matrix)
        else:
            self.permutation = GoalPermutation(num_qubits, self.id_pool, goal_matrix)

    def get_initial_state(self):
        return self.permutation.get_initial_state()

    def get_goal_state_for_time(self, t):
        return self.permutation.get_goal_state_for_time(t)

    def get_transition_predicate_for_time(self, t):
        return self.transitions.get_transition_predicate_for_time(t)

    def get_state_variables_for_time(self, t):
        n = self.circuit.num_qubits
        # The parity matrix, and the extra state variables of the parts
        state_variables = [m(i, j, t) for i in range(n) for j in range(n)]
        state_variables += self.transitions.get_state_variables_for_time(t)
        state_variables += self.permutation.get_state_variables_for_time(t)
        return state_variables

    def get_action_variables_for_time(self, t):
        return self.transitions.get_action_variables_for_time(t)

    def get_cx_sequence(self, reachability_solution):
        """
        Returns the CNOTs of each time step of the solution as (ctrl, trg) pairs.
        """
        return self.transitions.get_cx_sequence(reachability_solution)

    def decode_reachability_solution(self, reachability_solution):
        return self.permutation.decode(self.get_cx_sequence(reachability_solution), reachability_solution)
