import pytest
from qiskit import QuantumCircuit

from Tests.integration.reachability.utils import get_strategies
from Tests.test_utils import EXAMPLES_DIR, get_swap_count, get_cx_count, CIRCUITS_DIR
from qsynth import get_coupling_graph
from qsynth.ReachabilitySolver.encodings.layout_synthesis.layout_reachability_utils import fast_upper_bound_on_swaps
from qsynth.Synthesizers.layout_synthesizer import LayoutSynthesizer
from qsynth.api import is_equivalent

# We set timeout to None to make tests run faster by not creating python subprocesses.
timeout = None


def test_sat24_circuit(request):
    circuit = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/sat24.qasm")

    coupling_graph = [[0, 1], [1, 0], [1, 2], [2, 1]]

    for strategy in get_strategies(request, "kstep"):
        result = LayoutSynthesizer(allow_ancillary_qubits=False, search_strategy=strategy).run(circuit=circuit,
                                                                                               coupling_graph=coupling_graph,
                                                                                               timeout=timeout)
        assert is_equivalent(circuit, result)
        assert get_swap_count(result.circuit) == 2


def test_star_or_with_timeout(request):
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/or.qasm")
    coupling_graph = get_coupling_graph("star-4")
    upper_bound = fast_upper_bound_on_swaps(circuit_in, coupling_graph)

    for strategy in get_strategies(request, "inc"):
        result = LayoutSynthesizer(allow_ancillary_qubits=False, search_strategy=strategy,
                                   swap_upper_bound=upper_bound).run(circuit=circuit_in,
                                                                     coupling_graph=coupling_graph,
                                                                     timeout=600)

        assert is_equivalent(circuit_in, result)

        swaps = get_swap_count(result.circuit)
        assert swaps == 2


@pytest.mark.slow
def test_melbourne_vbe_adder_3(request):
    circuit_in = QuantumCircuit.from_qasm_file(
        f"{CIRCUITS_DIR}/Standard/vbe_adder_3.qasm"
    )
    coupling_graph = get_coupling_graph("melbourne")
    upper_bound = fast_upper_bound_on_swaps(circuit_in, coupling_graph)

    for strategy in get_strategies(request, "goingup"):
        result = LayoutSynthesizer(allow_ancillary_qubits=False, search_strategy=strategy,
                                   swap_upper_bound=upper_bound).run(circuit=circuit_in,
                                                                     coupling_graph=coupling_graph,
                                                                     timeout=timeout)

        assert is_equivalent(circuit_in, result)

        circuit = result.circuit
        swaps = get_swap_count(circuit)
        cx = get_cx_count(circuit)
        assert swaps == 8, f"Failed for strategy {strategy}"
        assert cx == 50


def test_melbourne_global_adder(request):
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/adder.qasm")
    coupling_graph = get_coupling_graph("melbourne")
    upper_bound = fast_upper_bound_on_swaps(circuit_in, coupling_graph)

    for strategy in get_strategies(request, "goingdown"):
        result = LayoutSynthesizer(allow_ancillary_qubits=False, search_strategy=strategy,
                                   swap_upper_bound=upper_bound).run(circuit=circuit_in,
                                                                     coupling_graph=coupling_graph,
                                                                     timeout=timeout)

        assert is_equivalent(circuit_in, result)

        circuit = result.circuit
        swaps = get_swap_count(circuit)
        cx = get_cx_count(circuit)
        assert swaps == 0
        assert cx == get_cx_count(circuit_in)


def test_tenerife_global_adder(request):
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/adder.qasm")
    coupling_graph = get_coupling_graph("tenerife")
    upper_bound = fast_upper_bound_on_swaps(circuit_in, coupling_graph)

    for strategy in get_strategies(request, "frommiddle"):
        result = LayoutSynthesizer(allow_ancillary_qubits=False, search_strategy=strategy,
                                   swap_upper_bound=upper_bound).run(circuit=circuit_in,
                                                                     coupling_graph=coupling_graph,
                                                                     timeout=timeout)

        assert is_equivalent(circuit_in, result)

        swaps = get_swap_count(result.circuit)
        cx = get_cx_count(result.circuit)
        assert swaps == 1
        assert cx == get_cx_count(circuit_in)


def test_melbourne_qaoa5(request):
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/qaoa5.qasm")
    coupling_graph = get_coupling_graph("melbourne")
    upper_bound = fast_upper_bound_on_swaps(circuit_in, coupling_graph)

    for strategy in get_strategies(request, "atmost"):
        result = LayoutSynthesizer(allow_ancillary_qubits=False, search_strategy=strategy,
                                   swap_upper_bound=upper_bound).run(circuit=circuit_in,
                                                                     coupling_graph=coupling_graph,
                                                                     timeout=timeout)

        assert is_equivalent(circuit_in, result)

        circuit = result.circuit
        swaps = get_swap_count(circuit)
        cx = get_cx_count(circuit)
        assert swaps == 0
        assert cx == get_cx_count(circuit_in)


def test_tenerife_4gt13_92(request):
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/4gt13_92.qasm")
    coupling_graph = get_coupling_graph("tenerife")
    upper_bound = fast_upper_bound_on_swaps(circuit_in, coupling_graph)

    for strategy in get_strategies(request, "maxsat"):
        result = LayoutSynthesizer(allow_ancillary_qubits=False, search_strategy=strategy,
                                   swap_upper_bound=upper_bound).run(circuit=circuit_in,
                                                                     coupling_graph=coupling_graph,
                                                                     timeout=timeout)

        assert is_equivalent(circuit_in, result)

        circuit = result.circuit
        swaps = get_swap_count(circuit)
        cx = get_cx_count(circuit)
        assert swaps == 0
        assert cx == get_cx_count(circuit_in)


def test_4_cnot_cycle_on_cycle_5_without_ancillas(request):
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/date24-sub.qasm")
    coupling_graph = get_coupling_graph("cycle-5")
    upper_bound = fast_upper_bound_on_swaps(circuit_in, coupling_graph, allow_ancillas=False)

    for strategy in get_strategies(request, "kstep"):
        result = LayoutSynthesizer(allow_ancillary_qubits=False, search_strategy=strategy,
                                   swap_upper_bound=upper_bound).run(circuit=circuit_in,
                                                                     coupling_graph=coupling_graph,
                                                                     timeout=timeout)

        assert is_equivalent(circuit_in, result)

        circuit = result.circuit
        swaps = get_swap_count(circuit)
        cx = get_cx_count(circuit)
        assert swaps == 2
        assert cx == get_cx_count(circuit_in)


def test_4_cnot_cycle_on_cycle_5_with_ancillas(request):
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/date24-sub.qasm")
    coupling_graph = get_coupling_graph("cycle-5")
    upper_bound = fast_upper_bound_on_swaps(circuit_in, coupling_graph)

    for strategy in get_strategies(request, "inc"):
        result = LayoutSynthesizer(allow_ancillary_qubits=True, search_strategy=strategy, swap_upper_bound=upper_bound).run(
            circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout
        )

        assert is_equivalent(circuit_in, result)

        circuit = result.circuit
        swaps = get_swap_count(circuit)
        cx = get_cx_count(circuit)
        assert swaps == 1
        assert cx == get_cx_count(circuit_in)


def test_timeout():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CIRCUITS_DIR}/Standard/qft_8.qasm")
    coupling_graph = get_coupling_graph("sycamore")

    result = LayoutSynthesizer(search_strategy="inc").run(circuit_in, coupling_graph, timeout=.5)

    # Asserts
    assert is_equivalent(circuit_in, result)
    assert result.timed_out


