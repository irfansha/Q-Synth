# Irfansha Shaik, Aarhus, 05 January 2023.
from typing import Callable

from qiskit import QuantumCircuit

from qsynth.PeepholeSlicing.circuit_slice import CircuitSlice as cs
from qsynth.LayoutSynthesis.CountOptimal.circuit_utils import (
    gate_get_qubit,
    gate_set_qubits,
    gate_set_qubit,
)
from qsynth.Utilities.slices import get_slices


# we initialize a Quantum circuit for a given number of qubits
# we only initialize classical bits if allowed:
def initialize_circuit(num_qubits, clbits=None):
    if clbits:
        circuit = QuantumCircuit(num_qubits, num_qubits)
    else:
        circuit = QuantumCircuit(num_qubits)
    return circuit


# If measurements are present at the end, we generate measurementless circuit and circuit with only measurements:
def separate_measurements(circuit, num_qubits, clbits):
    circuit_measurements = None
    barrier_flag = False
    for gate in circuit:
        if gate.operation.name == "barrier":
            barrier_flag = True
            # Initialize empty circuit:
            circuit_measurements = initialize_circuit(num_qubits, clbits)
        if barrier_flag:
            circuit_measurements.append(gate)
    # measurementless circuit:
    circuit.remove_final_measurements()
    return circuit, circuit_measurements


def project_circuit(
    circuit: QuantumCircuit, qubit_map: dict, num_qubits: int
) -> QuantumCircuit:
    projected_circuit = QuantumCircuit(num_qubits)
    for gate in circuit:
        if len(gate.qubits) == 1:
            # we update the qubit in the gate:
            q = gate_get_qubit(gate, 0)
            newgate = gate_set_qubit(gate, qubit_map[q], num_qubits)
        else:
            # we update the qubit in the gate:
            assert len(gate.qubits) == 2
            q0 = gate_get_qubit(gate, 0)
            q1 = gate_get_qubit(gate, 1)
            newgate = gate_set_qubits(gate, qubit_map[q0], qubit_map[q1], num_qubits)
        projected_circuit.append(newgate)
    return projected_circuit


def project_coupling_graph(coupling_map: list[list], qubit_map: dict) -> list[list]:
    projected_coupling_graph = []
    for [x0, x1] in coupling_map:
        if x0 in qubit_map and x1 in qubit_map:
            projected_coupling_graph.append([qubit_map[x0], qubit_map[x1]])
    return projected_coupling_graph


class CircuitUtils:
    def gate_get_qubit(self, gate, bit_idx):
        return gate.qubits[bit_idx]._index

    def compute_unused_qubits(self):
        for slice in self.slices:
            used_qubits = set()
            for gate in slice.optimization_slice:
                # qubit1
                used_qubits.add(gate_get_qubit(gate, 0))
                if len(gate.qubits) == 2:
                    # qubit2
                    used_qubits.add(gate_get_qubit(gate, 1))
            slice.used_qubits_optimization_slice = list(used_qubits)
            # creating map for qubits for projection:
            slice.projection_map = {
                k: v for v, k in enumerate(slice.used_qubits_optimization_slice)
            }
            slice.reverse_projection_map = {
                k: v for k, v in enumerate(slice.used_qubits_optimization_slice)
            }
            for i in range(self.num_qubits):
                if i not in used_qubits:
                    slice.unused_qubits_optimization_slice.append(i)
            # print(used_qubits)

    # Parses domain and problem file:
    def __init__(self, circuit, gate_set_includes: Callable, relaxed_dependencies: bool):
        self.circuit = circuit
        # if we have classical bits in original circuit, then we use it in the optimized circuit:
        if len(self.circuit.clbits) == 0:
            self.clbits = None
        else:
            self.clbits = True
        self.num_qubits = len(self.circuit.qubits)
        self.circuit, self.circuit_measurements = separate_measurements(
            self.circuit, self.num_qubits, self.clbits
        )
        self.measurementless_circuit = self.circuit.copy()
        self.slices = []
        current_slice_index = 0
        for non_opt, opt in get_slices(self.circuit, gate_set_includes, relaxed_dependencies):
            slice = cs()
            slice.non_optimization_slice = initialize_circuit(
                self.num_qubits, self.clbits
            )
            for i in non_opt:
                slice.non_optimization_slice.append(self.circuit.data[i])
            slice.optimization_slice = initialize_circuit(self.num_qubits, self.clbits)
            for i in opt:
                slice.optimization_slice.append(self.circuit.data[i])
            slice.slice_index = current_slice_index
            current_slice_index = current_slice_index + 1
            self.slices.append(slice)
        self.compute_unused_qubits()
