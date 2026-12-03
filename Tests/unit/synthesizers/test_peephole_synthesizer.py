from unittest.mock import MagicMock

import pytest
from qiskit import QuantumCircuit

from qsynth.Synthesizers.cnot_synthesizer import CnotSynthesizer
from qsynth.Synthesizers.peephole_synthesizer import PeepholeSynthesizer
from qsynth.Utilities.result import MappingResult


def test_raises_error_when_running_with_permutation_and_restrictions():
    circuit = QuantumCircuit(2)
    coupling_graph = [[0, 1], [1, 0]]

    with pytest.raises(ValueError, match="both layout restrictions and qubit permutation"):
        synth = MagicMock()
        synth.output_qubit_permute = True
        PeepholeSynthesizer(synth).run(circuit, coupling_graph)


def test_raises_error_when_circuit_is_not_mapped():
    circuit = QuantumCircuit(3)
    circuit.cx(0,2)

    coupling_graph = [[0, 1], [1, 0], [1, 2], [2, 1]]

    with pytest.raises(ValueError, match="circuit must be compatible"):
        synth = MagicMock()
        PeepholeSynthesizer(synth).run(circuit, coupling_graph)


def test_skip_empty_slice():
    # Make empty circuit
    circuit = QuantumCircuit(3)

    synth = MagicMock()
    peephole_synthesizer = PeepholeSynthesizer(synth)

    peephole_synthesizer.run(circuit)

    # Assert synthesizer's run method is not called
    synth.run.assert_not_called()


def test_run_called_twice_on_timeout():
    # Make circuit
    circuit = QuantumCircuit(3)
    circuit.cx(0,1)
    circuit.cx(1,0)

    stub_synth = MagicMock()
    # Return timed out circuit on first call of 'run' and return optimized circuit on second call
    stub_synth.run.side_effect = [MappingResult(circuit=circuit, timed_out=True), MappingResult(circuit=circuit)]

    peephole_synthesizer = PeepholeSynthesizer(stub_synth)

    peephole_synthesizer.run(circuit)

    # Assert synthesizer's run method is called twice
    assert stub_synth.run.call_count == 2



def test_verbose_run_without_timeout():
    circuit = QuantumCircuit(2)
    circuit.cx(0, 1)
    circuit.h(0)
    circuit.cx(0, 1)

    result = PeepholeSynthesizer(CnotSynthesizer(), verbose=0).run(circuit, timeout=None)

    assert result.circuit.count_ops()["cx"] == 2
