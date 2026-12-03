import pytest
from qiskit import QuantumCircuit

from qsynth import CnotSynthesizer


def test_raises_error_when_circuit_is_not_cnot_circuit():
    circuit = QuantumCircuit(3)
    circuit.cx(0, 1)
    circuit.cx(0, 2)
    circuit.h(2) #!!

    with pytest.raises(ValueError, match="only contain CNOT"):
        CnotSynthesizer().run(circuit)


def test_sat_default_options():
    synthesizer = CnotSynthesizer()
    config = synthesizer._config

    assert config.metric == "cx-depth"
    assert config.bound_metric is None
    assert config.output_qubit_permute is False
    assert config.search_strategy == "forward"
    assert config.model == "sat"
    assert config.solver == "cd30"
    assert config.intermediate_files_path == "./intermediate_files"
    assert config.verbose == -1


def test_planning_default_options():
    synthesizer = CnotSynthesizer(metric="cx-count", model="planning")
    config = synthesizer._config

    assert config.metric == "cx-count"
    assert config.bound_metric is None
    assert config.output_qubit_permute is False
    assert config.search_strategy == "forward"
    assert config.model == "planning"
    assert config.solver == "fd-ms"
    assert config.intermediate_files_path == "./intermediate_files"
    assert config.verbose == -1


@pytest.mark.parametrize(
    "metric, expected_circuit_quality",
    [
        ("cx-count", (2,1)),
        ("cx-depth", (1,2)),
    ]
)
def test_get_circuit_quality(metric, expected_circuit_quality):
    circuit = QuantumCircuit(4)
    circuit.cx(0, 1)
    circuit.cx(2, 3)

    # CX-count is 2, CX-depth is 1

    synthesizer = CnotSynthesizer(metric=metric)
    assert synthesizer.get_circuit_quality(circuit) == expected_circuit_quality

