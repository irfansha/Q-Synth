from qsynth.Synthesizers.cnot_metric_synthesizer import CnotMetricSynthesizer
from qsynth.Wrappers.synthesis_wrapper import SynthesisWrapper

from typing import Optional, Union

from qiskit import QuantumCircuit, QuantumRegister
from qiskit.circuit import Qubit, AncillaRegister

from qsynth.Utilities.coupling_graph import CouplingGraph
from qsynth.Utilities.result import MappingResult
from qsynth.Wrappers.mappingresult import QubitLocation, ExtendedMappingResult

class RegisterSupport(SynthesisWrapper):

    '''
    SynthesisWrapper implementation adding QuantumRegister support to Q-Synth synthesizers.
    Works on circuits with multiple registers by flattening them into a single-register
    circuit on input, followed by running the wrapped synthesizers. Finally, a post-processing
    step restores the original register structure, adding an ancillaregister as necessary.
    '''

    def run(
            self,
            circuit: QuantumCircuit,
            coupling_graph: Optional[CouplingGraph] = None,
            timeout: Optional[int | float] = None,
            bound_value: Optional[int] = None,
    ) -> ExtendedMappingResult:

        # Read off register information
        qubit_map: dict[int, QubitLocation] = {}
        register_map: dict[int, QuantumRegister] = {}
        for register_index, reg in enumerate(circuit.qregs):

            # Store the register for reconstruction
            register_map[register_index] = type(reg)(reg.size, reg.name)

            for qubit in reg:

                location = circuit.find_bit(qubit)
                _, local_index = location.registers[0]
                global_index = location.index

                # Store register index, and index within the register
                qubit_map[global_index] = QubitLocation(register_index, local_index)


        # Construct the flattened circuit
        qc = QuantumCircuit(circuit.num_qubits)
        qc.compose(circuit, inplace=True)


        # Run the parent optimizer
        opt: Union[MappingResult, ExtendedMappingResult] = self.synthesizer.run(
            circuit=qc,
            coupling_graph=coupling_graph,
            timeout=timeout,
            bound_value=bound_value
        )


        # Store ancillary qubits in an unnamed ancillary qubit register
        # to make sure that every unknown register is already mapped
        ancillas = [q for q in range(opt.circuit.num_qubits) if q not in qubit_map.keys()]
        if len(ancillas) > 0:
            ancilla_reg = AncillaRegister(len(ancillas))
            register_map[ancilla_reg_idx := len(register_map.keys())] = ancilla_reg

            for local_idx, qubit in enumerate(ancillas):
                qubit_map[qubit] = QubitLocation(ancilla_reg_idx, local_idx)


        # Reconstruction of the optimized circuit using saved registers
        qregs = [register_map[i] for i in sorted(register_map.keys())]
        qc = QuantumCircuit(*qregs)
        qubit_list: list[Qubit] = list(map(
            lambda v: Qubit(register=qregs[v.register], index=v.index),
            map(lambda q: qubit_map[opt.circuit.find_bit(q).index], opt.circuit.qubits)
        ))
        qc.compose(opt.circuit, qubit_list, inplace=True)

        # Locate the global index of a qubit based on its register and local index
        def glob_qubit_idx(q: QubitLocation) -> int:
            qubit = opt.circuit.qregs[q.register][q.index]
            return opt.circuit.find_bit(qubit).index


        # Convert initial and final mappings
        match (opt):

            case MappingResult():
                initial_mapping = {qubit_map[k]: qubit_map[v] for k,v in opt.initial_mapping.items()}
                final_mapping = {qubit_map[k]: qubit_map[v] for k,v in opt.final_mapping.items()}

            case ExtendedMappingResult():
                initial_mapping = {
                    qubit_map[glob_qubit_idx(f)]: qubit_map[glob_qubit_idx(t)]
                    for f,t in opt.initial_mapping.items()
                }
                final_mapping = {
                    qubit_map[glob_qubit_idx(f)]: qubit_map[glob_qubit_idx(t)]
                    for f,t in opt.final_mapping.items()
                }

            case _:
                raise TypeError(f"Unexpected type: {type(opt)}")


        # Return an ExtendedMappingResult which contains QubitLocation information
        return ExtendedMappingResult(
            circuit=qc,
            initial_mapping=initial_mapping,
            final_mapping=final_mapping,
            timed_out=opt.timed_out,
            no_plan_found=opt.no_plan_found
        )
