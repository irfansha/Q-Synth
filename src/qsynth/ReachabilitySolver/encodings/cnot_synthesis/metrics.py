from typing import Optional

from qiskit import QuantumCircuit

from qsynth.Utilities.circuit_utils import get_cx_metric, is_valid_solution


def uses_single_cnot_transitions(metric: str, bound_metric: Optional[str]) -> bool:
    """
    Returns True if the encoding uses single-CNOT transitions (one CNOT per time step). Otherwise, it uses CNOT-layer
    transitions (one layer of CNOTs per time step), which is also the case for both bounded metrics.
    """
    return metric == "cx-count" and bound_metric is None


def get_minimization_target(metric: str, bound_metric: Optional[str]) -> str:
    """
    Returns the target for the search strategy to minimize: "action_vars" (CNOTs) when minimizing cx-count while
    bounding cx-depth, and "time_steps" (CNOTs or CNOT layers, depending on the transitions) otherwise.
    """
    return "action_vars" if metric == "cx-count" and bound_metric == "cx-depth" else "time_steps"


def compute_time_step_and_action_variable_bounds(
            circuit: QuantumCircuit,
            metric: str,
            bound_metric: Optional[str],
            bound_value: Optional[int],
            coupling_graph: Optional[list[tuple[int, int]]],
            qubit_permutation: bool = False,
        ) -> tuple[Optional[int], Optional[int]]:
    """
    Computes the upper bounds on time steps and action variables for the CnotReachabilityEncoding of the given circuit.

    If a bound metric is given, bound_value is the bound on it. The bound on the optimized metric is taken from the
    input circuit if it is a solution, i.e., if it is compatible with the coupling graph and satisfies the bound (if
    any). With qubit permutation and no coupling graph, the input circuit with its swaps removed by relabeling is a
    solution, so its value is used. If the input circuit is not a solution, the bound on the optimized metric is
    implied by bound_value instead.
    """
    swaps_are_free = qubit_permutation and coupling_graph is None
    input_is_solution = is_valid_solution(circuit, coupling_graph, bound_metric, bound_value, swaps_are_free)

    def input_circuit_value(cx_metric):
        # The value of the input circuit as a solution
        return get_cx_metric(circuit, cx_metric, swaps_are_free)

    if bound_metric is None:
        if bound_value is not None:
            raise ValueError("A bound value requires a bound metric.")
        # Without a solution to bound the search, the number of time steps is unbounded
        return (input_circuit_value(metric) if input_is_solution else None), None

    if {metric, bound_metric} != {"cx-count", "cx-depth"}:
        raise ValueError(f"Invalid combination of metric {metric} and bound metric {bound_metric}.")

    # With a bound metric, the encoding uses CNOT-layer transitions, i.e., one time step is one layer of CNOTs
    if bound_metric == "cx-depth":
        # A CNOT layer contains at most floor(n/2) CNOTs
        if input_is_solution:
            action_variable_bound = input_circuit_value("cx-count")
        else:
            action_variable_bound = bound_value * (circuit.num_qubits // 2)
        # A solution with at most action_variable_bound CNOTs has at most as many CNOT layers
        time_step_bound = min(bound_value, action_variable_bound)
    else:  # bound_metric == "cx-count"
        action_variable_bound = bound_value
        # The CNOT depth is at most the CNOT count
        time_step_bound = input_circuit_value("cx-depth") if input_is_solution else bound_value

    return time_step_bound, action_variable_bound
