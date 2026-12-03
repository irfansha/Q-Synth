# Layout Synthesis via Command Line Interface

For choosing Layout Synthesis use the subcommand 'layout'.
For help, use the following command:

    ./q-synth.py layout --help

For Layout Synthesis, this tool takes a quantum circuit in OPENQASM 2.0 format and the coupling graph of a physical quantum platform.
The output is an optimal mapping of the circuit onto the platform, preserving the gates and their dependencies,
respecting the coupling graph, and minimizing the number of SWAP operations (with or without using ancillary qubits).
We also support ancillary qubits, bridges instead of SWAPS, and relaxed dependencies based on gate commutation rules.
We employ two main approaches, classical planning (v1.0) and SAT-solver based parallel plans (v2.0).

## Installation:

For detailed instructions on installation, see the [Installation Instructions](INSTALL_CLI.md).

## Usage

Q-Synth works by transforming a circuit + platform to a classical planning problem (v1.0) or a SAT problem (v2.0), and solving it with an external solver. The solution is translated back to reconstruct the optimally mapped quantum layout.

### Positional argument:

    INPUT.qasm                       input circuit file
    OUTPUT.qasm                      output circuit file: None (d), or output file

### Common Options:

    -p, --platform                   Quantum platform: tenerife, melbourne (d), tokyo and others
    -om, --metric                    Optimization metric: cx-count (d), cx-depth, depth
    -sm, --secondary_metric          Optional secondary metric, bounded by the primary: cx-count, cx-depth
    -sub, --subarchitectures         Map the circuit on maximal subarchitectures and keep the best result (*)
    -na, --num_ancillary_qubits      Number of ancillary qubits allowed: 0=none (d) (*), -1=unrestricted,
                                     N>0 (requires --subarchitectures) (*)
    -rd, --relaxed_dependencies      Use relaxed dependencies instead of strict dependencies
    --allow_bridges                  Allow bridge gates in the mapped circuit. Requires --model=sat

    -t, --timeout                    Solving time limit in seconds: 600 (d)
    -v, --verbose                    Verbosity [-1/0/1/2/3]:
                                       0=status (d), 1=visual, 2=extended, 3=debug, -1=silent
    -ifp, --intermediate_files_path  Location for intermediate files: ./intermediate_files (d)
    --qasm3                          Read the input circuit as OpenQASM 3
    -h, --help                       Help with detailed description of all options

### Classical Planning Options :

    -m, --model                      Model used for the encoding: -m planning
                                     Chooses the default planning model, depending on the metric
                                       count-metric: -m local (d), global, or lifted
                                       depth-metric: -m cond_cost_opt (d), cost_opt, or lc_incr
    -s, --solver                     Planner solvers: fd-bjolp (d), fd-ms, madagascar, and others

### SAT-based Options :

    -m, --model                      Model used for the encoding: -m sat (d)
    -s, --solver                     SAT solvers with --model=sat: cd30 (d), g42, etc (1)
    --search_strategy                forward (d) or backward (requires --swap_upper_bound)
    --swap_upper_bound               Upper bound on the number of swaps for backward search

### Experimental Options :

    -c, --cancel_cnots               Allow CNOT gates to be canceled
    --parallel_swaps                 Apply parallel swaps optimizing swap makespan. Only with --metric cx-count,
                                     -m sat, forward search and no bridges (*)

(d) default option  
(*) using these options might lead to suboptimal results  
(1) See for all supported SAT solvers: [PySat solvers](https://pysathq.github.io/docs/html/api/solvers.html#pysat.solvers.SolverNames)  

### Debug option

    --check                          Check correctness (equivalence, layout restrictions)

## Examples with Classical Planning (v1.0):

Map the Adder circuit on platform Tenerife (bi-directional) with 0 ancillary qubits (the default).
Do this using the local model, with planner FastDownward with Merge-and-Shrink:

    ./q-synth.py layout -m local -p tenerife -s fd-ms -v1 Benchmarks/ICCAD-23/adder.qasm

Ancillary qubits can reduce the number of swaps. To allow them, use `-na -1`:

    ./q-synth.py layout -na -1 -m local -p tenerife -s fd-ms -v1 Benchmarks/ICCAD-23/adder.qasm

Now map circuit barenco_tof_4.qasm to Melbourne, using FastDownward with BJOLP, and write the output to bar4_melbourne.qasm:

    ./q-synth.py layout -m local -p melbourne -s fd-bjolp -v1 Benchmarks/ICCAD-23/barenco_tof_4.qasm bar4_melbourne.qasm

This uses 5 swaps.

## Examples with SAT-based Parallel Plans (v2.0):

Map the 10-qubit vbe-adder circuit on platform 14-qubit Melbourne (bi-directional).
Do this using sat encoding, with sat solver Cadical:

    ./q-synth.py layout -m sat -p melbourne -s cd15 -v1 Benchmarks/SAT-24/Standard/vbe_adder_3.qasm

This used 8 swaps. Using above planning based approaches timeout after 3 hours.
We can now solve the same instance within 5 seconds.

Now map circuit 6-qubit mod5mils_65.qasm to 54-qubit Sycamore platform with swaps+bridges:

    ./q-synth.py layout -m sat -p sycamore -s cd15 -v1 Benchmarks/SAT-24/Standard/mod5mils_65.qasm --allow_bridges

This uses 1 swap and 3 bridges. Let's use relaxed dependencies instead of additional bridges:

    ./q-synth.py layout -m sat -p sycamore -s cd15 -v1 Benchmarks/SAT-24/Standard/mod5mils_65.qasm -rd

This uses only 4 swaps.


## Examples with Sub-architectures (v4.0):

Map the 5-qubit 4gt13_92 circuit on platform 54-qubit Sycamore (bi-directional) optimizing for cx-count.
Do this using sub-architectures allowing 2 ancillary qubits:

    ./q-synth.py layout -m sat -p sycamore -sub -na 2 -s cd19 -v1 Benchmarks/SAT-24/Standard/4gt13_92.qasm --metric cx-count

This uses 10 swaps.

Map the 8-qubit vqe circuit on platform 127-qubit IBM Eagle (bi-directional) optimizing for cx-count.
Do this using sub-architectures with 0 ancillary qubits (the default):

    ./q-synth.py layout -m sat -p eagle -sub -s cd19 -v1 Benchmarks/SAT-24/VQE/vqe_8_1_5_100.qasm --metric cx-count
    
This uses 3 swaps.

## Examples with Depth-Optimal Synthesis (v4.0):


Map the 4-qubit adder circuit on platform 5-qubits Tenerife optimizing for depth.

    ./q-synth.py layout -m sat -p tenerife -s cd19 -v1 Benchmarks/SAT-24/Standard/adder.qasm --metric depth

This gives a circuit with depth 15.

Now let's map this using optimization metric `cx-depth`:

    ./q-synth.py layout -m sat -p tenerife -s cd19 -v1 Benchmarks/SAT-24/Standard/adder.qasm --metric cx-depth

This yields a circuit with cx-depth 10.

One can also optimize for `depth` first, and then `cx-count`:

    ./q-synth.py layout -m sat -p tenerife -s cd19 -v1 Benchmarks/SAT-24/Standard/adder.qasm --metric depth --secondary_metric cx-count
    
Which results in a mapped circuit with depth 15 and 1 swap.

It is also possible to combine depth-optimal synthesis with sub-architectures :

    ./q-synth.py layout -m sat -p sycamore -s cd19 -v1 Benchmarks/SAT-24/Standard/4gt13_92.qasm --metric depth --secondary_metric cx-count -sub -na 2

This will compute the optimal mapping of 5-qubit circuit `4gt13_92` with respect to `depth` then `cx-count` metric on _7-qubit sub-architectures_ of the 54-qubit sycamore architecture.

## Run Experiments:

Use the following bash scripts for running the ICCAD 2023 experiments with Classical Planning:

    cd Scripts/ICCAD-23
    bash run_experiment1_tenerife.sh
    bash run_experiment2_melbourne.sh
    bash run_experiment3_noancillary.sh

Use the following bash scripts for running the SAT-2024 experiments with SAT-based Parallel Plans:

    cd Scripts/SAT-24
    bash run_experiment1_standard.sh
    bash run_experiment2_vqe.sh
    bash run_experiment3_additional_options.sh

## Copyright

(C) CC-BY Irfansha Shaik, Jaco van de Pol, Aarhus University, 2023, 2024, 2025, 2026.
