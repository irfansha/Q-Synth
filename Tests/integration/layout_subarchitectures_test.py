# Required imports
from qsynth import get_coupling_graph
from qsynth.Synthesizers.layout_synthesizer import LayoutSynthesizer
from qsynth.Synthesizers.subarchitecture_synthesizer import SubarchitectureSynthesizer
from Tests.test_utils import (
    CIRCUITS_DIR,
    get_swap_count, get_depth, get_cx_depth_swaps_as_3cx, get_cx_count,
)
from qiskit import QuantumCircuit

from qsynth import is_equivalent, is_compatible_with_coupling_graph

# We set timeout to None to make tests run faster by not creating python subprocesses. All
# LayoutSynthesizer instances below use the default model='sat', which supports this.
timeout = None


def test_sycamore_sat_4gt13_92_with_timeout():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/4gt13_92.qasm")
    coupling_graph = get_coupling_graph("sycamore")

    ls = LayoutSynthesizer(metric="cx-count", allow_ancillary_qubits=True)
    subarch_synth = SubarchitectureSynthesizer(ls, num_ancillary_qubits=2)
    result = subarch_synth.run(circuit=circuit_in, coupling_graph=coupling_graph)

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    assert is_compatible_with_coupling_graph(result.circuit, coupling_graph)
    swaps = get_swap_count(circuit)
    cx = get_cx_count(circuit)
    assert swaps == 10
    assert cx == 30


def test_tokyo_sat_mod5mils_65():
    circuit_in = QuantumCircuit.from_qasm_file(
        f"{CIRCUITS_DIR}/Standard/mod5mils_65.qasm"
    )
    coupling_graph = get_coupling_graph("tokyo")

    ls = LayoutSynthesizer(metric="cx-count", search_strategy="backward", swap_upper_bound=2, allow_ancillary_qubits=True)
    subarch_synth = SubarchitectureSynthesizer(ls, num_ancillary_qubits=2)
    result = subarch_synth.run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout)

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    assert is_compatible_with_coupling_graph(result.circuit, coupling_graph)
    swaps = get_swap_count(circuit)
    cx = get_cx_count(circuit)
    assert swaps == 0
    assert cx == 16


def test_eagle_sat_vqe_8_4_5_100():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/VQE/vqe_8_1_5_100.qasm")
    coupling_graph = get_coupling_graph("eagle")

    ls = LayoutSynthesizer(metric="cx-count")
    subarch_synth = SubarchitectureSynthesizer(ls, num_ancillary_qubits=0)
    result = subarch_synth.run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout)

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    assert is_compatible_with_coupling_graph(result.circuit, coupling_graph)
    swaps = get_swap_count(circuit)
    cx = get_cx_count(circuit)
    assert swaps == 3
    assert cx == 18


# Perform some tests with depth as well
def test_tokyo_sat_qaoa5_depth():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/qaoa5.qasm")
    coupling_graph = get_coupling_graph("tokyo")

    ls = LayoutSynthesizer(metric="depth", allow_ancillary_qubits=True)
    subarch_synth = SubarchitectureSynthesizer(ls, num_ancillary_qubits=2)
    result = subarch_synth.run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout)

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    assert is_compatible_with_coupling_graph(result.circuit, coupling_graph)
    depth = get_depth(circuit)
    assert depth == 14


def test_tenerife_sat_adder_cx_depth_cx_count():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/adder.qasm")
    coupling_graph = get_coupling_graph("tenerife")

    ls = LayoutSynthesizer(metric="cx-depth", secondary_metric="cx-count", allow_ancillary_qubits=True)
    subarch_synth = SubarchitectureSynthesizer(ls, num_ancillary_qubits=1)
    result = subarch_synth.run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout)

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    assert is_compatible_with_coupling_graph(result.circuit, coupling_graph)
    cx_depth = get_cx_depth_swaps_as_3cx(circuit)
    swaps = get_swap_count(circuit)
    assert cx_depth == 10
    assert swaps == 1


def test_tokyo_sat_qaoa5_cx_depth_cx_count():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/qaoa5.qasm")
    coupling_graph = get_coupling_graph("tokyo")

    ls = LayoutSynthesizer(metric="cx-depth", secondary_metric="cx-count", allow_ancillary_qubits=True)
    subarch_synth = SubarchitectureSynthesizer(ls, num_ancillary_qubits=2)
    result = subarch_synth.run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout)

    circuit = result.circuit
    # Asserts
    assert is_equivalent(circuit_in, result)
    assert is_compatible_with_coupling_graph(result.circuit, coupling_graph)
    cx_depth = get_cx_depth_swaps_as_3cx(circuit)
    swaps = get_swap_count(circuit)
    assert cx_depth == 8
    assert swaps == 0


def test_negative_ancillas():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/or.qasm")
    coupling_graph = get_coupling_graph("melbourne")

    ls = LayoutSynthesizer(allow_ancillary_qubits=True)
    subarch_synth = SubarchitectureSynthesizer(ls, num_ancillary_qubits=-1)

    result = subarch_synth.run(circuit_in, coupling_graph, timeout=timeout)

    assert is_equivalent(circuit_in, result)

    assert is_compatible_with_coupling_graph(result.circuit, coupling_graph)
    swaps = get_swap_count(result.circuit)
    assert swaps == 2
    assert result.circuit.num_qubits == 14 # All qubits on melbourne are used


def test_clamp_ancillas():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/or.qasm")
    coupling_graph = get_coupling_graph("line-4")

    ls = LayoutSynthesizer(allow_ancillary_qubits=True)
    # 3 circuit qubits + 5 ancillas = 8 qubits, but platform only has 4 qubits.
    subarch_synth = SubarchitectureSynthesizer(ls, num_ancillary_qubits=5)

    result = subarch_synth.run(circuit_in, coupling_graph, timeout=timeout)

    assert is_equivalent(circuit_in, result)

    assert is_compatible_with_coupling_graph(result.circuit, coupling_graph)
    assert result.circuit.num_qubits == 4


def test_subarch_timeout():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/or.qasm")
    coupling_graph = get_coupling_graph("eagle")
    # Large platform, so subarchitecture synthesis cannot be done in .2 seconds

    ls = LayoutSynthesizer(allow_ancillary_qubits=True)
    subarch_synth = SubarchitectureSynthesizer(ls, num_ancillary_qubits=8)

    result = subarch_synth.run(circuit_in, coupling_graph, timeout=.2)

    assert result.timed_out


def test_layout_synthesis_timeout_using_subarch():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/qft_8.qasm")
    coupling_graph = get_coupling_graph("melbourne")
    # Small platform, so subarchitecture synthesis finishes in time
    # Large circuit, so layout synthesis times out

    ls = LayoutSynthesizer(allow_ancillary_qubits=True)
    subarch_synth = SubarchitectureSynthesizer(ls, num_ancillary_qubits=2)

    result = subarch_synth.run(circuit_in, coupling_graph, timeout=.5)

    assert result.timed_out
