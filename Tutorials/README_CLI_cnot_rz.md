# CNOT+Rz Synthesis in Q-Synth (v6.0.beta) via Command Line Interface

For choosing CNOT+Rz (Re)Synthesis use the subcommand `cnot_rz`.
For help, use the following command:

    ./q-synth.py cnot_rz --help

## Strong and Weak Equivalence and Layout Restrictions

A CNOT+Rz circuit contains only CNOT gates and gates that rotate around the Z axis: CNOT, SWAP, Rz, Z, T, S, Tdg and Sdg.
SWAP gates count as 3 CNOTs. Compared to CNOT synthesis, this allows larger sub-circuits to be resynthesized, since Rz gates no longer split them.
The metrics only consider the CNOT gates, and the output is equivalent to the input circuit, so the rotations it applies are preserved.

Given an input quantum CNOT+Rz circuit in OPENQASM 2.0 format, we provide 4 synthesis combinations:
- S   : output is an equivalent optimal CNOT+Rz circuit (strong equivalence).
- W   : output is an optimal CNOT+Rz circuit equivalent up to a permutation of output qubits (weak equivalence).

If a coupling graph of a physical quantum platform is given as an input:
- S+R : output is an equivalent optimal CNOT+Rz circuit respecting the connectivity restrictions.
- W+R : output is an optimal CNOT+Rz circuit equivalent up to a permutation of output qubits while respecting the connectivity restrictions.

## Encoding in SAT

We employ a SAT encoding for synthesis, with all 4 synthesis combinations available.
We provide gate (CNOT count) and depth (CNOT depth) optimization metrics.
Unlike CNOT synthesis, there are no planning or QBF models, so there is no `--model` option.

## Peephole Optimization

Peephole optimization is applied automatically, depending on the input circuit, and there is no option to enable or disable it:
- If the input circuit only contains gates from the CNOT+Rz gate set (CNOT, SWAP, Rz, Z, T, S, Tdg and Sdg), it is synthesized directly.
- If it contains any other gate (including measurements), Q-Synth generates the CNOT+Rz slices in the given circuit and resynthesizes them for the chosen synthesis combination and optimization metric.

Notes:
- Optimality holds for each slice, and is not guaranteed for the complete circuit.
- W+R combination and `--bound_value` are not available via peephole optimization.
- The peephole options `--allow_ancillary_qubits` and `--relaxed_dependencies` have no effect when the circuit is synthesized directly.

## Installation

For detailed instructions on installation, see the [Installation Instructions](INSTALL_CLI.md).
CNOT+Rz synthesis only needs the Python dependencies, including PySAT.

## Usage

Q-Synth works by transforming each CNOT+Rz sub-circuit into a SAT instance, and solving it with a SAT solver from PySAT.
The solution is translated back to reconstruct the corresponding optimal CNOT+Rz sub-circuit.

### Positional argument:

    INPUT.qasm                       input circuit file
    OUTPUT.qasm                      output circuit file: None (d)

### Choosing synthesis combination:

    -q, --output_qubit_permute       Allow a final qubit permutation in the output circuit
    -p, --platform                   Quantum platform: tenerife, melbourne, tokyo and others; None (d)

### Choosing solver and search strategy:

    -s, --solver                     PySAT solver to use: cd30 (d) or any other PySAT solver
    --search_strategy                forward (d), backward, binary, maxsat
                                     Only forward supports input circuits that are not compatible with the platform

### Optimization metric:

    -om, --metric                    Optimization metric for CNOT+Rz synthesis:
                                       cx-depth = depth of CNOT gates (default)
                                       cx-count = number of CNOT gates
    -bm, --bound_metric              Optional metric that may not increase: cx-count, cx-depth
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

Resynthesize a CNOT+Rz slice of the barenco_tof_3 circuit, a 5-qubit circuit with 13 CNOT gates (CNOT depth 11) and 7 Rz-type gates, minimizing gate count:

    ./q-synth.py cnot_rz --metric cx-count -v 1 Benchmarks/Slices/CNOT-Rz/tpar-optimized/barenco_tof_3/slice_0.qasm output.qasm

Our 13 CNOT circuit is replaced with an optimized circuit with only 9 CNOT gates and still 7 Rz-type gates. The optimized circuit is returned as output.qasm file.

To minimize depth of the circuit instead of gate count, use the following command (`cx-depth` is the default metric):

    ./q-synth.py cnot_rz -v 1 Benchmarks/Slices/CNOT-Rz/tpar-optimized/barenco_tof_3/slice_0.qasm

From original CNOT depth of 11, the optimized circuit depth is reduced to only 7, using 12 CNOT gates.
Another metric can be bounded at the same time. Here, we ask for the minimal CNOT depth among the circuits with at most 9 CNOT gates:

    ./q-synth.py cnot_rz --bound_metric cx-count --bound_value 9 -v 1 Benchmarks/Slices/CNOT-Rz/tpar-optimized/barenco_tof_3/slice_0.qasm

This keeps the CNOT depth at 7 with only 9 CNOT gates. If no such circuit exists, the input circuit is returned and "No plan found." is reported, as happens here with `--bound_value 8`.

Instead of a CNOT+Rz circuit, resynthesize the complete 5-qubit barenco_tof_3.qasm circuit with 52 CNOTs and 28 single qubit gates:

    ./q-synth.py cnot_rz --metric cx-count -v 1 Benchmarks/ECAI-24/tpar-optimized/barenco_tof_3.qasm

Now we have 5 slices with CNOT+Rz circuits, and the CNOT gate count is reduced from 52 to 33. Using CNOT synthesis on the same circuit only reaches 41 CNOTs, as described in [README_CLI_cnot.md](README_CLI_cnot.md).

## Examples for W synthesis:

Allowing qubit permutation can result in further gate and depth reduction.
Let us resynthesize the earlier barenco_tof_3.qasm now allowing qubit permutation (using flag `-q`, short for `--output_qubit_permute`):

    ./q-synth.py cnot_rz --metric cx-count -q -v 1 Benchmarks/ECAI-24/tpar-optimized/barenco_tof_3.qasm

Instead of 33 CNOT gates from S synthesis, the final CNOT count is only 20.

## Examples for S+R synthesis:

With S+R synthesis, we can resynthesize even optimally mapped circuits.
The barenco_tof_3.qasm circuit optimally mapped onto the 14-qubit melbourne platform is available in the benchmarks folder:

    Benchmarks/ECAI-24/permuted_mapped/barenco_tof_3.qasm

We can resynthesize the circuit while taking layout restrictions (using option `-p melbourne`) into account using the following command:

    ./q-synth.py cnot_rz --metric cx-count -p melbourne -v 1 Benchmarks/ECAI-24/permuted_mapped/barenco_tof_3.qasm

The total CNOT gates from 44 (counting SWAP gates as 3 CNOTs) is further reduced to 31.
One can also optimize the depth while being layout aware similarly.

## Examples for W+R synthesis:

We can only apply W+R synthesis for pure CNOT+Rz circuits.
First we map the slice to some platform of our choice (`-p tenerife`) using layout synthesis:

    ./q-synth.py layout -p tenerife -v 1 Benchmarks/Slices/CNOT-Rz/tpar-optimized/barenco_tof_3/slice_0.qasm slice_mapped.qasm

Now we can resynthesize it, allowing qubit permutation while respecting the connectivity restrictions:

    ./q-synth.py cnot_rz --metric cx-count -q -p tenerife -v 1 slice_mapped.qasm

The optimized circuit now has 8 CNOTs instead of 13 while respecting the connectivity restrictions.

If we only used S+R synthesis for the same instance:

    ./q-synth.py cnot_rz --metric cx-count -p tenerife -v 1 slice_mapped.qasm

We now need 9 CNOTs instead of 8.

## Copyright

(C) CC-BY Irfansha Shaik, Jaco van de Pol, Aarhus University, 2023, 2024, 2025, 2026.
