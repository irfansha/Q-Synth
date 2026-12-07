from unittest.mock import MagicMock

import pytest
from qiskit import QuantumCircuit

from Tests.test_utils import get_cx_count_swaps_as_3cx
from qsynth import LayoutSynthesizer, SubarchitectureSynthesizer, get_coupling_graph
from qsynth.Utilities.result import MappingResult


def test_positive_ancillas_require_method_that_allows_them():
    with pytest.raises(ValueError, match="allows ancillary qubits"):
        SubarchitectureSynthesizer(LayoutSynthesizer(), num_ancillary_qubits=1)


@pytest.mark.parametrize("num_ancillary_qubits", [0, -1])
def test_non_positive_ancillas_are_accepted_when_method_disallows_them(num_ancillary_qubits):
    SubarchitectureSynthesizer(LayoutSynthesizer(), num_ancillary_qubits=num_ancillary_qubits)


@pytest.mark.parametrize("allow_ancillary_qubits", [True, False])
def test_allow_ancillary_qubits_is_taken_from_wrapped_method(allow_ancillary_qubits):
    layout_synthesizer = LayoutSynthesizer(allow_ancillary_qubits=allow_ancillary_qubits)
    assert SubarchitectureSynthesizer(layout_synthesizer).allow_ancillary_qubits == allow_ancillary_qubits


def test_initial_mapping_is_not_supported():
    mock = MagicMock()
    subarch = SubarchitectureSynthesizer(mock)

    circuit = QuantumCircuit(2)
    coupling_graph = get_coupling_graph("tenerife")

    with pytest.raises(ValueError, match="Initial mapping not supported"):
        subarch.run(circuit, coupling_graph, initial_mapping={0: 0})


def test_should_have_2_subarchitectures_of_size_4_on_melbourne():
    mock = MagicMock()

    subarch_synth = SubarchitectureSynthesizer(mock)

    circuit = QuantumCircuit(4)
    circuit.cx(0, 1)
    circuit.cx(1, 2)
    circuit.cx(2, 3)

    coupling_graph = get_coupling_graph("melbourne")

    subarch_synth.run(circuit, coupling_graph)

    assert mock.run.call_count == 2

    # Assert circuit is propagated
    assert mock.run.call_args_list[0].kwargs["circuit"] == circuit
    assert mock.run.call_args_list[1].kwargs["circuit"] == circuit

    # Assert subarchitectures are different
    subarchs = {i: mock.run.call_args_list[i].kwargs["coupling_graph"] for i in range(2)}
    assert subarchs[0] != subarchs[1]


def test_no_plan_found():
    mock = MagicMock()

    subarch = SubarchitectureSynthesizer(mock)

    circuit = QuantumCircuit(2)
    circuit.cx(0, 1)

    # Let mock report that no plan is found
    mock.run.return_value = MappingResult(circuit=circuit, no_plan_found=True)

    coupling_graph = get_coupling_graph("tenerife")

    # If the layout synthesis method does not find a plan, neither should the subarchitecture synthesizer
    result = subarch.run(circuit, coupling_graph)

    assert result.no_plan_found
    assert result.circuit == circuit


def test_selects_best_circuit():
    mock = MagicMock()
    subarch = SubarchitectureSynthesizer(mock)

    circuit_in = QuantumCircuit(5)
    circuit_in.cx(1, 2)

    opt_circuit = QuantumCircuit(5)

    # Return a successful result for each subarchitecture.
    result_1 = MappingResult(circuit=opt_circuit)
    result_2 = MappingResult(circuit=circuit_in)
    mock.run.side_effect = [result_1, result_2]

    # Make cost function to select optimal circuit
    mock.get_circuit_cost.side_effect = lambda qc: len(qc)

    coupling_graph = get_coupling_graph("sycamore")

    result = subarch.run(circuit_in, coupling_graph)

    assert get_cx_count_swaps_as_3cx(result.circuit) == 0
    assert mock.run.call_count == 2


