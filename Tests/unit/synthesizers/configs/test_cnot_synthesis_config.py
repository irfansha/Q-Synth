import pytest

from qsynth.Synthesizers.configs.cnot_synthesis_config import CnotSynthesisConfig


def make_config(**overrides) -> CnotSynthesisConfig:
    config = {
        "metric": "cx-depth",
        "bound_metric": None,
        "output_qubit_permute": False,

        "search_strategy": "forward",
        "model": "sat",
        "solver": None,

        "intermediate_files_path": "./intermediate_files",
        "verbose": -1,
    }
    config.update(overrides)
    return CnotSynthesisConfig(**config)


@pytest.mark.parametrize(
    ("overrides", "error_message"),
    [
        (
                dict(
                    metric="invalid-metric"
                ), "Invalid metric"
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
                    metric="cx-count", bound_metric="cx-depth", search_strategy="inc"
                ), "not a valid search strategy for optimizing cx-count while bounding cx-depth"
        ),
        (
                dict(
                    model="invalid-model"
                ), "Invalid model"
        ),
        (
            dict(
                solver="invalid-solver"
            ), "not a valid PySAT solver"
        ),
        (
            dict(
                metric="cx-count",
                model="planning",
                solver="fd-bjolp"
            ), "Invalid planning solver"
        ),
        (
                dict(
                    model="planning", output_qubit_permute=True
                ), "Qubit permutation"
        ),
        (
                dict(
                    model="planning", metric="cx-depth"
                ), "Use cx-count"
        ),
        (
                dict(
                    model="qbf", output_qubit_permute=True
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
            ), "not compatible with model"
        ),
        (
            dict(
                metric="cx-count",
                bound_metric="cx-depth",
                model="qbf"
            ), "Bounding is"
        ),
        (
            dict(
                model="qbf",
                search_strategy="maxsat",
            ), "not compatible with model"
        ),
        (
            dict(
                model="qbf",
                solver="cd30"
            ), "Invalid qbf solver"
        )
    ]
)
def test_cnot_synthesis_config_rejects_invalid_input(overrides, error_message):
    with pytest.raises(ValueError, match=error_message):
        make_config(**overrides)


@pytest.mark.parametrize(
    ("overrides", "expected_solver"),
    [
        (dict(), "cd30"),
        (dict(metric="cx-count", model="planning"), "fd-ms"),
        (dict(model="qbf"), "caqe")
    ],
)
def test_cnot_synthesis_config_resolves_defaults(overrides, expected_solver):
    config = make_config(**overrides)
    assert config.solver == expected_solver


@pytest.mark.parametrize(
    "overrides",
    [
        (
                dict(
                    metric="cx-depth",
                    bound_metric="cx-count",
                    search_strategy="inc",
                    output_qubit_permute=True
                )
        ),
        (
                dict(
                    metric="cx-count",
                    model="planning",
                    solver="fd-ms"
                )
        ),
        (
                dict(
                    metric="cx-count",
                    bound_metric="cx-depth",
                    search_strategy="maxsat",
                    solver="g42"
                )
        )
    ],
)
def test_cnot_synthesis_config_accepts_valid_inputs(overrides):
    make_config(**overrides)


@pytest.mark.parametrize(
    "overrides",
    [
        dict(model="planning", metric="cx-count"),
        dict(model="qbf"),
    ],
)
def test_cnot_synthesis_config_rejects_none_timeout_for_unsupported_model(overrides):
    config = make_config(**overrides)
    with pytest.raises(ValueError, match="timeout=None is not supported"):
        config.validate_timeout(None)


def test_cnot_synthesis_config_accepts_none_timeout_for_sat_model():
    config = make_config(model="sat")
    config.validate_timeout(None)


@pytest.mark.parametrize(
    "overrides",
    [
        dict(model="sat"),
        dict(model="planning", metric="cx-count"),
        dict(model="qbf"),
    ],
)
def test_cnot_synthesis_config_accepts_numeric_timeout_for_any_model(overrides):
    config = make_config(**overrides)
    config.validate_timeout(600)
