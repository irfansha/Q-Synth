import numpy
from qiskit import QuantumCircuit
from qiskit.circuit import Gate


def is_multiple_of_piby2(param: float) -> bool:
    return ((param * 2) / numpy.pi).is_integer()


def is_cnot_gate(gate: Gate) -> bool:
    return gate.name in ["cx", "swap"]


def is_clifford_gate(gate) -> bool:
    clifford_gates = [
        "x",
        "y",
        "z",
        "cx",
        "h",
        "s",
        "sdg",
        "x",
        "sx",
        "sxdg",
        "swap",
        "cz",
        "cy",
    ]
    if gate.name in clifford_gates:
        return True
    elif gate.name in ["u", "u1", "u2", "u3", "rx", "ry", "rz"]:
        for param in gate.params:
            # check if param is a multiple of pi/2:
            if not is_multiple_of_piby2(param=param):
                return False
        return True
    else:
        return False


def is_cnot_rz_gate(gate) -> bool:
    return gate.name in ["cx", "swap", "rz", "z", "s", "sdg", "t", "tdg"]

def is_cnot_rz_cz_gate(gate) -> bool:
    return gate.name in ["cx", "swap", "rz", "z", "s", "sdg", "t", "tdg", "cz"]

def is_composite_gate(gate) -> bool:
    # NOTE: This list is not complete, and should be extended on demand
    return gate.name in ['swap', 'cz', 'ccx', 'ccz', 'cs', 'csdg']

def is_clifford_circuit(circuit: QuantumCircuit) -> bool:
    return all(is_clifford_gate(gate) for gate in circuit)

def is_cnot_circuit(circuit: QuantumCircuit) -> bool:
    return all(is_cnot_gate(gate) for gate in circuit)

def is_cnot_rz_circuit(circuit: QuantumCircuit) -> bool:
    return all(is_cnot_rz_gate(gate) for gate in circuit)

def is_cnot_rz_cz_circuit(circuit: QuantumCircuit) -> bool:
    return all(is_cnot_rz_cz_gate(gate) for gate in circuit)

def has_composite_gates(circuit: QuantumCircuit) -> bool:
    return any(is_composite_gate(gate) for gate in circuit)
