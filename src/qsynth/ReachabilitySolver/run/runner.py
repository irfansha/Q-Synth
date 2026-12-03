import json
import os
import subprocess
import sys
import traceback
from dataclasses import asdict
from pathlib import Path
from typing import Optional

from qiskit import QuantumCircuit, qpy

from qsynth.ReachabilitySolver.run.encoding_spec import EncodingSpec, make_encoding
from qsynth.ReachabilitySolver.run.run_with_timeout import EXIT_NO_SOLUTION
from qsynth.ReachabilitySolver.strategies.registry import make_search_strategy
from qsynth.Utilities.result import MappingResult


def solve_reachability_problem(
        circuit: QuantumCircuit,
        encoding_type: str,
        encoded_circuit: QuantumCircuit,
        params: dict,
        strategy: str,
        minimize: str,
        pysat_solver: str,
        timeout: Optional[float],
        run_in_subprocess: bool,
        intermediate_files_path: str | Path,
        input_is_solution: bool = True,
) -> MappingResult:
    """
    Makes a reachability encoding of the given type for encoded_circuit (see `make_encoding`) and solves it with the
    given search strategy.

    Args:
        circuit: The input circuit, which is returned if no solution is found.
        encoding_type: The type of encoding: "cnot", "cnot_rz" or "layout".
        encoded_circuit: The circuit to encode (often the input circuit itself).
        params: The keyword arguments for making the encoding, besides the circuit.
        strategy: The name of the search strategy (see `strategies/registry.py`).
        minimize: Either "time_steps" or "action_vars".
        pysat_solver: The PySAT solver to use as backend.
        timeout: The timeout in seconds. Only enforced if run_in_subprocess is True.
        run_in_subprocess: If True, the encoding is made and solved in a subprocess, which is killed after timeout
            seconds. Then, the last intermediate solution is returned (if any).
        intermediate_files_path: The path in which to place intermediate files.
        input_is_solution: Whether the input circuit is itself a solution of the problem. If the timeout is reached
            before any solution is found, this decides whether no_plan_found is set.
    Returns:
        The decoded solution. If no solution exists, the input circuit with no_plan_found=True. If the timeout is
        reached before any solution is found, the input circuit with timed_out=True, and with no_plan_found=True if
        the input circuit is not a solution.
    """
    if run_in_subprocess:
        # Make sure the intermediate directory exists so the subprocess can write files there
        os.makedirs(intermediate_files_path, exist_ok=True)
        circuit_path = f"{intermediate_files_path}/circuit.qpy"
        with open(circuit_path, "wb") as f:
            qpy.dump(encoded_circuit, f)
        encoding_spec = EncodingSpec(encoding_type=encoding_type, circuit_path=circuit_path, params=params)
        return solve_in_subprocess(circuit, encoding_spec, strategy, timeout,
                                                    intermediate_files_path, minimize, pysat_solver=pysat_solver,
                                                    input_is_solution=input_is_solution)

    encoding = make_encoding(encoding_type, encoded_circuit, params)
    search_strategy = make_search_strategy(strategy, pysat_solver=pysat_solver, minimize=minimize)
    solution = search_strategy.solve(encoding)
    if solution is None:
        # No solution exists within the bounds of the encoding
        return MappingResult(circuit=circuit, no_plan_found=True)
    return encoding.decode_reachability_solution(solution)


def solve_in_subprocess(
        circuit: QuantumCircuit,
        encoding_spec: EncodingSpec,
        strategy: str,
        timeout: float,
        intermediate_files_path: str | Path,
        minimize: str,
        pysat_solver: str,
        input_is_solution: bool = True,
):
    encoding_path = f"{intermediate_files_path}/encoding.json"

    with open(encoding_path, "w") as f:
        json.dump(asdict(encoding_spec), f)

    this_file_path = os.path.abspath(__file__)
    run_with_timeout_path = Path(this_file_path).parent / "run_with_timeout.py"
    result_path = f"{intermediate_files_path}/result.json"
    # Remove any preexisting file on result file path
    if os.path.exists(result_path):
        os.remove(result_path)

    # Run the subprocess using the same Python interpreter to avoid mismatches
    cmd_args = [sys.executable, str(run_with_timeout_path),
                "--encoding_path", encoding_path,
                "--result_path", result_path,
                "--strategy", strategy,
                "--minimize", minimize,
                "--solver", pysat_solver]

    try:
        result = subprocess.run(
            cmd_args,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        # Print the output of the subprocess
        if result.stdout:
            print(result.stdout)
        if result.returncode == EXIT_NO_SOLUTION:
            # No solution is found
            return MappingResult(circuit=circuit, no_plan_found=True)
        elif result.returncode != 0:
            print(f"Reachability subprocess exited with non-zero return code: {result.returncode}")
            print(result.stderr)
    except subprocess.TimeoutExpired as e:
        if e.stdout:
            print(e.stdout.decode())
        # If any intermediate solution exists, return it
        if os.path.exists(result_path):
            with open(result_path, "r") as f:
                intermediate_result = MappingResult.from_json(f.read())
                intermediate_result.timed_out = True
                return intermediate_result
        # else return original circuit, which is only a valid result if it is a solution itself
        return MappingResult(circuit=circuit, timed_out=True, no_plan_found=not input_is_solution)
    except Exception as e:
        # Catch other exceptions from subprocess.run
        print(f"Error while running reachability subprocess: {e}")
        traceback.print_exc()

    # Only attempt to read the solution if the subprocess completed and actually created the file
    mapping_result = None
    if not os.path.exists(result_path):
        raise FileNotFoundError(f"{result_path} does not exist")
    with open(result_path, "r") as f:
        mapping_result = MappingResult.from_json(f.read())

    return mapping_result
