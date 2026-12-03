import pytest
from qiskit import QuantumCircuit, QuantumRegister
from qsynth import get_coupling_graph, make_bidirectional_graph, is_equivalent, \
    is_compatible_with_coupling_graph
from qsynth.Utilities.result import MappingResult
from qsynth.Wrappers.mappingresult import ExtendedMappingResult, QubitLocation


# ------------------------------------------------------------------------------------------
# ---------------------------------- COUPLING GRAPHS --------------------------------------

def test_get_coupling_graph_is_bidirectional_by_default():
    assert sorted(get_coupling_graph("line-3")) == [[0, 1], [1, 0], [1, 2], [2, 1]]


def test_get_coupling_graph_unidirectional():
    assert get_coupling_graph("line-3", bidirectional=False) == [[0, 1], [1, 2]]


def test_get_coupling_graph_raises_for_unknown_platform():
    with pytest.raises(ValueError, match="Unknown platform"):
        get_coupling_graph("not-a-platform")


@pytest.mark.parametrize(
    ("coupling_graph", "expected"),
    [
        ([[0, 1], [1, 2]], [[0, 1], [1, 0], [1, 2], [2, 1]]),
        ([[1, 0], [0, 1]], [[0, 1], [1, 0]]),  # already bidirectional
        ([[0, 1], [1, 2], [0, 1]], [[0, 1], [1, 0], [1, 2], [2, 1]]),  # duplicate edge
        ([(2, 1)], [[1, 2], [2, 1]]),  # tuples
        ([], []),
    ],
)
def test_make_bidirectional_graph(coupling_graph, expected):
    assert make_bidirectional_graph(coupling_graph) == expected


# ------------------------------------------------------------------------------------------
# ---------------------------------- COUPLING GRAPH CHECK ---------------------------------

def make_cx_circuit(control, target, num_qubits=2) -> QuantumCircuit:
    circuit = QuantumCircuit(num_qubits)
    circuit.h(control)
    circuit.cx(control, target)
    return circuit


def test_is_compatible_with_coupling_graph_accepts_compatible_circuit():
    assert is_compatible_with_coupling_graph(make_cx_circuit(1, 0), [[1, 0]])


def test_is_compatible_with_coupling_graph_accepts_any_circuit_without_coupling_graph():
    assert is_compatible_with_coupling_graph(make_cx_circuit(1, 0), None)


def test_is_compatible_with_coupling_graph_returns_false_for_incompatible_circuit():
    # The coupling graph is directed, so cx(1, 0) is not allowed
    assert not is_compatible_with_coupling_graph(make_cx_circuit(1, 0), [[0, 1]])


# ------------------------------------------------------------------------------------------
# ---------------------------------- EQUIVALENCE CHECK ------------------------------------

def make_circuit(num_qubits: int, gates: list[tuple]) -> QuantumCircuit:
    circuit = QuantumCircuit(num_qubits)
    for name, *qubits in gates:
        getattr(circuit, name)(*qubits)
    return circuit


def make_result(circuit: QuantumCircuit, initial_mapping=None, final_mapping=None) -> MappingResult:
    # A MappingResult with the given mappings, which default to the identity
    return MappingResult(circuit=circuit, initial_mapping=initial_mapping, final_mapping=final_mapping)


@pytest.mark.parametrize(
    ("circuit", "non_equivalent_circuit", "mapping"),
    [
        # Differ by a final T gate, which partial equivalence ignores since it does not change measurement outcomes
        (make_circuit(2, [("t", 0), ("cx", 0, 1), ("t", 0)]), make_circuit(2, [("cx", 0, 1), ("t", 0)]), None),
        # Dropped CNOT whose target is then hit by H
        (make_circuit(2, [("t", 0), ("cx", 0, 1), ("h", 1)]), make_circuit(2, [("t", 0), ("h", 1)]), None),
        # Differ by a final Z gate. A non-identity initial mapping is checked with QCEC even for Clifford circuits
        (make_circuit(2, [("cx", 0, 1), ("z", 0)]), make_circuit(2, [("cx", 1, 0)]), {0: 1, 1: 0}),
    ],
)
def test_is_equivalent_returns_false_for_circuits_that_differ_by_phases(circuit, non_equivalent_circuit, mapping):
    # Repeat the check, since a non-deterministic check could accept the circuits in some runs
    for _ in range(10):
        assert not is_equivalent(circuit, make_result(non_equivalent_circuit, mapping, mapping))


def test_is_equivalent_accepts_equivalent_non_clifford_circuits():
    # The T gates commute with the control of the CNOT, so T CX T = CX S
    circuit = make_circuit(2, [("t", 0), ("cx", 0, 1), ("t", 0)])
    equivalent_circuit = make_circuit(2, [("cx", 0, 1), ("s", 0)])

    assert is_equivalent(circuit, make_result(equivalent_circuit))


def test_is_equivalent_accepts_equivalence_up_to_global_phase():
    # T X T X = e^(i pi/4) I
    assert is_equivalent(make_circuit(1, [("t", 0), ("x", 0), ("t", 0), ("x", 0)]), make_result(make_circuit(1, [])))


def test_is_equivalent_uses_initial_and_final_mapping():
    # Logical qubit 0 starts on physical qubit 2 and is moved to physical qubit 1, logical qubit 1 stays on qubit 0
    circuit = make_circuit(2, [("t", 0), ("cx", 0, 1), ("h", 1)])
    mapped_circuit = make_circuit(3, [("t", 2), ("swap", 1, 2), ("cx", 1, 0), ("h", 0)])

    assert is_equivalent(circuit, make_result(mapped_circuit, initial_mapping={0: 2, 1: 0}, final_mapping={0: 1, 1: 0}))
    assert not is_equivalent(circuit, make_result(mapped_circuit, initial_mapping={0: 2, 1: 0},
                                                  final_mapping={0: 2, 1: 0}))
    assert not is_equivalent(circuit, make_result(mapped_circuit, initial_mapping={0: 0, 1: 2},
                                                  final_mapping={0: 1, 1: 0}))


def test_is_equivalent_returns_false_for_ancillas_not_ending_in_input_state():
    mapped_circuit = make_circuit(2, [("t", 0), ("h", 0), ("cx", 0, 1)])  # ancilla is entangled with the logical qubit
    assert not is_equivalent(make_circuit(1, [("t", 0), ("h", 0)]),
                             make_result(mapped_circuit, initial_mapping={0: 0}, final_mapping={0: 0}))


@pytest.mark.parametrize(
    "mapping",
    [
        {0: 0},  # misses logical qubit 1
        {0: 1, 1: 1},  # not 1:1
        {0: 0, 1: 3},  # physical qubit 3 does not exist
    ],
)
def test_is_equivalent_raises_for_invalid_mappings(mapping):
    circuit = make_circuit(2, [("t", 0), ("cx", 0, 1)])
    with pytest.raises(ValueError, match="not a 1:1 map"):
        is_equivalent(circuit, make_result(make_circuit(3, [("t", 0), ("cx", 0, 1)]), initial_mapping=mapping,
                                           final_mapping={0: 0, 1: 1}))


def test_is_equivalent_raises_for_mapping_entries_of_qubits_not_in_the_original_circuit():
    # Without explicit mappings, a MappingResult maps all 3 qubits of its circuit, but the original circuit has 2
    circuit = make_circuit(2, [("t", 0), ("cx", 0, 1)])
    with pytest.raises(ValueError, match="not a 1:1 map"):
        is_equivalent(circuit, make_result(make_circuit(3, [("t", 0), ("cx", 0, 1)])))


def test_is_equivalent_accepts_equivalent_clifford_circuits():
    # H X H = Z
    assert is_equivalent(make_circuit(1, [("h", 0), ("x", 0), ("h", 0)]), make_result(make_circuit(1, [("z", 0)])))


def test_is_equivalent_returns_false_for_non_equivalent_clifford_circuits():
    assert not is_equivalent(make_cx_circuit(0, 1), make_result(make_cx_circuit(1, 0)))


def test_is_equivalent_accepts_clifford_circuits_of_different_widths():
    # The Clifford tableaus of circuits of different widths cannot be compared, so QCEC is used, which treats the extra
    # qubit as an ancilla
    assert is_equivalent(make_circuit(1, [("h", 0), ("x", 0), ("h", 0)]),
                         make_result(make_circuit(2, [("z", 0), ("cx", 0, 1), ("cx", 0, 1)]),
                                     initial_mapping={0: 0}, final_mapping={0: 0}))


def test_is_equivalent_uses_final_mapping():
    # A final SWAP can be replaced by permuting the output qubits
    circuit = make_cx_circuit(0, 1)
    circuit.swap(0, 1)

    assert is_equivalent(circuit, make_result(make_cx_circuit(0, 1), final_mapping={0: 1, 1: 0}))
    assert not is_equivalent(circuit, make_result(make_cx_circuit(0, 1)))


def make_t_circuit(with_cx: bool) -> QuantumCircuit:
    circuit = QuantumCircuit(2)
    circuit.t(0)
    if with_cx:
        circuit.cx(0, 1)
    return circuit


def test_is_equivalent_returns_false_for_non_equivalent_non_clifford_circuits():
    assert not is_equivalent(make_t_circuit(with_cx=True), make_result(make_t_circuit(with_cx=False)))


def test_is_equivalent_uses_initial_mapping():
    # Given a circuit mapped onto 3 physical qubits, with logical qubit 0 on physical qubit 2 and 1 on 0
    mapped_circuit = QuantumCircuit(3)
    mapped_circuit.t(2)
    mapped_circuit.cx(2, 0)
    mapping = {0: 2, 1: 0}

    assert is_equivalent(make_t_circuit(with_cx=True), make_result(mapped_circuit, mapping, mapping))
    reversed_mapping = {0: 0, 1: 2}
    assert not is_equivalent(make_t_circuit(with_cx=True), make_result(mapped_circuit, reversed_mapping, reversed_mapping))


def test_is_equivalent_converts_qubit_locations_of_an_extended_mapping_result():
    # Registers a[1] and b[1]. The optimized circuit drops the final SWAP and reports it as a permutation of the
    # registers' qubits instead.
    a, b = QuantumRegister(1, "a"), QuantumRegister(1, "b")
    circuit = QuantumCircuit(a, b)
    circuit.t(a[0])
    circuit.cx(a[0], b[0])
    circuit.swap(a[0], b[0])
    optimized_circuit = QuantumCircuit(a, b)
    optimized_circuit.t(a[0])
    optimized_circuit.cx(a[0], b[0])
    a_0, b_0 = QubitLocation(0, 0), QubitLocation(1, 0)
    identity = {a_0: a_0, b_0: b_0}

    assert is_equivalent(circuit, ExtendedMappingResult(optimized_circuit, identity, {a_0: b_0, b_0: a_0}))
    assert not is_equivalent(circuit, ExtendedMappingResult(optimized_circuit, identity, identity))


def test_is_equivalent_raises_for_other_result_types():
    with pytest.raises(TypeError, match="Expected a MappingResult or an ExtendedMappingResult"):
        is_equivalent(make_t_circuit(with_cx=True), make_t_circuit(with_cx=True))
