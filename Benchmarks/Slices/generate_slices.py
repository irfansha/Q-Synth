import os
from pathlib import Path

from qiskit import QuantumCircuit, qasm2

from qsynth import CnotSynthesizer, CnotRzSynthesizer
from qsynth.PeepholeSlicing.circuit_utils import CircuitUtils, project_circuit
from qsynth.Utilities.circuit_utils import get_used_qubits


def generate_slices(gate_set_includes, input_dir, output_dir, allow_ancillary_qubits):
    for file in input_dir.iterdir():
        if not file.is_file():
            continue
        circuit = QuantumCircuit.from_qasm_file(file)
        circuit_copy = circuit.copy()
        sliced_circuit = CircuitUtils(circuit_copy, gate_set_includes)
        output_path = f"{output_dir}/{file.name[:-5]}"
        os.makedirs(output_path, exist_ok=True)
        for index, slice in enumerate(sliced_circuit.slices):
            if not allow_ancillary_qubits:
                projection_map = {old_index: new_index
                                  for new_index, old_index
                                  in enumerate(sorted(get_used_qubits(slice.optimization_slice)))}
                slice.optimization_slice = project_circuit(slice.optimization_slice, projection_map, len(projection_map))

            file_path = Path(f"{output_path}/slice_{index}.qasm")
            qasm2.dump(slice.optimization_slice, file_path)



generate_slices(
    CnotSynthesizer().gate_set_includes,
    input_dir=Path(f"Benchmarks/ECAI-24/tpar-optimized/"),
    output_dir=Path(f"Benchmarks/Slices/CNOT/tpar-optimized/"),
    allow_ancillary_qubits=False
)

generate_slices(
    CnotSynthesizer().gate_set_includes,
    input_dir=Path(f"Benchmarks/ECAI-24/permuted_mapped/"),
    output_dir=Path(f"Benchmarks/Slices/CNOT/permuted_mapped/"),
    allow_ancillary_qubits=True
)

generate_slices(
    CnotRzSynthesizer().gate_set_includes,
    input_dir=Path(f"Benchmarks/ECAI-24/tpar-optimized/"),
    output_dir=Path(f"Benchmarks/Slices/CNOT-Rz/tpar-optimized/"),
    allow_ancillary_qubits=False
)

generate_slices(
    CnotRzSynthesizer().gate_set_includes,
    input_dir=Path(f"Benchmarks/ECAI-24/permuted_mapped/"),
    output_dir=Path(f"Benchmarks/Slices/CNOT-Rz/permuted_mapped/"),
    allow_ancillary_qubits=True
)
