import pytest

from qsynth.Synthesizers.configs.clifford_synthesis_config import CliffordSynthesisConfig


def make_config(**overrides) -> CliffordSynthesisConfig:
    config = {
        "metric": "cx-depth",
        "bound_metric": None,
        "output_qubit_permute": False,
        "postprocess_1q_gates": "greedy",

        "gate_ordering": True,
        "simple_path_restrictions": False,
        "cycle_bound": 3,

        "search_strategy": "forward",
        "model": "sat",
        "solver": None,

        "intermediate_files_path": "./intermediate_files",
        "verbose": -1,
    }
    config.update(overrides)
    return CliffordSynthesisConfig(**config)


@pytest.mark.parametrize(
    ("overrides", "error_message"),
    [
        (
            dict(
                model="planning",
                metric="cx-depth"
            ), "Invalid metric for planning"
        ),
        (
                dict(
                    metric="invalid-metric"
                ), "Invalid metric"
        ),
        (
            dict(
                model="invalid-model",
            ), "Invalid model"
        ),
        (
                dict(
                    metric="cx-count",
                    bound_metric="cx-count",
                ), "Bound metric must be different"
        ),
        (
                dict(
                    metric="cx-count",
                    bound_metric="invalid-bound",
                ), "Invalid bound"
        ),
        (
            dict(
                metric="cx-count",
                bound_metric="cx-depth",
                model="planning",
            ), "bound metric requires using model='sat'"
        ),
        (
            dict(
                solver="fd-ms"
            ), "not a valid PySAT solver"
        ),
        (
            dict(
                metric="cx-count",
                model="planning",
                solver="cd30",
            ), "Invalid solver"
        ),
        (
                dict(
                    metric="cx-count",
                    model="planning",
                    output_qubit_permute=True,
                ), "Qubit permutation"
        ),
        (
            dict(
                search_strategy="invalid-strategy",
            ), "not a valid search strategy"
        ),
        (
            dict(
                metric="cx-count",
                model="planning",
                search_strategy="backward",
            ), "not valid for model"
        ),
        (
            dict(
                postprocess_1q_gates="invalid-postprocess",
            ), "Invalid 1-qubit"
        )
    ]
)
def test_clifford_synthesis_config_rejects_invalid_input(overrides, error_message):
    with pytest.raises(ValueError, match=error_message):
        make_config(**overrides)


@pytest.mark.parametrize(
    ("overrides", "expected_solver"),
    [
        (dict(), "cd30"),
        (dict(metric="cx-count", model="planning"), "fd-ms"),
    ],
)
def test_clifford_synthesis_config_resolves_defaults(overrides, expected_solver):
    config = make_config(**overrides)
    assert config.solver == expected_solver


@pytest.mark.parametrize(
    "overrides",
    [
        (
                dict(
                    metric="cx-depth",
                    bound_metric="cx-count",
                    search_strategy="backward",
                    output_qubit_permute=True
                )
        ),
        (
                dict(
                    metric="cx-count",
                    model="planning",
                    solver="scorpion"
                )
        ),
        (
                dict(
                    metric="cx-count_1q-count",
                    model="planning",
                    solver="symk"
                )
        ),
        (
                dict(
                    metric="cx-count",
                    bound_metric="cx-depth",
                    gate_ordering=False,
                    simple_path_restrictions=True,
                    cycle_bound=2,
                    solver="g42"
                )
        )
    ],
)
def test_clifford_synthesis_config_accepts_valid_inputs(overrides):
    make_config(**overrides)


@pytest.mark.parametrize(
    "overrides",
    [
        dict(model="planning", metric="cx-count"),
        dict(model="sat", postprocess_1q_gates="rigid"),
        dict(model="planning", metric="cx-count", postprocess_1q_gates="rigid"),
    ],
)
def test_clifford_synthesis_config_rejects_none_timeout(overrides):
    # model='planning' always runs through an external planner process that requires a fixed
    # time budget, and postprocess_1q_gates='rigid' always makes a second, separate
    # model='planning' call for that step, regardless of the primary model.
    config = make_config(**overrides)
    with pytest.raises(ValueError, match="timeout=None is not supported"):
        config.validate_timeout(None)


@pytest.mark.parametrize(
    "overrides",
    [
        dict(model="sat"),
        dict(model="sat", postprocess_1q_gates=None),
        dict(model="sat", postprocess_1q_gates="greedy"),
    ],
)
def test_clifford_synthesis_config_accepts_none_timeout_for_sat_model(overrides):
    # model='sat' runs the main optimization through a subprocess whose timeout is enforced by
    # the caller, not by a numeric CLI flag, so it supports an unbounded timeout as long as
    # postprocess_1q_gates isn't 'rigid'.
    config = make_config(**overrides)
    config.validate_timeout(None)


@pytest.mark.parametrize(
    "overrides",
    [
        dict(model="sat"),
        dict(model="sat", postprocess_1q_gates="rigid"),
        dict(model="planning", metric="cx-count"),
    ],
)
def test_clifford_synthesis_config_accepts_numeric_timeout(overrides):
    config = make_config(**overrides)
    config.validate_timeout(600)
