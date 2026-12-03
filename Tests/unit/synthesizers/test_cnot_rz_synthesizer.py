from qiskit import QuantumCircuit
import pytest
from qsynth.Synthesizers.cnot_rz_synthesizer import CnotRzSynthesizer


def test_raises_error_when_circuit_is_not_cnot_rz_circuit():
    circuit = QuantumCircuit(3)
    circuit.cx(0, 1)
    circuit.cx(0, 2)
    circuit.s(0)
    circuit.tdg(2)
    circuit.h(2) #!!

    with pytest.raises(ValueError, match="only contain CNOT"):
        CnotRzSynthesizer().run(circuit)


def test_default_options():
    synthesizer = CnotRzSynthesizer()
    config = synthesizer._config

    assert config.metric == "cx-depth"
    assert config.bound_metric is None
    assert config.output_qubit_permute is False
    assert config.search_strategy == "forward"
    assert config.solver == "cd30"
    assert config.intermediate_files_path == "./intermediate_files"
    assert config.verbose == -1


@pytest.mark.parametrize(
    "metric, expected_circuit_quality",
    [
        ("cx-count", (2,3,1)),
        ("cx-depth", (1,3,2)),
    ]
)
def test_get_circuit_quality(metric, expected_circuit_quality):
    circuit = QuantumCircuit(4)
    circuit.cx(0, 1)
    circuit.cx(2, 3)
    circuit.s(0)
    circuit.tdg(2)
    circuit.z(2)

    # CX-count is 2, CX-depth is 1, RZ-count is 1

    synthesizer = CnotRzSynthesizer(metric=metric)
    assert synthesizer.get_circuit_quality(circuit) == expected_circuit_quality


def test_single_cz_is_decomposed_gate():
    from qiskit.quantum_info import Operator

    circuit = QuantumCircuit(2)
    circuit.cz(0,1)

    synthesizer = CnotRzSynthesizer(metric="cx-count")
    result = synthesizer.run(circuit).circuit

    target = QuantumCircuit(2)
    target.s(0)
    target.s(1)
    target.cx(0,1)
    target.sdg(1)
    target.cx(0,1)

    result_op = Operator.from_circuit(result)
    target_op = Operator.from_circuit(target)
    assert result_op.equiv(target_op)
    assert len(result.data) == 5

def test_simple_cz_circuit_cz_is_decomposed():
    from qiskit.quantum_info import Operator

    circuit = QuantumCircuit(3)
    circuit.cx(0,1)
    circuit.cz(1,2)
    circuit.cx(2,0)

    original = Operator.from_circuit(circuit)

    synthesizer = CnotRzSynthesizer(metric="cx-count")
    result = synthesizer.run(circuit).circuit
    result_op = Operator.from_circuit(result)

    assert result_op.equiv(original)
    assert len(result.data) == 6
    assert synthesizer._get_cx_metric(result, "cx-count", swaps_are_free=True) == 3


def test_optimal_circuit_is_left_unchanged():
    from qiskit.quantum_info import Operator

    circuit = QuantumCircuit(3)
    circuit.cx(0,1)
    circuit.cx(1,2)
    circuit.cx(2,0)


    synthesizer = CnotRzSynthesizer(metric="cx-count")
    result = synthesizer.run(circuit).circuit

    assert result == circuit

def test_optimal_swap_circuit_is_decomposed():
    from qiskit.quantum_info import Operator

    circuit = QuantumCircuit(2)
    circuit.swap(0, 1)

    target = QuantumCircuit(2)
    target.cx(1,0)
    target.cx(0,1)
    target.cx(1,0)


    synthesizer = CnotRzSynthesizer(metric="cx-count")
    result = synthesizer.run(circuit).circuit

    assert len(result.data) == 3

    result = Operator.from_circuit(result)
    target = Operator.from_circuit(target)


    assert result.equiv(target)
