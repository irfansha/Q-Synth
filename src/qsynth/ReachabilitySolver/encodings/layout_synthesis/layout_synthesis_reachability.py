from typing import Optional

from qiskit import QuantumCircuit

from qsynth.ReachabilitySolver.run.runner import solve_reachability_problem
from qsynth.ReachabilitySolver.encodings.layout_synthesis.layout_reachability_utils import fast_upper_bound_on_swaps
from qsynth.Utilities.coupling_graph import CouplingGraph
from qsynth.Utilities.result import MappingResult


def layout_synthesis_using_reachability(circuit: QuantumCircuit,
                                        swap_upper_bound: Optional[int],
                                        coupling_graph: CouplingGraph,
                                        strategy: str,
                                        allow_ancillas: bool,
                                        intermediate_files_path: str,
                                        timeout: Optional[int | float]
                                        ) -> MappingResult:
    """
    Does layout synthesis on the input circuit by making a LayoutReachabilityEncoding instance and solving it with a
    SearchStrategy according to the chosen strategy.
    Assumptions: Two way encoding with ancillas, without bridges, and with bidirectional coupling.
    Returns:
        A MappingResult containing the mapped circuit, initial and final mappings, and booleans to indicate
        if the synthesis timed out or no plan was found.
    """
    # Get the coupling graph and number of physical qubits
    num_physical_qubits = max([max(p, q) for p, q in coupling_graph]) + 1

    # One time step applies one SWAP. If no SWAP upper bound is given, we compute one using SABRE
    time_step_bound = swap_upper_bound
    if time_step_bound is None:
        time_step_bound = fast_upper_bound_on_swaps(circuit, coupling_graph)

    params = {
        "coupling_graph": coupling_graph,
        "num_pqubits": num_physical_qubits,
        "allow_ancillas": allow_ancillas,
        "time_step_bound": time_step_bound,
    }
    # If timeout is set, we run the layout synthesis in a subprocess with timeout
    return solve_reachability_problem(
        circuit,
        encoding_type="layout",
        encoded_circuit=circuit,
        params=params,
        strategy=strategy,
        minimize="time_steps",
        pysat_solver="cd30",
        timeout=timeout,
        run_in_subprocess=timeout is not None,
        intermediate_files_path=intermediate_files_path,
    )
