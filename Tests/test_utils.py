from qiskit import QuantumCircuit
import qsynth.Utilities.circuit_utils as circuit_utils

CIRCUITS_DIR = "Benchmarks/SAT-24"
EXAMPLES_DIR = "Benchmarks/Examples"
ECAI_DIR = "Benchmarks/ECAI-24"
CNOT_SLICES_DIR = "Benchmarks/Slices/CNOT"


def get_cx_depth_swaps_as_3cx(circuit: QuantumCircuit) -> int:
    return circuit_utils.get_cx_metric(circuit, "cx-depth", swaps_are_free=False)

def get_depth_swaps_as_3cx(circuit: QuantumCircuit) -> int:
    return circuit_utils.get_depth_swaps_as_3cx(circuit)

def get_cx_depth(circuit: QuantumCircuit) -> int:
    return circuit_utils.get_cx_metric(circuit, "cx-depth", swaps_are_free=True)

def get_depth(circuit: QuantumCircuit) -> int:
    return circuit.remove_final_measurements(inplace=False).depth()

def get_swap_count(circuit: QuantumCircuit) -> int:
    return circuit.count_ops().get("swap", 0)

def get_cx_count(circuit: QuantumCircuit) -> int:
    return circuit.count_ops().get("cx", 0)

def get_cx_count_swaps_as_3cx(circuit: QuantumCircuit) -> int:
    return circuit.count_ops().get("cx", 0) + 3 * circuit.count_ops().get("swap", 0)

def get_rz_count(circuit: QuantumCircuit) -> int:
    return circuit_utils.get_rz_count(circuit)

def get_1_qubit_gate_count(circuit: QuantumCircuit) -> int:
    return sum(1 for instr in circuit.data if len(instr.qubits) == 1)

def get_h_s_sx_count(circuit: QuantumCircuit) -> int:
    counts = circuit.count_ops()
    total = 0
    total += counts.get("h", 0)
    total += counts.get("s", 0)
    total += counts.get("sx", 0)
    return total
