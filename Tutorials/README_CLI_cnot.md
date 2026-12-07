# CNOT Synthesis in Q-Synth (v3.0) via Command Line Interface

For choosing CNOT (Re)Synthesis use the subcommand `cnot`.
For help, use the following command:

    ./q-synth.py cnot --help

## Strong and Weak Equivalence and Layout Restrictions

Given an input quantum CNOT circuit in OPENQASM 2.0 format, we provide 4 synthesis combinations:
- S   : output is an equivalent optimal CNOT circuit (strong equivalence).
- W   : output is an optimal CNOT circuit equivalent up to a permutation of output qubits (weak equivalence).

If a coupling graph of a physical quantum platform is given as an input:
- S+R : output is an equivalent optimal CNOT circuit respecting the connectivity restrictions.
- W+R : output is an optimal CNOT circuit equivalent up to a permutation of output qubits while respecting the connectivity restrictions.

## Encodings in Planning, SAT and QBF

We employ Classical Planning, SAT and QBF encodings for synthesis.
We provide gate (CNOT count) and depth optimization metrics.
For each solving technique, we list the available synthesis combinations:
- SAT: all 4 combinations, both for gate and depth optimization.
- QBF: S and S+R combinations, both for gate and depth optimization.
- Planning: S and S+R combinations only for gate optimization.

## Peephole Optimization

Peephole optimization is applied automatically, depending on the input circuit, and there is no option to enable or disable it:
- If the input circuit only contains gates from the CNOT gate set (CNOT and SWAP), it is synthesized directly.
- If it contains any other gate, Q-Synth generates the CNOT slices in the given circuit and resynthesizes them for the chosen synthesis combination and optimization metric.

Notes:
- Optimality holds for each slice, and is not guaranteed for the complete circuit.
- W+R combination and `--bound_value` are not available via peephole optimization.
- The peephole options `--allow_ancillary_qubits` and `--relaxed_dependencies` have no effect when the circuit is synthesized directly.

## Installation

For detailed instructions on installation, see the [Installation Instructions](INSTALL_CLI.md).

## Usage

Q-Synth works by transforming each CNOT sub-circuit in a planning, SAT, or QBF instance, and solving it with an external solver.
The solution is translated back to reconstruct the corresponding optimal CNOT sub-circuit.

### Positional argument:

    INPUT.qasm                       input circuit file
    OUTPUT.qasm                      output circuit file: None (d)

### Choosing synthesis combination:

    -q, --output_qubit_permute       Allow a final qubit permutation in the output circuit
    -p, --platform                   Quantum platform: tenerife, melbourne, tokyo and others; None (d)

### Choosing solving technique and solvers:

    -m, --model                      Encoding to use: planning, sat (d), qbf
    -s, --solver                     Solvers to use:
                                       for planning : fd-ms (d), lama, madagascar
                                       for sat      : cd30 (d) or any other PySAT solver
                                       for qbf      : caqe (d)
    --search_strategy                forward (d), backward, or (with sat) k-step, inc, going-up, going-down, binary, maxsat

### Optimization metric:

    -om, --metric                    Optimization metric for CNOT synthesis:
                                       cx-depth = depth of CNOT gates (default)
                                       cx-count = number of CNOT gates
    -bm, --bound_metric              Optional metric that may not increase (only with sat): cx-count, cx-depth
    -bv, --bound_value               Upper bound on the bound metric (default: its value in the input circuit)

### Peephole options:

    -a, --allow_ancillary_qubits     Allow ancillary qubits (by default, slices only use the qubits used in the input circuit)
    -rd, --relaxed_dependencies      Allow commuting gates to be reordered when slicing

### Other options:

    -t, --timeout                    Solving time limit in seconds: 600 (d)
    -v, --verbose                    Verbosity [-1/0/1/2/3]:
                                       0=status (d), 1=visual, 2=extended, 3=debug, -1=silent
    -h, --help                       Help with detailed description of all options
    -ifp, --intermediate_files_path  Location for intermediate files: ./intermediate_files (d)
    --qasm3                          Read the input circuit as OpenQASM 3


### Debug option

    --check                          Check correctness (equivalence, connectivity constraints)

## Examples for S synthesis:

Resynthesize the example from ECAI-2024 paper, a 4-qubit CNOT circuit with 6 CNOT gates, minimizing gate count.
Do this using the planning model, with planner FastDownward with Merge-and-Shrink:

    ./q-synth.py cnot -m planning -s fd-ms --metric cx-count -v 1 Benchmarks/Examples/ecai24.qasm output.qasm

Our 6 CNOT circuit is replaced with an optimized circuit with only 3 CNOT gates. The optimized circuit is returned as output.qasm file.

To minimize depth of the circuit instead of gate count.
Instead of planning, we use the default sat solver CaDiCaL using the following command:

    ./q-synth.py cnot -m sat --metric cx-depth -v 1 Benchmarks/Examples/ecai24.qasm

From original depth of 6, the optimized circuit depth reduced to only 3.

Instead of a CNOT circuit, resynthesize a 5-qubit barenco_tof_3.qasm circuit with 52 CNOTs and 28 single qubit gates.
Use the following command to use the qbf solver caqe:

    ./q-synth.py cnot -m qbf -s caqe --metric cx-count -v 1 Benchmarks/ECAI-24/tpar-optimized/barenco_tof_3.qasm

Now we have 14 slices with CNOT circuits, and the CNOT gate count is reduced from 52 to 41.

## Examples for W synthesis:

Allowing qubit permutation can result in further gate and depth reduction.
Let us resynthesize the earlier barenco_tof_3.qasm now allowing qubit permutation (using flag `-q`, short for `--output_qubit_permute`).
Since only the sat encoding allows permutation, we use the sat model with the following command:

    ./q-synth.py cnot -m sat --metric cx-count -q -v 1 Benchmarks/ECAI-24/tpar-optimized/barenco_tof_3.qasm

Instead of 41 CNOT gates from S synthesis, the final CNOT count is only 26.

## Examples for S+R synthesis:

With S+R synthesis, we can resynthesize even optimally mapped circuits.
For demonstration, we first W synthesis barenco_tof_3.qasm and optimally map it onto 14-qubit melbourne platform using Q-Synth v2.0.
The optimally mapped barenco_tof_3.qasm circuit is available in the benchmarks folder:

    Benchmarks/ECAI-24/permuted_mapped/barenco_tof_3.qasm

We can resynthesize the circuit while taking layout restrictions (using option `-p melbourne`) into account using the following command:

    ./q-synth.py cnot -m sat --metric cx-count -p melbourne -v 1 Benchmarks/ECAI-24/permuted_mapped/barenco_tof_3.qasm

The total CNOT gates from 44 is further reduced to 39.
One can also optimize the depth while being layout aware similarly.

## Examples for W+R synthesis:

We can only apply W+R synthesis for pure CNOT circuits.
First we map it to some platform of our choice (`-p tenerife`) using layout synthesis:

    ./q-synth.py layout -m sat -p tenerife -v 1 Benchmarks/Examples/ecai24.qasm ecai24_mapped.qasm

Now we can resynthesize it, allowing qubit permutation while respecting the connectivity restrictions:

    ./q-synth.py cnot -m sat --metric cx-count -q -p tenerife -v 1 ecai24_mapped.qasm

The optimized circuit now has 2 CNOTs instead of 6 while respecting the connectivity restrictions.

If we only used S+R synthesis for the same instance:

    ./q-synth.py cnot -m sat --metric cx-count -p tenerife -v 1 ecai24_mapped.qasm

We now need 3 CNOTs instead of 2.

## Run Experiments:

Use the following bash scripts for running the ECAI-2024 experiments:

    cd Scripts/ECAI-24
    bash run_experiment1.sh
    bash run_experiment2.sh


## Copyright

(C) CC-BY Irfansha Shaik, Jaco van de Pol, Aarhus University, 2023, 2024, 2025, 2026.
