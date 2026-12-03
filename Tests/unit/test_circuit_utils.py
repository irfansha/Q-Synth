import pytest
from qiskit import QuantumCircuit

from qsynth.Utilities.circuit_utils import get_cx_metric


def test_cx_metric_counts_cy_and_cz_as_cx():
    circuit = QuantumCircuit(3)
    circuit.cx(0, 1)
    circuit.cy(1, 2)
    circuit.cz(0, 2)

    assert get_cx_metric(circuit, "cx-count") == 3
    assert get_cx_metric(circuit, "cx-depth") == 3


# Regression test: simply ignoring swaps used to give the cx-depth of a different circuit
@pytest.mark.parametrize(
    "gates, swaps_are_free, expected_count, expected_depth",
    [
        # Simply ignoring the swap would give cx-depth 1, but the CNOTs act on the same qubit state
        ([("cx", 0, 1), ("swap", 1, 2), ("cx", 2, 3)], False, 5, 5),
        ([("cx", 0, 1), ("swap", 1, 2), ("cx", 2, 3)], True, 2, 2),
        # Simply ignoring the swap would give cx-depth 2, but the CNOTs act on different qubit states
        ([("cx", 0, 1), ("swap", 1, 2), ("cx", 1, 3)], False, 5, 5),
        ([("cx", 0, 1), ("swap", 1, 2), ("cx", 1, 3)], True, 2, 1),
    ]
)
def test_cx_metric_with_swaps(gates, swaps_are_free, expected_count, expected_depth):
    circuit = QuantumCircuit(4)
    for name, q0, q1 in gates:
        getattr(circuit, name)(q0, q1)

    assert get_cx_metric(circuit, "cx-count", swaps_are_free) == expected_count
    assert get_cx_metric(circuit, "cx-depth", swaps_are_free) == expected_depth
