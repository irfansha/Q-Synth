import numpy as np
from qiskit import QuantumCircuit

from Tests.integration.reachability.utils import get_strategies
from Tests.test_utils import get_cx_count_swaps_as_3cx, get_rz_count, EXAMPLES_DIR, get_cx_depth, \
    get_cx_depth_swaps_as_3cx
from qsynth import get_coupling_graph
from qsynth.Synthesizers.cnot_rz_synthesizer import CnotRzSynthesizer
from qsynth.Synthesizers.peephole_synthesizer import PeepholeSynthesizer
from qsynth.api import is_equivalent

cnot_rz_slices = "Benchmarks/Slices/CNOT-Rz/tpar-optimized/"

# We set timeout to None to make tests run faster by not creating python subprocesses.
timeout = None


# ----------- HANDLING RZ GATES -------------

def test_simple_cnot_t_circuit(request):
    circuit = QuantumCircuit(3)
    circuit.cx(0, 1)
    circuit.rz(np.pi / 4, 1)  # T
    circuit.cx(1, 2)
    circuit.rz(7 * np.pi / 4, 2)  # Tdg

    for strategy in get_strategies(request, "kstep"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", search_strategy=strategy)
        result = cnot_rz_synth.run(circuit=circuit, timeout=timeout)

        assert is_equivalent(circuit, result)
        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        rz_count = get_rz_count(result.circuit)
        # Already optimal
        assert rz_count == 2
        assert cx_count == 2


def test_rz_merge(request):
    circuit = QuantumCircuit(1)
    circuit.rz(np.pi / 4, 0)
    circuit.rz(np.pi / 4, 0)

    for strategy in get_strategies(request, "inc"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", search_strategy=strategy)
        result = cnot_rz_synth.run(circuit=circuit, timeout=timeout)

        assert is_equivalent(circuit, result)
        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        rz_count = get_rz_count(result.circuit)
        # Expect a single Rz(pi/2)
        assert rz_count == 1
        assert cx_count == 0


def test_rz_cancellation(request):
    circuit = QuantumCircuit(1)
    circuit.rz(np.pi / 4, 0)
    circuit.rz(-np.pi / 4, 0)

    for strategy in get_strategies(request, "goingup"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", search_strategy=strategy)
        result = cnot_rz_synth.run(circuit=circuit, timeout=timeout)

        assert is_equivalent(circuit, result)
        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        rz_count = get_rz_count(result.circuit)
        # Rz gates should cancel out each other
        assert rz_count == 0
        assert cx_count == 0


def test_rz_modulo_2pi(request):
    circuit = QuantumCircuit(1)
    circuit.rz(-np.pi / 2, 0)
    circuit.rz(5 * np.pi / 2, 0)

    for strategy in get_strategies(request, "goingdown"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", search_strategy=strategy)
        result = cnot_rz_synth.run(circuit=circuit, timeout=timeout)

        assert is_equivalent(circuit, result)
        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        rz_count = get_rz_count(result.circuit)
        # Rz gates should cancel out each other
        assert rz_count == 0
        assert cx_count == 0


def test_rz_commutes_through_cnot_control_qubit(request):
    circuit = QuantumCircuit(2)
    circuit.cx(0, 1)
    circuit.rz(np.pi / 4, 0)  # control
    circuit.cx(0, 1)

    for strategy in get_strategies(request, "frommiddle"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", search_strategy=strategy)
        result = cnot_rz_synth.run(circuit=circuit, timeout=timeout)

        assert is_equivalent(circuit, result)
        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        rz_count = get_rz_count(result.circuit)
        # Should reduce to a single Rz on qubit 1
        assert rz_count == 1
        assert cx_count == 0


def test_two_qubit_phase_gadget(request):
    circuit = QuantumCircuit(2)
    circuit.cx(0, 1)
    circuit.rz(np.pi / 3, 1)
    circuit.cx(0, 1)

    for strategy in get_strategies(request, "atmost"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", search_strategy=strategy)
        result = cnot_rz_synth.run(circuit=circuit, timeout=timeout)

        assert is_equivalent(circuit, result)
        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        rz_count = get_rz_count(result.circuit)
        # Should already be optimal
        assert rz_count == 1
        assert cx_count == 2


def test_merge_identical_phase_gadgets(request):
    circuit = QuantumCircuit(2)

    # First gadget
    circuit.cx(0, 1)
    circuit.rz(np.pi / 4, 1)
    circuit.cx(0, 1)

    # Second gadget (same parity)
    circuit.cx(0, 1)
    circuit.rz(np.pi / 4, 1)
    circuit.cx(0, 1)

    for strategy in get_strategies(request, "binary"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", search_strategy=strategy)
        result = cnot_rz_synth.run(circuit=circuit, timeout=timeout)

        assert is_equivalent(circuit, result)
        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        rz_count = get_rz_count(result.circuit)
        # Should merge into a single gadget with one Rz gate
        assert rz_count == 1
        assert cx_count == 2


def test_3_qubit_phase_gadget(request):
    circuit = QuantumCircuit(3)
    circuit.cx(0, 1)
    circuit.cx(1, 2)
    circuit.rz(np.pi, 2)  # Rz(π) on x0 ⨁ x1 ⨁ x2
    circuit.cx(2, 1)
    circuit.cx(1, 0)

    for strategy in get_strategies(request, "maxsat"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", search_strategy=strategy)
        result = cnot_rz_synth.run(circuit=circuit, timeout=timeout)

        assert is_equivalent(circuit, result)
        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        rz_count = get_rz_count(result.circuit)
        # Should already be optimal
        assert rz_count == 1
        assert cx_count == 4


def test_gate_conversions(request):
    circuit = QuantumCircuit(2)
    circuit.cx(1, 0)
    circuit.z(0)
    circuit.s(0)
    circuit.t(0)
    circuit.sdg(0)
    circuit.tdg(0)
    circuit.cx(1, 0)

    for strategy in get_strategies(request, "inc"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", search_strategy=strategy)
        result = cnot_rz_synth.run(circuit=circuit, timeout=timeout)

        assert is_equivalent(circuit, result)
        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        rz_count = get_rz_count(result.circuit)
        # Should merge into a single gadget with one Rz gate
        assert rz_count == 1
        assert cx_count == 2


# --------------------------- SYNTHESIS VARIANTS -------------------------------

def test_ecai24_qubit_permutation(request):
    circuit = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24.qasm")
    circuit.rz(np.pi, 1)

    for strategy in get_strategies(request, "kstep"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", output_qubit_permute=True, search_strategy=strategy)
        result = cnot_rz_synth.run(circuit=circuit, timeout=timeout)

        assert is_equivalent(circuit, result)
        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        rz_count = get_rz_count(result.circuit)
        # Should be CNOT count optimal as Rz gate is on output qubit states
        assert rz_count == 1
        assert cx_count == 2


def test_ecai24_no_permutation_with_restrictions(request):
    circuit = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24_S+R.qasm")
    circuit.rz(np.pi, 2)  # x2
    circuit.rz(np.pi / 4, 3)  # x1

    coupling_graph = get_coupling_graph("line-4")

    for strategy in get_strategies(request, "inc"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", search_strategy=strategy)
        result = cnot_rz_synth.run(circuit=circuit, coupling_graph=coupling_graph, timeout=timeout)

        assert is_equivalent(circuit, result)
        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        rz_count = get_rz_count(result.circuit)
        # Should be CNOT count optimal as Rz gates are on output qubit states
        assert rz_count == 2
        assert cx_count == 8


def test_ecai24_with_permutation_and_restrictions(request):
    circuit = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24_S+R.qasm")
    circuit.rz(np.pi, 2)  # x2
    circuit.rz(np.pi / 4, 3)  # x1

    coupling_graph = get_coupling_graph("line-4")

    for strategy in get_strategies(request, "goingup"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", output_qubit_permute=True, search_strategy=strategy)
        result = cnot_rz_synth.run(circuit=circuit, coupling_graph=coupling_graph, timeout=timeout)

        assert is_equivalent(circuit, result)
        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        rz_count = get_rz_count(result.circuit)
        # Should be CNOT count optimal as Rz gates are on output qubit states
        assert rz_count == 2
        assert cx_count == 5


# -------------------- METRIC TESTS -----------------------

def test_ecai24_depth_with_permutation_and_restrictions():
    circuit = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24.qasm")
    circuit.rz(np.pi, 2)  # x2
    circuit.rz(np.pi / 4, 3)  # x1

    coupling_graph = get_coupling_graph("line-4")

    # Circuit is not mapped, so the only possible strategy is forward search
    cnot_rz_synth = CnotRzSynthesizer(metric="cx-depth", search_strategy="forward")
    result = cnot_rz_synth.run(circuit=circuit, coupling_graph=coupling_graph, timeout=timeout)

    assert is_equivalent(circuit, result)
    cx_depth = get_cx_depth(result.circuit)
    rz_count = get_rz_count(result.circuit)
    # Should be CNOT depth optimal as Rz gates are on output qubit states
    assert rz_count == 2
    assert cx_depth == 7


def test_bounded_count_local_depth_no_permutations(request):
    circuit = QuantumCircuit.from_qasm_file(f"{cnot_rz_slices}/barenco_tof_3/slice_3.qasm")
    original_cx_count = get_cx_count_swaps_as_3cx(circuit)

    for strategy in get_strategies(request, "forward"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-depth", bound_metric="cx-count", search_strategy=strategy)
        result = cnot_rz_synth.run(circuit=circuit, timeout=timeout)

        assert is_equivalent(circuit, result)

        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
        rz_count = get_rz_count(result.circuit)

        assert rz_count == 6
        assert cx_count <= original_cx_count
        assert cx_depth == 7


def test_bounded_depth_local_count_with_permutations(request):
    circuit = QuantumCircuit.from_qasm_file(f"{cnot_rz_slices}/rc_adder_6/slice_6.qasm")
    original_cx_depth = get_cx_depth_swaps_as_3cx(circuit)

    for strategy in get_strategies(request, "backward", minimize="action_vars"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", bound_metric="cx-depth", output_qubit_permute=True,
                                          search_strategy=strategy)
        result = cnot_rz_synth.run(circuit=circuit, timeout=timeout)

        assert is_equivalent(circuit, result)

        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
        rz_count = get_rz_count(result.circuit)

        assert rz_count == 5
        assert cx_count == 6
        assert cx_depth <= original_cx_depth


# ---------------------- TIMEOUT ---------------------------

def test_timeout():
    circuit = QuantumCircuit.from_qasm_file(f"{cnot_rz_slices}/barenco_tof_5/slice_0.qasm")

    cnot_rz_synth = CnotRzSynthesizer(metric="cx-count")
    result = cnot_rz_synth.run(circuit=circuit, timeout=.5)

    # Asserts
    assert is_equivalent(circuit, result)
    assert result.timed_out


# --------------- PEEPHOLE SYNTHESIS TESTS ----------------------

def test_hadamard_gate_separating_gadgets_already_optimal(request):
    circuit = QuantumCircuit(2)

    # First gadget
    circuit.cx(0, 1)
    circuit.rz(np.pi / 4, 1)
    circuit.cx(0, 1)

    # Separate gadgets by a Hadamard gate
    circuit.h(0)

    # Second gadget (same parity)
    circuit.cx(0, 1)
    circuit.rz(np.pi / 4, 1)
    circuit.cx(0, 1)

    for strategy in get_strategies(request, "kstep"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", search_strategy=strategy)
        peephole_synth = PeepholeSynthesizer(cnot_rz_synth)
        result = peephole_synth.run(circuit=circuit, timeout=timeout)

        assert is_equivalent(circuit, result)
        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        rz_count = get_rz_count(result.circuit)
        # The H gate should split the circuit into two slices, so it is already optimal
        assert rz_count == 2
        assert cx_count == 4


def test_hadamard_gate_separating_gadgets_one_slice_optimal(request):
    circuit = QuantumCircuit(2)

    # First gadget
    circuit.cx(0, 1)
    circuit.rz(np.pi / 4, 1)
    circuit.cx(0, 1)

    # Separate gadgets by a Hadamard gate
    circuit.h(0)

    # Second gadget (same parity)
    circuit.cx(0, 1)
    circuit.rz(np.pi / 4, 1)
    circuit.cx(0, 1)

    # Third gadget
    circuit.cx(0, 1)
    circuit.rz(np.pi / 4, 1)
    circuit.cx(0, 1)

    for strategy in get_strategies(request, "inc"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", search_strategy=strategy)
        peephole_synth = PeepholeSynthesizer(cnot_rz_synth)
        result = peephole_synth.run(circuit=circuit, timeout=timeout)

        assert is_equivalent(circuit, result)
        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        rz_count = get_rz_count(result.circuit)
        # The H gate should split the circuit into two slices, so only the two last gadgets can merge
        assert rz_count == 2
        assert cx_count == 4


def test_slicing_with_permutation(request):
    circuit = QuantumCircuit(2)

    # SWAP gate, but the intermediate Rz gate makes the optimal number of gates 2 with permutation
    circuit.cx(0, 1)
    circuit.rz(np.pi / 4, 1)
    circuit.cx(1, 0)
    circuit.cx(0, 1)

    # Split slices
    # As H gate is on q1 between the swaps, it should end up on q0
    circuit.h(1)

    # SWAP gate, should disappear as it only changes the final mapping
    circuit.cx(0, 1)
    circuit.cx(1, 0)
    circuit.cx(0, 1)

    for strategy in get_strategies(request, "goingup"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", output_qubit_permute=True, search_strategy=strategy)
        peephole_synth = PeepholeSynthesizer(cnot_rz_synth)
        result = peephole_synth.run(circuit=circuit, timeout=timeout)

        assert is_equivalent(circuit, result)
        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        rz_count = get_rz_count(result.circuit)
        assert rz_count == 1
        assert cx_count == 2


def test_random_clifford_circuit_no_permutation(request):
    circuit_path = "Benchmarks/Random-Clifford/tket_optimized_without_swaps_no_u3_gates/04q_33936.qasm"
    circuit = QuantumCircuit.from_qasm_file(circuit_path)

    for strategy in get_strategies(request, "goingdown"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", search_strategy=strategy)
        peephole_synth = PeepholeSynthesizer(cnot_rz_synth)
        result = peephole_synth.run(circuit=circuit, timeout=timeout)

        assert is_equivalent(circuit, result)
        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        # CNOT+Rz synthesis should not improve upon optimal result from Clifford synthesis
        assert cx_count >= 6


def test_random_clifford_circuit_with_permutation(request):
    circuit_path = "Benchmarks/Random-Clifford/tket_optimized_without_swaps_no_u3_gates/04q_50494.qasm"
    circuit = QuantumCircuit.from_qasm_file(circuit_path)

    for strategy in get_strategies(request, "frommiddle"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", output_qubit_permute=True, search_strategy=strategy)
        peephole_synth = PeepholeSynthesizer(cnot_rz_synth)
        result = peephole_synth.run(circuit=circuit, timeout=timeout)

        assert is_equivalent(circuit, result)
        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        # CNOT+Rz synthesis should not improve upon optimal result from Clifford synthesis
        assert cx_count >= 4


def test_mod5_4_no_permutation_on_sycamore(request):
    circuit_path = "Benchmarks/Feynman/mapped/sycamore-54/mod5_4.qasm"
    circuit = QuantumCircuit.from_qasm_file(circuit_path)
    sycamore_coupling_graph = get_coupling_graph("sycamore")

    for strategy in get_strategies(request, "atmost"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", search_strategy=strategy)
        peephole_synth = PeepholeSynthesizer(cnot_rz_synth)
        result = peephole_synth.run(circuit=circuit, coupling_graph=sycamore_coupling_graph, timeout=timeout)

        assert is_equivalent(circuit, result)

        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        assert cx_count == 33


def test_depth_random_clifford_circuit_no_permutation(request):
    circuit_path = "Benchmarks/Random-Clifford/tket_optimized_without_swaps_no_u3_gates/04q_99346.qasm"
    circuit = QuantumCircuit.from_qasm_file(circuit_path)

    for strategy in get_strategies(request, "binary"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-depth", search_strategy=strategy)
        peephole_synth = PeepholeSynthesizer(cnot_rz_synth)
        result = peephole_synth.run(circuit=circuit, timeout=timeout)
        assert is_equivalent(circuit, result)
        cx_depth = get_cx_depth(result.circuit)
        # CNOT+Rz synthesis should not improve upon optimal result from Clifford synthesis
        assert cx_depth >= 3


def test_depth_random_clifford_circuit_with_permutation(request):
    circuit_path = "Benchmarks/Random-Clifford/tket_optimized_without_swaps_no_u3_gates/04q_50494.qasm"
    circuit = QuantumCircuit.from_qasm_file(circuit_path)

    for strategy in get_strategies(request, "maxsat"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-depth", search_strategy=strategy)
        peephole_synth = PeepholeSynthesizer(cnot_rz_synth)
        result = peephole_synth.run(circuit=circuit, timeout=timeout)

        assert is_equivalent(circuit, result)
        cx_depth = get_cx_depth(result.circuit)

        # CNOT+Rz synthesis should not improve upon optimal result from Clifford synthesis
        assert cx_depth >= 3


def test_bounded_depth_local_count_on_tof_3(request):
    circuit_in = QuantumCircuit.from_qasm_file("Benchmarks/ECAI-24/tpar-optimized/tof_3.qasm")

    depth_optimal_cnot_rz_synth = CnotRzSynthesizer(metric="cx-depth", search_strategy="binary")
    depth_optimal_peephole_synth = PeepholeSynthesizer(depth_optimal_cnot_rz_synth)
    depth_optimal_circuit = depth_optimal_peephole_synth.run(circuit=circuit_in, timeout=timeout).circuit
    depth_optimal_cx_count = get_cx_count_swaps_as_3cx(depth_optimal_circuit)
    last_cx_count = None

    for strategy in get_strategies(request, "forward", minimize="action_vars"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-count", bound_metric="cx-depth", search_strategy=strategy)
        peephole_synth = PeepholeSynthesizer(cnot_rz_synth)
        result = peephole_synth.run(circuit=circuit_in, timeout=timeout)
        final_optimized_circuit = result.circuit
        assert is_equivalent(circuit_in, result)

        cx_count = get_cx_count_swaps_as_3cx(final_optimized_circuit)
        assert cx_count <= depth_optimal_cx_count
        if last_cx_count is not None:
            assert cx_count == last_cx_count


def test_bounded_count_local_depth_on_barenco_tof_3(request):
    circuit_in = QuantumCircuit.from_qasm_file("Benchmarks/ECAI-24/permuted_mapped/barenco_tof_3.qasm")
    coupling_graph = get_coupling_graph("melbourne")

    original_cx_count = get_cx_count_swaps_as_3cx(circuit_in)

    for strategy in get_strategies(request, "inc"):
        cnot_rz_synth = CnotRzSynthesizer(metric="cx-depth", bound_metric="cx-count", search_strategy=strategy)
        peephole_synth = PeepholeSynthesizer(cnot_rz_synth)
        result = peephole_synth.run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout)
        optimized_circuit = result.circuit

        assert is_equivalent(circuit_in, result)

        cx_count = get_cx_count_swaps_as_3cx(optimized_circuit)
        # Slicing can change so cx_count may be lowered even more
        assert cx_count <= original_cx_count
