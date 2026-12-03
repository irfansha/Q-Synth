# Required imports

from qsynth import get_coupling_graph
from qsynth.Synthesizers.layout_synthesizer import LayoutSynthesizer
from Tests.test_utils import (
    CIRCUITS_DIR,
    get_depth_swaps_as_3cx, get_swap_count, get_cx_depth_swaps_as_3cx,
)
from qiskit import QuantumCircuit

from qsynth.api import is_equivalent

# We set timeout to None for model='sat' tests to make them run faster by not creating python subprocesses.
timeout = None


def test_sat_timeout():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/qft_8.qasm")
    coupling_graph = get_coupling_graph("melbourne")

    result = LayoutSynthesizer(metric="depth").run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=.5)

    assert is_equivalent(circuit_in, result)
    assert result.timed_out


def test_planning_timeout():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/qft_8.qasm")
    coupling_graph = get_coupling_graph("melbourne")

    result = LayoutSynthesizer(metric="depth", model="planning").run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=.5)

    assert is_equivalent(circuit_in, result)
    assert result.timed_out


def test_tenerife_sat_adder_depth_with_timeout():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/adder.qasm")
    coupling_graph = get_coupling_graph("tenerife")

    result = LayoutSynthesizer(metric="depth").run(circuit=circuit_in, coupling_graph=coupling_graph)

    circuit = result.circuit
    
    assert is_equivalent(circuit_in, result)
    depth = get_depth_swaps_as_3cx(circuit)
    assert depth == 15


def test_melbourne_sat_adder_depth():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/adder.qasm")
    coupling_graph = get_coupling_graph("melbourne")

    result = LayoutSynthesizer(metric="depth").run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout)

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    depth = get_depth_swaps_as_3cx(circuit)
    assert depth == 11


def test_melbourne_sat_qaoa5_depth():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/qaoa5.qasm")
    coupling_graph = get_coupling_graph("melbourne")

    result = LayoutSynthesizer(metric="depth").run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout)

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    depth = get_depth_swaps_as_3cx(circuit)
    assert depth == 14


def test_tokyo_sat_qaoa5_depth():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/qaoa5.qasm")
    coupling_graph = get_coupling_graph("tokyo")

    result = LayoutSynthesizer(metric="depth").run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout)

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    depth = get_depth_swaps_as_3cx(circuit)
    assert depth == 14


def test_tenerife_sat_adder_cx_depth():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/adder.qasm")
    coupling_graph = get_coupling_graph("tenerife")

    result = LayoutSynthesizer(metric="cx-depth").run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout)

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    cx_depth = get_cx_depth_swaps_as_3cx(circuit)
    assert cx_depth == 10


def test_tenerife_sat_adder_depth_cx_count():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/adder.qasm")
    coupling_graph = get_coupling_graph("tenerife")

    result = LayoutSynthesizer(metric="depth", secondary_metric="cx-count").run(
        circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout
    )

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    depth = get_depth_swaps_as_3cx(circuit)
    swaps = get_swap_count(circuit)
    assert depth == 15
    assert swaps == 1


def test_tenerife_sat_adder_cx_depth_cx_count():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/adder.qasm")
    coupling_graph = get_coupling_graph("tenerife")

    result = LayoutSynthesizer(metric="cx-depth", secondary_metric="cx-count").run(
        circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout
    )

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    cx_depth = get_cx_depth_swaps_as_3cx(circuit)
    swaps = get_swap_count(circuit)
    assert cx_depth == 10
    assert swaps == 1


def test_tenerife_sat_adder_cx_count_cx_depth():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/or.qasm")
    coupling_graph = get_coupling_graph("melbourne")

    result = LayoutSynthesizer(metric="cx-count", secondary_metric="cx-depth", allow_ancillary_qubits=True).run(
        circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout
    )

    circuit = result.circuit
    
    assert is_equivalent(circuit_in, result)
    cx_depth = get_cx_depth_swaps_as_3cx(circuit)
    swaps = get_swap_count(circuit)
    assert cx_depth == 11 # Without secondary_metric, cx-depth is 12
    assert swaps == 2


# Slow but unmarked to get good coverage when running pytest -m "not slow"
def test_tenerife_plan_cost_opt_depth_adder():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/adder.qasm")
    coupling_graph = get_coupling_graph("tenerife")

    result = LayoutSynthesizer(metric="depth", model="cost_opt", solver="fd-bjolp").run(
        circuit=circuit_in, coupling_graph=coupling_graph
    )

    circuit = result.circuit
    
    assert is_equivalent(circuit_in, result)
    depth = get_depth_swaps_as_3cx(circuit)
    assert depth == 15


def test_tenerife_plan_cond_cost_opt_depth_adder():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/adder.qasm")
    coupling_graph = get_coupling_graph("tenerife")

    result = LayoutSynthesizer(metric="depth", allow_ancillary_qubits=False, model="cond_cost_opt",
                               solver="fd-ms").run(circuit=circuit_in, coupling_graph=coupling_graph)

    circuit = result.circuit
    
    assert is_equivalent(circuit_in, result)
    depth = get_depth_swaps_as_3cx(circuit)
    assert depth == 15


def test_tenerife_plan_lc_incr_depth_or():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/or.qasm")
    coupling_graph = get_coupling_graph("tenerife")

    result = LayoutSynthesizer(metric="depth", allow_ancillary_qubits=False, model="lc_incr",
                               solver="fd-bjolp").run(circuit=circuit_in, coupling_graph=coupling_graph)

    circuit = result.circuit
    
    assert is_equivalent(circuit_in, result)
    depth = get_depth_swaps_as_3cx(circuit)
    assert depth == 8
