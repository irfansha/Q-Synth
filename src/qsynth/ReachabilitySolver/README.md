# Reachability framework (developer guide)

`qsynth.ReachabilitySolver` is a generic framework for SAT-based optimization of quantum circuits. A problem is
formulated once as a **reachability problem** (an *encoding*) and can then be solved by any of several **search
strategies**, which use a PySAT solver as backend. Encodings and strategies are independent: each new encoding should work with every 
strategy, and each new strategy should work with every existing encoding.

The framework was introduced in my (Rasmus Bagge, hi👋) bachelor's thesis *A Reachability Framework for SAT-based Optimization of Quantum
Circuits*, which can be found [here](https://gitlab.au.dk/au754257/qsynth-reachability/-/raw/main/bachelor_thesis.pdf?ref_type=heads&inline=true).
The thesis covers the theory and gives an experimental comparison of
the strategies. This guide describes the current code, which has been extended since the thesis (see
[Changes since the thesis](#changes-since-the-thesis)).

- [The reachability problem](#the-reachability-problem)
- [Module layout](#module-layout)
- [How it works](#how-it-works)
- [Existing encodings](#existing-encodings)
- [Adding a new encoding](#adding-a-new-encoding)
- [Adding a new search strategy](#adding-a-new-search-strategy)
- [Changes since the thesis](#changes-since-the-thesis)

>[!note]
>For extending the framework, it might be easiest to skip "How it works" and "Existing encodings", and then refer back to them as needed.
>You should be able to create a new encoding without understanding the details of the strategies, and vice versa.


## The reachability problem

An encoding defines three predicates in CNF over Boolean state vectors `x` and action vectors `a`:

- `I(x)`: the initial state,
- `G(x)`: the goal state,
- `T(x, x', a)`: the allowed transitions from state `x` to the next state `x'` using actions `a`.

A solution with `k` time steps is a sequence of states `x⁰ … xᵏ` and actions `a⁰ … aᵏ⁻¹` that satisfies

```
I(x⁰) ∧ T(x⁰, x¹, a⁰) ∧ … ∧ T(xᵏ⁻¹, xᵏ, aᵏ⁻¹) ∧ G(xᵏ)
```

A strategy finds an optimal solution for one of two minimization targets:

- `"time_steps"`: the smallest `k`. This is the default and is used for most metrics. For example, one time step is
  one CNOT for cx-count synthesis, one CNOT layer for cx-depth synthesis, and one SWAP for layout synthesis.
- `"action_vars"`: the smallest total number of true action variables over all time steps, within a bound on the
  number of time steps. It is used to minimize cx-count while bounding cx-depth: a time step is one CNOT layer, and
  every action variable is one CNOT.

Note that, as actions are vectors, a single action can have several true action variables (such as a layer of parallel CNOTs).

## Module layout

| Path | Contents |
| --- | --- |
| `framework/reachability_encoding.py` | `ReachabilityEncoding`, the abstract interface that every encoding implements. |
| `framework/search_strategy.py` | `SearchStrategy`, the abstract interface that every strategy implements (`solve(encoding)`). |
| `framework/reachability_solution.py` | `ReachabilitySolution`, the output of a search strategy, which is passed back to the encoding for decoding. |
| `framework/variable.py` | `Variable(name, params, time_step)`, the type of all encoding variables. |
| `strategies/k_step.py` | The K-STEP strategy. |
| `strategies/inc.py` | The INC strategy. |
| `strategies/ind.py` | The IND encoding and the strategies that use it: going-up, going-down, from-middle, atmost, binary, maxsat. |
| `strategies/action_var.py` | Strategies that minimize action variables (`minimize="action_vars"`). These are all based on the IND encoding. |
| `strategies/registry.py` | `STRATEGIES`, the registry of strategy names and classes, and `make_search_strategy`. |
| `strategies/utils.py` | Shared helpers for search strategies. |
| `run/runner.py` | `solve_reachability_problem`, the entry point used by the synthesizers. It can run in a subprocess with a timeout. |
| `run/run_with_timeout.py` | The subprocess script; allows running a search strategy from the command line. |
| `run/encoding_spec.py` | `EncodingSpec`, the JSON description of an encoding that is passed to the subprocess, and `make_encoding`, the registry of encoding types. |
| `encodings/cnot_synthesis/` | CNOT synthesis (cx-count / cx-depth; S, W, S+R and W+R variants). |
| `encodings/cnot_rz_synthesis/` | CNOT+Rz synthesis (parity matrix plus phase polynomial), built on the CNOT encoding. |
| `encodings/layout_synthesis/` | SWAP-count-optimal layout synthesis. |


## How it works

`solve_reachability_problem` runs the search strategy either in-process or in a subprocess:

- **In-process** (no timeout): everything runs directly. If `solve` returns `None`, the result is the input circuit
  with `no_plan_found=True`.
- **Subprocess** (with a timeout): the circuit is written as QPY and the encoding as an `EncodingSpec` JSON file to
  `intermediate_files_path`. Then `run_with_timeout.py` runs with the same Python interpreter. The subprocess
  writes its `MappingResult` as JSON to `result.json`. Exit code `10`
  (`EXIT_NO_SOLUTION`) means that no solution exists. On a timeout, the subprocess is killed, and the last
  *intermediate* solution in `result.json` is returned with `timed_out=True`. If there is none, the input circuit is
  returned with `timed_out=True`, and with `no_plan_found=True` unless the input circuit is itself a solution.

The CNOT and CNOT+Rz entry points only use a subprocess if a timeout is given and the circuit has more than 4 qubits.
The layout entry point uses a subprocess whenever a timeout is given.

### Encodings: `ReachabilityEncoding`

An encoding gives its goal and transition predicates **per time step**. The strategies decide which time steps to instantiate and how to
combine them.

| Method | Returns | Used by |
| --- | --- | --- |
| `get_initial_state()` | `CNF` for `I(x⁰)`, the initial state at time step 0. | all |
| `get_goal_state_for_time(t)` | `CNF` for `G(xᵗ)`. | all |
| `get_transition_predicate_for_time(t)` | `CNF` for `T(xᵗ, xᵗ⁺¹, aᵗ)`. It may refer to variables at times `t` and `t+1`. | all |
| `get_state_variables_for_time(t)` | `list[Variable]`, the state vector `xᵗ`. | IND strategies to propagate the state for unused time steps |
| `get_action_variables_for_time(t)` | `list[Variable]`, the action vector `aᵗ`. | action-variable bounds and minimization |
| `decode_reachability_solution(solution)` | A `MappingResult`. | `solve_reachability_problem`, intermediate solutions |

The constructor takes two bounds, which strategies read from the encoding:

- `time_step_bound`: an upper bound on the number of time steps, such as the input circuit's metric value or an
  upper bound on the number of SWAPs. `None` means unbounded. Only K-STEP and INC accept `None`.
- `action_variable_bound`: an optional upper bound on the total number of true action variables over all time steps.
  If set, every `"time_steps"` strategy adds an at-most constraint on the action variables. The `"action_vars"`
  strategies minimize this number anyway, and `backward` starts its search from the bound.

Every encoding variable is a `Variable(name, params, time_step)`. Variables are translated to SAT literals through the
encoding's `self.id_pool` (a PySAT `IDPool`). Strategies use the same pool for their own auxiliary variables, so
variable IDs never clash, and solutions can be mapped back from IDs to `Variable` objects.

### Solutions: `ReachabilitySolution`

A `ReachabilitySolution` with `k` time steps holds the true variables (both state and action variables) at each time
step `0, …, k`. Time step 0 holds the initial state and time step `k` the goal state, and the actions at time step `t`
lead from state `t` to state `t+1`. Decoders read it with:

- `num_time_steps`: `k`, the number of transitions.
- `true_variables(t, name=None)`: the true variables at time step `t`, optionally only those named `name`. A negative
  `t` counts from the goal state, so `true_variables(-1, "p")` gives the `p` variables of the goal state.

Strategies build it with `ReachabilitySolution.from_model(model, id_pool, time_steps)`. The argument `time_steps` lists
the time steps of the encoding that make up the solution, and their variables are renumbered to `0, …, k`. The
auxiliary variables of the strategy are left out. So a solution looks the same whichever strategy found it. For
example, if an IND strategy leaves steps 1 and 2 unused, the encoding's time steps `[0, 3, …, time_step_bound]` become
time steps `[0, 1, …, k]` of the solution. This is correct because the state is copied over unused steps.

### Strategies

All strategies build their formulas from the encoding's predicates in one of three ways (thesis, Section 3.1):

- **K-STEP**: a fresh SAT problem `I(x⁰) ∧ T(x⁰,x¹,a⁰) ∧ … ∧ G(xᵏ)` for `k = 0, 1, 2, …`
  (`k_step.make_k_step_cnf`).
- **INC**: uses incremental SAT solving. Step `k` adds `T(xᵏ⁻¹, xᵏ, aᵏ⁻¹)` and `fᵏ → G(xᵏ)`, assumes `fᵏ`, and adds the
  unit clause `¬fᵏ⁻¹` so that the solver can drop the old goal clauses (`inc.make_inc_cnf_for_step`).
- **IND**: the problem is encoded once for `b = time_step_bound` steps. Each time step has an *indicator variable*
  `iᵗ` (`ind.i(t)`) and the formula
  `I(x⁰) ∧ G(xᵇ) ∧ ⋀ₜ (iᵗ → T(xᵗ, xᵗ⁺¹, aᵗ)) ∧ (¬iᵗ → xᵗ = xᵗ⁺¹)` (`ind.make_ind_cnf`). `make_ind_cnf` also adds
  the at-most constraint for `action_variable_bound`, and with `consecutive_time_steps=True` (used by `binary` and
  `maxsat`) the clauses `¬iᵗ → ¬iᵗ⁺¹`, so that only the first time steps can be used. The IND strategies differ only
  in the assumptions and extra clauses they place on the indicator variables, and build their solutions with
  `ind.make_ind_solution`.

| Name(s) (`minimize="time_steps"`) | Class | Search | Needs `time_step_bound` | Finds improving solutions |
| --- | --- | --- | --- | --- |
| `k-step`, `forward` | `KStepTimeStepStrategy` | K-STEP, `k` upwards | no | no (the first solution is optimal) |
| `inc` | `IncTimeStepStrategy` | INC, `k` upwards | no | no |
| `going-up` | `GoingUpTimeStepStrategy` | IND: assume `i⁰…iᵏ⁻¹` true and the rest false, `k` upwards | yes | no |
| `going-down`, `backward` | `GoingDownTimeStepStrategy` | IND, linear from the bound down: after a solution with `k` steps, only the first `k-1` steps may be used | yes | yes |
| `from-middle` | `FromMiddleTimeStepStrategy` | IND, like going-down but the *middle* indicators are assumed false | yes | yes |
| `atmost` | `AtMostTimeStepStrategy` | IND: after each solution, keep the unused steps false and add AtLeast1(¬iᵗ) over the used steps | yes | yes |
| `binary` | `BinaryTimeStepStrategy` | IND, binary search on "only the first `m` steps may be used" | yes | yes |
| `maxsat` | `MaxSatTimeStepStrategy` | IND as hard clauses, soft clauses `¬iᵗ`, solved with RC2 | yes | no |

| Name(s) (`minimize="action_vars"`) | Class | Search |
| --- | --- | --- |
| `forward` | `ForwardActionVarStrategy` | K-STEP-like with `min(k, time_step_bound)` time steps and AtMost(k) on the action variables, `k` upwards |
| `backward` | `BackwardActionVarStrategy` | IND with `¬iᵗ → ¬a` for every action variable, and AtMost(`action_variable_bound`) if set. A totalizer lowers AtMost(k) from the first solution, and restricts the search to the first `k` steps. Finds improving solutions. |
| `maxsat` | `MaxSatActionVarStrategy` | IND as hard clauses, soft clauses `¬a` for every action variable, solved with RC2 |

`registry.STRATEGIES` maps each minimization target to its strategies, by name. Everything else is derived
from it: `make_search_strategy` looks up the class, the synthesizer configs validate names with
`is_valid_strategy(strategy, minimize)`, and the tests take the strategies to run from it. Strategy names are normalized
by removing `-`, `_` and spaces (`normalize_strategy_name`), so `going-down`, `going_down` and `goingdown` are the
same strategy.

Every strategy takes an `on_solution` callback and calls it with every solution it finds, in improving order, ending
with the solution that `solve` returns. The subprocess (`run_with_timeout.py`) passes a callback that decodes the
solution and writes it to `result.json`. "Sat-to-unsat" strategies (going-down, from-middle, atmost, binary, and
backward for action variables) find a series of improving solutions, so a timed-out subprocess can return the
best solution found so far. The other strategies only find an optimal solution, so a timeout before that returns no
solution.

### Where the framework is used

- `Synthesizers/cnot_synthesizer.py` uses `encodings/cnot_synthesis/`.
- `Synthesizers/cnot_rz_synthesizer.py` uses `encodings/cnot_rz_synthesis/`.
- `Synthesizers/layout_synthesizer.py` uses `encodings/layout_synthesis/`.

The minimization target for CNOT and CNOT+Rz comes from `cnot_synthesis/metrics.get_minimization_target`. It is
`"action_vars"` for cx-count bounded by cx-depth, and `"time_steps"` otherwise.
`Synthesizers/configs/config_utils.validate_reachability_search_strategy` uses it to reject strategies that cannot
minimize that target. The layout config only accepts strategies for `"time_steps"`.

## Existing encodings

### CNOT synthesis (`encodings/cnot_synthesis/`)

The state is the parity matrix `m(r, c, t)`, and the goal is the parity matrix of the input circuit (thesis Sections
2.3.1 and 3.2). `CnotReachabilityEncoding` (`cnot_reachability_encoding.py`) is assembled from two parts, which it
chooses from its arguments:

| Part | Options |
| --- | --- |
| `Transitions` (`transitions.py`) | `SingleCnotTransitions`: one CNOT per step, `ctrl`/`trg` variables, used for cx-count without a bound metric. Its `ColumnAddition` is `CubicColumnAddition` (the thesis encoding) or `QuadraticColumnAddition` (copies the control column to `extr(r, t)`). `CnotLayerTransitions`: a layer of CNOTs per step, `cnot(i, j, t)` variables, used for cx-depth and whenever there is a bound metric. |
| `QubitPermutation` (`permutation.py`) | `NoPermutation` (S, and S+R with a coupling graph); `InitialPermutation` (W: the initial state is any permutation matrix, only without a coupling graph); `GoalPermutation` (W+R: the goal matrix with permuted columns, with permutation variables `p(j, k, t)` as extra state). The permutation also decodes the solution into a circuit and a qubit mapping. |

The variables are defined in `variables.py`. `metrics.py` holds how metrics map onto the encoding: which transitions
to use, the minimization target, and `compute_time_step_and_action_variable_bounds`, which derives both bounds from
the input circuit, if it is a valid solution, or otherwise from `bound_metric`/`bound_value`.

### CNOT+Rz synthesis (`encodings/cnot_rz_synthesis/`)

`CnotRzReachabilityEncoding` wraps a CNOT encoding of the circuit with its Rz gates removed, and shares that
encoding's `id_pool`. It adds the phase polynomial: each distinct rotation `r` (a parity vector and an angle) has a
variable `e(r, t)` (rotation `r` is still pending) and variables `ar(r, q, t)` (column `q` of the parity matrix equals
the parity vector of `r` at time `t`). A pending rotation must be applied on some qubit before the goal is reached.
The decoder places each Rz gate at the first time step where one of its `ar` variables is true.

### Layout synthesis (`encodings/layout_synthesis/`)

`LayoutSynthesisReachabilityEncoding` follows thesis Chapter 4. Each time step applies a set of CNOTs and then exactly
one SWAP. The SWAP takes effect at `t+1`. The action variables are the SWAP variables `s(p1, p2, t)`. The state holds
the mapping `m(l, p, t)`, the CNOT status `mc`/`ac`/`dc` (mapped/advanced/delayed), and the helper variables `mp`, `st`
and `lp`. The decoder reads the initial mapping (`m`) at time step 0, and
the applied CNOTs (`mc`) and the SWAP (`s`) at each time step.

## Adding a new encoding

### 1. Implement `ReachabilityEncoding`

Put the encoding in `encodings/<problem>/`. Define a small factory function for each variable kind (see
`layout_reachability_utils.py`), and implement the six methods. Here is an example toy encoding: it flips
`n` bits from all 0 to all 1, one bit per time step.

```python
from pysat.card import CardEnc
from pysat.formula import CNF

from qsynth.ReachabilitySolver.framework.reachability_encoding import ReachabilityEncoding
from qsynth.ReachabilitySolver.framework.variable import Variable


def b(i, t):
    return Variable(name="b", params=[i], time_step=t)


def flip(i, t):
    return Variable(name="flip", params=[i], time_step=t)


class BitFlipEncoding(ReachabilityEncoding):
    def __init__(self, n, time_step_bound=None):
        super().__init__(time_step_bound)
        self.n = n

    def get_initial_state(self):
        v_id = self.id_pool.id
        cnf = CNF()
        for i in range(self.n):
            cnf.append([-v_id(b(i, 0))])
        return cnf

    def get_goal_state_for_time(self, t):
        v_id = self.id_pool.id
        cnf = CNF()
        for i in range(self.n):
            cnf.append([v_id(b(i, t))])
        return cnf

    def get_transition_predicate_for_time(self, t):
        v_id = self.id_pool.id
        cnf = CNF()
        # Exactly one flip per time step
        cnf.extend(CardEnc.equals(lits=[v_id(flip(i, t)) for i in range(self.n)], bound=1, vpool=self.id_pool))
        for i in range(self.n):
            # flip_i => (b_i != b'_i)
            cnf.append([-v_id(flip(i, t)), v_id(b(i, t)), v_id(b(i, t + 1))])
            cnf.append([-v_id(flip(i, t)), -v_id(b(i, t)), -v_id(b(i, t + 1))])
            # ¬flip_i => (b_i = b'_i)
            cnf.append([v_id(flip(i, t)), v_id(b(i, t)), -v_id(b(i, t + 1))])
            cnf.append([v_id(flip(i, t)), -v_id(b(i, t)), v_id(b(i, t + 1))])
        return cnf

    def get_state_variables_for_time(self, t):
        return [b(i, t) for i in range(self.n)]

    def get_action_variables_for_time(self, t):
        return [flip(i, t) for i in range(self.n)]

    def decode_reachability_solution(self, reachability_solution):
        # A real encoding returns a MappingResult.
        # The bit flipped at each time step
        return [[var.params[0] for var in reachability_solution.true_variables(t, "flip")]
                for t in range(reachability_solution.num_time_steps)]
```

```python
from qsynth.ReachabilitySolver.strategies.registry import make_search_strategy

encoding = BitFlipEncoding(n=4, time_step_bound=6)
solution = make_search_strategy("binary", pysat_solver="cd30").solve(encoding)
encoding.decode_reachability_solution(solution)  # e.g. [[3], [0], [2], [1]]
```

### 2. The encoding contract

The strategies rely on these properties. Breaking one of them usually gives wrong results for *some* strategies only.

- **Map variables through `self.id_pool` at call time, and never cache literal IDs.** K-STEP and the forward
  action-variable strategy call `id_pool.restart()` between iterations. Pass `vpool=self.id_pool` to `CardEnc` so that
  its auxiliary variables get fresh IDs. If you compose encodings, share one pool (`self.id_pool = inner.id_pool`, as
  in CNOT+Rz).
- **Return a new `CNF` on every call.** Strategies modify the returned clauses in place. For example, IND appends
  `¬iᵗ` to every transition clause and INC appends `¬fᵏ` to every goal clause (`utils.add_implication_to_cnf`).
  Encode cardinality constraints as clauses with `CardEnc` (which returns clauses with its default encodings), not as
  native cardinality constraints in a `CNFPlus`. Those would not get these implications, and CaDiCaL does not accept
  them.
- **Keep each predicate within its time steps.** `I` should only constrain variables at time 0, and `G` for time `t`
  only variables at time `t`. `T` for time `t` should only constrain variables at times `t` and `t+1`. INC switches goal states on and off by
  time step, and IND switches whole transitions on and off.
- **`get_state_variables_for_time` must list every variable that carries information across time steps**, in the same
  order for every `t`. When IND leaves step `t` unused, these variables are copied from `t` to `t+1`. Variables that are missing from the list are unconstrained after an unused step.
- **`get_action_variables_for_time` must list exactly the variables that should be counted**, because it is used for
  `action_variable_bound` and for `minimize="action_vars"`.

### 3. Register and wire it up

1. Register an `encoding_type` string in `run/encoding_spec.py::make_encoding`, and add it to the
   docstrings of `EncodingSpec` and `solve_reachability_problem`. The encoding is built in the subprocess from
   `(encoding_type, QPY circuit, params)`, so all constructor arguments except the circuit must be JSON-serializable.
2. Make `decode_reachability_solution` return a `MappingResult` (`Utilities/result.py`). It is serialized with
   `to_json` for subprocess results and intermediate solutions.
3. Add an entry point `encodings/<problem>/<problem>_reachability.py` that builds the params and calls
   `solve_reachability_problem`.
4. Add tests: unit tests in `Tests/unit/reachability/`, and integration tests in
   `Tests/integration/reachability/<problem>_test.py` that loop over `get_strategies(request, "<default strategy>")`,
   so that `pytest --all-strategies` runs every strategy.

## Adding a new search strategy

### 1. Implement `SearchStrategy`

Subclass `SearchStrategy` and implement `solve(encoding) -> Optional[ReachabilitySolution]`. The base constructor
takes the PySAT solver name (`self.solver_name`) and an optional callback for solutions (`self.on_solution`), so a
strategy usually needs no constructor of its own.


### 2. The strategy contract

- **Respect both bounds.** If the strategy needs `time_step_bound`, raise a `ValueError` when it is `None`
  (`require_time_step_bound` does this). If
  `action_variable_bound` is set, add the at-most constraint (`make_ind_cnf` does this for IND strategies). Otherwise, CNOT
  synthesis with a bound metric would return solutions that violate the bound.
- **Return `None` when no solution exists within the bounds.** Do not raise an exception.
- **Return an optimal solution** for the minimization target. Do not stop early: the subprocess runner handles
  timeouts.
- **Build the solution with `ReachabilitySolution.from_model(model, id_pool, time_steps)`**, where `time_steps` are
  the time steps that make up the solution: `range(k + 1)` for K-STEP and INC. For IND, `make_ind_solution` does
  this.
- **Call `self.on_solution(solution)` with every solution the strategy finds**, including the one it returns. The
  subprocess runner only gets solutions through this callback.
- **Create auxiliary variables through the encoding's `id_pool`.** Use `AuxiliaryVariable` objects with a string
  that no other auxiliary variable uses (such as `"i <t>"` for the indicator variables, see `ind.i`), or for
  totalizers, call `id_pool.occupy(...)` on the IDs they use (see `initialize_totalizer_for_action_var_bound`).

### 3. Register and wire it up

1. Add the normalized name and the class to `strategies/registry.py::STRATEGIES`, under the right `minimize`
   target. Further names for the same class are aliases; the first name is the one the tests use.
2. Run `pytest Tests/unit/reachability` and `pytest Tests/integration/reachability --all-strategies`, and see all tests
   pass!
3. List the strategy in the user-facing docstrings and docs (`CnotSynthesizer`, `CnotRzSynthesizer`,
   `LayoutSynthesizer`, their configs, `q-synth.py`, `Tutorials/`, `README.md`).

## Changes since the thesis

- Most notably, the framework has been extended with an encoding for depth optimal CNOT synthesis, and an encoding for CNOT+Rz synthesis, that is built upon the CNOT encoding.

- Alongside the strategies for minimizing the number of time steps, there are now also strategies for minimizing the number of action variables.
  These new strategies were introduced to be able to minimize CX-count while bounding the CX-depth. 

- Similarly, all strategies minimizing time steps now also support *bounding* the number of action variables.
  This was introduced to be able to minimize CX-depth while bounding the CX-count.

- It is now possible to run a search strategy with a timeout.

- ATMOST and ATMOST-BINARY strategies have been removed.
  `binary` implements NAIVE-BINARY, and `atmost` implements ATMOST-HELP.


