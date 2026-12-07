import pytest
from qiskit import QuantumCircuit

from qsynth import LayoutSynthesizer


@pytest.mark.parametrize(
    ("metric", "secondary_metric", "circuit_cost"),
    [
        ("cx-count", None, (5,)),
        ("cx-count", "cx-depth", (5,3)),
        ("cx-depth", None, (3,)),
        ("cx-depth", "cx-count", (3,5)),
        ("depth", None, (4,)),
        ("depth", "cx-count", (4,5)),
    ]
)
def test_get_circuit_cost(metric, secondary_metric, circuit_cost):
    circuit = QuantumCircuit(4)
    circuit.cx(0,1)
    circuit.cx(1,0)
    circuit.swap(2,3)
    circuit.h(2)
    # CX-count: 5
    # CX-depth: 3
    # Depth: 4
    assert LayoutSynthesizer(metric=metric, secondary_metric=secondary_metric).get_circuit_cost(circuit) == circuit_cost


def test_ancillary_qubits_are_disallowed_by_default():
    assert not LayoutSynthesizer().allow_ancillary_qubits
    assert LayoutSynthesizer(allow_ancillary_qubits=True).allow_ancillary_qubits


def test_raises_when_p_qubits_less_than_l_qubits():
    # Circuit has more qubits than coupling graph
    circuit = QuantumCircuit(3)
    coupling_graph = [[0,1]]
    with pytest.raises(ValueError, match="physical qubits"):
        LayoutSynthesizer().run(circuit, coupling_graph)


@pytest.mark.parametrize(
    "synth_kwargs, expected_match",
    [
        # search_strategy not in forward/backward
        (
            dict(search_strategy="inc"),
            "not supported for search strategy",
        ),
        # metric != cx-count
        (
            dict(metric="depth"),
            "only compatible with optimizing for cx-count",
        ),
        # secondary_metric is not None
        (
            dict(metric="cx-count", secondary_metric="cx-depth"),
            "only compatible with optimizing for cx-count",
        ),
        # model != sat
        (
            dict(model="local"),
            "only compatible with model='sat'",
        ),
        # allow_bridges
        (
            dict(allow_bridges=True),
            "not compatible with allowing bridges",
        ),
    ],
)
def test_initial_mapping_incompatibilities(synth_kwargs, expected_match):
    synth = LayoutSynthesizer(**synth_kwargs)
    circuit = QuantumCircuit(2)
    coupling_graph = [[0, 1]]

    with pytest.raises(ValueError, match=expected_match):
        synth.run(circuit, coupling_graph, initial_mapping={0: 0, 1: 1})


@pytest.mark.parametrize(
    "initial_mapping",
    [
        {0: 0, 1: 1},  # logical qubit 2 is not mapped
        {0: 0, 1: 1, 2: 2, 3: 3},  # logical qubit 3 does not exist
        {0: 0, 1: 0, 2: 2},  # physical qubit 0 is used twice
        {0: 0, 1: 1, 2: 4},  # physical qubit 4 does not exist
    ],
)
def test_raises_for_invalid_initial_mapping(initial_mapping):
    circuit = QuantumCircuit(3)
    coupling_graph = [[0, 1], [1, 2], [2, 3]]

    with pytest.raises(ValueError, match="must map every logical qubit"):
        LayoutSynthesizer().run(circuit, coupling_graph, initial_mapping=initial_mapping)