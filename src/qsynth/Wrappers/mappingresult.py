from typing import Optional
from dataclasses import dataclass

from qiskit import QuantumCircuit

@dataclass(frozen=True)
class QubitLocation:
    '''
    Qubit location information, constructed from a register index
    as well as a local qubit index within that register
    '''
    register: int
    index: int

    def __str__(self):
        return f"QubitLocation(register={self.register}, index={self.index})"

    def __repr__(self):
        return self.__str__()

@dataclass
class ExtendedMappingResult:
    '''
    An extended variant of the MappingResult object.
    This replaces the initial_ and final_mapping dictionaries with
    maps from QubitLocation to QubitLocation to support mapping qubits of different named registers.
    Furthermore, we always require an explicit mapping to be provided.
    '''

    circuit: QuantumCircuit
    initial_mapping: dict[QubitLocation, QubitLocation]
    final_mapping: dict[QubitLocation, QubitLocation]
    timed_out: bool
    no_plan_found: bool

    def __str__(self):
        return f"ExtendedMappingResult(circuit={self.circuit}, initial_mapping={self.initial_mapping}, final_mapping={self.final_mapping}, timed_out={self.timed_out}, no_plan_found={self.no_plan_found})"

    def __repr__(self):
        return self.__str__()

    def __init__(
            self,
            circuit: QuantumCircuit,
            initial_mapping: dict[QubitLocation, QubitLocation],
            final_mapping: dict[QubitLocation, QubitLocation],
            timed_out=False,
            no_plan_found=False
    ):
        """
        Constructs a MappingResult object containing a circuit, initial and final mappings, and information on whether
        the optimization was successful, timed out, or no plan was found.
        """
        self.circuit = circuit
        self.initial_mapping = initial_mapping
        self.final_mapping = final_mapping
        self.timed_out = timed_out
        self.no_plan_found = no_plan_found
