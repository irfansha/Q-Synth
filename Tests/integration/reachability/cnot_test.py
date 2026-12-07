import pytest
from qiskit import QuantumCircuit

from Tests.integration.reachability.utils import get_strategies
from Tests.test_utils import ECAI_DIR, EXAMPLES_DIR, \
    get_cx_count, get_cx_count_swaps_as_3cx, \
    get_cx_depth_swaps_as_3cx
from qsynth.Synthesizers.cnot_synthesizer import CnotSynthesizer
from qsynth.Synthesizers.peephole_synthesizer import PeepholeSynthesizer
from qsynth.api import is_equivalent, get_coupling_graph
from qsynth.Utilities.result import MappingResult

cnot_slices = f"Benchmarks/Slices/CNOT/tpar-optimized"
solver = "cd30"
verbose = -1

# We set timeout to None to make tests run faster by not creating python subprocesses.
timeout = None


# ------------------------------------------------------------------------------------------
# ---------------------------------- PURE CNOT SYNTHESIS ----------------------------------

# ------------- CX-COUNT SYNTHESIS VARIANTS -------------------

def test_ecai24_S_variant(request):
    # Given circuit ecai24
    circuit = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24.qasm")

    # When encoding and solving using S variant
    for strategy in get_strategies(request, "k-step"):
        cnot_synth = CnotSynthesizer(metric="cx-count", search_strategy=strategy, solver=solver, verbose=verbose)
        result = cnot_synth.run(circuit, timeout=timeout)
        assert is_equivalent(circuit, result)

        # Then the solution should be correct
        cnots = get_cx_count_swaps_as_3cx(result.circuit)
        assert cnots == 3


def test_ecai24_with_permutation(request):
    # Given circuit ecai24
    circuit = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24.qasm")

    # When encoding and solving using W variant
    for strategy in get_strategies(request, "inc"):
        cnot_synth = CnotSynthesizer(metric="cx-count", output_qubit_permute=True, search_strategy=strategy,
                                     solver=solver, verbose=verbose)
        result = cnot_synth.run(circuit, timeout=timeout)
        assert is_equivalent(circuit, result)

        # Then the solution should be correct
        cnots = get_cx_count(result.circuit)
        assert cnots == 2


def test_ecai24_with_restrictions(request):
    # Given circuit ecai24 with coupling graph connecting qubit neighbors
    circuit = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24_S+R.qasm")
    coupling_graph = get_coupling_graph("line-4")

    # When encoding and solving using S+R variant
    for strategy in get_strategies(request, "goingup"):
        cnot_synth = CnotSynthesizer(metric="cx-count", search_strategy=strategy, solver=solver, verbose=verbose)
        result = cnot_synth.run(circuit, coupling_graph=coupling_graph, timeout=timeout)
        assert is_equivalent(circuit, result)

        # Then the solution should be correct
        cnots = get_cx_count_swaps_as_3cx(result.circuit)
        assert cnots == 8


def test_ecai24_with_permutations_and_restrictions(request):
    # Given circuit ecai24 with coupling graph connecting qubit neighbours
    circuit = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24_S+R.qasm")
    coupling_graph = get_coupling_graph("line-4")

    # When encoding and solving using W+R variant
    for strategy in get_strategies(request, "goingdown"):
        cnot_synth = CnotSynthesizer(metric="cx-count", output_qubit_permute=True, search_strategy=strategy,
                                     solver=solver, verbose=verbose)
        result = cnot_synth.run(circuit, coupling_graph=coupling_graph, timeout=timeout)
        assert is_equivalent(circuit, result)

        # Then the solution should be correct
        cnots = get_cx_count(result.circuit)
        assert cnots == 5


def test_barenco_slice_upper_bound_regression_test(request):
    circuit = QuantumCircuit.from_qasm_file(f"{cnot_slices}/barenco_tof_5/slice_30.qasm")

    for strategy in get_strategies(request, "goingdown"):
        cnot_synth = CnotSynthesizer(metric="cx-count", search_strategy=strategy, solver=solver)
        result = cnot_synth.run(circuit, timeout=timeout)
        assert is_equivalent(circuit, result)

        # Then the solution should be correct
        cnots = get_cx_count(result.circuit)
        assert cnots == 3


# --------------- CX-DEPTH SYNTHESIS VARIANTS -------------------

def test_depth_ecai24_no_platform_no_permutation(request):
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24.qasm")

    for strategy in get_strategies(request, "frommiddle"):
        cnot_synth = CnotSynthesizer(metric="cx-depth", search_strategy=strategy, solver=solver)
        result = cnot_synth.run(circuit=circuit_in, timeout=timeout)
        assert is_equivalent(circuit_in, result)

        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
        assert cx_depth == 3


def test_depth_ecai24_no_platform_with_permutation(request):
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24.qasm")

    for strategy in get_strategies(request, "atmost"):
        cnot_synth = CnotSynthesizer(metric="cx-depth", output_qubit_permute=True, search_strategy=strategy,
                                     solver=solver)
        result = cnot_synth.run(circuit=circuit_in, timeout=timeout)
        assert is_equivalent(circuit_in, result)

        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
        assert cx_depth == 2


def test_depth_ecai24_platform_no_permutation(request):
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24_S+R.qasm")
    coupling_graph = get_coupling_graph("line-4")

    for strategy in get_strategies(request, "binary"):
        cnot_synth = CnotSynthesizer(metric="cx-depth", search_strategy=strategy, solver=solver)
        result = cnot_synth.run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout)
        assert is_equivalent(circuit_in, result)
        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
        assert cx_depth == 7


def test_depth_ecai24_platform_with_permutation(request):
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24_S+R.qasm")
    coupling_graph = get_coupling_graph("line-4")

    for strategy in get_strategies(request, "maxsat"):
        cnot_synth = CnotSynthesizer(metric="cx-depth", output_qubit_permute=True, search_strategy=strategy,
                                     solver=solver)
        result = cnot_synth.run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout)
        assert is_equivalent(circuit_in, result)
        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
        assert cx_depth == 4


def test_depth_rc_adder_6_slice_35_no_platform_no_permutation(request):
    circuit_in = QuantumCircuit.from_qasm_file(f"{cnot_slices}/rc_adder_6/slice_34.qasm")

    for strategy in get_strategies(request, "kstep"):
        cnot_synth = CnotSynthesizer(metric="cx-depth", search_strategy=strategy, solver=solver)
        result = cnot_synth.run(circuit=circuit_in, timeout=timeout)
        assert is_equivalent(circuit_in, result)
        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
        assert cx_depth == 5


# ------------------- MULTIPLE METRICS --------------------------

@pytest.mark.slow
def test_bounded_depth_local_count_no_permutation(request):
    circuit_in = QuantumCircuit.from_qasm_file(f"{cnot_slices}/vbe_adder_3/slice_5.qasm")

    original_cx_depth = get_cx_depth_swaps_as_3cx(circuit_in)

    for strategy in get_strategies(request, default_strategy="backward", minimize="action_vars"):
        cnot_synth = CnotSynthesizer(metric="cx-count", bound_metric="cx-depth", search_strategy=strategy,
                                     solver=solver)
        result = cnot_synth.run(circuit=circuit_in, timeout=timeout)
        assert is_equivalent(circuit_in, result)

        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)

        assert cx_depth <= original_cx_depth
        assert cx_count == 8, f"Failed for strategy {strategy}"


def test_bounded_depth_local_count_with_permutation(request):
    circuit_in = QuantumCircuit.from_qasm_file(f"{cnot_slices}/vbe_adder_3/slice_3.qasm")

    original_cx_depth = get_cx_depth_swaps_as_3cx(circuit_in)

    for strategy in get_strategies(request, default_strategy="backward", minimize="action_vars"):
        cnot_synth = CnotSynthesizer(metric="cx-count", bound_metric="cx-depth", output_qubit_permute=True,
                                     search_strategy=strategy, solver=solver)
        mapping_result = cnot_synth.run(circuit=circuit_in, timeout=timeout)
        assert is_equivalent(circuit_in, mapping_result)
        circuit = mapping_result.circuit

        cx_count = get_cx_count_swaps_as_3cx(circuit)
        cx_depth = get_cx_depth_swaps_as_3cx(circuit)

        assert cx_depth <= original_cx_depth
        assert cx_count == 5, f"Failed for strategy {strategy}"


def test_bounded_count_local_depth_no_permutation(request):
    circuit_in = QuantumCircuit.from_qasm_file(f"{cnot_slices}/qft_4/slice_24.qasm")

    original_cx_count = get_cx_count_swaps_as_3cx(circuit_in)

    for strategy in get_strategies(request, default_strategy="kstep"):
        cnot_synth = CnotSynthesizer(metric="cx-depth", bound_metric="cx-count", search_strategy=strategy,
                                     solver=solver)
        result = cnot_synth.run(circuit=circuit_in, timeout=timeout)
        assert is_equivalent(circuit_in, result)

        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)

        assert cx_count <= original_cx_count, f"Failed for strategy {strategy}"
        assert cx_depth == 6, f"Failed for strategy {strategy}"


def test_bounded_count_local_depth_with_permutations(request):
    circuit_in = QuantumCircuit.from_qasm_file(f"{cnot_slices}/mod_mult_55/slice_5.qasm")

    original_cx_count = get_cx_count_swaps_as_3cx(circuit_in)

    for strategy in get_strategies(request, default_strategy="inc"):
        cnot_synth = CnotSynthesizer(metric="cx-depth", bound_metric="cx-count", search_strategy=strategy,
                                     solver=solver)
        result = cnot_synth.run(circuit=circuit_in, timeout=timeout)
        assert is_equivalent(circuit_in, result)

        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)

        assert cx_count <= original_cx_count
        assert cx_depth == 4, f"Failed for strategy {strategy}"


# ---------------------- TIMEOUT ---------------------------

def test_timeout():
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/8_qubit_cnot_circuit.qasm")

    cnot_synth = CnotSynthesizer(metric="cx-count", search_strategy="binary")
    result = cnot_synth.run(circuit=circuit_in, timeout=.5)

    # Asserts
    assert is_equivalent(circuit_in, result)
    assert result.timed_out


# ---------------- INTERMEDIATE SOLUTION -----------------

@pytest.mark.slow
def test_count_8_qubit_circuit_intermediate_solution():
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/8_qubit_cnot_circuit.qasm")

    # NAIVE-BINARY should find optimal solution in about 2 seconds, but it takes a minute to terminate

    cnot_synth = CnotSynthesizer(metric="cx-count", search_strategy="binary")
    result = cnot_synth.run(circuit=circuit_in, timeout=5)
    assert is_equivalent(circuit_in, result)

    assert result.timed_out

    cnots = get_cx_count_swaps_as_3cx(result.circuit)
    assert cnots == 11


@pytest.mark.slow
def test_intermediate_solution_with_permutation():
    circuit_in = QuantumCircuit.from_qasm_file(f"{cnot_slices}/mod_mult_55/slice_3.qasm")

    # On my M1 Macbook Air, backward finds the optimal solution in 3 seconds but takes 7 seconds to terminate

    cnot_synth = CnotSynthesizer(metric="cx-count", search_strategy="backward", output_qubit_permute=True)
    result = cnot_synth.run(circuit=circuit_in, timeout=5)

    assert is_equivalent(circuit_in, result)

    assert result.timed_out

    cnots = get_cx_count_swaps_as_3cx(result.circuit)
    assert cnots == 9


# -------------------------------------------------------------------------------------------------
# ------------------------------------- PEEPHOLE SYNTHESIS ----------------------------------------

# -------------- CX-COUNT ON BENCHMARKS -------------------

def test_peephole_count_barenco_tof_3_on_melbourne_no_permutation(request):
    input_circuit = QuantumCircuit.from_qasm_file(f"{ECAI_DIR}/permuted_mapped/barenco_tof_3.qasm")
    coupling_graph = get_coupling_graph("melbourne")

    for strategy in get_strategies(request, default_strategy="kstep"):
        cnot_synth = CnotSynthesizer(metric="cx-count", search_strategy=strategy, solver=solver, verbose=verbose)
        peephole_synth = PeepholeSynthesizer(cnot_synth, verbose=verbose)
        result = peephole_synth.run(circuit=input_circuit, coupling_graph=coupling_graph, timeout=timeout)

        assert is_equivalent(input_circuit, result)

        cnots = get_cx_count_swaps_as_3cx(result.circuit)
        assert cnots == 39, f"Got wrong CNOT count for {strategy}"


def test_peephole_count_barenco_tof_3_no_platform_no_permutation(request):
    input_circuit = QuantumCircuit.from_qasm_file(f"{ECAI_DIR}/tpar-optimized/barenco_tof_3.qasm")

    for strategy in get_strategies(request, default_strategy="inc"):
        cnot_synth = CnotSynthesizer(metric="cx-count", search_strategy=strategy, solver=solver, verbose=verbose)
        peephole_synth = PeepholeSynthesizer(cnot_synth, verbose=verbose)
        result = peephole_synth.run(circuit=input_circuit, timeout=timeout)
        assert is_equivalent(input_circuit, result)

        cnots = get_cx_count_swaps_as_3cx(result.circuit)
        assert cnots == 41, f"Got wrong CNOT count for {strategy}"


def test_peephole_count_mod5_4_melbourne_no_permutation(request):
    input_circuit = QuantumCircuit.from_qasm_file(f"{ECAI_DIR}/permuted_mapped/mod5_4.qasm")
    coupling_graph = get_coupling_graph("melbourne")

    for strategy in get_strategies(request, default_strategy="goingup"):
        cnot_synth = CnotSynthesizer(metric="cx-count", search_strategy=strategy, solver=solver, verbose=verbose)
        peephole_synth = PeepholeSynthesizer(cnot_synth, verbose=verbose)
        result = peephole_synth.run(circuit=input_circuit, coupling_graph=coupling_graph, timeout=timeout)
        assert is_equivalent(input_circuit, result)

        cnots = get_cx_count_swaps_as_3cx(result.circuit)
        assert cnots == 48, f"Got wrong CNOT count for {strategy}"


def test_peephole_count_mod5_4_no_platform_with_permutation(request):
    input_circuit = QuantumCircuit.from_qasm_file(f"{ECAI_DIR}/tpar-optimized/mod5_4.qasm")

    for strategy in get_strategies(request, default_strategy="goingdown"):
        cnot_synth = CnotSynthesizer(metric="cx-count", output_qubit_permute=True, search_strategy=strategy,
                                     solver=solver, verbose=verbose)
        peephole_synth = PeepholeSynthesizer(cnot_synth, verbose=verbose)
        result = peephole_synth.run(circuit=input_circuit, timeout=timeout)
        assert is_equivalent(input_circuit, result)

        cnots = get_cx_count_swaps_as_3cx(result.circuit)
        assert cnots == 32, f"Got wrong CNOT count for {strategy}"


def test_peephole_bounded_count_local_depth_with_timeout(request):
    input_circuit = QuantumCircuit.from_qasm_file(f"{ECAI_DIR}/tpar-optimized/tof_3.qasm")

    for strategy in get_strategies(request, default_strategy="atmost"):
        cnot_synth = CnotSynthesizer(metric="cx-depth", bound_metric="cx-count", search_strategy=strategy,
                                     solver=solver, verbose=verbose)
        peephole_synth = PeepholeSynthesizer(cnot_synth, verbose=verbose)
        result = peephole_synth.run(circuit=input_circuit)
        assert is_equivalent(input_circuit, result)

        cnots = get_cx_count_swaps_as_3cx(result.circuit)
        assert cnots <= 35, f"Got wrong CNOT count for {strategy}"


@pytest.mark.slow
def test_peephole_bounded_count_local_depth():
    # Regression test for a bug related to action variable upper bounds
    input_circuit = QuantumCircuit.from_qasm_file(f"{ECAI_DIR}/tpar-optimized/tof_5.qasm")

    cnot_synth = CnotSynthesizer(metric="cx-depth", bound_metric="cx-count", search_strategy="backward",
                                 solver=solver, verbose=verbose)
    peephole_synth = PeepholeSynthesizer(cnot_synth, verbose=verbose)
    result = peephole_synth.run(circuit=input_circuit, timeout=timeout)
    assert is_equivalent(input_circuit, result)

    cnots = get_cx_count_swaps_as_3cx(result.circuit)
    assert cnots <= 86, f"Got wrong CNOT count"


def test_peephole_bounded_depth_local_count_on_melbourne(request):
    circuit_in = QuantumCircuit.from_qasm_file("Benchmarks/ECAI-24/permuted_mapped/barenco_tof_3.qasm")
    coupling_graph = get_coupling_graph("melbourne")

    original_cx_depth = get_cx_depth_swaps_as_3cx(circuit_in)

    for strategy in get_strategies(request, default_strategy="backward", minimize="action_vars"):
        cnot_synth = CnotSynthesizer(metric="cx-count", bound_metric="cx-depth", search_strategy=strategy,
                                     solver=solver, verbose=verbose)
        peephole_synth = PeepholeSynthesizer(cnot_synth, verbose=verbose)
        result = peephole_synth.run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout)
        assert is_equivalent(circuit_in, result)

        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)

        assert cx_depth <= original_cx_depth
        assert cx_count == 39, f"Failed for strategy {strategy}"


@pytest.mark.slow
def test_peephole_bounded_depth_local_count_with_permutations(request):
    circuit_in = QuantumCircuit.from_qasm_file("Benchmarks/ECAI-24/tpar-optimized/tof_5.qasm")

    depth_optimal_cnot_synth = CnotSynthesizer(metric="cx-depth", output_qubit_permute=True, search_strategy="inc",
                                               solver=solver, verbose=verbose)
    depth_optimal_peephole_synth = PeepholeSynthesizer(depth_optimal_cnot_synth, verbose=verbose)
    depth_optimal_result = depth_optimal_peephole_synth.run(circuit=circuit_in, timeout=timeout)
    depth_optimal_circuit_in = depth_optimal_result.circuit

    for strategy in get_strategies(request, default_strategy="maxsat", minimize="action_vars"):
        cnot_synth = CnotSynthesizer(metric="cx-count", bound_metric="cx-depth", output_qubit_permute=True,
                                     search_strategy=strategy, solver=solver, verbose=verbose)
        peephole_synth = PeepholeSynthesizer(cnot_synth, verbose=verbose)
        result = peephole_synth.run(circuit=depth_optimal_circuit_in, timeout=timeout)

        combined_final_mapping = {i: result.final_mapping[depth_optimal_result.final_mapping[i]] for i in
                                  result.final_mapping}
        assert is_equivalent(circuit_in, MappingResult(result.circuit, final_mapping=combined_final_mapping))
        circuit = result.circuit

        cx_count = get_cx_count_swaps_as_3cx(circuit)

        assert cx_count == 52, f"Failed for strategy {strategy}"
