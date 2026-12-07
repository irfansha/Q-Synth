import pytest
from qiskit import QuantumCircuit

from Tests.test_utils import get_cx_count_swaps_as_3cx, get_cx_depth_swaps_as_3cx
from qsynth import CnotSynthesizer, CnotRzSynthesizer, CliffordSynthesizer, get_coupling_graph
from qsynth.api import is_equivalent

CNOT_SLICES = "Benchmarks/Slices/CNOT/tpar-optimized"
CNOT_RZ_SLICES = "Benchmarks/Slices/CNOT-Rz/tpar-optimized"
RANDOM_CLIFFORD_PATH = "Benchmarks/Random-Clifford/tket_optimized_without_swaps_no_u3_gates"

# We set timeout to None to make tests run faster by not creating python subprocesses.
timeout = None

METRIC_FUNCTIONS = {"cx-count": get_cx_count_swaps_as_3cx, "cx-depth": get_cx_depth_swaps_as_3cx}


def assert_optimal_within_bound(circuit_in, result, metric, bound_metric, bound_value, expected_value):
    assert is_equivalent(circuit_in, result)
    assert not result.no_plan_found
    assert METRIC_FUNCTIONS[bound_metric](result.circuit) <= bound_value
    assert METRIC_FUNCTIONS[metric](result.circuit) == expected_value


def assert_no_plan_found(circuit_in, result):
    assert result.no_plan_found
    assert not result.timed_out
    assert result.circuit == circuit_in


def assert_compatible_with_coupling_graph(circuit, coupling_graph):
    for instruction in circuit.data:
        if instruction.operation.num_qubits == 2:
            assert [circuit.find_bit(q).index for q in instruction.qubits] in coupling_graph


# ------------------------------------------------------------------------------------------
# ------------------------------------- CNOT SYNTHESIS -------------------------------------

# mod5_4/slice_1: 5 qubits, cx-count 8, cx-depth 7.
#   Optimal cx-count is 6 (with cx-depth 5). With cx-depth at most 4, the optimal cx-count is 7. Depth 3 is impossible.
# vbe_adder_3/slice_5: 7 qubits, cx-count 11, cx-depth 7.
#   Optimal cx-depth is 4, which is reachable with 8 CNOTs.

@pytest.mark.parametrize(
    "file, metric, bound_metric, bound_value, expected_value",
    [
        # A bound below the value of the input circuit
        ("mod5_4/slice_1", "cx-count", "cx-depth", 4, 7),
        # A bound above the value of the input circuit
        ("mod5_4/slice_1", "cx-count", "cx-depth", 20, 6),
        ("vbe_adder_3/slice_5", "cx-depth", "cx-count", 8, 4),
    ]
)
def test_cnot_bound_value(file, metric, bound_metric, bound_value, expected_value):
    circuit_in = QuantumCircuit.from_qasm_file(f"{CNOT_SLICES}/{file}.qasm")

    synthesizer = CnotSynthesizer(metric=metric, bound_metric=bound_metric)
    result = synthesizer.run(circuit_in, timeout=timeout, bound_value=bound_value)

    assert_optimal_within_bound(circuit_in, result, metric, bound_metric, bound_value, expected_value)


def test_cnot_infeasible_bound_value():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CNOT_SLICES}/mod5_4/slice_1.qasm")

    synthesizer = CnotSynthesizer(metric="cx-count", bound_metric="cx-depth", search_strategy="backward")
    result = synthesizer.run(circuit_in, timeout=timeout, bound_value=3)

    assert_no_plan_found(circuit_in, result)


def test_cnot_bounded_depth_is_optimal_for_all_strategies():
    # Regression test: backward search used to lower the depth bound to the depth of each intermediate solution. On
    # this circuit, it first found 7 CNOTs with depth 4, which excluded the optimum of 6 CNOTs with depth 5.
    circuit_in = QuantumCircuit.from_qasm_file(f"{CNOT_SLICES}/mod5_4/slice_1.qasm")

    for strategy in ["forward", "backward", "maxsat"]:
        synthesizer = CnotSynthesizer(metric="cx-count", bound_metric="cx-depth", search_strategy=strategy)
        result = synthesizer.run(circuit_in, timeout=timeout)

        assert_optimal_within_bound(circuit_in, result, "cx-count", "cx-depth", 7, 6)


def test_cnot_bound_value_with_timeout():
    # With a timeout and more than 4 qubits, the solver runs in a subprocess, which must receive the bound value
    circuit_in = QuantumCircuit.from_qasm_file(f"{CNOT_SLICES}/mod5_4/slice_1.qasm")

    synthesizer = CnotSynthesizer(metric="cx-count", bound_metric="cx-depth", search_strategy="backward")
    result = synthesizer.run(circuit_in, timeout=60, bound_value=4)

    assert_optimal_within_bound(circuit_in, result, "cx-count", "cx-depth", 4, 7)


@pytest.mark.parametrize("bound_value, expected_no_plan_found", [(4, True), (None, False)])
def test_cnot_timeout_before_any_solution(bound_value, expected_no_plan_found):
    # The timeout is reached before the solver finds any solution. With depth bound 4, the input circuit (depth 7) is
    # not a valid result, so no plan is found. With the default bound, the input circuit is a valid result.
    circuit_in = QuantumCircuit.from_qasm_file(f"{CNOT_SLICES}/mod5_4/slice_1.qasm")

    synthesizer = CnotSynthesizer(metric="cx-count", bound_metric="cx-depth", search_strategy="backward")
    result = synthesizer.run(circuit_in, timeout=0.01, bound_value=bound_value)

    assert result.timed_out
    assert result.no_plan_found == expected_no_plan_found
    assert result.circuit == circuit_in


def test_cnot_bound_value_with_input_incompatible_with_coupling_graph():
    # Regression test: bounding a metric used to crash when the input circuit was not compatible with the coupling
    # graph. A CNOT between the ends of a line of 3 qubits needs 4 CNOTs in 4 layers.
    circuit_in = QuantumCircuit(3)
    circuit_in.cx(0, 2)
    coupling_graph = [[0, 1], [1, 0], [1, 2], [2, 1]]

    synthesizer = CnotSynthesizer(metric="cx-count", bound_metric="cx-depth")
    result = synthesizer.run(circuit_in, coupling_graph=coupling_graph, timeout=timeout, bound_value=4)

    assert_optimal_within_bound(circuit_in, result, "cx-count", "cx-depth", 4, 4)
    assert_compatible_with_coupling_graph(result.circuit, coupling_graph)


def test_cnot_bound_value_with_output_qubit_permute():
    # Without permutation, the optimal cx-count with cx-depth at most 4 is 7
    circuit_in = QuantumCircuit.from_qasm_file(f"{CNOT_SLICES}/mod5_4/slice_1.qasm")

    synthesizer = CnotSynthesizer(metric="cx-count", bound_metric="cx-depth", output_qubit_permute=True)
    result = synthesizer.run(circuit_in, timeout=timeout, bound_value=4)

    assert_optimal_within_bound(circuit_in, result, "cx-count", "cx-depth", 4, 6)


# ------------------------------------------------------------------------------------------
# ------------------------------------ CNOT+RZ SYNTHESIS -----------------------------------

# rc_adder_6/slice_6: 5 qubits, cx-count 11, cx-depth 10.
#   Optimal cx-count is 6 (with cx-depth 5), optimal cx-depth is 5. Depth 4 is impossible.

@pytest.mark.parametrize(
    "metric, bound_metric, bound_value, expected_value",
    [
        ("cx-count", "cx-depth", 5, 6),
        ("cx-depth", "cx-count", 6, 5),
    ]
)
def test_cnot_rz_bound_value(metric, bound_metric, bound_value, expected_value):
    circuit_in = QuantumCircuit.from_qasm_file(f"{CNOT_RZ_SLICES}/rc_adder_6/slice_6.qasm")

    synthesizer = CnotRzSynthesizer(metric=metric, bound_metric=bound_metric)
    result = synthesizer.run(circuit_in, timeout=timeout, bound_value=bound_value)

    assert_optimal_within_bound(circuit_in, result, metric, bound_metric, bound_value, expected_value)


def test_cnot_rz_infeasible_bound_value():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CNOT_RZ_SLICES}/rc_adder_6/slice_6.qasm")

    synthesizer = CnotRzSynthesizer(metric="cx-count", bound_metric="cx-depth", search_strategy="backward")
    result = synthesizer.run(circuit_in, timeout=timeout, bound_value=4)

    assert_no_plan_found(circuit_in, result)


# ------------------------------------------------------------------------------------------
# ----------------------------------- CLIFFORD SYNTHESIS -----------------------------------

# 04q_33936: 4 qubits, cx-count 8, cx-depth 7.
#   Optimal cx-count is 6 (with cx-depth 4), optimal cx-depth is 4. Count 5 and depth 3 are impossible.
#   With permutation, the optimal cx-count is 5 (with cx-depth 3). Count 4 and depth 2 are impossible.
#   On a line of 4 qubits, the input circuit is not compatible. The optimal cx-depth is 6, which is reachable with 8
#   CNOTs. Count 7 is impossible.

@pytest.mark.parametrize(
    "metric, bound_metric, bound_value, expected_value",
    [
        # Bounds below the value of the input circuit
        ("cx-count", "cx-depth", 4, 6),
        ("cx-depth", "cx-count", 6, 4),
        # Bounds above the value of the input circuit
        ("cx-count", "cx-depth", 10, 6),
        ("cx-depth", "cx-count", 10, 4),
    ]
)
def test_clifford_bound_value(metric, bound_metric, bound_value, expected_value):
    circuit_in = QuantumCircuit.from_qasm_file(f"{RANDOM_CLIFFORD_PATH}/04q_33936.qasm")

    synthesizer = CliffordSynthesizer(metric=metric, bound_metric=bound_metric)
    result = synthesizer.run(circuit_in, timeout=timeout, bound_value=bound_value)

    assert_optimal_within_bound(circuit_in, result, metric, bound_metric, bound_value, expected_value)


@pytest.mark.parametrize(
    "metric, bound_metric, bound_value, output_qubit_permute",
    [
        ("cx-depth", "cx-count", 5, False),
        ("cx-count", "cx-depth", 3, False),
        ("cx-depth", "cx-count", 4, True),
        ("cx-count", "cx-depth", 2, True),
    ]
)
def test_clifford_infeasible_bound_value(metric, bound_metric, bound_value, output_qubit_permute):
    circuit_in = QuantumCircuit.from_qasm_file(f"{RANDOM_CLIFFORD_PATH}/04q_33936.qasm")

    synthesizer = CliffordSynthesizer(metric=metric, bound_metric=bound_metric,
                                      output_qubit_permute=output_qubit_permute)
    result = synthesizer.run(circuit_in, timeout=timeout, bound_value=bound_value)

    assert_no_plan_found(circuit_in, result)


@pytest.mark.parametrize(
    "metric, bound_metric, bound_value, expected_value",
    [
        ("cx-count", "cx-depth", 3, 5),
        ("cx-depth", "cx-count", 5, 3),
    ]
)
def test_clifford_bound_value_with_output_qubit_permute(metric, bound_metric, bound_value, expected_value):
    circuit_in = QuantumCircuit.from_qasm_file(f"{RANDOM_CLIFFORD_PATH}/04q_33936.qasm")

    synthesizer = CliffordSynthesizer(metric=metric, bound_metric=bound_metric, output_qubit_permute=True)
    result = synthesizer.run(circuit_in, timeout=timeout, bound_value=bound_value)

    assert_optimal_within_bound(circuit_in, result, metric, bound_metric, bound_value, expected_value)


def test_clifford_bound_value_with_coupling_graph():
    # The input circuit is not compatible with the coupling graph, so it is never a valid result
    circuit_in = QuantumCircuit.from_qasm_file(f"{RANDOM_CLIFFORD_PATH}/04q_33936.qasm")
    coupling_graph = get_coupling_graph("line-4")

    synthesizer = CliffordSynthesizer(metric="cx-depth", bound_metric="cx-count")
    result = synthesizer.run(circuit_in, coupling_graph=coupling_graph, timeout=timeout, bound_value=8)

    assert_optimal_within_bound(circuit_in, result, "cx-depth", "cx-count", 8, 6)
    assert_compatible_with_coupling_graph(result.circuit, coupling_graph)


# ------------------------------------------------------------------------------------------
# ------------------------------------ ALL SYNTHESIZERS ------------------------------------

@pytest.mark.parametrize("synthesizer_class", [CnotSynthesizer, CnotRzSynthesizer, CliffordSynthesizer])
@pytest.mark.parametrize("metric, bound_metric", [("cx-count", "cx-depth"), ("cx-depth", "cx-count")])
def test_bound_value_counts_swaps_as_3_cx_with_output_qubit_permute(synthesizer_class, metric, bound_metric):
    # The bound value always counts swaps as 3 CNOTs. The input circuit has cx-count and cx-depth 5 when the swap
    # counts as 3 CNOTs, but 2 when it is removed by relabeling the qubits. So with bound value 2, the input circuit
    # is not a valid result, but the same circuit without the swap is.
    circuit_in = QuantumCircuit(4)
    circuit_in.cx(0, 1)
    circuit_in.swap(1, 2)
    circuit_in.cx(2, 3)

    synthesizer = synthesizer_class(metric=metric, bound_metric=bound_metric, output_qubit_permute=True)
    result = synthesizer.run(circuit_in, timeout=timeout, bound_value=2)

    assert_optimal_within_bound(circuit_in, result, metric, bound_metric, 2, 2)
