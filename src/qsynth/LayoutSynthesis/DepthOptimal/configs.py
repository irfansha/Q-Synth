from qsynth.LayoutSynthesis.DepthOptimal.synthesizers.planning.cond_cost_based_optimal_planning import (
    ConditionalCostBasedOptimalPlanningSynthesizer,
)
from qsynth.LayoutSynthesis.DepthOptimal.synthesizers.planning.synthesizer import (
    PlanningSynthesizer,
)
from qsynth.LayoutSynthesis.DepthOptimal.synthesizers.planning.cost_based_optimal_planning import (
    CostBasedOptimalPlanningSynthesizer,
)
from qsynth.LayoutSynthesis.DepthOptimal.synthesizers.planning.local_clock_incremental_planning import (
    LocalClockIncrementalPlanningSynthesizer,
)
from qsynth.LayoutSynthesis.DepthOptimal.synthesizers.sat.synthesizer import SATSynthesizer
import qsynth.LayoutSynthesis.DepthOptimal.synthesizers.sat.synthesizer as sat
from qsynth.LayoutSynthesis.DepthOptimal.synthesizers.sat.phys import PhysSynthesizer

from qsynth.LayoutSynthesis.DepthOptimal.synthesizers.planning.solvers import (
    FAST_DOWNWARD_MERGE_AND_SHRINK,
    FAST_DOWNWARD_BJOLP,
    Solver,
)

import pysat.solvers

synthesizers: dict[str, PlanningSynthesizer | SATSynthesizer] = {
    "cost_opt": CostBasedOptimalPlanningSynthesizer(),
    "cond_cost_opt": ConditionalCostBasedOptimalPlanningSynthesizer(),
    "lc_incr": LocalClockIncrementalPlanningSynthesizer(),
    "sat": PhysSynthesizer(),
}

OPTIMAL_PLANNING_SYNTHESIZERS = [
    name
    for name, inst in synthesizers.items()
    if isinstance(inst, PlanningSynthesizer) and inst.is_optimal
]
CONDITIONAL_PLANNING_SYNTHESIZERS = [
    name
    for name, inst in synthesizers.items()
    if isinstance(inst, PlanningSynthesizer) and inst.uses_conditional_effects
]

# Do not pre-initialize solvers
solvers: dict[str, Solver | sat.Solver] = {
    "fd-ms": FAST_DOWNWARD_MERGE_AND_SHRINK,
    "fd-bjolp": FAST_DOWNWARD_BJOLP,
    "cd15": pysat.solvers.Cadical153,
    "cd19": pysat.solvers.Cadical195,
    "cd30": pysat.solvers.Cadical300,
    "g42": pysat.solvers.Glucose42,
    "mcm": pysat.solvers.MapleCM,
    "mcb": pysat.solvers.MapleChrono,
    "m22": pysat.solvers.Minisat22,
}
