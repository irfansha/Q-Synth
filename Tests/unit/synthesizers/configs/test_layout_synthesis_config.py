import pytest

from qsynth.Synthesizers.configs.layout_synthesis_config import LayoutSynthesisConfig


def make_config(**overrides) -> LayoutSynthesisConfig:
    config = {
        "metric": "cx-count",
        "secondary_metric": None,
        "parallel_swaps": False,
        "allow_ancillary_qubits": True,
        "search_strategy": "forward",
        "swap_upper_bound": None,
        "relaxed_dependencies": False,
        "cancel_cnots": False,
        "allow_bridges": False,
        "model": "sat",
        "solver": None,
        "intermediate_files_path": "./intermediate_files",
        "verbose": -1,
    }
    config.update(overrides)
    return LayoutSynthesisConfig(**config)


@pytest.mark.parametrize(
    ("overrides", "error_message"),
    [
        ({"metric": "invalid-metric"}, "not a valid primary metric"),
        ({"secondary_metric": "depth"}, "not a valid secondary metric"),
        ({"search_strategy": "invalid-strategy"}, "not a valid search strategy"),
        ({"model": "invalid-model"}, "Invalid model"),
        ({"model": "invalid-model", "solver": "cd30"}, "not a valid model"),
        ({"metric": "cx-count", "secondary_metric": "cx-count"}, "Secondary metric should be different"),
        ({"metric": "depth", "secondary_metric": "cx-depth"}, "Having cx-depth as secondary metric"),
        ({"metric": "depth", "parallel_swaps": True}, "Parallel swaps is only compatible"),
        ({"parallel_swaps": True, "model": "local", "solver": "fd-bjolp"}, "Parallel swaps are only supported"),
        ({"parallel_swaps": True, "search_strategy": "backward", "swap_upper_bound": 1}, "Parallel swaps are only supported"),
        ({"parallel_swaps": True, "search_strategy": "k-step"}, "Parallel swaps are only supported"),
        ({"parallel_swaps": True, "allow_bridges": True}, "Parallel swaps are only supported"),
        ({"search_strategy": "k-step", "relaxed_dependencies": True}, "Relaxed dependencies are not supported"),
        ({"search_strategy": "k-step", "cancel_cnots": True}, "CNOT cancellations are not supported"),
        ({"search_strategy": "k-step", "allow_bridges": True}, "Bridges are not supported for search strategy"),
        ({"search_strategy": "backward", "swap_upper_bound": None}, "swap_upper_bound must be provided"),
        ({"search_strategy": "backward", "swap_upper_bound": 1, "metric": "depth"}, "can only be used for optimizing cx-count"),
        ({"search_strategy": "backward", "swap_upper_bound": 1, "secondary_metric": "cx-depth"}, "can only be used for optimizing cx-count"),
        (
            {"search_strategy": "backward", "swap_upper_bound": 1, "model": "local", "solver": "fd-bjolp"},
            "is not supported for model=local",
        ),
        ({"search_strategy": "backward", "swap_upper_bound": 1, "allow_bridges": True}, "Bridges are not supported for search strategy backward"),
        ({"model": "global", "solver": "fd-bjolp", "allow_bridges": True}, "Bridges are not supported for model global"),
        (
            {"model": "lifted", "solver": "fd-bjolp", "allow_bridges": True, "allow_ancillary_qubits": True},
            "Allowing ancillary qubits are not supported",
        ),
        (
            {
                "model": "lifted",
                "solver": "fd-bjolp",
                "allow_bridges": True,
                "allow_ancillary_qubits": False,
                "relaxed_dependencies": True,
            },
            "Relaxed dependencies are not supported for running 'lifted' model with bridges",
        ),
        ({"metric": "depth", "model": "local", "solver": "fd-bjolp"}, "'local' is not supported for depth-metric"),
        ({"metric": "depth", "model": "cost_opt", "solver": "madagascar"}, "'madagascar' is not supported for depth-metric"),
        ({"metric": "cx-count", "model": "cost_opt", "solver": "fd-bjolp"}, "not supported for count-metric"),
        ({"metric": "cx-count", "solver": "not-a-solver"}, "not supported for count-metric"),
        ({"model": "sat", "solver": "fd-ms"}, "not supported for 'sat'-based solving"),
        ({"model": "local", "solver": "cd30"}, "not supported for planning model"),
        ({"metric": "depth", "model": "cond_cost_opt", "solver": "fd-bjolp"}, "uses conditional effects"),
        ({"model": "planning", "search_strategy": "inc"}, "Use model='sat'"),
        ({"search_strategy": "backward", "swap_upper_bound": -2}, "non-negative"),
    ],
)
def test_layout_synthesizer_rejects_invalid_input(overrides, error_message):
    with pytest.raises(ValueError, match=error_message):
        make_config(**overrides)


@pytest.mark.parametrize(
    ("overrides", "expected_model", "expected_solver"),
    [
        ({}, "sat", "cd30"),
        ({"model": "sat", "solver": "g42"}, "sat", "g42"),
        ({"model": "local"}, "local", "fd-bjolp"),
        ({"model": "planning", "metric": "cx-count", "secondary_metric": "cx-depth"}, "local", "fd-bjolp"),
        ({"model": "planning", "metric": "cx-depth"}, "cond_cost_opt", "fd-ms"),
        ({"model": "planning", "metric": "depth"}, "cond_cost_opt", "fd-ms"),
        ({"metric": "depth", "model": "sat", "solver": "cd30"}, "sat", "cd30"),
        ({"metric": "depth", "model": "cost_opt"}, "cost_opt", "fd-bjolp"),
        ({"metric": "depth", "model": "cond_cost_opt"}, "cond_cost_opt", "fd-ms"),
        ({"search_strategy": "backward", "swap_upper_bound": 2}, "sat", "cd30"),
        ({"search_strategy": "k-step"}, "sat", "cd30"),
        (
            {
                "model": "lifted",
                "solver": "fd-bjolp",
                "allow_bridges": True,
                "allow_ancillary_qubits": False,
                "relaxed_dependencies": False,
                "metric": "cx-count",
            },
            "lifted",
            "fd-bjolp",
        ),
    ],
)
def test_layout_synthesis_config_accepts_valid_inputs_and_resolves_defaults(
        overrides, expected_model, expected_solver
):
    config = make_config(**overrides)

    assert config.model == expected_model
    assert config.solver == expected_solver


@pytest.mark.parametrize(
    "overrides",
    [
        dict(metric="cx-count", model="local", solver="fd-bjolp"),
        dict(metric="cx-count", model="global", solver="fd-bjolp"),
        dict(metric="cx-count", model="lifted", solver="fd-bjolp"),
        dict(metric="depth", model="cost_opt"),
        dict(metric="depth", model="cond_cost_opt"),
        dict(metric="cx-depth", model="lc_incr"),
    ],
)
def test_layout_synthesis_config_rejects_none_timeout_for_planning_model(overrides):
    # Every planning model always runs through an external solver process, regardless of metric.
    config = make_config(**overrides)
    with pytest.raises(ValueError, match="timeout=None is not supported"):
        config.validate_timeout(None)


@pytest.mark.parametrize(
    "overrides",
    [
        dict(metric="cx-count", model="sat"),
        dict(metric="cx-count", model="sat", search_strategy="backward", swap_upper_bound=1),
        dict(metric="cx-count", model="sat", search_strategy="k-step"),
        dict(metric="depth", model="sat"),
        dict(metric="cx-depth", model="sat"),
        dict(metric="cx-count", secondary_metric="cx-depth", model="sat"),
    ],
)
def test_layout_synthesis_config_accepts_none_timeout_for_sat_model(overrides):
    # model='sat' always runs in-process without a fixed time budget, regardless of metric,
    # search strategy, or a secondary_metric='cx-depth' pass (itself also model='sat').
    config = make_config(**overrides)
    config.validate_timeout(None)


@pytest.mark.parametrize(
    "overrides",
    [
        dict(metric="cx-count", model="sat"),
        dict(metric="cx-count", model="local", solver="fd-bjolp"),
        dict(metric="depth", model="sat"),
        dict(metric="depth", model="cost_opt"),
    ],
)
def test_layout_synthesis_config_accepts_numeric_timeout_for_any_configuration(overrides):
    config = make_config(**overrides)
    config.validate_timeout(600)