import pytest
from qiskit import QuantumCircuit

from qsynth import CnotSynthesizer
from qsynth.ReachabilitySolver.encodings.cnot_synthesis.cnot_reachability_encoding import CnotReachabilityEncoding
from qsynth.ReachabilitySolver.encodings.cnot_synthesis.metrics import get_minimization_target
from qsynth.ReachabilitySolver.strategies.registry import make_search_strategy
from qsynth.Utilities.result import MappingResult


def make_cx_chain() -> QuantumCircuit:
    # CX-count is 3, CX-depth is 3
    circuit = QuantumCircuit(4)
    circuit.cx(0, 1)
    circuit.cx(1, 2)
    circuit.cx(2, 3)
    return circuit


@pytest.mark.parametrize(
    "bound_metric, bound_value, error_message",
    [
        (None, 3, "bound_value requires a bound_metric"),
        ("cx-depth", -1, "must be non-negative"),
        ("cx-depth", 2.5, "must be an integer"),
    ]
)
def test_run_raises_error_for_invalid_bound_value(bound_metric, bound_value, error_message):
    synthesizer = CnotSynthesizer(metric="cx-count", bound_metric=bound_metric)

    with pytest.raises(ValueError, match=error_message):
        synthesizer.run(make_cx_chain(), timeout=None, bound_value=bound_value)


@pytest.mark.parametrize("bound_metric", ["cx-count", "cx-depth"])
def test_default_bound_counts_swaps_as_3_cx(bound_metric):
    # The default bound is the value of the bound metric in the input circuit, where swaps count as 3 CNOTs, even if
    # the qubits may be permuted. Here, cx-count and cx-depth are 5 (and 2 with the swap removed by relabeling).
    circuit = QuantumCircuit(4)
    circuit.cx(0, 1)
    circuit.swap(1, 2)
    circuit.cx(2, 3)
    metric = "cx-depth" if bound_metric == "cx-count" else "cx-count"

    synthesizer = CnotSynthesizer(metric=metric, bound_metric=bound_metric, output_qubit_permute=True)

    assert synthesizer.get_bound_metric_value(circuit) == 5


class StubCnotSynthesizer(CnotSynthesizer):
    """
    CnotSynthesizer whose synthesis returns a fixed result, for testing how run selects the returned result.
    """

    def __init__(self, result: MappingResult, **kwargs):
        super().__init__(**kwargs)
        self.result = result

    def _synthesize(self, circuit, coupling_graph, timeout, bound_value):
        return self.result


def test_run_returns_input_when_no_plan_is_found():
    circuit = make_cx_chain()
    synthesizer = StubCnotSynthesizer(MappingResult(circuit=circuit, no_plan_found=True),
                                      metric="cx-count", bound_metric="cx-depth")

    result = synthesizer.run(circuit, timeout=None, bound_value=2)

    assert result.circuit == circuit
    assert result.no_plan_found


def test_run_returns_result_satisfying_bound_although_input_has_fewer_cnots():
    # The input circuit (cx-count 3, cx-depth 3) violates the depth bound 2, so it is not a valid result, although it
    # has fewer CNOTs than the synthesized circuit (cx-count 4, cx-depth 2)
    circuit = make_cx_chain()
    synthesized = QuantumCircuit(4)
    synthesized.cx(0, 1)
    synthesized.cx(2, 3)
    synthesized.cx(1, 2)
    synthesized.cx(0, 3)
    synthesizer = StubCnotSynthesizer(MappingResult(circuit=synthesized), metric="cx-count", bound_metric="cx-depth")

    result = synthesizer.run(circuit, timeout=None, bound_value=2)

    assert result.circuit == synthesized


@pytest.mark.parametrize(
    "metric, bound_metric, bound_value, strategy",
    # The CX chain needs 3 CNOTs in 3 layers, so a depth bound of 1 or a count bound of 2 is impossible
    [("cx-count", "cx-depth", 1, strategy) for strategy in ["forward", "backward", "maxsat"]] +
    [("cx-depth", "cx-count", 2, strategy) for strategy in ["k-step", "inc", "going-up", "going-down", "from-middle",
                                                            "atmost", "binary", "maxsat"]]
)
def test_strategies_return_none_for_infeasible_bound(metric, bound_metric, bound_value, strategy):
    # Regression test: some strategies used to crash or loop forever when no solution exists
    encoding = CnotReachabilityEncoding(make_cx_chain(), False, None, metric, "qubic",
                                        bound_metric=bound_metric, bound_value=bound_value)
    minimize = get_minimization_target(metric, bound_metric)
    search_strategy = make_search_strategy(strategy, pysat_solver="cd30", minimize=minimize)

    assert search_strategy.solve(encoding) is None
