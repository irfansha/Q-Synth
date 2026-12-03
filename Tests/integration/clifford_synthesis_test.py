# Required imports
import pytest

from qsynth import get_coupling_graph
from qsynth.Synthesizers.clifford_synthesizer import CliffordSynthesizer
from qsynth.Synthesizers.peephole_synthesizer import PeepholeSynthesizer
from qsynth.api import is_equivalent
from Tests.test_utils import (
    EXAMPLES_DIR,
    get_h_s_sx_count, get_cx_depth_swaps_as_3cx, get_cx_count_swaps_as_3cx,
)
from qiskit import QuantumCircuit

RANDOM_CLIFFORD_PATH = "Benchmarks/Random-Clifford/tket_optimized_without_swaps_no_u3_gates"
UNMAPPED_FEYNMAN_PATH = "Benchmarks/Feynman/tket_optimized_without_swaps"
FEYNMAN_RIGETTI_PATH = "Benchmarks/Feynman/mapped/rigetti-80"

# We set timeout to None to make tests run faster by not creating python subprocesses.
timeout = None


# Note: Tests taking > 2 seconds are generally marked as slow. However, exceptions are made
# to ensure good coverage when disabling slow tests.

# ------------------------------------------------------------------------------------------------
# -------------------------------- PURE CLIFFORD SYNTHESIS ---------------------------------------

# ----------------------------------------- SAT --------------------------------------

def test_sat_ecai24_no_platform_no_permutation():
    circuit = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24.qasm")

    for strategy in ["forward", "backward"]:
        clifford_synth = CliffordSynthesizer(metric="cx-count", search_strategy=strategy, gate_ordering=False)
        result = clifford_synth.run(circuit, timeout=timeout)

        assert is_equivalent(circuit, result)

        cnots = get_cx_count_swaps_as_3cx(result.circuit)
        assert cnots == 3


def test_sat_ecai24_with_permutation():
    circuit = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24.qasm")

    for strategy in ["forward", "backward"]:
        clifford_synth = CliffordSynthesizer(metric="cx-count", output_qubit_permute=True, search_strategy=strategy,
                                             gate_ordering=False)
        result = clifford_synth.run(circuit, timeout=timeout)

        assert is_equivalent(circuit, result)

        cnots = get_cx_count_swaps_as_3cx(result.circuit)
        assert cnots == 2


def test_sat_ecai24_with_restrictions():
    circuit = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24_S+R.qasm")
    coupling_graph = get_coupling_graph("line-4")

    for strategy in ["forward", "backward"]:
        clifford_synth = CliffordSynthesizer(metric="cx-count", search_strategy=strategy, gate_ordering=False)
        result = clifford_synth.run(circuit, coupling_graph=coupling_graph, timeout=timeout)

        assert is_equivalent(circuit, result)

        cnots = get_cx_count_swaps_as_3cx(result.circuit)
        assert cnots == 7


def test_sat_depth_ecai24_no_platform_no_permutation():
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24.qasm")

    for strategy in ["forward", "backward"]:
        clifford_synth = CliffordSynthesizer(metric="cx-depth", search_strategy=strategy, gate_ordering=False)
        result = clifford_synth.run(circuit=circuit_in, timeout=timeout)
        assert is_equivalent(circuit_in, result)

        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
        assert cx_depth == 3


def test_sat_depth_ecai24_no_platform_with_permutation():
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24.qasm")

    for strategy in ["forward", "backward"]:
        clifford_synth = CliffordSynthesizer(metric="cx-depth", output_qubit_permute=True, search_strategy=strategy,
                                             gate_ordering=False)
        result = clifford_synth.run(circuit=circuit_in, timeout=timeout)
        assert is_equivalent(circuit_in, result)

        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
        assert cx_depth == 2


def test_sat_depth_ecai24_platform_no_permutation():
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24_S+R.qasm")
    coupling_graph = get_coupling_graph("line-4")

    for strategy in ["forward", "backward"]:
        clifford_synth = CliffordSynthesizer(metric="cx-depth", search_strategy=strategy, gate_ordering=False)
        result = clifford_synth.run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout)

        assert is_equivalent(circuit_in, result)

        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
        assert cx_depth == 6


def test_sat_depth_permutation_with_swaps_in_input():
    # Regression test: We used to calculate the depth without swaps by removing them. Without relabelling, this is wrong.
    #
    # With qubit permutation, the swaps can be removed by relabeling the subsequent gates, which gives cx-depth 3.
    # Simply ignoring the swaps gives cx-depth 2, which equals the optimal cx-depth, so it must not be used as the
    # bound on the input circuit's cx-depth.
    circuit_in = QuantumCircuit(4)
    circuit_in.cx(3, 0)
    circuit_in.swap(1, 0)
    circuit_in.cx(1, 2)
    circuit_in.swap(2, 1)
    circuit_in.cx(0, 1)
    circuit_in.cx(2, 3)
    circuit_in.swap(1, 2)

    for strategy in ["forward", "backward"]:
        clifford_synth = CliffordSynthesizer(metric="cx-depth", output_qubit_permute=True, search_strategy=strategy,
                                             gate_ordering=False)
        result = clifford_synth.run(circuit=circuit_in, timeout=timeout)

        assert is_equivalent(circuit_in, result)

        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
        assert cx_depth == 2, f"Failed for strategy {strategy}"


def test_sat_bounded_depth_local_count():
    circuit_in = QuantumCircuit.from_qasm_file(f"{RANDOM_CLIFFORD_PATH}/04q_50494.qasm")

    depth_optimal = CliffordSynthesizer(metric="cx-depth").run(circuit=circuit_in, timeout=timeout).circuit

    for strategy in ["forward", "backward"]:
        clifford_synth = CliffordSynthesizer(metric="cx-count", bound_metric="cx-depth", search_strategy=strategy,
                                             gate_ordering=False)
        result = clifford_synth.run(circuit=depth_optimal, timeout=timeout)

        assert is_equivalent(circuit_in, result)

        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
        assert cx_count == 7
        assert cx_depth == 4


def test_sat_bounded_count_local_depth():
    circuit_in = QuantumCircuit.from_qasm_file(f"{RANDOM_CLIFFORD_PATH}/04q_33936.qasm")

    count_optimal = CliffordSynthesizer(metric="cx-count").run(circuit=circuit_in, timeout=timeout).circuit

    for strategy in ["forward", "backward"]:
        clifford_synth = CliffordSynthesizer(metric="cx-depth", bound_metric="cx-count", search_strategy=strategy,
                                             gate_ordering=False)
        result = clifford_synth.run(circuit=count_optimal, timeout=timeout)

        assert is_equivalent(circuit_in, result)

        cx_count = get_cx_count_swaps_as_3cx(result.circuit)
        cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
        assert cx_count == 6
        assert cx_depth == 4


def test_sat_count_gate_ordering_simple_paths():
    circuit_in = QuantumCircuit.from_qasm_file(f"{RANDOM_CLIFFORD_PATH}/03q_05306.qasm")
    synthesizer = CliffordSynthesizer(metric="cx-count", simple_path_restrictions=True)
    result = synthesizer.run(circuit=circuit_in, timeout=timeout)

    # Asserts
    assert is_equivalent(circuit_in, result)

    cx_count = get_cx_count_swaps_as_3cx(result.circuit)
    assert cx_count == 4


def test_sat_depth_gate_ordering_simple_paths():
    circuit_in = QuantumCircuit.from_qasm_file(f"{RANDOM_CLIFFORD_PATH}/03q_33936.qasm")
    synthesizer = CliffordSynthesizer(metric="cx-depth", simple_path_restrictions=True)
    result = synthesizer.run(circuit=circuit_in, timeout=timeout)

    # Asserts
    assert is_equivalent(circuit_in, result)

    cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
    assert cx_depth == 3


def test_sat_timeout():
    circuit_in = QuantumCircuit.from_qasm_file(f"{RANDOM_CLIFFORD_PATH}/07q_05306.qasm")
    result = CliffordSynthesizer().run(circuit=circuit_in, timeout=0.5)

    # Assert that we return the input circuit and that the solver timed out
    assert is_equivalent(circuit_in, result)
    assert result.timed_out


def test_timeout_without_1q_optimization():
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/8_qubit_cnot_circuit.qasm")
    result = CliffordSynthesizer().run(circuit=circuit_in, timeout=0.5)

    # Assert that we return the input circuit and that the solver timed out
    assert is_equivalent(circuit_in, result)
    assert result.timed_out


# ------------------------------------- PLANNING --------------------------------------

@pytest.mark.slow
def test_planning_ecai24_no_platform():
    circuit_in = QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24.qasm")

    synthesizer = CliffordSynthesizer(metric="cx-count", model="planning", postprocess_1q_gates=None)
    result = synthesizer.run(circuit=circuit_in)

    # Asserts
    assert is_equivalent(circuit_in, result)

    cx = get_cx_count_swaps_as_3cx(result.circuit)
    assert cx == 3


def test_planning_cx_count_03q55125_fd_ms():
    circuit_in = QuantumCircuit.from_qasm_file(f"{RANDOM_CLIFFORD_PATH}/03q_55125.qasm")
    synthesizer = CliffordSynthesizer(metric="cx-count", postprocess_1q_gates=None, model="planning")
    result = synthesizer.run(circuit=circuit_in)

    # Asserts
    assert is_equivalent(circuit_in, result)

    cx = get_cx_count_swaps_as_3cx(result.circuit)
    one_q_count = get_h_s_sx_count(result.circuit)
    assert cx == 3
    assert one_q_count == 14


# Slow but unmarked to have good coverage when running pytest -m "not slow"
def test_planning_cx_count_03q55125_lama():
    circuit_in = QuantumCircuit.from_qasm_file(f"{RANDOM_CLIFFORD_PATH}/03q_55125.qasm")
    synthesizer = CliffordSynthesizer(metric="cx-count", postprocess_1q_gates=None, model="planning", solver="lama")
    result = synthesizer.run(circuit=circuit_in)

    # Asserts
    assert is_equivalent(circuit_in, result)

    cx = get_cx_count_swaps_as_3cx(result.circuit)
    one_q_count = get_h_s_sx_count(result.circuit)
    assert cx == 3
    assert one_q_count == 14


# Slow but unmarked to have good coverage when running pytest -m "not slow"
def test_planning_cx_count_madagascar_03q55125():
    circuit_in = QuantumCircuit.from_qasm_file(f"{RANDOM_CLIFFORD_PATH}/03q_55125.qasm")
    synthesizer = CliffordSynthesizer(metric="cx-count", postprocess_1q_gates=None, model="planning", solver="madagascar")
    result = synthesizer.run(circuit=circuit_in)

    # Asserts
    assert is_equivalent(circuit_in, result)

    cx = get_cx_count_swaps_as_3cx(result.circuit)
    one_q_count = get_h_s_sx_count(result.circuit)
    assert cx == 3
    assert one_q_count == 14


# TODO: Add tests for symk and scorpion planners


def test_planning_timeout():
    circuit_in = QuantumCircuit.from_qasm_file(f"{RANDOM_CLIFFORD_PATH}/07q_05306.qasm")
    result = CliffordSynthesizer(metric="cx-count", model="planning").run(circuit=circuit_in, timeout=0.5)

    # Assert that we return the input circuit
    assert is_equivalent(circuit_in, result)
    # TODO: Make planning-based CNOT synthesis report timeout
    assert result.no_plan_found


# ---------------------- 1-qubit resynthesis ---------------------

def test_planning_cx_count_1q_count_fd_ms_03q55125():
    circuit_in = QuantumCircuit.from_qasm_file(f"{RANDOM_CLIFFORD_PATH}/03q_55125.qasm")
    synthesizer = CliffordSynthesizer(metric="cx-count_1q-count", postprocess_1q_gates=None, model="planning",
                                      solver="fd-ms")
    result = synthesizer.run(circuit=circuit_in)

    # Asserts
    assert is_equivalent(circuit_in, result)

    cx = get_cx_count_swaps_as_3cx(result.circuit)
    one_q_count = get_h_s_sx_count(result.circuit)
    assert cx == 3
    assert one_q_count == 6


@pytest.mark.slow
def test_planning_cx_count_1q_count_1q_lama_03q33936():
    circuit_in = QuantumCircuit.from_qasm_file(f"{RANDOM_CLIFFORD_PATH}/03q_33936.qasm")
    synthesizer = CliffordSynthesizer(metric="cx-count_1q-count", postprocess_1q_gates=None, model="planning",
                                      solver="lama")
    result = synthesizer.run(circuit=circuit_in)

    # Asserts
    assert is_equivalent(circuit_in, result)

    cx = get_cx_count_swaps_as_3cx(result.circuit)
    one_q_count = get_h_s_sx_count(result.circuit)
    assert cx == 3
    assert one_q_count == 4


def test_sat_1q_rigid_03q_99346():
    circuit_in = QuantumCircuit.from_qasm_file(f"{RANDOM_CLIFFORD_PATH}/03q_99346.qasm")
    synthesizer = CliffordSynthesizer(metric="cx-count", postprocess_1q_gates="rigid", model="sat")
    result = synthesizer.run(circuit=circuit_in)

    # Asserts
    assert is_equivalent(circuit_in, result)

    cx = get_cx_count_swaps_as_3cx(result.circuit)
    one_q_count = get_h_s_sx_count(result.circuit)
    assert cx == 4
    assert one_q_count == 9


@pytest.mark.slow
def test_sat_1q_rigid_04q99346():
    circuit_in = QuantumCircuit.from_qasm_file(f"{RANDOM_CLIFFORD_PATH}/04q_99346.qasm")
    synthesizer = CliffordSynthesizer(metric="cx-count", postprocess_1q_gates="rigid", model="sat")
    result = synthesizer.run(circuit=circuit_in)

    # Asserts
    assert is_equivalent(circuit_in, result)

    cx = get_cx_count_swaps_as_3cx(result.circuit)
    one_q_count = get_h_s_sx_count(result.circuit)
    assert cx == 5
    assert one_q_count == 13


# ------------------------------------------------------------------------------------------------
# -------------------------------- CLIFFORD PEEPHOLE SYNTHESIS ---------------------------------------

def test_sat_count_permute_barenco_tof_3():
    circuit_in = QuantumCircuit.from_qasm_file(
        f"{UNMAPPED_FEYNMAN_PATH}/barenco_tof_3.qasm"
    )
    synthesizer = PeepholeSynthesizer(CliffordSynthesizer(metric="cx-count", output_qubit_permute=True))
    result = synthesizer.run(circuit=circuit_in, timeout=timeout)

    # Asserts
    assert is_equivalent(circuit_in, result)

    cx = get_cx_count_swaps_as_3cx(result.circuit)
    assert cx == 23


def test_sat_depth_permute_tof_3_with_timeout():
    circuit_in = QuantumCircuit.from_qasm_file(
        f"{UNMAPPED_FEYNMAN_PATH}/tof_3.qasm"
    )
    synthesizer = PeepholeSynthesizer(CliffordSynthesizer(metric="cx-depth", output_qubit_permute=True))
    result = synthesizer.run(circuit=circuit_in)

    # Asserts
    assert is_equivalent(circuit_in, result)

    cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
    assert cx_depth == 16


def test_sat_count_permute_gate_ordering_simple_paths_barenco_tof_3():
    circuit_in = QuantumCircuit.from_qasm_file(
        f"{UNMAPPED_FEYNMAN_PATH}/barenco_tof_3.qasm"
    )
    synthesizer = PeepholeSynthesizer(
        CliffordSynthesizer(metric="cx-count", output_qubit_permute=True, simple_path_restrictions=True))
    result = synthesizer.run(circuit=circuit_in, timeout=timeout)

    # Asserts
    assert is_equivalent(circuit_in, result)

    cx = get_cx_count_swaps_as_3cx(result.circuit)
    assert cx == 23


@pytest.mark.slow
def test_sat_depth_gate_ordering_simple_paths_qft_4():
    circuit_in = QuantumCircuit.from_qasm_file(
        f"{UNMAPPED_FEYNMAN_PATH}/qft_4.qasm"
    )
    synthesizer = PeepholeSynthesizer(
        CliffordSynthesizer(metric="cx-depth", simple_path_restrictions=True))
    result = synthesizer.run(circuit=circuit_in, timeout=timeout)

    # Asserts
    assert is_equivalent(circuit_in, result)

    cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
    assert cx_depth == 39


@pytest.mark.slow
def test_sat_count_permute_allow_ancillas_mod5_4():
    circuit_in = QuantumCircuit.from_qasm_file(
        f"{UNMAPPED_FEYNMAN_PATH}/mod5_4.qasm"
    )
    synthesizer = PeepholeSynthesizer(
        CliffordSynthesizer(metric="cx-count", output_qubit_permute=True),
        allow_ancillary_qubits=True)
    result = synthesizer.run(circuit=circuit_in, timeout=timeout)

    # Asserts
    assert is_equivalent(circuit_in, result)

    cx = get_cx_count_swaps_as_3cx(result.circuit)
    assert cx == 19


@pytest.mark.slow
def test_sat_depth_tof_3_rigetti():
    circuit_in = QuantumCircuit.from_qasm_file(
        f"{FEYNMAN_RIGETTI_PATH}/tof_3.qasm"
    )
    coupling_graph = get_coupling_graph("rigetti-80")
    synthesizer = PeepholeSynthesizer(CliffordSynthesizer(metric="cx-depth"))
    result = synthesizer.run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout)

    # Asserts
    assert is_equivalent(circuit_in, result)

    cx_depth = get_cx_depth_swaps_as_3cx(result.circuit)
    assert cx_depth == 28


@pytest.mark.slow
def test_sat_count_barenco_tof_3_rigetti():
    circuit_in = QuantumCircuit.from_qasm_file(
        f"{FEYNMAN_RIGETTI_PATH}/barenco_tof_3.qasm"
    )
    coupling_graph = get_coupling_graph("rigetti-80")
    synthesizer = PeepholeSynthesizer(CliffordSynthesizer(metric="cx-count"))
    result = synthesizer.run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=timeout)

    # Asserts (these are wrt. considering swaps as swaps)
    assert is_equivalent(circuit_in, result)

    cx_count = get_cx_count_swaps_as_3cx(result.circuit)
    assert cx_count == 38


def test_peephole_timeout():
    circuit_in = QuantumCircuit.from_qasm_file(f"{UNMAPPED_FEYNMAN_PATH}/rc_adder_6.qasm")
    synthesizer = PeepholeSynthesizer(CliffordSynthesizer(metric="cx-count", model="sat"))
    result = synthesizer.run(circuit=circuit_in, timeout=.5)

    # Assert that we return the optimized circuit and that the solver timed out
    assert is_equivalent(circuit_in, result)
    assert result.timed_out
