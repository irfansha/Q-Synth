# CNOT-Optimal Clifford Synthesis in Q-Synth (v5.0) via Command Line Interface

For choosing CNOT-Optimal Clifford (Re)Synthesis use the subcommand `clifford`.
For help, use the following command:

    ./q-synth.py clifford --help

## Strong and Weak Equivalence and Layout Restrictions

Given an input quantum Clifford circuit in OPENQASM 2.0 format, we provide 3 synthesis combinations:
- S   : output is an equivalent CNOT-Optimal Clifford circuit (strong equivalence).
- W   : output is a CNOT-Optimal Clifford circuit equivalent up to a permutation of output qubits (weak equivalence).

If a coupling graph of a physical quantum platform is given as an input:
- S+R : output is an equivalent CNOT-Optimal Clifford circuit respecting the connectivity restrictions.

## Search Strategies

We allow two search strategies:
- Forward : outputs optimal Clifford circuit or timeouts.
- Backward : outputs the best Clifford circuit found within the time limit.

## Search space reduction

We employ two search reduction strategies for forward search:
- gate ordering: we fix the order on independent gates
- simple path restrictions: break cycles when reaching the target tableau (by default we break all 3-cycles)

## Peephole Optimization

Peephole optimization is applied automatically, depending on the input circuit, and there is no option to enable or disable it:
- If the input circuit only contains gates from the Clifford gate set (X, Y, Z, H, S, Sdg, SX, SXdg, CNOT, CZ, CY, SWAP, and U, U1, U2, U3, Rx, Ry and Rz with angles that are multiples of pi/2), it is synthesized directly.
- If it contains any other gate (including measurements), Q-Synth generates the Clifford slices in the given circuit and resynthesizes them for the chosen synthesis combination and optimization metric.

Notes:
- We do not guarantee optimal CNOT-count or CNOT-depth when peephole optimization is applied on arbitrary circuits.
- `--bound_value` is not available via peephole optimization.
- The peephole options `--allow_ancillary_qubits` and `--relaxed_dependencies` have no effect when the circuit is synthesized directly.

## Installation

For detailed instructions on installation, see the [Installation Instructions](INSTALL_CLI.md).

## Usage

Q-Synth works by encoding each Clifford sub-circuit in SAT or classical planning, and solving it with an external solver.
The solution is translated back to reconstruct the corresponding CNOT-Optimal Clifford sub-circuit.

### Positional argument:

    INPUT.qasm                       input circuit file
    OUTPUT.qasm                      output circuit file: None (d)

### Choosing synthesis combination:

    -q, --output_qubit_permute       Allow a final qubit permutation in the output circuit
    -p, --platform                   Quantum platform: tenerife, melbourne, tokyo and others; None (d)

### Choosing solving technique and solvers:

    -m, --model                      Encoding to use: sat (d), planning
    -s, --solver                     Solvers to use:
                                       for sat      : cd30 (d) or any other PySAT solver
                                       for planning : fd-ms (d), lama, scorpion, symk, madagascar
    --search_strategy                forward (d) or backward (sat only)

### Optimization metric:

    -om, --metric                    Optimization metric for CNOT-Optimal Clifford synthesis:
                                       cx-depth          = depth of CNOT gates (default)
                                       cx-count          = number of CNOT gates
                                       cx-count_1q-count = 1-qubit gates while keeping optimal CNOT count (planning only)
    -bm, --bound_metric              Optional metric that may not increase (only with sat): cx-count, cx-depth
    -bv, --bound_value               Upper bound on the bound metric (default: its value in the input circuit)

### Search space reduction:

    -nog, --no_gate_ordering         Do not fix the parallel gate ordering (it is fixed by default)
    -r, --simple_path_restrictions   Restrict to only simple paths aka break cycles (sat only)
    --cycle_bound                    Number of layers to break cycles with simple path restrictions: 3 (d)

### Post-processing:

    --postprocess_1q_gates           Post-processing of 1-qubit gates: greedy (d), rigid, none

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

## Examples for S synthesis i.e., without permutation:

Resynthesize the example from Clifford Synthesis paper, a 2-qubit Clifford circuit with 2 CNOT gates and 3 single-qubit gates, minimizing CNOT gate count.
Do this using the default SAT solver CaDiCaL:

    ./q-synth.py clifford --metric cx-count -v 1 Benchmarks/Examples/sat25.qasm output.qasm

Our Clifford circuit with 2 CNOTs is replaced with an optimized circuit with only 1 CNOT gate. The optimized circuit is returned as output.qasm file.

Resynthesize the random 6-qubit Clifford circuit "6q50494" from Experiment 1, minimizing CNOT depth:

    ./q-synth.py clifford --metric cx-depth -v 1 Benchmarks/Random-Clifford/tket_optimized_without_swaps_no_u3_gates/06q_50494.qasm

From original CNOT depth of 14, the optimized circuit depth reduced to only 5.

Instead of a Clifford circuit, resynthesize a 10-qubit vbe_adder_3.qasm circuit with 52 CNOT depth.
By default, ancillary qubits are not allowed, so each slice only uses the qubits of the input circuit (recommended for scalability):

    ./q-synth.py clifford --metric cx-depth -v 1 Benchmarks/Feynman/state_phase_folded/vbe_adder_3.qasm

Now we have 16 slices with Clifford circuits, and the CNOT depth is reduced from 52 to 37.

## Examples for W synthesis i.e., with permutation:

Allowing qubit permutation can result in further CNOT gate and CNOT depth reduction.
Let us resynthesize the earlier vbe_adder_3.qasm now allowing qubit permutation (using flag `-q`, short for `--output_qubit_permute`):

    ./q-synth.py clifford --metric cx-depth -v 1 -q Benchmarks/Feynman/state_phase_folded/vbe_adder_3.qasm

Instead of 37 CNOT depth from S synthesis, the final CNOT depth is only 34.

## Examples for S+R synthesis:

With S+R synthesis, we can resynthesize even optimally mapped circuits.
Let us resynthesize vbe_adder_3.qasm mapped to 54-qubit sycamore platform mapped by qiskit.
The qiskit mapped vbe_adder_3.qasm circuit is available in the benchmarks folder:

    Benchmarks/Feynman/mapped/sycamore-54/vbe_adder_3.qasm

For efficient resynthesis, we keep the defaults of no ancillary qubits and gate ordering, and enable simple path restrictions using option `-r`.
We can now resynthesize the circuit while taking layout restrictions (using option `-p sycamore`) into account using the following command:

    ./q-synth.py clifford --metric cx-depth -p sycamore -r -v 1 Benchmarks/Feynman/mapped/sycamore-54/vbe_adder_3.qasm

The total CNOT depth from 79 is further reduced to 56.
One can also optimize the CNOT count while being layout aware similarly.

## Example using Planning model:

Instead of SAT, we can use classical planning for CNOT-count optimization (requires FastDownward installed):

    ./q-synth.py clifford --model planning -s fd-ms --metric cx-count -v 1 Benchmarks/Examples/sat25.qasm

## Run Experiments:

Use the following bash scripts for running the SAT-2025 experiments:

    cd Scripts/SAT-25-CliffordSynthesis
    bash run_experiment1.sh
    bash run_experiment2.sh
    bash run_experiment3.sh


Use the following Python scripts for running the ICAPS-2026 planning experiments
(see `Scripts/ICAPS-26-CliffordSynthesis/README.md` for the required planners and how to install them):

    cd Scripts/ICAPS-26-CliffordSynthesis
    python run_experiment1.py
    python run_experiment2a.py
    python run_experiment2b.py
    python run_experiment3.py

## Copyright

(C) CC-BY Irfansha Shaik, Jaco van de Pol, Aarhus University, 2023, 2024, 2025, 2026.
