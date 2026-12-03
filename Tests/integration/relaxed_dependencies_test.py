import pytest
from qiskit import QuantumCircuit

from Tests.test_utils import ECAI_DIR, get_cx_count
from qsynth import CnotSynthesizer, CnotRzSynthesizer, CliffordSynthesizer, PeepholeSynthesizer, is_equivalent

# We set timeout to None to make tests run faster by not creating python subprocesses.
timeout = None


def run_peephole(synthesizer, circuit: QuantumCircuit, relaxed_dependencies: bool) -> QuantumCircuit:
    """
    Runs peephole synthesis with the given synthesizer, checks that the result is equivalent to circuit, and returns the
    optimized circuit.
    """
    peephole_synthesizer = PeepholeSynthesizer(synthesizer, relaxed_dependencies=relaxed_dependencies)
    result = peephole_synthesizer.run(circuit, timeout=timeout)
    assert is_equivalent(circuit, result)
    return result.circuit


def repeated_cnot_circuit(gate_between: str, qubit: int) -> QuantumCircuit:
    """
    Returns a circuit with two equal CNOTs and the given 1-qubit gate between them on the given qubit, so the CNOTs
    cancel only if the gate commutes with them.
    """
    circuit = QuantumCircuit(2)
    circuit.cx(0, 1)
    getattr(circuit, gate_between)(qubit)
    circuit.cx(0, 1)
    return circuit


def clifford_around_t_circuit() -> QuantumCircuit:
    """
    Returns H CX T CX H, where the T gate is on the CNOT control, so the Clifford gates around it form the identity.
    """
    circuit = QuantumCircuit(2)
    circuit.h(1)
    circuit.cx(0, 1)
    circuit.t(0)
    circuit.cx(0, 1)
    circuit.h(1)
    return circuit


@pytest.mark.parametrize(
    ("synthesizer", "circuit"),
    [
        # The T gate is not a CNOT, but it commutes with the CNOT control
        (CnotSynthesizer(metric="cx-count"), repeated_cnot_circuit("t", 0)),
        # The X gate is not a CNOT+Rz gate, but it commutes with the CNOT target
        (CnotRzSynthesizer(metric="cx-count"), repeated_cnot_circuit("x", 1)),
        # The T gate is not a Clifford gate, but it commutes with the CNOT control
        (CliffordSynthesizer(metric="cx-count"), clifford_around_t_circuit()),
    ],
)
def test_relaxed_dependencies_merge_slices_across_commuting_gate(synthesizer, circuit):
    # With strict dependencies, the commuting gate splits the circuit into two slices with one CNOT each
    assert get_cx_count(run_peephole(synthesizer, circuit, relaxed_dependencies=False)) == 2

    # With relaxed dependencies, the gate is moved out of the way, so the CNOTs are in one slice and cancel
    assert get_cx_count(run_peephole(synthesizer, circuit, relaxed_dependencies=True)) == 0


@pytest.mark.parametrize("synthesizer", [
    CnotSynthesizer(metric="cx-count"),
    CliffordSynthesizer(metric="cx-count"),
])
def test_relaxed_dependencies_improve_barenco_tof_3(synthesizer):
    circuit = QuantumCircuit.from_qasm_file(f"{ECAI_DIR}/tpar-optimized/barenco_tof_3.qasm")

    strict_cx_count = get_cx_count(run_peephole(synthesizer, circuit, relaxed_dependencies=False))
    relaxed_cx_count = get_cx_count(run_peephole(synthesizer, circuit, relaxed_dependencies=True))

    assert relaxed_cx_count < strict_cx_count


def test_relaxed_dependencies_keep_order_of_swaps_sharing_a_qubit():
    # Given SWAPs sharing a qubit, which do not commute, separated from other gates by H gates
    circuit = QuantumCircuit(3)
    circuit.h(2)
    circuit.swap(0, 1)
    circuit.swap(1, 2)
    circuit.h(0)

    # Then peephole synthesis with relaxed dependencies gives an equivalent circuit
    run_peephole(CnotSynthesizer(metric="cx-count"), circuit, relaxed_dependencies=True)


def test_relaxed_dependencies_with_unsupported_gates():
    # Given gates that the commutation check does not support between the CNOTs
    circuit = QuantumCircuit(2)
    circuit.cx(0, 1)
    circuit.u(0.1, 0.2, 0.3, 0)
    circuit.barrier()
    circuit.p(0.5, 1)
    circuit.cx(0, 1)

    # Then they are assumed not to commute, so no CNOTs are canceled
    optimized_circuit = run_peephole(CnotSynthesizer(metric="cx-count"), circuit, relaxed_dependencies=True)
    assert get_cx_count(optimized_circuit) == 2
