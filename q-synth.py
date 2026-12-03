#! /usr/bin/env python3

# (C) CC-BY Irfansha Shaik, Jaco van de Pol, Aarhus University, 2023, 2024, 2025, 2026

import argparse
import datetime
import subprocess
import textwrap
from typing import Optional
from qiskit import QuantumCircuit, qasm2
from qiskit import qasm3 # Change to allow qasm3 imports

from qsynth import get_coupling_graph, LayoutSynthesizer, CnotSynthesizer, PeepholeSynthesizer, CnotRzSynthesizer, \
    CliffordSynthesizer, ExtendedMappingResult, is_equivalent, is_compatible_with_coupling_graph
from qsynth.Utilities.coupling_graph import CouplingGraph
from qsynth.Utilities.result import MappingResult
from qsynth.Utilities.gate_sets import is_clifford_circuit, is_cnot_circuit, is_cnot_rz_cz_circuit
from qsynth.Synthesizers.configs.layout_synthesis_config import LAYOUT_MODELS, LAYOUT_SOLVERS
from qsynth.Synthesizers.subarchitecture_synthesizer import SubarchitectureSynthesizer
from qsynth.Wrappers.register_support import RegisterSupport


def configure_layout_parser(layout_parser):
    layout_parser.add_argument(
        "-p",
        "--platform",
        help=textwrap.dedent(
            """\
                               Either provider name:
                                 tenerife  = FakeTenerife/IBM QX2, 5 qubit
                                 melbourne = FakeMelbourne, 14 qubit (default)
                                 tokyo     = FakeTokyo, 20 qubit
                               Or generated platforms:
                                 rigetti-{8,12,14,16} = various subgraphs of the rigetti platform
                                 sycamore  = google sycamore platform with grid like topology - 54 qubits
                                 line-<n>  = linear platform of <n> qubits (good for testing use of ancilla qubits)
                                 cycle-<n> = cycle of <n> qubits (good for testing use of ancilla qubits)
                                 star-<n>  = center qubit + <n>-legged star (need swaps before first cnot)
                                 grid-<n>  = <n> x <n> grid (standard platforms for experiments)
                                 test      = test platform (can be anything for experimentation)
                               """
        ),
        default="melbourne",
    )
    layout_parser.add_argument(
        "-om",
        "--metric",
        help=textwrap.dedent(
            """\
                               The optimization metric. The output circuit is optimal for this metric:
                                 cx-count = number of CNOT gates (default)
                                 cx-depth = depth of CNOT gates
                                 depth    = total circuit depth"""
        ),
        default="cx-count",
        choices=("cx-count", "cx-depth", "depth"),
    )
    layout_parser.add_argument(
        "-sm",
        "--secondary_metric",
        help=textwrap.dedent(
            """\
                               If provided, a second optimization run optimizes this metric while bounding the
                               optimal value of the primary metric. Note that 'depth' and 'cx-depth' cannot be
                               combined as primary/secondary metrics. Defaults to None. Options are:
                                 cx-count = number of CNOT gates
                                 cx-depth = depth of CNOT gates"""
        ),
        default=None,
        choices=("cx-count", "cx-depth"),
    )
    layout_parser.add_argument(
        "--parallel_swaps",
        help=textwrap.dedent(
            """\
                               Apply parallel swaps optimizing swap makespan, instead of sequential swaps optimizing
                               swap count. Only compatible with --metric=cx-count, --model=sat,
                               --search_strategy=forward and without --allow_bridges (*)"""
        ),
        action="store_true",
    )
    layout_parser.add_argument(
        "-sub",
        "--subarchitectures",
        help="Map the circuit on maximal subarchitectures and keep the best result (*)",
        action="store_true",
    )
    layout_parser.add_argument(
        "-na",
        "--num_ancillary_qubits",
        type=int,
        help=textwrap.dedent(
            """\
                               Number of ancillary qubits allowed, in addition to the qubits used by the input circuit:
                                 0  = no ancillary qubits (default) (*)
                                 -1 = unrestricted
                                 N  = N ancillary qubits, requires --subarchitectures (*)
                               With --subarchitectures, the subarchitectures have the size of the circuit plus this
                               number. If unrestricted, or if this exceeds the platform size, the full architecture
                               is used"""
        ),
        default=0,
    )
    layout_parser.add_argument(
        "--search_strategy",
        help=textwrap.dedent(
            """\
                               The search strategy to use:
                                 forward  = forward search (default)
                                 backward = backward search from --swap_upper_bound"""
        ),
        default="forward",
    )
    layout_parser.add_argument(
        "--swap_upper_bound",
        type=int,
        help="Upper bound on the number of swaps for --search_strategy=backward, where it is required",
    )
    layout_parser.add_argument(
        "-rd",
        "--relaxed_dependencies",
        help="Use relaxed dependencies",
        action="store_true",
    )
    layout_parser.add_argument(
        "-c",
        "--cancel_cnots",
        help="Allow CNOT gates to be canceled",
        action="store_true",
    )
    layout_parser.add_argument(
        "--allow_bridges",
        help="Allow bridge gates in the mapped circuit. Requires --model=sat",
        action="store_true",
    )
    layout_parser.add_argument(
        "-m",
        "--model",
        help=textwrap.dedent(
            """\
                               The model to use for solving the optimization problem:
                                 sat      = SAT encoding (default)
                                 planning = the default planning model for the chosen metric
                               For planning-based cx-count optimization, the options are:
                                 local  = local dependencies, grounded model (default for planning)
                                 global = uses global levels to ensure dependencies (with separate initial mapping)
                                 lifted = lifted, non-grounded local model
                               For planning-based (cx-)depth optimization, the options are:
                                 cond_cost_opt = conditional cost-based optimal planning model (default for planning)
                                 cost_opt      = cost-based optimal planning model
                                 lc_incr       = local, clock-incremental planning model"""
        ),
        default="sat",
        choices=sorted(LAYOUT_MODELS),
    )
    layout_parser.add_argument(
        "-s",
        "--solver",
        help=textwrap.dedent(
            """\
                               Either a planner tool combination (with planning models):
                                 fd-bjolp (default), fd-ms, madagascar, etc (1)
                               Or a SAT solver from PySAT (with --model=sat):
                                 cd30 = cadical300 (default), g42 = glucose42, etc (2)"""
        ),
        choices=sorted(LAYOUT_SOLVERS),
        metavar="SOLVER",
    )


def add_bound_arguments(parser, model_note=""):
    parser.add_argument(
        "-bm",
        "--bound_metric",
        help=textwrap.dedent(
            f"""\
                               If provided, the optimization is bounded by this metric: the synthesized circuit has
                               the minimal value of --metric among the circuits whose bound metric is at most
                               --bound_value.{model_note} Defaults to None. Options are:
                                 cx-count = number of CNOT gates
                                 cx-depth = depth of CNOT gates"""
        ),
        default=None,
        choices=("cx-count", "cx-depth"),
    )
    parser.add_argument(
        "-bv",
        "--bound_value",
        type=int,
        help=textwrap.dedent(
            """\
                               Upper bound on the bound metric in the synthesized circuit. SWAP gates count as 3 CNOTs.
                               Requires --bound_metric. Not supported when the input circuit is optimized by peephole
                               synthesis. Defaults to None (the value of the bound metric in the input circuit)."""
        ),
        default=None,
    )


def add_output_qubit_permute_argument(parser):
    parser.add_argument(
        "-q",
        "--output_qubit_permute",
        help="Allow a final qubit permutation in the output circuit",
        action="store_true",
    )


def add_peephole_arguments(parser):
    parser.add_argument(
        "-a",
        "--allow_ancillary_qubits",
        help=textwrap.dedent(
            """\
                               Peephole synthesis only: allow ancillary qubits. Otherwise, the circuit and coupling
                               graph are projected to the qubits used in the input circuit. Allowing them may give
                               longer solving time but better solutions"""
        ),
        action="store_true",
    )
    parser.add_argument(
        "-rd",
        "--relaxed_dependencies",
        help=textwrap.dedent(
            """\
                               Peephole synthesis only: allow commuting gates to be reordered when slicing the
                               circuit, which may give larger slices and better solutions"""
        ),
        action="store_true",
    )


def configure_cnot_parser(cnot_parser):
    cnot_parser.add_argument(
        "-om",
        "--metric",
        help=textwrap.dedent(
            """\
                               The optimization metric:
                                 cx-depth = depth of CNOT gates (default)
                                 cx-count = number of CNOT gates"""
        ),
        default="cx-depth",
        choices=("cx-depth", "cx-count"),
    )
    add_bound_arguments(cnot_parser, model_note=" Requires --model=sat.")
    add_output_qubit_permute_argument(cnot_parser)
    cnot_parser.add_argument(
        "--search_strategy",
        help=textwrap.dedent(
            """\
                               The optimization strategy to use:
                                 forward  = forward search (default)
                                 backward = backward search
                               Or a reachability-based strategy (with --model=sat):
                                 k-step, inc, going-up, going-down, binary, maxsat"""
        ),
        default="forward",
    )
    cnot_parser.add_argument(
        "-m",
        "--model",
        help=textwrap.dedent(
            """\
                               The model to use for optimization:
                                 planning = only for cx-count, without qubit permutation or bound metric
                                 qbf      = without qubit permutation or bound metric
                                 sat      = works with all combinations (default)"""
        ),
        default="sat",
        choices=("planning", "qbf", "sat"),
    )
    cnot_parser.add_argument(
        "-s",
        "--solver",
        help=textwrap.dedent(
            """\
                               Either a SAT solver (with --model=sat):
                                 cd30           = PySAT with CaDiCaL 3.0.0 backend (default)
                                 [pysat solver] = any other PySAT solver name
                               Or a planner (with --model=planning):
                                 fd-ms          = FastDownward with merge-and-shrink (default)
                                 lama           = LAMA
                                 madagascar     = Madagascar (M) (sequential, optimal)
                               Or a QBF solver (with --model=qbf):
                                 caqe           = CAQE solver with Bloqqer preprocessor (default)"""
        ),
    )
    add_peephole_arguments(cnot_parser)


def configure_cnot_rz_parser(cnot_rz_parser):
    cnot_rz_parser.add_argument(
        "-om",
        "--metric",
        help=textwrap.dedent(
            """\
                               The optimization metric:
                                 cx-depth = depth of CNOT gates (default)
                                 cx-count = number of CNOT gates"""
        ),
        default="cx-depth",
        choices=("cx-depth", "cx-count"),
    )
    add_bound_arguments(cnot_rz_parser)
    add_output_qubit_permute_argument(cnot_rz_parser)
    cnot_rz_parser.add_argument(
        "--search_strategy",
        help=textwrap.dedent(
            """\
                               The optimization strategy to use:
                                 forward  = forward search (default)
                                 backward = backward search
                                 binary   = binary search
                                 maxsat   = using the RC2 MaxSAT algorithm from PySAT"""
        ),
        default="forward",
    )
    cnot_rz_parser.add_argument(
        "-s",
        "--solver",
        help="The PySAT solver to use for optimization: cd30 (default) or any other PySAT solver name",
        default="cd30",
    )
    add_peephole_arguments(cnot_rz_parser)


def configure_clifford_parser(clifford_parser):
    clifford_parser.add_argument(
        "-om",
        "--metric",
        help=textwrap.dedent(
            """\
                               The optimization metric. For --model=sat:
                                 cx-depth          = depth of CNOT gates (default)
                                 cx-count          = number of CNOT gates
                               For --model=planning:
                                 cx-count          = number of CNOT gates
                                 cx-count_1q-count = number of 1-qubit gates, while guaranteeing the optimal
                                                     number of CNOT gates"""
        ),
        default="cx-depth",
        choices=("cx-depth", "cx-count", "cx-count_1q-count"),
    )
    add_bound_arguments(clifford_parser, model_note=" Requires --model=sat.")
    add_output_qubit_permute_argument(clifford_parser)
    clifford_parser.add_argument(
        "--postprocess_1q_gates",
        help=textwrap.dedent(
            """\
                               Post-processing mode for 1-qubit gates:
                                 greedy = rewrite rules, linear time (default)
                                 rigid  = planning-based with fixed CNOT structure, uses the remaining time
                                 none   = no post-processing"""
        ),
        choices=("greedy", "rigid", "none"),
        default="greedy",
    )
    clifford_parser.add_argument(
        "-nog",
        "--no_gate_ordering",
        help=textwrap.dedent(
            """\
                               Do not fix the parallel gate ordering. SAT-only. Gate ordering is not compatible with
                               --search_strategy=backward"""
        ),
        action="store_true",
    )
    clifford_parser.add_argument(
        "-r",
        "--simple_path_restrictions",
        help="Allow only simple paths across layers. SAT-only",
        action="store_true",
    )
    clifford_parser.add_argument(
        "--cycle_bound",
        type=int,
        help="Number of layers to break cycles with simple path restrictions. SAT-only. Defaults to 3",
        default=3,
    )
    clifford_parser.add_argument(
        "--search_strategy",
        help=textwrap.dedent(
            """\
                               The optimization strategy to use. SAT-only:
                                 forward  = forward search (default)
                                 backward = backward search"""
        ),
        default="forward",
    )
    clifford_parser.add_argument(
        "-m",
        "--model",
        help="The optimization model to use: sat (default) or planning",
        default="sat",
        choices=("sat", "planning"),
    )
    clifford_parser.add_argument(
        "-s",
        "--solver",
        help=textwrap.dedent(
            """\
                               Either a SAT solver (with --model=sat):
                                 cd30           = PySAT with CaDiCaL 3.0.0 backend (default)
                                 [pysat solver] = any other PySAT solver name
                               Or a planner (with --model=planning):
                                 fd-ms (default), lama, scorpion, symk or madagascar"""
        ),
    )
    # clifford_parser.add_argument(
    #    "--nthreads",
    #    type=int,
    #    help="number of threads for parallel sat solvers, default 4",
    #    default=4,
    # )
    # clifford_parser.add_argument(
    #    "--mallob_solver_string",
    #    help="solver sequence for mallob, default 'k+(ck)*'",
    #    default="k+(ck)*",
    # )
    add_peephole_arguments(clifford_parser)


def make_common_parsers():
    io_parser = argparse.ArgumentParser(add_help=False)
    io_parser.add_argument(
        "circuit_in",
        help="input file: logical quantum circuit",
        metavar="INPUT.qasm",
        nargs="?",
    )
    io_parser.add_argument(
        "circuit_out",
        help="output file: mapped quantum circuit (default None - no output)",
        nargs="?",
        metavar="OUTPUT.qasm",
    )
    io_parser.add_argument("--qasm3", help="Use OpenQASM3 import", action="store_true")

    platform_parser = argparse.ArgumentParser(add_help=False)
    platform_parser.add_argument(
        "-p",
        "--platform",
        help=textwrap.dedent(
            """\
                               Either provider name:
                                 tenerife  = FakeTenerife/IBM QX2, 5 qubit
                                 melbourne = FakeMelbourne, 14 qubit
                                 tokyo     = FakeTokyo, 20 qubit
                               Or generated platforms:
                                 rigetti-{8,12,14,16} = various subgraphs of the rigetti platform
                                 sycamore   = google sycamore platform with grid like topology - 54 qubits
                                 star-{3,7} = test with 3/7-legged star topology (need swaps before first cnot)
                                 cycle-5    = cycle of 5 qubits (good for testing use of ancilla qubits)
                                 grid-{4,5,6,7,8}  = nxn grid (standard platforms for experiments)
                                 test       = test platform (can be anything for experimentation)
                               If none provided, there are no connectivity restrictions (default = None)
                               """
        ),
        default=None,
    )

    run_parser = argparse.ArgumentParser(add_help=False)
    run_parser.add_argument(
        "-v",
        "--verbose",
        type=int,
        help="Verbosity [-1/0/1/2/3]: -1=silent, 0=status (default), 1=visual, 2=extended, 3=debug",
        default=0,
        choices=(-1, 0, 1, 2, 3),
    )
    run_parser.add_argument(
        "-t",
        "--timeout",
        type=int,
        help="The maximum time in seconds allowed for the synthesis. Defaults to 600 seconds",
        default=600,
    )
    run_parser.add_argument(
        "-ifp",
        "--intermediate_files_path",
        help="The path in which to place intermediate files (default ./intermediate_files)",
        default="./intermediate_files",
        metavar="DIR",
    )
    run_parser.add_argument("--check", help="Check correctness (equivalence, connectivity)", action="store_true")

    return io_parser, platform_parser, run_parser


def run_cnot_metric_synthesizer(synthesizer, do_peephole, circuit_in, coupling_graph, args, parser):
    """
    Runs the CNOT, CNOT+Rz or Clifford synthesizer on the input circuit. If the circuit contains gates that the
    synthesizer does not support (do_peephole), the synthesizer is instead applied to slices of the circuit by
    peephole synthesis.
    """


    if not do_peephole:
        return RegisterSupport(synthesizer).run(
            circuit=circuit_in,
            coupling_graph=coupling_graph,
            timeout=args.timeout,
            bound_value=args.bound_value
        )

    if args.bound_value is not None: parser.error("--bound_value is not supported with peephole synthesis.")

    peephole_synthesizer = PeepholeSynthesizer(
        synthesizer,
        allow_ancillary_qubits=args.allow_ancillary_qubits,
        relaxed_dependencies=args.relaxed_dependencies,
        verbose=args.verbose
    )

    return RegisterSupport(peephole_synthesizer).run(
        circuit=circuit_in,
        coupling_graph=coupling_graph,
        timeout=args.timeout
    )


def check_correctness(
        org_circuit: QuantumCircuit,
        result: MappingResult | ExtendedMappingResult,
        coupling_graph: Optional[CouplingGraph],
        verbose: int
):
    """
    Convenience wrapper for calling is_equivalent and is_compatible_with_coupling_graph.
    Raises if any of these calls return False.
    """
    if not is_compatible_with_coupling_graph(result.circuit, coupling_graph):
        raise ValueError("The optimized circuit is not compatible with the coupling graph. Likely a timeout occurred "
                         "during optimization and the original circuit was returned.")
    if not is_equivalent(org_circuit, result):
        raise AssertionError("Optimized circuit is not equivalent to original circuit")
    if verbose > 0:
        print("Equivalence check and coupling graph check passed.")


if __name__ == "__main__":
    version = "Version 6.0.beta"
    text = f"Q-Synth - Optimal Quantum-Circuit Synthesis ({version})"
    parser = argparse.ArgumentParser(
        description=text,
        formatter_class=argparse.RawTextHelpFormatter,
        epilog=textwrap.dedent(
            """\
                                Use 'q-synth.py layout -h'    for detailed help on Quantum Layout Synthesis
                                Use 'q-synth.py cnot -h'      for detailed help on CNOT Synthesis and Peephole Optimization
                                Use 'q-synth.py cnot_rz -h'   for detailed help on CNOT+Rz Synthesis and Peephole Optimization
                                Use 'q-synth.py clifford -h'  for detailed help on Clifford Synthesis and Peephole Optimization
            """
        ),
    )
    parser.add_argument("--version", help="show program version", action="store_true")
    sub_parsers = parser.add_subparsers(
        help="Available Synthesis subcommands", dest="subparser_name"
    )

    common_io_parser, common_platform_parser, common_run_parser = make_common_parsers()

    layout_subparser = sub_parsers.add_parser(
        "layout",
        parents=[common_io_parser, common_run_parser],
        help="Quantum Layout Synthesis",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog=textwrap.dedent(
            """\
                                (*) using these options may result in sub-optimal results
                                (1) Other supported planners: fd-lmcut, fdss-sat (*), fdss-opt (*), fdss-opt-2 (*)
                                (2) See for PySat solvers: https://pysathq.github.io/docs/html/api/solvers.html#pysat.solvers.SolverNames
            """
        ),
    )
    configure_layout_parser(layout_subparser)

    # CNOT synthesis with Peephole optimization:
    cnot_subparser = sub_parsers.add_parser(
        "cnot",
        parents=[common_io_parser, common_platform_parser, common_run_parser],
        help="CNOT synthesis, with automatic peephole optimization for other input gates",
        description=textwrap.dedent(
            """\
                                CNOT synthesis. If the input circuit has gates outside the CNOT gate set
                                (cx, swap), peephole optimization is applied automatically to its CNOT slices."""
        ),
        formatter_class=argparse.RawTextHelpFormatter,
    )
    configure_cnot_parser(cnot_subparser)

    # CNOT+Rz synthesis with Peephole optimization:
    cnot_rz_subparser = sub_parsers.add_parser(
        "cnot_rz",
        parents=[common_io_parser, common_platform_parser, common_run_parser],
        help="CNOT+Rz synthesis, with automatic peephole optimization for other input gates",
        description=textwrap.dedent(
            """\
                                CNOT+Rz synthesis. If the input circuit has gates outside the CNOT+Rz gate set
                                (cx, swap, rz, z, s, sdg, t, tdg), peephole optimization is applied automatically
                                to its CNOT+Rz slices."""
        ),
        formatter_class=argparse.RawTextHelpFormatter,
    )
    configure_cnot_rz_parser(cnot_rz_subparser)

    # Clifford synthesis:
    clifford_subparser = sub_parsers.add_parser(
        "clifford",
        parents=[common_io_parser, common_platform_parser, common_run_parser],
        help="Clifford synthesis, with automatic peephole optimization for other input gates",
        description=textwrap.dedent(
            """\
                                Clifford synthesis. If the input circuit has gates outside the Clifford gate set
                                (see Tutorials/README_CLI_clifford.md), peephole optimization is applied automatically
                                to its Clifford slices."""
        ),
        formatter_class=argparse.RawTextHelpFormatter,
    )
    configure_clifford_parser(clifford_subparser)

    args = parser.parse_args()

    if getattr(args, "bound_value", None) is not None and args.bound_metric is None:
        parser.error("--bound_value requires --bound_metric.")

    if getattr(args, "num_ancillary_qubits", 0) > 0 and not args.subarchitectures:
        parser.error("A positive --num_ancillary_qubits requires --subarchitectures.")

    #  print(args)

    try:
        git_label = subprocess.check_output(
            ["git", "describe", "--always"], text=True
        ).strip()
    except subprocess.CalledProcessError:
        git_label = "Not under git"

    if args.version:
        print(
            "Q-Synth - Optimal Quantum Layout Synthesis, and CNOT, CNOT+Rz and Clifford resynthesis"
        )
        print("(c) Irfansha Shaik, Jaco van de Pol, Aarhus, 2023, 2024, 2025, 2026")
        print(version)
        print("Git commit hash: " + git_label)
        exit(0)

    # The subcommand is only optional for --version
    if args.subparser_name is None:
        parser.error("a subcommand is required: layout, cnot, cnot_rz or clifford")

    if args.verbose > -1:
        print(
            "Q-Synth - Optimal Quantum Layout Synthesis, and CNOT, CNOT+Rz and Clifford resynthesis"
        )
        print(f"{version}, git commit hash: " + git_label)
        print("arguments:")
        for key, val in vars(args).items():
            print(f"\t{key:26}{val}")
        print("Start time: " + str(datetime.datetime.now()))

    # Make sure that input circuit is specified
    if not args.circuit_in:
        print("Error: Input file not specified.")
        exit(1)

    try:
        # Read the input file and convert it into a quantum circuit using Qiskit
        if args.qasm3:
            circuit_in = qasm3.load(args.circuit_in)
        else:
            circuit_in = QuantumCircuit.from_qasm_file(args.circuit_in)

        coupling_graph = None
        if args.platform:
            coupling_graph = get_coupling_graph(args.platform)

        if args.subparser_name == "layout":
            print("Layout Synthesis")

            synthesizer = LayoutSynthesizer(metric=args.metric,
                                            secondary_metric=args.secondary_metric, parallel_swaps=args.parallel_swaps,
                                            allow_ancillary_qubits=args.num_ancillary_qubits != 0,
                                            search_strategy=args.search_strategy,
                                            swap_upper_bound=args.swap_upper_bound,
                                            relaxed_dependencies=args.relaxed_dependencies,
                                            cancel_cnots=args.cancel_cnots,
                                            allow_bridges=args.allow_bridges, model=args.model, solver=args.solver,
                                            intermediate_files_path=args.intermediate_files_path,
                                            verbose=args.verbose - 1 if args.subarchitectures else args.verbose)

            if args.subarchitectures:
                print("Using subarchitectures")
                synthesizer = SubarchitectureSynthesizer(synthesizer, num_ancillary_qubits=args.num_ancillary_qubits,
                                                         verbose=args.verbose)

            result = synthesizer.run(circuit=circuit_in, coupling_graph=coupling_graph, timeout=args.timeout)

        elif args.subparser_name == "cnot":
            print("CNOT Synthesis")
            do_peephole = not is_cnot_circuit(circuit_in)
            synthesizer = CnotSynthesizer(metric=args.metric, bound_metric=args.bound_metric,
                                          output_qubit_permute=args.output_qubit_permute,
                                          search_strategy=args.search_strategy,
                                          model=args.model,
                                          solver=args.solver,
                                          intermediate_files_path=args.intermediate_files_path,
                                          # Make verbosity of synthesizer one less to avoid duplicate information during normal run
                                          verbose=args.verbose - 1 if do_peephole else args.verbose)
            result = run_cnot_metric_synthesizer(synthesizer, do_peephole, circuit_in, coupling_graph, args, parser)

        elif args.subparser_name == "cnot_rz":
            print("CNOT+Rz Synthesis")
            do_peephole = not is_cnot_rz_cz_circuit(circuit_in)
            synthesizer = CnotRzSynthesizer(metric=args.metric, bound_metric=args.bound_metric,
                                            output_qubit_permute=args.output_qubit_permute,
                                            search_strategy=args.search_strategy,
                                            solver=args.solver,
                                            intermediate_files_path=args.intermediate_files_path,
                                            verbose=args.verbose - 1 if do_peephole else args.verbose)
            result = run_cnot_metric_synthesizer(synthesizer, do_peephole, circuit_in, coupling_graph, args, parser)
        else:
            assert args.subparser_name == "clifford"
            print("Clifford Synthesis")
            do_peephole = not is_clifford_circuit(circuit_in)
            synthesizer = CliffordSynthesizer(metric=args.metric, bound_metric=args.bound_metric,
                                              output_qubit_permute=args.output_qubit_permute,
                                              postprocess_1q_gates=None if args.postprocess_1q_gates == "none" else args.postprocess_1q_gates,
                                              gate_ordering=not args.no_gate_ordering,
                                              simple_path_restrictions=args.simple_path_restrictions,
                                              cycle_bound=args.cycle_bound, search_strategy=args.search_strategy,
                                              model=args.model, solver=args.solver,
                                              intermediate_files_path=args.intermediate_files_path,
                                              verbose=args.verbose - 1 if do_peephole else args.verbose)
            result = run_cnot_metric_synthesizer(synthesizer, do_peephole, circuit_in, coupling_graph, args, parser)

        if args.check:
            check_correctness(circuit_in, result, coupling_graph, verbose=args.verbose)
            print("Correctness check passed.")

        if args.circuit_out:
            qasm2.dump(result.circuit, args.circuit_out)

    except Exception as e:
        print(f"Q-Synth exited with error:")
        print(e)
        exit(1)
