import numpy as np
from qiskit import QuantumCircuit
import pytest
from qiskit.circuit import Gate
from qiskit.circuit.library import RXGate, U3Gate, RZGate, RYGate, U1Gate

from qsynth.Synthesizers.clifford_synthesizer import CliffordSynthesizer


def test_raises_error_when_circuit_is_not_clifford_circuit():
    circuit = QuantumCircuit(3)
    circuit.cx(0, 1)
    circuit.cx(0, 2)
    circuit.h(2)
    circuit.s(0)
    circuit.swap(1,0)
    circuit.t(1) #!!

    with pytest.raises(ValueError, match="only contain Clifford"):
        CliffordSynthesizer().run(circuit)


def test_sat_default_options():
    synthesizer = CliffordSynthesizer()
    config = synthesizer._config

    assert config.metric == "cx-depth"
    assert config.bound_metric is None
    assert config.output_qubit_permute is False
    assert config.postprocess_1q_gates == "greedy"
    assert config.gate_ordering is True
    assert config.simple_path_restrictions is False
    assert config.cycle_bound == 3
    assert config.search_strategy == "forward"
    assert config.model == "sat"
    assert config.solver == "cd30"
    assert config.intermediate_files_path == "./intermediate_files"
    assert config.verbose == -1


def test_planning_default_options():
    synthesizer = CliffordSynthesizer(metric="cx-count", model="planning")
    config = synthesizer._config

    assert config.metric == "cx-count"
    assert config.bound_metric is None
    assert config.output_qubit_permute is False
    assert config.postprocess_1q_gates == "greedy"
    assert config.gate_ordering is True
    assert config.simple_path_restrictions is False
    assert config.cycle_bound == 3
    assert config.search_strategy == "forward"
    assert config.model == "planning"
    assert config.solver == "fd-ms"
    assert config.intermediate_files_path == "./intermediate_files"
    assert config.verbose == -1


@pytest.mark.parametrize(
    "metric, model, expected_circuit_quality",
    [
        ("cx-count", "sat", (2,1,0)),
        ("cx-depth", "sat", (1,2,0)),
        ("cx-count_1q-count", "planning", (2,0,1))
    ]
)
def test_get_circuit_quality(metric, model, expected_circuit_quality):
    circuit = QuantumCircuit(4)
    circuit.cx(0, 1)
    circuit.cx(2, 3)

    # CX-count is 2, CX-depth is 1, 1q-count is 0

    synthesizer = CliffordSynthesizer(metric=metric, model=model)
    assert synthesizer.get_circuit_quality(circuit) == expected_circuit_quality


def test_gate_set_includes():
    synthesizer = CliffordSynthesizer()
    clifford_gates = [
        RXGate(np.pi),
        RYGate(np.pi * 10),
        RZGate(np.pi * 3),
        U3Gate(7 * np.pi / 2, np.pi / 2, np.pi),
    ]
    non_clifford_gates = [
        RYGate(np.pi / 3),
        U1Gate(np.pi / 4),
    ]

    for gate in clifford_gates:
        assert synthesizer.gate_set_includes(gate)

    for gate in non_clifford_gates:
        assert not synthesizer.gate_set_includes(gate)