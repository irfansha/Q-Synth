import time
from typing import Optional

from qiskit import QuantumCircuit

from qsynth.Subarchitectures.subarchitecture_synthesis import SubarchitectureSynthesis, \
    convert_circuit_to_full_architecture, MappingSolution
from qsynth.Synthesizers.interfaces.layout_synthesis_method import LayoutSynthesisMethod
from qsynth.Utilities.circuit_utils import get_cx_metric, get_swap_count
from qsynth.Utilities.coupling_graph import CouplingGraph, is_compatible_with_coupling_graph
from qsynth.Utilities.result import MappingResult


class SubarchitectureSynthesizer(LayoutSynthesisMethod):
    """
    Decorator around a LayoutSynthesisMethod that performs subarchitecture mapping.

    Instead of running layout synthesis directly on the full coupling graph, this
    circuit_synthesis_method partitions the graph into maximal subarchitectures (subgraphs with
    the same number of qubits as the input circuit, plus any allowed ancillary
    qubits), runs the wrapped `layout_synthesis_method` on each subarchitecture in
    turn, and keeps the best result according to the wrapped method's own
    `get_circuit_cost`. The winning solution is then converted back onto the full
    architecture before being returned.
    """

    def __init__(self, layout_synthesis_method: LayoutSynthesisMethod, num_ancillary_qubits: int = 0,
                 verbose: int = -1):
        """
        Configure a subarchitecture circuit_synthesis_method.

        Args:
            layout_synthesis_method (LayoutSynthesisMethod): The layout synthesis method to run
                on each candidate subarchitecture. Its `get_circuit_cost` is used to rank and select the
                best solution found across subarchitectures.
            num_ancillary_qubits (int, optional): The number of ancillary qubits to allow when selecting
                subarchitectures, in addition to the qubits used by the input circuit. A positive
                value requires a `layout_synthesis_method` that allows ancillary qubits. If negative,
                or if the requested total (circuit qubits + ancillary qubits) exceeds the number of
                physical qubits available, this is clamped to use the full architecture. Defaults to 0.
            verbose (int, optional): The verbosity level for logging. Higher values produce more
                detailed output. Options are -1 to 3 (included). Defaults to -1 (silent).
        Raises:
            ValueError: If `num_ancillary_qubits` is positive and `layout_synthesis_method` does not
                allow ancillary qubits.
        """
        if num_ancillary_qubits > 0 and not layout_synthesis_method.allow_ancillary_qubits:
            raise ValueError(
                f"num_ancillary_qubits={num_ancillary_qubits} requires a layout synthesis method that allows "
                f"ancillary qubits. For LayoutSynthesizer, set allow_ancillary_qubits=True."
            )
        super().__init__(layout_synthesis_method.allow_ancillary_qubits)
        self.layout_synthesis_method = layout_synthesis_method
        self.num_ancillary_qubits = num_ancillary_qubits
        self.verbose = verbose

    def run(self, circuit: QuantumCircuit, coupling_graph: CouplingGraph, timeout: Optional[int | float] = 600,
            initial_mapping: Optional[dict[int, int]] = None) -> MappingResult:
        """
        Map the given circuit onto the given coupling graph via subarchitecture synthesis.

        The coupling graph is partitioned into maximal subarchitectures sized to fit the input
        circuit plus any configured ancillary qubits. The wrapped `layout_synthesis_method` is
        run once per subarchitecture, sharing the overall `timeout` across all runs, and the best
        resulting solution (per the wrapped method's `cost_key`) is mapped back onto the full
        architecture and returned.

        Args:
            circuit (QuantumCircuit): The input quantum circuit to be synthesized.
            coupling_graph (CouplingGraph): The coupling graph representing the connectivity of
                the quantum hardware.
            timeout (Optional[int | float], optional): The maximum total time (in seconds)
                allowed across all subarchitecture synthesis attempts. If None, every
                subarchitecture attempt runs without an enforced timeout; this is only supported
                if the wrapped layout_synthesis_method itself supports timeout=None — otherwise
                the first attempt's `run` call raises. Defaults to 600 seconds.
            initial_mapping (Optional[dict[int, int]], optional): Not supported for subarchitecture
                synthesis; must be None. Defaults to None.
        Returns:
            MappingResult: The result of the layout synthesis on the best subarchitecture found,
            mapped onto the full architecture. If no subarchitecture yields a solution, a
            MappingResult with `no_plan_found=True` is returned.
        Raises:
            ValueError: If `initial_mapping` is provided.
        """
        overall_time_start = time.perf_counter()
        if initial_mapping is not None:
            raise ValueError(f"Initial mapping not supported for subarchitecture synthesis.")

        input_circuit = circuit

        num_physical_qubits = max(max(q1, q2) for q1, q2 in coupling_graph) + 1

        # Clamp number of ancillary qubits to be within valid range
        if (
                self.num_ancillary_qubits < 0
                or len(input_circuit.qubits) + self.num_ancillary_qubits > num_physical_qubits
        ):
            self.num_ancillary_qubits = num_physical_qubits - len(input_circuit.qubits)
            if self.verbose > 0:
                print(
                    f"Limiting number of ancillary qubits to {self.num_ancillary_qubits}. Using full architecture."
                )

        # Prepare sub-architectures
        subarchitecture_time_start = time.perf_counter()
        sb = SubarchitectureSynthesis(
            len(input_circuit.qubits), coupling_graph, self.num_ancillary_qubits
        )
        subarchitecture_time = time.perf_counter() - subarchitecture_time_start

        if has_timed_out(overall_time_start, timeout):
            if self.verbose > -1:
                print(f"Subarchitecture synthesis timed out.")
            return MappingResult(circuit=circuit, no_plan_found=True, timed_out=True)

        if self.verbose > -1:
            print(
                f"Selected {len(sb.maximal_subarchitectures)} maximal subarchitectures from {len(sb.all_subarchitectures)} candidates"
            )
        if self.verbose > 0:
            print(f"Subarchitecture computation done in {subarchitecture_time}s")
            mapping_time_start = time.perf_counter()

        # Perform layout synthesis for each sub-architecture
        best_solution = None
        timed_out = False
        for i, subarch in enumerate(sb.maximal_subarchitectures):
            if has_timed_out(overall_time_start, timeout):
                if self.verbose > -1:
                    print(f"Subarchitecture synthesis timed out.")
                timed_out = True
                break

            if self.verbose > 0:
                print(
                    f"Running layout-synthesis {i + 1} of {len(sb.maximal_subarchitectures)}"
                )

            # Compute  graph of subarchitecture
            edge_list = list(map(list, subarch.edge_list()))

            if self.verbose > 0:
                qubit_map = dict(
                    [(l, subarch.nodes()[l]) for edge in edge_list for l in edge]
                )
                print(f"Using sub-architecture mapping: {qubit_map}")

            # Perform layout synthesis
            solve_time_start = time.perf_counter()
            synthesis_result = self.layout_synthesis_method.run(
                circuit=input_circuit,
                coupling_graph=edge_list,
                timeout=None if timeout is None else timeout - (time.perf_counter() - overall_time_start),
                initial_mapping=None
            )
            solve_time = time.perf_counter() - solve_time_start

            # Check if mapping was successful
            if synthesis_result.no_plan_found:
                if self.verbose > 0:
                    print("Mapping not found for current sub-architecture.")
                continue

            # Assert that the circuit is mapped correctly
            assert is_compatible_with_coupling_graph(synthesis_result.circuit, edge_list)

            result_cost = self.layout_synthesis_method.get_circuit_cost(synthesis_result.circuit)

            if self.verbose > 0:
                print(f"Found mapping with cost {result_cost} in {solve_time}s.")

            if best_solution is None or result_cost < self.layout_synthesis_method.get_circuit_cost(
                    best_solution.circuit):
                # Make new best solution
                best_solution = MappingSolution(
                    circuit=synthesis_result.circuit,
                    architecture=subarch,
                    initial_mapping=synthesis_result.initial_mapping,
                    final_mapping=synthesis_result.final_mapping,
                )



        if self.verbose > 0:
            mapping_time = time.perf_counter() - mapping_time_start
            print(f"{mapping_time}s elapsed.")

        # Check if any mapping was found
        if best_solution is None:
            if self.verbose > -1:
                print("Mapping could not be found.")
            return MappingResult(circuit=circuit, no_plan_found=True, timed_out=timed_out)

        if self.verbose > -1:
            print(
                f"{'Completed mapping. ' if not timed_out else ''}"
                f"Best solution {'found ' if timed_out else ''}has "
                f"{get_swap_count(best_solution.circuit)} swaps "
                f"and {get_cx_metric(best_solution.circuit, 'cx-depth', swaps_are_free=False)} cx-depth."
            )

        # Convert circuit into full architecture
        mapped_circuit, initial_mapping, final_mapping = (
            convert_circuit_to_full_architecture(
                best_solution.circuit,
                best_solution.architecture,
                sb.full_architecture_size,
                best_solution.initial_mapping,
                best_solution.final_mapping,
            )
        )
        if self.verbose > 0:
            print("Final circuit mapped onto full architecture:")
            print(mapped_circuit)

        mapped_result = MappingResult(
            circuit=mapped_circuit,
            initial_mapping=initial_mapping,
            final_mapping=final_mapping,
        )
        # Return the final circuit
        return mapped_result

    def get_circuit_cost(self, circuit: QuantumCircuit) -> tuple[int, ...]:
        """
        Return a sortable cost key for `circuit`, delegating to the wrapped layout synthesis
        method. Lower is better; keys are compared lexicographically.

        This exists so that SubarchitectureSynthesizer itself satisfies the
        LayoutSynthesisMethod contract and can be composed with other decorators — ranking is
        always defined by whichever concrete method is at the bottom of the decorator chain,
        never by SubarchitectureSynthesizer itself.

        Args:
            circuit (QuantumCircuit): The circuit to compute a cost key for. Must be a circuit
                produced by (or comparable to circuits produced by) `layout_synthesis_method`.
        Returns:
            tuple[int, ...]: The cost key, as defined by `layout_synthesis_method.cost_key`.
        """
        return self.layout_synthesis_method.get_circuit_cost(circuit)


def has_timed_out(start_time, timeout):
    if timeout is None:
        return False
    if time.perf_counter() - start_time > timeout:
        return True
    return False
