"""
End-to-end tests of the RegisterSupport wrapper with real synthesizers.

Each test splits a benchmark circuit into several named quantum registers (keeping the global qubit order), runs it
through RegisterSupport, and checks that the register layout is restored and that the result is correct, using the
result's QubitLocation mappings and, where given, the coupling graph. Tests/unit/synthesizers/test_register_support.py
covers the flattening and rebuilding in detail with a fake synthesizer.
"""
from qiskit import QuantumCircuit, QuantumRegister

from qsynth import (
    CnotRzSynthesizer,
    CnotSynthesizer,
    PeepholeSynthesizer,
    RegisterSupport,
    get_coupling_graph,
)
from qsynth.Wrappers.mappingresult import QubitLocation
from qsynth import is_equivalent, is_compatible_with_coupling_graph
from Tests.test_utils import EXAMPLES_DIR, get_cx_count_swaps_as_3cx


def split_into_registers(circuit: QuantumCircuit, registers: list[tuple[str, int]]) -> QuantumCircuit:
    """
    Returns a copy of circuit whose qubits are divided, in order, over registers with the given (name, size). The
    sizes must add up to the number of qubits, so global qubit i of the copy is global qubit i of circuit.
    """
    assert sum(size for _, size in registers) == circuit.num_qubits
    split = QuantumCircuit(*(QuantumRegister(size, name) for name, size in registers))
    split.compose(circuit, inplace=True)
    return split


def register_layout(circuit: QuantumCircuit) -> list[tuple[str, str, int]]:
    # (class, name, size) of each quantum register, in order
    return [(type(reg).__name__, reg.name, reg.size) for reg in circuit.qregs]


def all_locations(circuit: QuantumCircuit) -> set[QubitLocation]:
    return {QubitLocation(r, i) for r, reg in enumerate(circuit.qregs) for i in range(reg.size)}


def test_cnot_synthesis_with_registers_on_coupling_graph():
    # Optimal CNOT count of ecai24_S+R on line-4 is 8, also without registers
    circuit_in = split_into_registers(
        QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24_S+R.qasm"), [("a", 2), ("b", 2)]
    )
    coupling_graph = get_coupling_graph("line-4")

    result = RegisterSupport(CnotSynthesizer(metric="cx-count")).run(
        circuit=circuit_in, coupling_graph=coupling_graph, timeout=60
    )

    assert not result.timed_out and not result.no_plan_found
    assert register_layout(result.circuit) == register_layout(circuit_in)
    assert is_equivalent(circuit_in, result)
    assert is_compatible_with_coupling_graph(result.circuit, coupling_graph)
    assert get_cx_count_swaps_as_3cx(result.circuit) == 8


def test_cnot_rz_peephole_with_registers_and_qubit_permutation():
    # sat24 contains non-CNOT+Rz gates, so it is optimized slice by slice. It is followed by a swap of data[1] and
    # flag[0] built from 3 CNOTs, which output_qubit_permute removes. The resulting permutation crosses registers, and
    # RegisterSupport must report it in QubitLocations of the original registers.
    base = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/sat24.qasm")
    base.cx(1, 2)
    base.cx(2, 1)
    base.cx(1, 2)
    circuit_in = split_into_registers(base, [("data", 2), ("flag", 1)])
    synthesizer = PeepholeSynthesizer(CnotRzSynthesizer(metric="cx-count", output_qubit_permute=True))

    result = RegisterSupport(synthesizer).run(circuit=circuit_in, timeout=60)

    assert not result.timed_out and not result.no_plan_found
    assert register_layout(result.circuit) == register_layout(circuit_in)
    assert set(result.initial_mapping) == all_locations(circuit_in)
    data_0, data_1, flag_0 = QubitLocation(0, 0), QubitLocation(0, 1), QubitLocation(1, 0)
    assert result.final_mapping == {data_0: data_0, data_1: flag_0, flag_0: data_1}
    assert is_equivalent(circuit_in, result)
    assert get_cx_count_swaps_as_3cx(result.circuit) == 6
