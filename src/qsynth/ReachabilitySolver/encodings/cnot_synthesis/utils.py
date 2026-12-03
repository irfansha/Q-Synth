import numpy as np


def get_goal_matrix_from_cnot_circuit(circuit):
    """
    Computes the goal matrix from the given CNOT circuit by applying each CNOT gate and SWAP gate as column
    additions and column swaps of the parity matrix, beginning with the identity matrix.
    """
    number_of_qubits = circuit.num_qubits
    goal_matrix = np.eye(number_of_qubits, dtype=int)

    for circuit_instruction in circuit.data:
        if circuit_instruction.name == "cx":
            ctrl, trg = [circuit.find_bit(q).index for q in circuit_instruction.qubits]
            goal_matrix[:, trg] = (goal_matrix[:, trg] + goal_matrix[:, ctrl]) % 2
        elif circuit_instruction.name == "swap":
            i, j = [circuit.find_bit(q).index for q in circuit_instruction.qubits]
            goal_matrix[:, [i, j]] = goal_matrix[:, [j, i]]
        else:
            raise ValueError(f"Unsupported gate: {circuit_instruction.name}")

    return goal_matrix


def get_initial_state_matrix_from_variables(num_qubits, reachability_solution):
    """
    Computes the initial state matrix from the given ReachabilitySolution by reading the matrix variables at time 0.
    """
    initial_state_matrix = np.zeros((num_qubits, num_qubits))
    for var in reachability_solution.true_variables(0, "m"):
        i, j = var.params
        initial_state_matrix[i, j] = 1

    assert_one_per_row_and_col(initial_state_matrix)
    return initial_state_matrix


def assert_one_per_row_and_col(matrix):
    assert np.all(np.sum(matrix, axis=0) == 1), "Not exactly one '1' in every column"
    assert np.all(np.sum(matrix, axis=1) == 1), "Not exactly one '1' in every row"

