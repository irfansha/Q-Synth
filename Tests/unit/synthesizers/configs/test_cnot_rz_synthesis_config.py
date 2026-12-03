import pytest

from qsynth.Synthesizers.configs.cnot_rz_synthesis_config import CnotRzSynthesisConfig


def make_config(**overrides) -> CnotRzSynthesisConfig:
    config = {
        "metric": "cx-depth",
        "bound_metric": None,
        "output_qubit_permute": False,

        "search_strategy": "forward",
        "solver": "cd30",

        "intermediate_files_path": "./intermediate_files",
        "verbose": -1,
    }
    config.update(overrides)
    return CnotRzSynthesisConfig(**config)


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
                    metric="cx-count", bound_metric="cx-depth", search_strategy="binary"
                ), "not a valid search strategy for optimizing cx-count while bounding cx-depth"
        ),
        (
            dict(
                solver="invalid-solver"
            ), "not a valid PySAT solver"
        ),
        (
            dict(
                search_strategy="invalid-strategy",
            ), "not a valid search strategy"
        )
    ]
)
def test_cnot_rz_synthesis_config_rejects_invalid_input(overrides, error_message):
    with pytest.raises(ValueError, match=error_message):
        make_config(**overrides)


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
                    bound_metric="cx-depth",
                    search_strategy="backward",
                    solver="m22"
                )
        ),
        (
                dict(
                    metric="cx-count",
                    bound_metric=None,
                    search_strategy="maxsat",
                    solver="g42"
                )
        )
    ],
)
def test_cnot_rz_synthesis_config_accepts_valid_inputs(overrides):
    make_config(**overrides)


@pytest.mark.parametrize("timeout", [None, 0.5, 600])
def test_cnot_rz_synthesis_config_never_rejects_timeout(timeout):
    # CNOT+Rz synthesis is always reachability-based, so timeout=None is always supported.
    config = make_config()
    config.validate_timeout(timeout)
