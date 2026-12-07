from abc import ABC, abstractmethod
from typing import Optional, Union, final

from qiskit import QuantumCircuit

from qsynth.Synthesizers.interfaces.circuit_synthesis_method import CircuitSynthesisMethod
from qsynth.Utilities.coupling_graph import CouplingGraph
from qsynth.Wrappers.mappingresult import ExtendedMappingResult

class SynthesisWrapper(ABC):
    '''
    Interface for algorithms that wrap a CircuitSynthesisMethod, extending it with
    additional functionality. By design a SynthesisWrapper can wrap both existing
    synthesizers which implement CircuitSynthesisMethod or other wrappers which
    implement the SynthesisWrapper interface.

    Implementations of SynthesisWrapper are expected to be self-contained,
    accepting only a single parameter which is an instance of either a
    CircuitSynthesisMethod or a SynthesisWrapper.
    Every child class must provide an implementation for the run method
    which copies the signature of the run method in CircuitSynthesisMethod,
    except it returns an ExtendedMappingResult.

    An implementation of SynthesisWrapper is expected to correctly handle
    the outcome of an optimization, regardless of whether it is an instance
    of MappingResult (CircuitSynthesisMethod)
    or ExtendedMappingResult (SynthesisWrapper)
    '''

    @final
    def __init__(self, synthesizer: Union[CircuitSynthesisMethod, "SynthesisWrapper"]):
        self.synthesizer = synthesizer

    @abstractmethod
    def run(
            self,
            circuit: QuantumCircuit,
            coupling_graph: Optional[CouplingGraph] = None,
            timeout: Optional[int | float] = None,
            bound_value: Optional[int] = None
    ) -> ExtendedMappingResult:
        pass
