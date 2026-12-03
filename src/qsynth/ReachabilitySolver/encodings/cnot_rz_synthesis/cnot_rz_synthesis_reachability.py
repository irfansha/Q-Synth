from typing import Optional

from qiskit import QuantumCircuit

from qsynth.ReachabilitySolver.encodings.cnot_rz_synthesis.cnot_rz_utils import get_circuit_converted_to_cnot_rz
from qsynth.ReachabilitySolver.encodings.cnot_synthesis.metrics import get_minimization_target
from qsynth.ReachabilitySolver.run.runner import solve_reachability_problem
from qsynth.Utilities.circuit_utils import is_valid_solution
from qsynth.Utilities.result import MappingResult


def optimize_cnot_rz_circuit_with_reachability_encoding(
        circuit: QuantumCircuit,
        qubit_permutation: bool,
        coupling_graph: Optional[list[tuple[int,int]]],
        metric: str,
        strategy: str,
        pysat_solver: str,
        timeout: Optional[float],
        intermediate_files_path: str,
        transition_encoding_for_count: str = "qubic",
        bound_metric: Optional[str] = None,
        bound_value: Optional[int] = None,
) -> MappingResult:
    """
    CNOT (count or depth) optimal synthesis of circuits of gate set { CNOT, SWAP, Rz, Z, T, S, Tdg, Sdg }.
    Args:
        circuit: the circuit to be optimized
        qubit_permutation: whether to allow qubit permutation of the output
        coupling_graph: optionally, the synthesis can respect layout restrictions
        metric: the metric to optimize ('cx-count' or 'cx-depth').
        strategy: the search strategy to use
        pysat_solver: the PySAT solver to use for optimization (defaults to 'cd30')
        timeout: optional timeout in seconds (search is unbounded per default)
        intermediate_files_path: path to intermediate files (defaults to 'intermediate_files')
        transition_encoding_for_count: the transition encoding to use for cx-count ('qubic' or 'quadratic',
            defaults to 'qubic')
        bound_metric: optionally, the metric to bound while optimizing metric ('cx-count' or 'cx-depth', different
            from metric).
        bound_value: the bound on the bound metric (required if bound_metric is given).
    """
    cnot_rz_circuit = get_circuit_converted_to_cnot_rz(circuit)

    # Circuit should be CNOT+Rz circuit
    for gate in cnot_rz_circuit.data:
        assert gate.name in ["cx", "swap", "rz"]

    params = {
        "qubit_permutation": qubit_permutation,
        "coupling_graph": coupling_graph,
        "metric": metric,
        "transition_encoding_for_count": transition_encoding_for_count,
        "bound_metric": bound_metric,
        "bound_value": bound_value,
    }
    # We run the synthesis with timeout if timeout parameter is set and there are >4 used qubits in the circuit
    return solve_reachability_problem(
        circuit,
        encoding_type="cnot_rz",
        encoded_circuit=cnot_rz_circuit,
        params=params,
        strategy=strategy,
        minimize=get_minimization_target(metric, bound_metric),
        pysat_solver=pysat_solver,
        timeout=timeout,
        run_in_subprocess=timeout is not None and circuit.num_qubits > 4,
        intermediate_files_path=intermediate_files_path,
        input_is_solution=is_valid_solution(circuit, coupling_graph, bound_metric, bound_value,
                                            swaps_are_free=qubit_permutation and coupling_graph is None),
    )
