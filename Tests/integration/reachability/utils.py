from typing import Literal

from qsynth.ReachabilitySolver.strategies.registry import STRATEGIES


def get_strategies(request,
                   default_strategy: str,
                   minimize: Literal["time_steps", "action_vars"] = "time_steps"):
    """
    Returns the main name of every strategy for minimize if --all-strategies is given, and else only default_strategy.
    """
    if request.config.getoption("--all-strategies"):
        main_names = {}
        for name, strategy_class in STRATEGIES[minimize].items():
            main_names.setdefault(strategy_class, name)
        return list(main_names.values())

    return [default_strategy]
