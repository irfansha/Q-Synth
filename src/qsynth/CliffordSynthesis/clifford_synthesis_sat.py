#! /usr/bin/env python3

# Irfansha Shaik, 31.01.2024, Aarhus

# Optimize a clifford circuit by synthesis:
# - input: an input clifford circuit
# - goal: transform stabilizer matric to goal matrix by CNOT, H, S operations
# - output: minimal number of CNOT gates (for now; later depth)

import os
import time as clock
from qiskit import QuantumCircuit
from qiskit.quantum_info import Clifford
from qsynth.CliffordSynthesis.circuit_utils import (
    extract_circuit,
    compute_cx_count_swaps_as_3_cx,
    compute_cx_depth_swaps_as_3cx,
    compute_cx_count_without_swaps,
    compute_cx_depth_without_swaps,
)
from qsynth.CnotSynthesis.options import Options as op
from qsynth.CliffordSynthesis.clifford_synthesis_planning import equivalence_check
from qsynth.CliffordSynthesis.encodings.simple_aux import SimpleAux
from qsynth.Utilities.circuit_utils import remove_zero_cost_swaps
from qsynth.Utilities.run_solvers import RunSolvers
from qsynth.CliffordSynthesis.encodings.extract_plan import (
    ExtractPlan,
)
from qsynth.CliffordSynthesis.encodings.recover_phase import recover_phase
from qsynth.CnotSynthesis.cnot_synthesis import coupling_graph_check
from qsynth.Utilities.coupling_graph import is_compatible_with_coupling_graph
from qsynth.Utilities.result import MappingResult


# solve using a sat solver:
def solve_clifford_synth(matrix, options, num_qubits):
    solver = RunSolvers(options)

    # # simple encoding with a sat solver:
    encoder = SimpleAux(matrix, options, num_qubits)
    start_run_time = clock.perf_counter()
    if options.solver == "gimsatul":
        encoder.print_encoding_tofile(options.dimacs_out)
        solver.run_gimsatul()
    elif options.solver == "mallob":
        encoder.print_encoding_tofile(options.dimacs_out)
        solver.run_mallob()
    elif options.solver == "cd":
        # by default, we run cadical:
        encoder.print_encoding_tofile(options.dimacs_out)
        solver.run_cadical()
    else:
        assert options.solver.startswith("pysat-"), "Unknown solver: " + options.solver
        # If no timeout is set, we run pysat directly without creating a subprocess.
        # This reduces the overhead of launching python on each solver call.
        if options.remaining_time is None:
            solver.run_pysat_solver_inprocess(encoder.clause_list)
        else:
            encoder.print_encoding_tofile(options.dimacs_out)
            solver.run_pysat_solver()

    solving_time = clock.perf_counter() - start_run_time
    if options.verbose > 1:
        print("Solving time: " + str(solving_time))

    if options.remaining_time is not None:
        options.remaining_time = options.remaining_time - solving_time
    if options.verbose > 1:
        print("Remaining time: " + str(options.remaining_time))

    if solver.sat == -1:
        if options.verbose > 1:
            print("Timed out")
        return None, True
    elif solver.sat == 0:
        if options.verbose > 1:
            print("No plan found")
        return None, False
    elif solver.sat == 1:
        if options.verbose > 1:
            print("Plan found")
        # Extract the plan:
        extract_plan = ExtractPlan(options=options, solver=solver)
        extract_plan.extract_simpleaux_plan(encoder)
        # finding current phase:
        opt_circuit, _ = extract_circuit(
            extract_plan.plan, len(extract_plan.plan), options, num_qubits
        )
        current_phase = Clifford(opt_circuit).phase
        phase_gates = recover_phase(
            optimal_phase=current_phase,
            goal_phase=encoder.matrix.phase,
            num_qubits=num_qubits,
        )
        extract_plan.plan = phase_gates + extract_plan.plan
        return extract_plan.plan, False


# Solve clifford_synth problem with a sat solver, and print the result
def clifford_synth_main(matrix, options, num_qubits):
    if options.verbose > 1:
        print(f"Using {options.encoding} encoding,", end=" ")
    if options.verbose > 1:
        print(f"Using Solver {options.solver}")
    if options.verbose > 1:
        print(f"Searching for plan length {options.plan_length}")
    if options.verbose > 1 and options.coupling_graph:
        print(f"Mapping to Coupling graph:\n {options.coupling_graph}")
    plan, timed_out = solve_clifford_synth(matrix, options, num_qubits)
    if plan == None:
        # empty:
        return None, None, timed_out
    plan_length = len(plan)
    opt_circuit, _ = extract_circuit(plan, plan_length, options, num_qubits)
    # print(f"\nSolved in {plan_length} steps")
    return plan_length, opt_circuit, timed_out


# get right bound based on qubit permute option and metric:
def compute_bound(circuit, metric, qubit_permute):
    if metric == "cx-count":
        # if qubit permute allows, we ignore swaps:
        if qubit_permute:
            bound = compute_cx_count_without_swaps(circuit)
        else:
            bound = compute_cx_count_swaps_as_3_cx(circuit)
    elif metric == "cx-depth":
        if qubit_permute:
            bound = compute_cx_depth_without_swaps(circuit)
        else:
            bound = compute_cx_depth_swaps_as_3cx(circuit)
    return bound


def set_options(
    encoding,
    solver,
    nthreads,
    time,
    minimization,
    verbose,
    platform,
    coupling_graph,
    plan_length,
    search_strategy,
    qubit_permute,
    gate_ordering,
    simple_path_restrictions,
    cycle_bound,
    intermediate_files_path,
    check,
    cardinality,
):
    options = op()
    options.verbose = verbose
    # default current model is sat:
    options.model = "sat"
    options.encoding = encoding
    options.solver = solver
    options.nthreads = nthreads
    options.time = time
    options.remaining_time = time
    options.platform = platform
    options.coupling_graph = coupling_graph
    options.minimization = minimization
    options.plan_length = plan_length
    options.search_strategy = search_strategy
    options.qubit_permute = qubit_permute
    options.gate_ordering = gate_ordering
    options.simple_path_restrictions = simple_path_restrictions
    options.cycle_bound = cycle_bound
    options.check = check
    options.cardinality = cardinality

    # find Benchmarks and Domains,
    aux_files = intermediate_files_path

    # we use intermediate directory for intermediate files:
    os.makedirs(aux_files, exist_ok=True)
    options.dimacs_out = os.path.join(aux_files, "out.dimacs")
    options.solver_out = os.path.join(aux_files, "out.txt")
    return options


# Returns a more optimal circuit if found or returns the original circuit:
def clifford_optimization(
    circuit,
    solver,
    time,
    minimization,
    verbose,
    coupling_graph,
    gate_ordering,
    simple_path_restrictions,
    cycle_bound,
    search_strategy,
    qubit_permute,
    intermediate_files_path,
    check,
    bound_value=None,
):
    # Hardcoding arguments not used by API:
    encoding = "simpleaux"
    nthreads = 1
    platform = None
    plan_length = None
    cardinality = 1

    # if coupling graph is not None, we set platform to custom:
    if coupling_graph is not None:
        platform = "custom"
    if platform is not None or coupling_graph is not None:
        assert (
            qubit_permute == False
        ), "qubit permutation is not supported with coupling graph"
    # By default, we set timed_out as false.:
    timed_out = False
    options = set_options(
        encoding,
        solver,
        nthreads,
        time,
        minimization,
        verbose,
        platform,
        coupling_graph,
        plan_length,
        search_strategy,
        qubit_permute,
        gate_ordering,
        simple_path_restrictions,
        cycle_bound,
        intermediate_files_path,
        check,
        cardinality,
    )
    # we give the complete clifford matrix, we only next destabilizer X matrix for cnot synthesis:
    matrix = Clifford(circuit)
    num_qubits = len(circuit.qubits)

    if minimization == "cx-count":
        bound = compute_bound(circuit, "cx-count", qubit_permute)
        if verbose > 1:
            print("Original number of CNOTs : ", bound)
    elif minimization == "cx-depth":
        bound = compute_bound(circuit, "cx-depth", qubit_permute)
        if verbose > 1:
            print("Original circuit CNOT depth : ", bound)
    else:
        assert (
            minimization == "bounded_cx-depth_local_cx-count"
            or minimization == "bounded_cx-count_local_cx-depth"
        ), ("Unknown minimization metric: " + minimization)
        # the original circuit is a solution if it is compatible and satisfies the bound (bound_value):
        original_is_solution = coupling_graph is None or is_compatible_with_coupling_graph(circuit, coupling_graph)
        if minimization == "bounded_cx-depth_local_cx-count":
            original_is_solution = original_is_solution and compute_bound(circuit, "cx-depth", qubit_permute) <= bound_value
            if original_is_solution:
                # the bound here is on cx-count, we do not optimize cx-depth:
                bound = compute_bound(circuit, "cx-count", qubit_permute)
            else:
                # at most n/2 CNOTs fit in each of the bound_value layers:
                bound = bound_value * (num_qubits // 2) + 1
            if verbose > 1:
                print("Original circuit CNOT count (for local optimization) : ", bound)
        else:
            assert minimization == "bounded_cx-count_local_cx-depth"
            original_is_solution = original_is_solution and compute_bound(circuit, "cx-count", qubit_permute) <= bound_value
            if original_is_solution:
                # the bound here is on cx-depth, we do not optimize cx-count:
                bound = compute_bound(circuit, "cx-depth", qubit_permute)
            else:
                # the cx-depth is at most the cx-count:
                bound = bound_value + 1
            # we fix local cx-count:
            options.local_cxcount_bound = bound_value
        # we set the optimal search to backward "b":
        options.search_strategy = "backward"
        options.gate_ordering = False

    # initializing optimal circuit with original circuit:
    opt_circuit = circuit
    if minimization.startswith("bounded") and not original_is_solution:
        opt_circuit = None
    if verbose > 1:
        print("Original Circuit:")
        print(circuit)
    start_time = clock.perf_counter()
    # forward search:
    if options.search_strategy == "forward":
        for cur_plan_length in range(bound):
            # update plan length:
            options.plan_length = cur_plan_length
            _, cur_opt_circuit, timed_out = clifford_synth_main(
                matrix, options, num_qubits
            )
            # we stop if solution is found:
            if cur_opt_circuit != None:
                if verbose > 0:
                    print("Optimal solution found")
                opt_circuit = cur_opt_circuit
                break
            elif timed_out:
                if verbose > 1:
                    print("Timed out, search stopped")
                break
    elif options.search_strategy == "unbounded-forward":
        cur_plan_length = 0
        while 1:
            # update plan length:
            options.plan_length = cur_plan_length
            _, cur_opt_circuit, timed_out = clifford_synth_main(
                matrix, options, num_qubits
            )
            # we stop if solution is found:
            if cur_opt_circuit != None:
                if verbose > 0:
                    print("Optimal solution found")
                opt_circuit = cur_opt_circuit
                break
            elif timed_out:
                if verbose > 1:
                    print("Timed out, search stopped")
                break
            else:
                # else we increase the plan length:
                cur_plan_length += 1
    # backward search:
    elif options.search_strategy == "backward":
        while bound > 0:
            # update plan length:
            if minimization == "bounded_cx-depth_local_cx-count":
                # we date local CNOT bound:
                options.local_cxcount_bound = bound - 1
                # at most bound - 1 CNOTs fit in bound - 1 layers, within the fixed depth bound:
                options.plan_length = min(bound_value, bound - 1)
                if verbose > 1:
                    print("Local CNOT count bound: ", options.local_cxcount_bound)
            else:
                options.plan_length = bound - 1
            _, cur_opt_circuit, timed_out = clifford_synth_main(
                matrix, options, num_qubits
            )
            # we stop if no solution is found:
            if timed_out:
                if verbose > 1:
                    print("Timed out, search stopped")
                break
            elif not cur_opt_circuit:
                if verbose > 0:
                    print("Optimal solution found")
                break
            else:
                # the bound on the bound metric stays fixed, so the result is optimal within it:
                if minimization == "bounded_cx-depth_local_cx-count":
                    bound = compute_bound(cur_opt_circuit, "cx-count", qubit_permute)
                elif minimization == "bounded_cx-count_local_cx-depth":
                    bound = compute_bound(cur_opt_circuit, "cx-depth", qubit_permute)
                else:
                    bound = compute_bound(cur_opt_circuit, minimization, qubit_permute)
                opt_circuit = cur_opt_circuit
    else:
        # running for a specific plan length:
        assert options.search_strategy == None and options.plan_length != None
        _, cur_opt_circuit, timed_out = clifford_synth_main(matrix, options, num_qubits)
        opt_circuit = cur_opt_circuit
    total_time = clock.perf_counter() - start_time
    if options.verbose > 0:
        print(f"Time taken: {total_time}")
    # if opt circuit in not None, then we compute costs and check equivalence:
    if opt_circuit is None:
        return MappingResult(circuit=circuit, timed_out=timed_out, no_plan_found=True)
    if options.verbose > 1:
        print(opt_circuit)
    if options.check:
        equivalence_check(circuit, opt_circuit, None, options)

    final_mapping = { i:i for i in range(circuit.num_qubits) }
    if qubit_permute:
        opt_circuit, final_mapping = remove_zero_cost_swaps(opt_circuit, opt_circuit.num_qubits)
    result = MappingResult(circuit=opt_circuit, timed_out=timed_out, final_mapping=final_mapping)
    return result


# Optimize clifford circuit given a qasm file:
# Returns a more optimal circuit if found or returns the original circuit:
def clifford_optimization_from_file(
    circuit_in,
    encoding="simpleaux",
    solver="pysat-cd",
    nthreads=1,
    time=1800,
    minimization="cx-count",
    verbose=0,
    platform=None,
    coupling_graph=None,
    plan_length=None,
    gate_ordering=None,
    simple_path_restrictions=None,
    cycle_bound=3,
    search_strategy="forward",
    qubit_permute=False,
    intermediate_files_path="intermediate_files",
    check=0,
):
    circuit = QuantumCircuit.from_qasm_file(circuit_in)
    if not coupling_graph_check(circuit, coupling_graph):
        print("Circuit CNOT gates don't satisfy the coupling graph restrictions")
        print("(Hint: use 'q-synth layout' first)")
        exit(-1)
    return clifford_optimization(
        circuit=circuit,
        encoding=encoding,
        solver=solver,
        nthreads=nthreads,
        time=time,
        minimization=minimization,
        verbose=verbose,
        coupling_graph=coupling_graph,
        plan_length=plan_length,
        search_strategy=search_strategy,
        qubit_permute=qubit_permute,
        gate_ordering=gate_ordering,
        simple_path_restrictions=simple_path_restrictions,
        cycle_bound=cycle_bound,
        intermediate_files_path=intermediate_files_path,
        check=check,
    )
