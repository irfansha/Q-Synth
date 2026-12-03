# Required imports
import pytest

from qsynth import get_coupling_graph, is_compatible_with_coupling_graph
from qsynth.CnotSynthesis.cnot_synthesis_sat_qbf import cnot_optimization
from qsynth.Synthesizers.cnot_synthesizer import CnotSynthesizer
from qsynth.Synthesizers.peephole_synthesizer import PeepholeSynthesizer
from qsynth.api import is_equivalent
from Tests.test_utils import (
    EXAMPLES_DIR,
    ECAI_DIR,
    get_cx_count_swaps_as_3cx, CNOT_SLICES_DIR, get_cx_depth_swaps_as_3cx, get_depth,
)
from qiskit import QuantumCircuit


# ---------------------------------- QBF AND PLANNING ---------------------------------------

# -------------- PURE CNOT SYNTHESIS -----------------

@pytest.mark.parametrize(
    ("model", "solver", "strategy"), [
        ("sat", "cd19", "forward"),
        ("qbf", "caqe", "forward"),
        ("qbf", "caqe", "backward"),
        ("planning", "fd-ms", "forward"),
        ("planning", "madagascar", "forward"),
    ]
)
def test_count_ecai24_no_layout_restrictions(model, solver, strategy):
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24.qasm")

    result = CnotSynthesizer(metric="cx-count", model=model, solver=solver, search_strategy=strategy).run(
        circuit=circuit_in)

    assert is_equivalent(circuit_in, result)

    cx_count = get_cx_count_swaps_as_3cx(result.circuit)
    assert cx_count == 3


@pytest.mark.parametrize(
    ("model", "solver", "strategy"), [
        ("sat", "cd19", "forward"),
        ("qbf", "caqe", "forward"),
        ("qbf", "caqe", "backward"),
        ("planning", "fd-ms", "forward"),
        ("planning", "madagascar", "forward"),
    ]
)
def test_count_ecai24_with_layout_restrictions(model, solver, strategy):
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24_S+R.qasm")
    coupling_graph = get_coupling_graph("line-4")

    result = CnotSynthesizer(metric="cx-count", model=model, solver=solver, search_strategy=strategy).run(
        circuit=circuit_in, coupling_graph=coupling_graph)

    assert is_equivalent(circuit_in, result)

    cx_count = get_cx_count_swaps_as_3cx(result.circuit)
    assert cx_count == 8


@pytest.mark.slow
def test_qbf_depth_no_layout_restrictions():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CNOT_SLICES_DIR}/tpar-optimized/rc_adder_6/slice_34.qasm")

    # QBF fails for depth-optimal synthesis using backward strategy
    result = CnotSynthesizer(metric="cx-depth", model="qbf", search_strategy="forward").run(
        circuit=circuit_in)

    # Asserts (cx-depth is the optimization target; total depth is an incidental secondary measure)
    assert is_equivalent(circuit_in, result)

    cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
    assert cx_depth == 5


@pytest.mark.slow
def test_qbf_depth_on_melbourne():
    circuit_in = QuantumCircuit.from_qasm_file(f"{CNOT_SLICES_DIR}/permuted_mapped/mod5_4/slice_1.qasm")
    coupling_graph = get_coupling_graph("melbourne")

    # QBF fails for depth-optimal synthesis using backward strategy
    result = CnotSynthesizer(metric="cx-depth", model="qbf", search_strategy="forward").run(
        circuit=circuit_in, coupling_graph=coupling_graph)

    assert is_equivalent(circuit_in, result)

    cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
    assert cx_depth == 4


def test_qbf_timeout():
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/8_qubit_cnot_circuit.qasm")

    result = CnotSynthesizer(metric="cx-count", model="qbf", solver="caqe").run(circuit=circuit_in, timeout=0.5)

    # Assert that we return the input circuit and that the solver timed out
    assert is_equivalent(circuit_in, result)
    assert result.timed_out


def test_planning_timeout():
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/8_qubit_cnot_circuit.qasm")

    result = CnotSynthesizer(metric="cx-count", model="planning").run(circuit=circuit_in, timeout=0.5)

    # Assert that we return the input circuit
    assert is_equivalent(circuit_in, result)
    # TODO: Make planning-based CNOT synthesis report timeout
    assert result.no_plan_found



# ------------------ PEEPHOLE CNOT SYNTHESIS ----------------------

@pytest.mark.slow
@pytest.mark.parametrize(
    ("model", "solver", "strategy"), [
        ("sat", "cd19", "forward"),
        ("qbf", "caqe", "forward"),
        ("qbf", "caqe", "backward"),
        ("planning", "fd-ms", "forward"),
        ("planning", "madagascar", "forward"),
    ]
)
def test_count_barenco_tof_3_no_layout_restrictions(model, solver, strategy):
    circuit_in = QuantumCircuit.from_qasm_file(f"{ECAI_DIR}/tpar-optimized/barenco_tof_3.qasm")

    synth = CnotSynthesizer(metric="cx-count", model=model, solver=solver)
    result = PeepholeSynthesizer(synth).run(circuit=circuit_in)

    assert is_equivalent(circuit_in, result)

    cx_count = get_cx_count_swaps_as_3cx(result.circuit)
    assert cx_count == 41


@pytest.mark.slow
@pytest.mark.parametrize(
    ("model", "solver", "strategy"), [
        ("sat", "cd19", "forward"),
        ("qbf", "caqe", "forward"),
        ("qbf", "caqe", "backward"),
        ("planning", "fd-ms", "forward"),
        ("planning", "madagascar", "forward"),
    ]
)
def test_count_tof_3_on_melbourne(model, solver, strategy):
    circuit_in = QuantumCircuit.from_qasm_file(f"{ECAI_DIR}/permuted_mapped/tof_3.qasm")
    coupling_graph = get_coupling_graph("melbourne")

    synth = CnotSynthesizer(metric="cx-count", model=model, solver=solver)
    result = PeepholeSynthesizer(synth).run(circuit=circuit_in, coupling_graph=coupling_graph)

    assert is_equivalent(circuit_in, result)

    cx_count = get_cx_count_swaps_as_3cx(result.circuit)
    assert cx_count == 34


# ------------------------------------ SAT LEGACY TESTS --------------------------------------------
# These tests are for the old SAT implementation, which has been replaced by the reachability-based
# implementation, and therefore is not accessible from the API.

def run_cnot_op_sat(circuit, coupling_graph, metric, output_qubit_permute, search_strategy, time=600):
    return cnot_optimization(
        circuit=circuit,
        coupling_graph=coupling_graph,
        solver="pysat-cd30",
        time=time,
        minimization=metric,
        verbose=-1,
        search_strategy=search_strategy,
        qubit_permute=output_qubit_permute,
        intermediate_files_path="./intermediate_files",
    )


def test_sat_timeout():
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/8_qubit_cnot_circuit.qasm")

    result = run_cnot_op_sat(circuit_in, coupling_graph=None, metric="cx-count", output_qubit_permute=False,
                             search_strategy="forward", time=0.5)

    # Assert that we return the input circuit and that the solver timed out
    assert is_equivalent(circuit_in, result)
    assert result.timed_out


def test_sat_count_ecai_24_no_permutation_no_layout_restrictions():
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24.qasm")

    for strategy in ["forward", "backward"]:
        result = run_cnot_op_sat(circuit_in, coupling_graph=None, metric="cx-count", output_qubit_permute=False,
                                 search_strategy=strategy)

        # Asserts (these are wrt. considering swaps as swaps)
        assert is_equivalent(circuit_in, result)

        cx = get_cx_count_swaps_as_3cx(result.circuit)
        assert cx == 3


def test_sat_count_ecai_24_no_permutation_layout_aware():
    # Circuit is not mapped, so unbounded forward search must be used
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24.qasm")
    coupling_graph = get_coupling_graph("line-4")

    # Circuit is not mapped, so unbounded forward search must be used
    result = run_cnot_op_sat(circuit_in, coupling_graph=coupling_graph, metric="cx-count", output_qubit_permute=False,
                             search_strategy="unbounded-forward")

    # Asserts (these are wrt. considering swaps as swaps)
    assert is_equivalent(circuit_in, result)
    assert is_compatible_with_coupling_graph(result.circuit, coupling_graph)

    cx = get_cx_count_swaps_as_3cx(result.circuit)
    assert cx == 8


def test_sat_count_ecai24_with_permutation_no_layout_restrictions():
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24.qasm")

    for strategy in ["forward", "backward"]:
        result = run_cnot_op_sat(circuit_in, coupling_graph=None, metric="cx-count", output_qubit_permute=True,
                                 search_strategy=strategy)

        # Asserts
        assert is_equivalent(circuit_in, result)

        cx = get_cx_count_swaps_as_3cx(result.circuit)
        assert cx == 2


def test_sat_count_ecai_24_line_4_with_permutation():
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24_S+R.qasm")
    coupling_graph = get_coupling_graph("line-4")

    for strategy in ["forward", "backward"]:
        result = run_cnot_op_sat(circuit_in, coupling_graph=coupling_graph, metric="cx-count",
                                 output_qubit_permute=True, search_strategy=strategy)

        # Asserts (these are wrt. considering swaps as swaps)
        assert is_equivalent(circuit_in, result)
        assert is_compatible_with_coupling_graph(result.circuit, coupling_graph)

        cx = get_cx_count_swaps_as_3cx(result.circuit)
        assert cx == 5


def test_sat_depth_ecai24_line_4_with_permutation():
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24_S+R.qasm")
    coupling_graph = get_coupling_graph("line-4")

    for strategy in ["forward", "backward"]:
        result = run_cnot_op_sat(circuit_in, coupling_graph=coupling_graph, metric="cx-depth",
                                 output_qubit_permute=False, search_strategy=strategy)

        # Asserts
        assert is_equivalent(circuit_in, result)
        assert is_compatible_with_coupling_graph(result.circuit, coupling_graph)

        depth = get_depth(result.circuit)
        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
        assert depth == 7
        assert cx_depth == 7


def test_sat_bounded_depth_local_count_ecai24_line_4():
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24_S+R.qasm")
    coupling_graph = get_coupling_graph("line-4")
    depth_optimal = run_cnot_op_sat(
        circuit_in,
        coupling_graph=coupling_graph,
        metric="cx-depth",
        output_qubit_permute=False,
        search_strategy="forward"
    ).circuit

    for strategy in ["forward", "backward"]:
        result = run_cnot_op_sat(depth_optimal,
                                 coupling_graph=coupling_graph,
                                 metric="bounded_cx-depth_local_cx-count",
                                 output_qubit_permute=False,
                                 search_strategy=strategy)
        # Asserts
        assert is_equivalent(circuit_in, result)

        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
        assert cx_depth == 7
        assert cx_count == 8


def test_sat_bounded_count_local_depth_ecai24_line_4():
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24_S+R.qasm")
    coupling_graph = get_coupling_graph("line-4")
    count_optimal = run_cnot_op_sat(
        circuit_in,
        coupling_graph=coupling_graph,
        metric="cx-depth",
        output_qubit_permute=False,
        search_strategy="forward"
    ).circuit

    for strategy in ["forward", "backward"]:
        result = run_cnot_op_sat(count_optimal,
                                 coupling_graph=coupling_graph,
                                 metric="bounded_cx-count_local_cx-depth",
                                 output_qubit_permute=False,
                                 search_strategy=strategy)
        # Asserts
        assert is_equivalent(circuit_in, result)

        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
        assert cx_depth == 7
        assert cx_count == 8

