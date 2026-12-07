import subprocess
import sys

import pytest
from qiskit import QuantumCircuit, qasm3

from Tests.test_utils import CIRCUITS_DIR, EXAMPLES_DIR, get_cx_count, get_swap_count

CLI = "q-synth.py"
CHECK_PASSED = "Correctness check passed."


def run_cli(*args) -> subprocess.CompletedProcess:
    """
    Runs the q-synth.py command line interface with the given arguments, and returns the completed process.
    """
    return subprocess.run([sys.executable, CLI, *map(str, args)], capture_output=True, text=True)


def run_and_check(tmp_path, subcommand, circuit_file, *options) -> QuantumCircuit:
    """
    Runs the subcommand on circuit_file with the given options and --check, asserts that it succeeds and that the
    correctness check passes, and returns the output circuit.
    """
    output_file = tmp_path / "output.qasm"
    process = run_cli(subcommand, circuit_file, output_file, "--check", "-ifp", tmp_path, *options)
    assert process.returncode == 0, process.stdout + process.stderr
    assert CHECK_PASSED in process.stdout
    return QuantumCircuit.from_qasm_file(str(output_file))


# ------------------------------------------------------------------------------------------
# ---------------------------------- GENERAL ----------------------------------------------

def test_version():
    process = run_cli("--version")
    assert process.returncode == 0
    assert "Version" in process.stdout


def test_missing_subcommand_is_rejected():
    process = run_cli()
    assert process.returncode == 2
    assert "a subcommand is required" in process.stderr


def test_missing_input_file_is_rejected():
    process = run_cli("cnot")
    assert process.returncode == 1
    assert "Input file not specified" in process.stdout


def test_bound_value_requires_bound_metric():
    process = run_cli("cnot", f"{EXAMPLES_DIR}/ecai24.qasm", "--bound_value", 3)
    assert process.returncode == 2
    assert "--bound_value requires --bound_metric" in process.stderr


def test_num_ancillary_qubits_requires_subarch():
    process = run_cli("layout", f"{EXAMPLES_DIR}/ecai24.qasm", "-na", 2)
    assert process.returncode == 2
    assert "A positive --num_ancillary_qubits requires --subarchitectures" in process.stderr


def test_num_ancillary_qubits_defaults_to_zero(tmp_path):
    adder = f"{CIRCUITS_DIR}/Standard/adder.qasm"
    full_architecture = "Using full architecture"

    # By default, subarchitectures have the size of the circuit
    process = run_cli("layout", adder, "-p", "tenerife", "-sub", "-v", 1, "-ifp", tmp_path)
    assert process.returncode == 0, process.stdout + process.stderr
    assert full_architecture not in process.stdout

    # Unrestricted ancillary qubits must be requested explicitly
    process = run_cli("layout", adder, "-p", "tenerife", "-sub", "-na", -1, "-v", 1, "-ifp", tmp_path)
    assert process.returncode == 0, process.stdout + process.stderr
    assert full_architecture in process.stdout


def test_invalid_options_are_reported():
    # Parallel swaps are only supported when optimizing cx-count
    process = run_cli("layout", f"{EXAMPLES_DIR}/ecai24.qasm", "--parallel_swaps", "--metric", "depth")
    assert process.returncode == 1
    assert "Q-Synth exited with error" in process.stdout


def test_qasm2_input_with_legacy_gates(tmp_path):
    # Given a circuit with gates that strict OpenQASM 2 does not define in qelib1.inc
    qasm_file = tmp_path / "legacy_gates.qasm"
    qasm_file.write_text('''OPENQASM 2.0;
include "qelib1.inc";
qreg q[2];
u(pi/2,0,pi) q[0];
sx q[1];
swap q[0],q[1];
cx q[0],q[1];
''')

    # When running CNOT synthesis, then the circuit is read and optimized
    run_and_check(tmp_path, "cnot", qasm_file)


def test_qasm3_input(tmp_path):
    # Given ecai24 stored as an OpenQASM 3 file
    qasm3_file = tmp_path / "ecai24.qasm3"
    with open(qasm3_file, "w") as f:
        qasm3.dump(QuantumCircuit.from_qasm_file(f"{EXAMPLES_DIR}/ecai24.qasm"), f)

    # When running CNOT synthesis with --qasm3
    circuit = run_and_check(tmp_path, "cnot", qasm3_file, "--qasm3")

    # Then the circuit is read and optimized
    assert get_cx_count(circuit) == 3


# ------------------------------------------------------------------------------------------
# ---------------------------------- LAYOUT SYNTHESIS -------------------------------------

def test_layout(tmp_path):
    circuit = run_and_check(tmp_path, "layout", f"{CIRCUITS_DIR}/Standard/adder.qasm", "-p", "tenerife")
    assert get_swap_count(circuit) == 1


@pytest.mark.parametrize("options", [
    ["--metric", "cx-depth", "--secondary_metric", "cx-count"],
    ["-om", "cx-depth", "-sm", "cx-count", "-s", "cd30"],
    ["--metric", "depth"],
    ["-rd"],
    ["--allow_bridges"],
    ["-c"],
    ["--parallel_swaps"],
    ["-na", 0],
    ["-na", -1],
    ["--subarchitectures"],
    ["-sub", "-na", 0],
    ["-sub", "--num_ancillary_qubits", 1],
    ["--search_strategy", "backward", "--swap_upper_bound", 2],
])
def test_layout_options(tmp_path, options):
    run_and_check(tmp_path, "layout", f"{CIRCUITS_DIR}/Standard/adder.qasm", "-p", "tenerife", *options)


# ------------------------------------------------------------------------------------------
# ---------------------------------- CNOT SYNTHESIS ---------------------------------------

@pytest.mark.parametrize(("circuit_file", "options", "expected_cx_count"), [
    ("ecai24.qasm", ["--metric", "cx-count"], 3),
    ("ecai24.qasm", ["--metric", "cx-count", "-q"], 2),
    ("ecai24_S+R.qasm", ["--metric", "cx-count", "-p", "line-4"], 8),
    ("ecai24.qasm", [], None),
    ("ecai24.qasm", ["--bound_metric", "cx-count", "--bound_value", 5], None),
    ("ecai24.qasm", ["-om", "cx-depth", "-bm", "cx-count", "-bv", 5], None),
    ("ecai24.qasm", ["--metric", "cx-count", "--search_strategy", "binary"], 3),
])
def test_cnot(tmp_path, circuit_file, options, expected_cx_count):
    circuit = run_and_check(tmp_path, "cnot", f"{EXAMPLES_DIR}/{circuit_file}", *options)
    if expected_cx_count is not None:
        assert get_cx_count(circuit) == expected_cx_count


def test_cnot_peephole(tmp_path):
    # sat24 contains non-CNOT gates, so it is optimized by peephole synthesis
    run_and_check(tmp_path, "cnot", f"{EXAMPLES_DIR}/sat24.qasm", "-rd", "-a")


def test_bound_value_is_rejected_with_peephole():
    process = run_cli("cnot", f"{EXAMPLES_DIR}/sat24.qasm", "--bound_metric", "cx-count", "--bound_value", 6)
    assert process.returncode == 2
    assert "--bound_value is not supported with peephole synthesis" in process.stderr


# ------------------------------------------------------------------------------------------
# ---------------------------------- CNOT+RZ SYNTHESIS ------------------------------------

@pytest.mark.parametrize(("circuit_file", "options"), [
    ("adder_tgate_optimal.qasm", []),
    ("adder_tgate_optimal.qasm", ["-q"]),
    ("ecai24_S+R.qasm", ["-p", "line-4"]),
    ("adder_tgate_optimal.qasm", ["--bound_metric", "cx-count", "--search_strategy", "binary"]),
    ("adder_tgate_optimal.qasm", ["-om", "cx-count", "-s", "g42"]),
])
def test_cnot_rz(tmp_path, circuit_file, options):
    run_and_check(tmp_path, "cnot_rz", f"{EXAMPLES_DIR}/{circuit_file}", *options)


def test_cnot_rz_peephole(tmp_path):
    # sat24 contains non-CNOT+Rz gates, so it is optimized by peephole synthesis
    run_and_check(tmp_path, "cnot_rz", f"{EXAMPLES_DIR}/sat24.qasm", "-rd", "--allow_ancillary_qubits")


# ------------------------------------------------------------------------------------------
# ---------------------------------- CLIFFORD SYNTHESIS -----------------------------------

@pytest.mark.parametrize("options", [
    [],
    ["-q"],
    ["-p", "line-2"],
    ["-om", "cx-count", "-nog"],
    ["--bound_metric", "cx-count"],
    ["-r", "--cycle_bound", 2],
    ["--postprocess_1q_gates", "none"],
])
def test_clifford(tmp_path, options):
    run_and_check(tmp_path, "clifford", f"{EXAMPLES_DIR}/sat25.qasm", *options)


def test_clifford_peephole(tmp_path):
    # sat24 contains non-Clifford gates, so it is optimized by peephole synthesis
    run_and_check(tmp_path, "clifford", f"{EXAMPLES_DIR}/sat24.qasm", "-rd", "--allow_ancillary_qubits")
