import time
from typing import Optional

from qiskit import QuantumCircuit

from qsynth.PeepholeSlicing.circuit_utils import CircuitUtils
from qsynth.Synthesizers.interfaces.circuit_synthesis_method import CircuitSynthesisMethod
from qsynth.Utilities.circuit_utils import remove_zero_cost_swaps
from qsynth.Synthesizers.disable_unused_qubits_synthesizer import UnusedQubitsDisabled
from qsynth.Utilities.circuit_utils import add_trailing_swaps
from qsynth.Utilities.coupling_graph import CouplingGraph, is_compatible_with_coupling_graph
from qsynth.Utilities.print_utils import print_org_circuit, print_optimization_complete, print_result_and_stats
from qsynth.Utilities.result import MappingResult


class PeepholeSynthesizer(CircuitSynthesisMethod):
    """
    Synthesizer that optimizes arbitrary quantum circuits via peephole synthesis: the circuit is
    sliced into subcircuits matching the gate set of a given circuit_synthesis_method, each subcircuit is
    optimized individually, and the results are recomposed into the final circuit.

    Slices are solved in order of increasing hardness, with the optimization time budget split
    across remaining slices. Any slices that time out in this first pass are retried afterward
    with whatever time remains.

    The synthesizer is configured once via `__init__` and can then be reused across multiple
    calls to `run` with different circuits, coupling graphs, or timeouts.
    """
    def __init__(
            self,
            circuit_synthesis_method: CircuitSynthesisMethod,
            allow_ancillary_qubits: bool = False,
            relaxed_dependencies: bool = False,
            verbose: int = -1,
    ):
        """
        Configure a peephole circuit_synthesis_method.

        Args:
            circuit_synthesis_method (CircuitSynthesisMethod): The circuit_synthesis_method used to optimize each individual
                subcircuit slice. Its gate set determines how the input circuit is sliced, and its
                `output_qubit_permute` setting determines whether the final circuit may have a
                permuted qubit mapping.
            allow_ancillary_qubits (bool, optional): If False, ancillary qubits are not allowed, so
                circuit and coupling graph are projected to only contain the number of qubits used
                in the input circuit. Setting it to True may give longer solving time but better
                solutions. Defaults to False.
            relaxed_dependencies (bool, optional): If True, allows commuting gates to be reordered
                when slicing the circuit, which may give larger slices and better solutions.
                Defaults to False.
            verbose (int, optional): The verbosity level for logging. -1 for silent. Higher values
                produce more detailed output. Defaults to -1.
        """
        super().__init__(circuit_synthesis_method.output_qubit_permute)
        self.circuit_synthesis_method = circuit_synthesis_method
        self.verbose = verbose
        self.allow_ancillary_qubits = allow_ancillary_qubits
        self.relaxed_dependencies = relaxed_dependencies


    def run(
            self,
            circuit: QuantumCircuit,
            coupling_graph: Optional[CouplingGraph] = None,
            timeout: Optional[int | float] = 600,
            bound_value: Optional[int] = None
    ) -> MappingResult:
        """
        Perform peephole optimization on the given circuit, using the circuit_synthesis_method and settings
        configured at initialization.

        Args:
            circuit (QuantumCircuit): The input quantum circuit to be optimized. May contain
                arbitrary gates; it is internally sliced into subcircuits matching the configured
                circuit_synthesis_method's gate set.
            coupling_graph (Optional[CouplingGraph], optional): The coupling graph representing the
                connectivity of the quantum hardware. If provided, the optimized circuit will be
                compatible with this graph, and the input circuit must already be compatible with
                it. Cannot be combined with `output_qubit_permute=True` on the configured
                circuit_synthesis_method. Defaults to None.
            timeout (Optional[int | float], optional): The maximum total time (in seconds) allowed
                for optimizing all slices, including any retry pass over timed-out slices. If
                None, every slice is solved without a per-slice budget or retry pass; this is only
                supported if the configured circuit_synthesis_method itself supports timeout=None
                — otherwise the first slice's `run` call raises. Defaults to 600 seconds.
            bound_value (Optional[int], optional): Should always be set to None, since
                peephole_synthesizer does not support a bound value.
        Returns:
            MappingResult: The result of the peephole optimization, including the optimized
            circuit, final mapping (if qubit permutation is enabled), and whether any slice timed
            out.
        Raises:
            ValueError: If the input circuit is not compatible with the given coupling graph, or
                if both a coupling graph and `output_qubit_permute=True` are specified, since
                peephole synthesis does not support combining layout restrictions with qubit
                permutation, or if a non-None value is set for bound_value parameter, since
                peephole synthesis does not support bound values.
        Notes:
            - If the configured circuit_synthesis_method's `output_qubit_permute` is enabled, zero-cost swaps
              are removed from the optimized circuit, and the result's final mapping reflects this
              removal.
        """
        if not is_compatible_with_coupling_graph(circuit, coupling_graph):
            raise ValueError(f"The input circuit must be compatible with the provided coupling graph.")

        if coupling_graph is not None and self.circuit_synthesis_method.output_qubit_permute:
            raise ValueError(
                f"Peephole synthesis does not support running with both layout restrictions and qubit permutation (W+R).")

        if bound_value is not None:
            raise ValueError("Peephole synthesis does not support bound values")

        synthesizer = self.circuit_synthesis_method
        if not self.allow_ancillary_qubits:
            synthesizer = UnusedQubitsDisabled(self.circuit_synthesis_method)

        start_time = time.perf_counter()
        print_org_circuit(circuit, self.verbose)

        circuit_copy = circuit.copy()
        sliced_circuit = CircuitUtils(circuit_copy, synthesizer.gate_set_includes, self.relaxed_dependencies)

        total_slices = len(sliced_circuit.slices)

        # Sorting slices to prioritize easy slices first,
        slices_order = list(range(len(sliced_circuit.slices)))
        sorted_slices_order = sorted(
            slices_order,
            key=lambda k: synthesizer.get_circuit_hardness(sliced_circuit.slices[k].optimization_slice)
        )

        remaining_time = timeout
        current_slice_count = 0
        timed_out_slices = []
        for slice_id in sorted_slices_order:
            if remaining_time is None:
                current_slice_time = None
            else:
                current_slice_time = set_single_slice_timelimit(
                    remaining_time=remaining_time,
                    remaining_slices=(total_slices - current_slice_count),
                )
                if remaining_time < 0.001:
                    print("Timed out, remaining time less than 0.001s")
                    break
            current_slice_count += 1
            slice = sliced_circuit.slices[slice_id]
            max_num_characters_in_slice_number = len(str(total_slices))
            if self.verbose >= 0:
                timelimit = "no" if current_slice_time is None else f"{round(current_slice_time, 2)}s"
                print(
                    f"({str(current_slice_count).rjust(max_num_characters_in_slice_number)}/{total_slices}) solving slice {str(slice_id + 1).rjust(max_num_characters_in_slice_number)} with {timelimit} timelimit"
                )

            # Skip if slice is empty
            if len(slice.optimization_slice.data) == 0:
                continue

            # Run synthesis
            start_run_time = time.perf_counter()

            result = synthesizer.run(
                slice.optimization_slice,
                coupling_graph,
                current_slice_time
            )

            # Add trailing swaps to have 1:1 final mapping
            add_trailing_swaps(result.circuit, result.final_mapping)

            # Replace slice
            slice.optimization_slice = result.circuit

            if result.timed_out:
                timed_out_slices.append(slice_id)

            if remaining_time is not None:
                solving_time = time.perf_counter() - start_run_time
                remaining_time = remaining_time - solving_time

        timed_out = False
        number_of_timedout_slices = len(timed_out_slices)
        if number_of_timedout_slices > 0 and self.verbose >= 0:
            print(
                f"Running {number_of_timedout_slices} timed-out slices with remaining time"
            )
        current_slice_count = 0
        for timed_out_slice_id in timed_out_slices:
            if remaining_time < 0.001:
                timed_out = True
                if self.verbose >= 0:
                    print("Timed out, remaining time less than 0.001s")
                break
            current_slice_count += 1
            # number of spaces needed for printing the slice number:
            num_spaces = len(str(number_of_timedout_slices))
            if self.verbose >= 0:
                print(
                    f"({str(current_slice_count).rjust(num_spaces)}/{number_of_timedout_slices}) solving timedout slice {str(timed_out_slice_id + 1).rjust(num_spaces)} with {round(remaining_time, 2)}s timelimit"
                )
            slice = sliced_circuit.slices[timed_out_slice_id]

            # Run synthesis
            start_run_time = time.perf_counter()

            result = synthesizer.run(slice.optimization_slice, coupling_graph, remaining_time)

            # Add trailing swaps to have 1:1 final mapping
            add_trailing_swaps(result.circuit, result.final_mapping)

            # Replace slice
            slice.optimization_slice = result.circuit

            if result.timed_out:
                timed_out_slices.append(timed_out_slice_id)

            solving_time = time.perf_counter() - start_run_time
            remaining_time = remaining_time - solving_time

        # Composing optimized circuit from slices:
        opt_circuit = QuantumCircuit(circuit.num_qubits)
        for slice in sliced_circuit.slices:
            opt_circuit.compose(slice.non_optimization_slice, inplace=True)
            opt_circuit.compose(slice.optimization_slice, inplace=True)

        if synthesizer.output_qubit_permute:
            # we remove zero-cost swaps, mapping can change with swap removal:
            opt_circuit, post_mapping = remove_zero_cost_swaps(opt_circuit, circuit.num_qubits)
            result = MappingResult(
                circuit=opt_circuit,
                final_mapping=post_mapping,
                timed_out=timed_out,
            )
        else:
            result = MappingResult(circuit=opt_circuit, timed_out=timed_out)

        print_optimization_complete(self.verbose)

        print_result_and_stats(circuit, result, self.verbose)

        total_time = time.perf_counter() - start_time
        if self.verbose >= 0:
            print(f"Time taken: {total_time:.2f}")
            #print("Full circuit stats:")
            #print_stats(circuit, result.circuit)

        return result

    def gate_set_includes(self, gate) -> bool:
        """
        PeepholeSynthesizer accepts every gate, so this function trivially returns True.
        """
        return True

    def get_circuit_hardness(self, circuit: QuantumCircuit) -> tuple:
        """
        As we have no accurate measure of circuit hardness for peephole synthesis, this function
        returns a simple tuple of the form (num_qubits, num_gates) as a very rough indicator
        of the circuit hardness.
        """
        return circuit.num_qubits, circuit.size()



def set_single_slice_timelimit(
        remaining_time: float, remaining_slices: int, minimum_slice_time: float = 2.0
) -> float:
    # we divide the remaining time with #slices to get per slice time:
    current_slice_time = remaining_time / (remaining_slices)
    # if we have enough time then we give atleast minimum slice-time per slice:
    if remaining_time > minimum_slice_time and current_slice_time < minimum_slice_time:
        current_slice_time = minimum_slice_time
    return current_slice_time
