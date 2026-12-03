from unittest.mock import MagicMock

from qiskit import QuantumCircuit

from qsynth import get_coupling_graph
from qsynth.Synthesizers.disable_unused_qubits_synthesizer import UnusedQubitsDisabled


def test_projects_circuit():
    mock = MagicMock()
    synth = UnusedQubitsDisabled(mock)

    # Given a circuit with 3 qubits where only 2 are used
    circuit = QuantumCircuit(3)
    circuit.cx(2, 1)

    # When running the UnusedQubitsDisabled decorator
    synth.run(circuit)

    # Then the unused qubit is disabled
    projected_circuit = mock.run.call_args.args[0]

    assert projected_circuit.num_qubits == 2


def test_projects_coupling_graph():
    mock = MagicMock()
    synth = UnusedQubitsDisabled(mock)

    # Given a circuit with 5 qubits where only q1 and q2 are used
    circuit = QuantumCircuit(5)
    circuit.cx(2, 1)

    # And given a coupling graph connecting only neighboring qubits
    coupling_graph = get_coupling_graph("line-5")

    # When running the UnusedQubitsDisabled decorator
    synth.run(circuit, coupling_graph)

    # Then the unused qubits are disabled and the graph is projected
    projected_circuit = mock.run.call_args.args[0]
    projected_graph = mock.run.call_args.args[1]

    assert projected_circuit.num_qubits == 2
    assert [0,1] in projected_graph and [1,0] in projected_graph




