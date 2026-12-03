import numpy as np
from pysat.formula import CNF
from qiskit import QuantumCircuit

from qsynth.ReachabilitySolver.encodings.cnot_rz_synthesis.cnot_rz_utils import remove_gates_by_name, e, ar, \
    get_goal_matrix_and_phase_polynomial_from_cnot_rz_circuit, get_rz_sequence_from_solution, \
    get_cnot_rz_circuit_converted_to_z_t_tdg_s_sdg
from qsynth.ReachabilitySolver.encodings.cnot_synthesis.cnot_reachability_encoding import CnotReachabilityEncoding
from qsynth.ReachabilitySolver.encodings.cnot_synthesis.utils import \
    get_initial_state_matrix_from_variables
from qsynth.ReachabilitySolver.encodings.cnot_synthesis.variables import m
from qsynth.ReachabilitySolver.framework.reachability_encoding import ReachabilityEncoding
from qsynth.ReachabilitySolver.framework.reachability_solution import ReachabilitySolution
from qsynth.ReachabilitySolver.framework.variable import Variable
from qsynth.Utilities.result import MappingResult


class CnotRzReachabilityEncoding(ReachabilityEncoding):
    def __init__(self,
                 circuit: QuantumCircuit,
                 qubit_permutation=False,
                 coupling_graph=None,
                 metric="cx-count",
                 transition_encoding_for_count="qubic",
                 bound_metric=None,
                 bound_value=None,
                 ):
        cnot_circuit = remove_gates_by_name(circuit, "rz")
        self.cnot_encoding = CnotReachabilityEncoding(
            circuit=cnot_circuit,
            qubit_permutation=qubit_permutation,
            coupling_graph=coupling_graph,
            metric=metric,
            transition_encoding_for_count=transition_encoding_for_count,
            bound_metric=bound_metric,
            bound_value=bound_value,
        )
        super().__init__(self.cnot_encoding.time_step_bound, self.cnot_encoding.action_variable_bound)
        self.id_pool = self.cnot_encoding.id_pool

        _, state_to_phase = get_goal_matrix_and_phase_polynomial_from_cnot_rz_circuit(circuit)
        self.rz_gates = []
        for state, theta in state_to_phase.items():
            self.rz_gates.append((theta, state))

    def get_initial_state(self) -> CNF:
        cnf = self.cnot_encoding.get_initial_state()
        v_id = self.id_pool.id

        for r in range(len(self.rz_gates)):
            cnf.append([v_id(e(r, 0))])

        return cnf

    def get_goal_state_for_time(self, t) -> CNF:
        cnf = self.cnot_encoding.get_goal_state_for_time(t)
        v_id = self.id_pool.id
        n = self.cnot_encoding.circuit.num_qubits

        for r in range(len(self.rz_gates)):
            cnf.append([-v_id(e(r, t))] + [v_id(ar(r, q, t)) for q in range(n)])

        cnf.extend(self._get_applied_rotation_constraints_for_time(t))

        return cnf

    def get_transition_predicate_for_time(self, t) -> CNF:
        cnf = self.cnot_encoding.get_transition_predicate_for_time(t)
        v_id = self.id_pool.id
        n = self.cnot_encoding.circuit.num_qubits

        # Extend disjunction of ar (applied rotation) variables
        # Each rotation should happen on some qubit at some time step
        for r in range(len(self.rz_gates)):
            cnf.append([-v_id(e(r, t))] + [v_id(ar(r, q, t)) for q in range(n)] + [v_id(e(r, t + 1))])

        cnf.extend(self._get_applied_rotation_constraints_for_time(t))

        return cnf

    def _get_applied_rotation_constraints_for_time(self, t):
        cnf = CNF()
        v_id = self.id_pool.id
        n = self.cnot_encoding.circuit.num_qubits

        # ar_{r,q} <=> the state on qubit q matches rotation r
        for r, rz_gate_tuple in enumerate(self.rz_gates):
            theta, state = rz_gate_tuple
            for q in range(n):
                # ar_{r,q} => AND(m_{i,q} if state[i] else -m_{i,q} for 0 ≤ i < n)
                for i in range(n):
                    if state[i]:
                        cnf.append([ -v_id(ar(r, q, t)), v_id(m(i, q, t))])
                    else:
                        cnf.append([ -v_id(ar(r, q, t)), -v_id(m(i, q, t))])
                # ar_{r,q} <= AND(m_{i,q} if state[i] else -m_{i,q} for 0 ≤ i < n)
                cnf.append([ v_id(ar(r, q, t)) ] + [ -v_id(m(i, q, t)) if state[i]
                                                     else --v_id(m(i, q, t)) for i in range(n)])
        return cnf


    def get_state_variables_for_time(self, t) -> list[Variable]:
        state_vars = self.cnot_encoding.get_state_variables_for_time(t)
        for r in range(len(self.rz_gates)):
            state_vars.append(e(r, t))
            for q in range(self.cnot_encoding.circuit.num_qubits):
                state_vars.append(ar(r, q, t))
        return state_vars

    def get_action_variables_for_time(self, t) -> list[Variable]:
        action_vars = self.cnot_encoding.get_action_variables_for_time(t)
        return action_vars

    def decode_reachability_solution(self, reachability_solution: ReachabilitySolution):
        num_qubits = self.cnot_encoding.circuit.num_qubits
        circuit = QuantumCircuit(num_qubits)

        cx_sequence = self.cnot_encoding.get_cx_sequence(reachability_solution)
        rz_sequence = get_rz_sequence_from_solution(reachability_solution)

        initial_state_matrix = get_initial_state_matrix_from_variables(num_qubits, reachability_solution)
        permutation = np.argwhere(initial_state_matrix == 1)
        mapping = {}

        for qi, qj in permutation:
            # If entry (i,j) is 1 in initial state matrix then qubit j will map to qubit i
            mapping[qj] = qi

        for timestep, rz_gates in enumerate(rz_sequence):
            # Apply rotations before CNOT gates
            for rz_index, qubit in rz_gates:
                theta, _ = self.rz_gates[rz_index]
                circuit.rz(theta, mapping[qubit])
            if timestep == len(cx_sequence):
                # The Rz sequence includes the goal state, so it is a time step longer than the CNOT sequence
                break
            for ctrl, trg in cx_sequence[timestep]:
                circuit.cx(mapping[ctrl], mapping[trg])

        for var in reachability_solution.true_variables(-1, "p"):
            # Permutation variables p_{j,k,t} in the goal state
            j, k = var.params
            mapping[k] = j

        circuit = get_cnot_rz_circuit_converted_to_z_t_tdg_s_sdg(circuit)
        return MappingResult(circuit, final_mapping=mapping)
