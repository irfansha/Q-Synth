from typing import Optional

from qiskit import QuantumCircuit

clifford_gates = set(["id", "x", "y", "z", "h", "s", "sdg", "cx", "cz", "cy", "swap"])


# The dag is a dictionary with entries gate_idx -> [gate_idx, ...]
# The initial entry (root of dag) is -1
def compute_dag(circuit):
    # initialize dag
    G = len(circuit.data)  # number of gates
    dag = dict()
    dag[-1] = []
    for q in range(G):
        dag[q] = []

    # initialize last gate per qubit
    N = circuit.num_qubits  # number of qbits
    last_gate = [-1] * N

    # add all gates to dag, with dependency on last gate per qubit-
    for gate in range(G):
        for qubit in circuit.data[gate].qubits:
            q = qubit._index
            dag[last_gate[q]].append(gate)
            last_gate[q] = gate
    return dag

# Relaxed DAG which takes gate commutation into account
def compute_dag_relaxed(circuit: QuantumCircuit):

    # Structure of the DAG
    # Root node (-1)
    # dag[gate_idx] = [gate_id1, gate_id2, ...]
    # s.t. those gates come immediately after gate_idx, on the affected qubits

    # Initialize DAG structure
    G = len(circuit.data)  # number of gates
    dag = dict()
    dag[-1] = range(G) # important!
    for q in range(G):
        dag[q] = []

    # Keep track of previously occurring gates on each qubit
    N = circuit.num_qubits  # number of qbits
    previous_gates = [[] for _ in range(N)]

    # Evaluate whether two operations fully commute
    def commutes(a, b) -> bool:

        # Provides a tableau-based vector representation of the basis of a gate, or None for an unsupported gate
        def get_basis(gate_name, qubit1, qubit2=None) -> Optional[tuple[list, list]]:

            res_x = [0,] * N
            res_z = [0,] * N
            match (gate_name):
                case "id":
                    pass
                case "x" | "sx" | "sxdg" | "rx":
                    res_x[qubit1] = 1
                case "z"| "s"| "sdg"| "t"| "tdg"| "rz":
                    res_z[qubit1] = 1
                case "h" | "y" | "ry":
                    res_x[qubit1] = 1
                    res_z[qubit1] = 1
                case "cx":
                    res_z[qubit1] = 1
                    res_x[qubit2] = 1
                case "cz":
                    res_z[qubit1] = 1
                    res_z[qubit2] = 1
                case "cy":
                    res_z[qubit1] = 1
                    res_z[qubit2] = 1
                    res_x[qubit2] = 1
                case "swap":
                    res_z[qubit1] = 1
                    res_x[qubit1] = 1
                    res_z[qubit2] = 1
                    res_x[qubit2] = 1
                case _:
                    return None

            return (res_z, res_x)

        # Computes inner product between two vectors
        def inner(v, w):
            assert len(v) == len(w)
            sum = 0
            for a, b in zip(v, w):
                sum += a * b
            return sum

        a_qubits = list(map(lambda q: q._index, circuit.data[a].qubits))
        b_qubits = list(map(lambda q: q._index, circuit.data[b].qubits))

        a_basis = get_basis(circuit.data[a].name, a_qubits[0], None if len(a_qubits) < 2 else a_qubits[1])
        b_basis = get_basis(circuit.data[b].name, b_qubits[0], None if len(b_qubits) < 2 else b_qubits[1])

        # Unsupported gates are assumed not to commute with any gate
        if a_basis is None or b_basis is None:
            return False

        # The same type of gate always commutes, as long as it is not a CX, CY or SWAP gate
        if circuit.data[a].name == circuit.data[b].name and circuit.data[a].name not in ("cx", "cy", "swap"):
            return True

        # Check inner products between bases of gates
        if inner(a_basis[0], b_basis[1]) + inner(a_basis[1], b_basis[0]) > 0:
            return False

        # Otherwise, operations commute
        return True

    # Add all gates to DAG, keeping track of dependencies
    # This runs in O(n^2) time complexity
    for gate in range(G):

        for qubit in circuit.data[gate].qubits:
            q = qubit._index

            for other in previous_gates[q]:
                if not commutes(gate, other):

                    dag[other].append(gate)
                    # NOTE: fanin can be computed here

            previous_gates[q].append(gate)



    return dag

# Compute a maximal slice from the dag starting from front,
# A slice consists of gate indices satisfying "predicate"
# This also updates front and fanin for the next round
def slice(dag, fanin, front, predicate):
    next_front = []
    current = []

    while len(front) > 0:
        n = front.pop()
        if predicate(n):
            current.append(n)  # add n to current slice
            for s in dag[n]:
                fanin[s] -= 1
                if fanin[s] == 0:  # all predecessors are handled
                    front.append(s)
        else:
            next_front.append(n)
    front.extend(next_front)
    return current


# Yield all pairs of (non-predicate, predicate) slices:
# predicate is supposed to be applied to gates
def get_slices(circuit, predicate, relaxed):

    if relaxed: dag = compute_dag_relaxed(circuit)
    else: dag = compute_dag(circuit)

    # Compute fanin for each node
    fanin = [0] * len(circuit.data)
    for n in dag:
        for s in dag[n]:
            fanin[s] += 1

    # chop off artificial root slice (updates fanin and front)
    front = [-1]
    slice(dag, fanin, front, lambda g: g == -1)

    # keep reporting pairs of bad and good slices
    while True:
        bad_gates = slice(dag, fanin, front, lambda g: not predicate(circuit.data[g]))
        good_gates = slice(dag, fanin, front, lambda g: predicate(circuit.data[g]))
        if len(bad_gates) + len(good_gates) > 0:
            yield (bad_gates, good_gates)
        if len(good_gates) == 0:
            break


if __name__ == "__main__":
    from sys import argv
    from qiskit import qasm2

    circuit = QuantumCircuit.from_qasm_file(argv[1])
    # print("Input circuit:")
    # print(circuit)
    print("Slices:")

    def is_clifford(g):
        return g.name in clifford_gates

    for n, c in get_slices(circuit, is_clifford):
        print("non-clif:", n)
        for g in n:
            print("\t", circuit.data[g].name)
        print("clifford:", c)
        for g in c:
            print("\t", circuit.data[g].name)
