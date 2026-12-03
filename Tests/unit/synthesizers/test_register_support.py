"""
Tests for the RegisterSupport wrapper.

RegisterSupport flattens a circuit with arbitrary quantum registers into a single-register circuit,
hands it to the wrapped synthesizer, and rebuilds the original register layout around the result.
Qubits the synthesizer adds are collected in one AncillaRegister, appended last.

The wrapped synthesizer is always a FakeSynthesizer that records what it receives and returns a
fixed transformation of it:
  * identity:                   the input must be restored exactly;
  * drop_trailing_qubits(k):    a narrower output, which must still restore every original register;
  * add_ancillas(k):            a wider output, which must gain one AncillaRegister of size k.
"""
from typing import Callable, Optional

import pytest
from qiskit import QuantumCircuit, QuantumRegister
from qiskit.circuit import AncillaRegister

from qsynth.Synthesizers.interfaces.circuit_synthesis_method import CircuitSynthesisMethod
from qsynth.Utilities.result import MappingResult
from qsynth.Wrappers.mappingresult import QubitLocation
from qsynth.Wrappers.register_support import RegisterSupport
from qsynth.Wrappers.synthesis_wrapper import SynthesisWrapper


# ===========================================================================
# Fake synthesizer and the transformations it can apply
# ===========================================================================

Transform = Callable[[QuantumCircuit], QuantumCircuit]


def identity(flat: QuantumCircuit) -> QuantumCircuit:
    return flat.copy()


def drop_trailing_qubits(k: int) -> Transform:
    # Same gates on the first n - k qubits. The dropped qubits must be idle in the input.
    def transform(flat: QuantumCircuit) -> QuantumCircuit:
        out = QuantumCircuit(flat.num_qubits - k)
        for instruction in flat.data:
            out.append(instruction.operation, [flat.find_bit(q).index for q in instruction.qubits])
        return out
    return transform


def add_ancillas(k: int) -> Transform:
    # The input on qubits 0..n-1, plus k new qubits n..n+k-1, each entangled with qubit n-1
    def transform(flat: QuantumCircuit) -> QuantumCircuit:
        n = flat.num_qubits
        out = QuantumCircuit(n + k)
        out.compose(flat, range(n), inplace=True)
        for i in range(k):
            out.cx(n - 1, n + i)
        return out
    return transform


class FakeSynthesizer(CircuitSynthesisMethod):
    """
    Applies `transform` to the flat circuit it receives and returns it in a MappingResult with the
    given mappings (identity if None) and status flags. Records the arguments of every call.
    """

    def __init__(
            self,
            transform: Transform = identity,
            initial_mapping: Optional[dict[int, int]] = None,
            final_mapping: Optional[dict[int, int]] = None,
            timed_out: bool = False,
            no_plan_found: bool = False,
    ):
        super().__init__(output_qubit_permute=False)
        self.transform = transform
        self.initial_mapping = initial_mapping
        self.final_mapping = final_mapping
        self.timed_out = timed_out
        self.no_plan_found = no_plan_found
        self.received: list[QuantumCircuit] = []
        self.received_coupling_graphs: list = []
        self.received_timeouts: list = []

    def run(self, circuit, coupling_graph=None, timeout=None, bound_value=None):
        self.received.append(circuit)
        self.received_coupling_graphs.append(coupling_graph)
        self.received_timeouts.append(timeout)
        return MappingResult(
            self.transform(circuit),
            initial_mapping=self.initial_mapping,
            final_mapping=self.final_mapping,
            timed_out=self.timed_out,
            no_plan_found=self.no_plan_found,
        )

    def gate_set_includes(self, gate) -> bool:
        return True

    def get_circuit_hardness(self, circuit) -> tuple[int, ...]:
        return (0,)


def stack(synthesizer: CircuitSynthesisMethod, depth: int) -> SynthesisWrapper:
    # RegisterSupport(RegisterSupport(...(synthesizer))), `depth` wrappers deep
    wrapped = RegisterSupport(synthesizer)
    for _ in range(depth - 1):
        wrapped = RegisterSupport(wrapped)
    return wrapped


# ===========================================================================
# Input circuits
# ===========================================================================

def single_register() -> QuantumCircuit:
    r = QuantumRegister(3, "r")
    qc = QuantumCircuit(r)
    qc.cx(r[0], r[2])
    qc.t(r[1])
    return qc


def two_registers() -> QuantumCircuit:
    # a: global qubits 0-1, b: global qubits 2-4
    a = QuantumRegister(2, "a")
    b = QuantumRegister(3, "b")
    qc = QuantumCircuit(a, b)
    qc.cx(a[0], b[1])
    qc.h(a[1])
    qc.cx(b[2], a[1])
    qc.rz(0.25, b[0])
    qc.t(b[2])
    return qc


def many_registers() -> QuantumCircuit:
    # Size-1 registers, declared in non-alphabetical order
    z = QuantumRegister(1, "z")
    m = QuantumRegister(3, "m")
    a = QuantumRegister(1, "a")
    k = QuantumRegister(2, "k")
    qc = QuantumCircuit(z, m, a, k)
    qc.cx(z[0], k[1])
    qc.cx(m[2], a[0])
    qc.h(m[0])
    qc.s(k[0])
    qc.cx(k[0], m[1])
    return qc


def with_ancilla_register() -> QuantumCircuit:
    # The input already has an AncillaRegister of its own
    data = QuantumRegister(2, "data")
    work = AncillaRegister(1, "work")
    qc = QuantumCircuit(data, work)
    qc.cx(data[1], work[0])
    return qc


def trailing_idle_register() -> QuantumCircuit:
    # The last register (global qubits 2-3) is never used
    used = QuantumRegister(2, "used")
    idle = QuantumRegister(2, "idle")
    qc = QuantumCircuit(used, idle)
    qc.cx(used[0], used[1])
    return qc


INPUT_CIRCUITS = [single_register, two_registers, many_registers, with_ancilla_register, trailing_idle_register]
INPUT_IDS = [f.__name__ for f in INPUT_CIRCUITS]


# ===========================================================================
# Comparison helpers
# ===========================================================================

def registers(circuit: QuantumCircuit) -> list[tuple[str, str, int]]:
    # (class, name, size) of each quantum register, in order. QuantumCircuit.__eq__ ignores the class.
    return [(type(reg).__name__, reg.name, reg.size) for reg in circuit.qregs]


def gates_on_global_indices(circuit: QuantumCircuit) -> list[tuple[str, tuple, tuple[int, ...]]]:
    # Each gate as (name, params, global qubit indices), independent of registers
    return [
        (instruction.operation.name, tuple(instruction.operation.params),
         tuple(circuit.find_bit(q).index for q in instruction.qubits))
        for instruction in circuit.data
    ]


def identity_mapping(circuit: QuantumCircuit) -> dict[QubitLocation, QubitLocation]:
    # Maps every (register index, index within register) location of `circuit` to itself
    return {
        QubitLocation(r, i): QubitLocation(r, i)
        for r, reg in enumerate(circuit.qregs)
        for i in range(reg.size)
    }


def assert_same_circuit(actual: QuantumCircuit, expected: QuantumCircuit):
    assert registers(actual) == registers(expected)
    assert actual == expected


def with_ancillas(original: QuantumCircuit, k: int, ancilla_name: str) -> QuantumCircuit:
    # What add_ancillas(k) should give after rebuilding: the original registers and gates, an
    # AncillaRegister of size k appended last, and a CX from the last original qubit to each ancilla.
    # The ancilla register's name is chosen by Qiskit, so the test passes in the one it got.
    ancilla = AncillaRegister(k, ancilla_name)
    expected = QuantumCircuit(*original.qregs, ancilla)
    expected.compose(original, range(original.num_qubits), inplace=True)
    for i in range(k):
        expected.cx(original.qubits[-1], ancilla[i])
    return expected


# ===========================================================================
# Flattening
# ===========================================================================

@pytest.mark.parametrize("make_circuit", INPUT_CIRCUITS, ids=INPUT_IDS)
def test_synthesizer_receives_one_register_with_gates_on_global_indices(make_circuit):
    original = make_circuit()
    synthesizer = FakeSynthesizer()

    RegisterSupport(synthesizer).run(original)

    [flat] = synthesizer.received
    assert len(flat.qregs) == 1
    assert flat.num_qubits == original.num_qubits
    assert gates_on_global_indices(flat) == gates_on_global_indices(original)


def test_flattened_gates_use_global_indices():
    # Spelled out for two_registers: a[i] is global qubit i, b[i] is global qubit 2 + i
    synthesizer = FakeSynthesizer()

    RegisterSupport(synthesizer).run(two_registers())

    [flat] = synthesizer.received
    assert gates_on_global_indices(flat) == [
        ("cx", (), (0, 3)),     # cx(a[0], b[1])
        ("h", (), (1,)),        # h(a[1])
        ("cx", (), (4, 1)),     # cx(b[2], a[1])
        ("rz", (0.25,), (2,)),  # rz(b[0])
        ("t", (), (4,)),        # t(b[2])
    ]


def test_input_circuit_is_not_modified():
    # Checked for all three output widths; the wider one must not add its ancilla register here
    for transform in [identity, drop_trailing_qubits(2), add_ancillas(2)]:
        original = trailing_idle_register()
        original.global_phase = 0.5
        untouched_copy = original.copy()

        RegisterSupport(FakeSynthesizer(transform)).run(original)

        assert_same_circuit(original, untouched_copy)


# ===========================================================================
# Rebuilding: circuits, mappings and status flags
# ===========================================================================

@pytest.mark.parametrize("make_circuit", INPUT_CIRCUITS, ids=INPUT_IDS)
def test_identity_restores_the_original_circuit(make_circuit):
    original = make_circuit()

    result = RegisterSupport(FakeSynthesizer(identity)).run(original)

    assert_same_circuit(result.circuit, original)
    assert result.initial_mapping == identity_mapping(original)
    assert result.final_mapping == identity_mapping(original)


@pytest.mark.parametrize("dropped", [1, 2])
def test_narrower_output_restores_all_original_registers(dropped):
    # The synthesizer drops idle qubits from the end. Every original register comes back at full
    # size, and no ancilla register is added.
    original = trailing_idle_register()

    result = RegisterSupport(FakeSynthesizer(drop_trailing_qubits(dropped))).run(original)

    assert_same_circuit(result.circuit, original)


@pytest.mark.parametrize("k", [1, 3])
@pytest.mark.parametrize("make_circuit", INPUT_CIRCUITS, ids=INPUT_IDS)
def test_wider_output_adds_one_ancilla_register(make_circuit, k):
    original = make_circuit()

    result = RegisterSupport(FakeSynthesizer(add_ancillas(k))).run(original)

    ancilla_name = result.circuit.qregs[-1].name
    expected = with_ancillas(original, k, ancilla_name)
    assert_same_circuit(result.circuit, expected)
    assert result.initial_mapping == identity_mapping(expected)
    assert result.final_mapping == identity_mapping(expected)


@pytest.mark.parametrize("depth", [1, 2])
def test_permuted_mappings_are_translated_to_register_locations(depth):
    # On two_registers plus one added ancilla, the synthesizer reports a final mapping that cycles
    # a[0] (global 0) -> b[2] (global 4) -> ancilla[0] (global 5) -> a[0], and fixes the rest
    a, b, ancilla = 0, 1, 2  # register indices
    final_mapping = {0: 4, 4: 5, 5: 0, 1: 1, 2: 2, 3: 3}
    synthesizer = FakeSynthesizer(add_ancillas(1), final_mapping=final_mapping)

    result = stack(synthesizer, depth).run(two_registers())

    assert result.final_mapping == {
        QubitLocation(a, 0): QubitLocation(b, 2),
        QubitLocation(b, 2): QubitLocation(ancilla, 0),
        QubitLocation(ancilla, 0): QubitLocation(a, 0),
        QubitLocation(a, 1): QubitLocation(a, 1),
        QubitLocation(b, 0): QubitLocation(b, 0),
        QubitLocation(b, 1): QubitLocation(b, 1),
    }
    assert result.initial_mapping == identity_mapping(result.circuit)


@pytest.mark.parametrize("timed_out, no_plan_found", [(False, False), (True, False), (False, True)])
def test_arguments_are_passed_down_and_flags_are_passed_up(timed_out, no_plan_found):
    coupling_graph = [[0, 1], [1, 2], [2, 3], [3, 4]]
    synthesizer = FakeSynthesizer(timed_out=timed_out, no_plan_found=no_plan_found)

    result = RegisterSupport(synthesizer).run(two_registers(), coupling_graph=coupling_graph, timeout=42)

    assert synthesizer.received_coupling_graphs == [coupling_graph]
    assert synthesizer.received_timeouts == [42]
    assert (result.timed_out, result.no_plan_found) == (timed_out, no_plan_found)


# ===========================================================================
# Stacking several RegisterSupport wrappers
# ===========================================================================

@pytest.mark.parametrize("depth", [2, 3])
@pytest.mark.parametrize("make_circuit", INPUT_CIRCUITS, ids=INPUT_IDS)
def test_stacked_identity_restores_the_original_circuit(make_circuit, depth):
    original = make_circuit()
    synthesizer = FakeSynthesizer(identity)

    result = stack(synthesizer, depth).run(original)

    [flat] = synthesizer.received
    assert len(flat.qregs) == 1
    assert_same_circuit(result.circuit, original)
    assert result.initial_mapping == identity_mapping(original)
    assert result.final_mapping == identity_mapping(original)


@pytest.mark.parametrize("depth", [2, 3])
@pytest.mark.parametrize("make_circuit", INPUT_CIRCUITS, ids=INPUT_IDS)
def test_stacked_wider_output_adds_one_ancilla_register(make_circuit, depth):
    # Each inner wrapper adds its own ancilla register; the outermost must still return only one
    original = make_circuit()

    result = stack(FakeSynthesizer(add_ancillas(2)), depth).run(original)

    ancilla_name = result.circuit.qregs[-1].name
    expected = with_ancillas(original, 2, ancilla_name)
    assert_same_circuit(result.circuit, expected)
    assert result.initial_mapping == identity_mapping(expected)
    assert result.final_mapping == identity_mapping(expected)
