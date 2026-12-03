from qiskit import QuantumCircuit
from qsynth.CliffordSynthesis.circuit_utils import (
    compute_cx_count_swaps_as_3_cx,
    compute_cx_depth_swaps_as_3cx,
    compute_1q_gate_count,
)


def print_stats(circuit: QuantumCircuit, opt_circuit: QuantumCircuit) -> None:
    print(
        f"1q-count        : {compute_1q_gate_count(circuit)} -> {compute_1q_gate_count(opt_circuit)}"
    )
    #print(
    #    f"cx-depth        : {compute_cnot_depth(circuit)} -> {compute_cnot_depth(opt_circuit)}"
    #)
    #print(
    #    f"cx-count        : {compute_cnot_without_swaps_cost(circuit)} -> {compute_cnot_without_swaps_cost(opt_circuit)}"
    #)
    print(
        f"cx-depth (s=3cx): {compute_cx_depth_swaps_as_3cx(circuit)} -> {compute_cx_depth_swaps_as_3cx(opt_circuit)}"
    )
    print(
        f"cx-count (s=3cx): {compute_cx_count_swaps_as_3_cx(circuit)} -> {compute_cx_count_swaps_as_3_cx(opt_circuit)}"
    )

def print_org_circuit(circuit, verbose):
    if verbose > 0:
        print("Original circuit:")
        print(circuit)


def print_optimization_complete(verbose):
    if verbose > -1:
        print(f"Optimization complete.")


def print_no_plan_found(verbose):
    if verbose > -1:
        print(f"No plan found.")


def print_result_and_stats(org_circuit, result, verbose):
    if verbose > 0:
        print("Optimized circuit:")
        print(result.circuit)
        print("Final mapping:")
        print(result.final_mapping)
    if verbose >= 0:
        print("Change in circuit stats:")
        print_stats(org_circuit, result.circuit)
