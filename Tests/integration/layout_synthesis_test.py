# Required imports
import pytest

from qsynth import get_coupling_graph
from qsynth.Synthesizers.layout_synthesizer import LayoutSynthesizer
from Tests.test_utils import CIRCUITS_DIR, get_swap_count, get_cx_count
from qiskit import QuantumCircuit
from qsynth import is_equivalent, is_compatible_with_coupling_graph

# We set timeout to None for model='sat' tests to make them run faster by not creating python subprocesses.
timeout = None


@pytest.mark.slow
def test_melbourne_sat_vbe_adder_3():
    circuit_in = QuantumCircuit.from_qasm_file(
        f"{CIRCUITS_DIR}/Standard/vbe_adder_3.qasm"
    )
    coupling_graph = get_coupling_graph("melbourne")

    # Compute circuit and opt_val
    synth = LayoutSynthesizer()
    result = synth.run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout)

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    swaps = get_swap_count(circuit)
    cx = get_cx_count(circuit)
    assert swaps == 8
    assert cx == 50


def test_sycamore_sat_mod5mils_65_with_timeout():
    circuit_in = QuantumCircuit.from_qasm_file(
        f"{CIRCUITS_DIR}/Standard/mod5mils_65.qasm"
    )
    coupling_graph = get_coupling_graph("sycamore")
    synth = LayoutSynthesizer(allow_bridges=True, allow_ancillary_qubits=True)

    # Compute circuit and opt_val
    result = synth.run(circuit=circuit_in, coupling_graph=coupling_graph)

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    swaps = get_swap_count(circuit)
    cx_count = get_cx_count(circuit)
    assert swaps == 1
    assert cx_count == 25


def test_sycamore_sat_mod5mils_65_relaxed():
    circuit_in = QuantumCircuit.from_qasm_file(
        f"{CIRCUITS_DIR}/Standard/mod5mils_65.qasm"
    )
    coupling_graph = get_coupling_graph("sycamore")

    # Compute circuit and opt_val
    result = LayoutSynthesizer(relaxed_dependencies=True).run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout)

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    cx_count = get_cx_count(circuit)
    swaps = get_swap_count(circuit)
    assert swaps == 4
    assert cx_count == 16


# Perform some planning tests
def test_melbourne_global_adder():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/adder.qasm")
    coupling_graph = get_coupling_graph("melbourne")

    # Compute circuit and opt_val
    result = LayoutSynthesizer(allow_ancillary_qubits=False, model="global", solver="fd-bjolp").run(
        circuit=circuit_in, coupling_graph=coupling_graph
    )

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    swaps = get_swap_count(circuit)
    assert swaps == 0


def test_tenerife_global_adder():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/adder.qasm")
    coupling_graph = get_coupling_graph("tenerife")

    # Compute circuit and opt_val
    result = LayoutSynthesizer(allow_ancillary_qubits=False, model="global", solver="fd-ms").run(
        circuit=circuit_in, coupling_graph=coupling_graph
    )

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    swaps = get_swap_count(circuit)
    assert swaps == 1


def test_melbourne_local_qaoa5():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/qaoa5.qasm")
    coupling_graph = get_coupling_graph("melbourne")

    # Compute circuit and opt_val
    result = LayoutSynthesizer(allow_ancillary_qubits=False, model="local", solver="fd-bjolp").run(
        circuit=circuit_in, coupling_graph=coupling_graph
    )

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    swaps = get_swap_count(circuit)
    assert swaps == 0


def test_tenerife_lifted_4gt13_92():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/4gt13_92.qasm")
    coupling_graph = get_coupling_graph("tenerife")

    # Compute circuit and opt_val
    result = LayoutSynthesizer(allow_ancillary_qubits=False, model="lifted", solver="fd-bjolp").run(
        circuit=circuit_in, coupling_graph=coupling_graph
    )

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    swaps = get_swap_count(circuit)
    assert swaps == 0


def test_star_lifted_madagascar_or():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/or.qasm")
    coupling_graph = get_coupling_graph("star-4")

    # Compute circuit and opt_val
    result = LayoutSynthesizer(allow_ancillary_qubits=False, model="lifted", solver="madagascar").run(
        circuit=circuit_in, coupling_graph=coupling_graph
    )

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    swaps = get_swap_count(circuit)
    assert swaps == 2


def test_cycle_local_relaxed_madagascar_or():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/or.qasm")
    coupling_graph = get_coupling_graph("cycle-4")

    # Compute circuit and opt_val
    result = LayoutSynthesizer(allow_ancillary_qubits=True, relaxed_dependencies=True, model="local",
                               solver="madagascar").run(circuit=circuit_in, coupling_graph=coupling_graph)

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    swaps = get_swap_count(circuit)
    assert swaps == 1


def test_OCQ_or_madagascar():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/or.qasm")
    coupling_graph = get_coupling_graph("OCQ-tokyo")

    # Compute circuit and opt_val
    result = LayoutSynthesizer(allow_ancillary_qubits=False, model="local", solver="madagascar").run(
        circuit=circuit_in, coupling_graph=coupling_graph
    )

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    swaps = get_swap_count(circuit)
    assert swaps == 2


def test_sat_timeout():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/qft_8.qasm")
    coupling_graph = get_coupling_graph("sycamore")

    result = LayoutSynthesizer().run(circuit_in, coupling_graph, timeout=.5)

    # Asserts
    assert is_equivalent(circuit_in, result)
    assert result.timed_out


def test_sat_bridges_timeout():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/qft_8.qasm")
    coupling_graph = get_coupling_graph("sycamore")

    result = LayoutSynthesizer(allow_bridges=True).run(circuit_in, coupling_graph, timeout=.5)

    # Asserts
    assert is_equivalent(circuit_in, result)
    assert result.timed_out


def test_planning_timeout():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/qft_8.qasm")
    coupling_graph = get_coupling_graph("sycamore")

    result = LayoutSynthesizer(model="planning", verbose=1).run(circuit_in, coupling_graph, timeout=.5)

    # Asserts
    assert is_equivalent(circuit_in, result)
    # TODO: Make planning-based layout synthesis report timeout
    assert result.no_plan_found


# ------------- CNOT CANCELLATION -------------------

def triangle_circuit(gate_between: str) -> QuantumCircuit:
    """
    Returns a 3-qubit circuit with CNOTs between all pairs of qubits, where the last CNOT is repeated with the given
    1-qubit gate on its control qubit in between. Mapping it onto a line of 3 qubits needs 1 SWAP, unless the repeated
    CNOTs are canceled.
    """
    circuit = QuantumCircuit(3)
    circuit.cx(0, 1)
    circuit.cx(1, 2)
    circuit.cx(0, 2)
    getattr(circuit, gate_between)(0)
    circuit.cx(0, 2)
    return circuit


@pytest.mark.parametrize("model", ["sat", "local", "global", "lifted"])
def test_cancel_cnots(model):
    # Given two CNOTs that cancel, as the T gate between them commutes with them
    circuit_in = triangle_circuit("t")
    coupling_graph = get_coupling_graph("line-3")

    # When mapping with CNOT cancellation
    result = LayoutSynthesizer(cancel_cnots=True, allow_ancillary_qubits=False, model=model).run(
        circuit_in, coupling_graph, timeout=timeout if model == "sat" else 60
    )

    # Then the CNOTs are canceled, so no SWAPs are needed
    assert is_equivalent(circuit_in, result)
    assert is_compatible_with_coupling_graph(result.circuit, coupling_graph)
    assert get_swap_count(result.circuit) == 0
    assert get_cx_count(result.circuit) == 2


def test_cancel_cnots_keeps_cnots_separated_by_non_commuting_gate():
    # Given two equal CNOTs with an H gate between them, which does not commute with them
    circuit_in = triangle_circuit("h")
    coupling_graph = get_coupling_graph("line-3")

    # When mapping with CNOT cancellation
    result = LayoutSynthesizer(cancel_cnots=True, allow_ancillary_qubits=False).run(
        circuit_in, coupling_graph, timeout=timeout
    )

    # Then no CNOTs are canceled
    assert is_equivalent(circuit_in, result)
    assert is_compatible_with_coupling_graph(result.circuit, coupling_graph)
    assert get_swap_count(result.circuit) == 1
    assert get_cx_count(result.circuit) == 4


# ------------- PARALLEL SWAPS -------------------

def test_parallel_swaps():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/mod5mils_65.qasm")
    coupling_graph = get_coupling_graph("tenerife")

    result = LayoutSynthesizer(parallel_swaps=True).run(circuit_in, coupling_graph, timeout=timeout)

    assert is_equivalent(circuit_in, result)

    assert is_compatible_with_coupling_graph(result.circuit, coupling_graph)
    # Parallel swaps minimize the number of SWAP time steps instead of SWAPs, so they cannot use fewer SWAPs than the
    # optimal 2 SWAPs for sequential swaps.
    assert get_swap_count(result.circuit) >= 2


# ------------- INITIAL MAPPING -------------------

@pytest.mark.parametrize(
    ("platform", "initial_mapping", "synth_kwargs", "expected_swaps"),
    [
        ("line-3", {0: 0, 1: 1, 2: 2}, dict(allow_ancillary_qubits=False), 0),
        ("line-3", {0: 1, 1: 0, 2: 2}, dict(allow_ancillary_qubits=False), 1),
        ("line-3", {0: 1, 1: 0, 2: 2}, dict(allow_ancillary_qubits=False, search_strategy="backward",
                                            swap_upper_bound=3), 1),
        ("line-4", {0: 0, 1: 1, 2: 3}, dict(allow_ancillary_qubits=True), 1),
    ],
)
def test_initial_mapping(platform, initial_mapping, synth_kwargs, expected_swaps):
    # Given a circuit that needs no SWAPs on a line when the initial mapping is free
    circuit_in = QuantumCircuit(3)
    circuit_in.cx(0, 1)
    circuit_in.cx(1, 2)
    coupling_graph = get_coupling_graph(platform)

    # When mapping from the given initial mapping
    result = LayoutSynthesizer(**synth_kwargs).run(circuit_in, coupling_graph, timeout=timeout,
                                                    initial_mapping=initial_mapping)

    # Then the initial mapping is kept and the optimal number of SWAPs for it is used
    assert is_equivalent(circuit_in, result)
    assert is_compatible_with_coupling_graph(result.circuit, coupling_graph)
    assert result.initial_mapping == initial_mapping
    assert get_swap_count(result.circuit) == expected_swaps
