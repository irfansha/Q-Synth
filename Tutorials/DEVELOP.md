## Project structure:

The package lives in `src/qsynth`. Users run Q-Synth either from Python, through the public API, or from the command
line, through the CLI.

### Public API and CLI

**Public API.** The public API is what users get with `pip install Q-Synth` and `import qsynth`. It is the set of
names in `__all__` in `src/qsynth/__init__.py`. User code depends on these names, so changing one of them is a breaking
change. Everything else in `src/qsynth` is internal and can be changed freely. The core of the public API is the
synthesizer classes in `src/qsynth/Synthesizers/`. Each synthesizer is configured once in `__init__` (the arguments are
validated in a config object in `Synthesizers/configs/`), and then `run(circuit, coupling_graph, timeout)` can be
called many times. Every `run` returns a `MappingResult` (`Utilities/result.py`). The public API also contain helpers
such as `get_coupling_graph` and `is_equivalent`.

**CLI.** The command-line interface is the script `q-synth.py` in the repository root (see `Tutorials/README_CLI_*.md`).
It reads a QASM circuit, translates the command-line arguments into the configuration of a synthesizer, runs it, and
writes the result as QASM. It builds the same synthesizers as exposed in the public API. The CLI is not part of the PyPI
package: `pip install Q-Synth` does not install a `q-synth` command, so the CLI is only available by cloning the repository.

### Interfaces and wrappers

There are two interfaces in `Synthesizers/synthesizer_interfaces.py`. The *base synthesizers* call a backend. The
*wrappers* (decorators) implement the same interface and wrap another synthesizer of that interface.

| Interface               | Base synthesizers                                         | Wrappers                                       |
|-------------------------|-----------------------------------------------------------|------------------------------------------------|
| `LayoutSynthesisMethod` | `LayoutSynthesizer`                                       | `SubarchitectureSynthesizer`                   |
| `CircuitSynthesisMethod`| `CnotSynthesizer`, `CnotRzSynthesizer`, `CliffordSynthesizer` | `PeepholeSynthesizer`, `UnusedQubitsDisabled` |

A wrapper can only wrap a synthesizer of its own interface, so layout synthesis and circuit synthesis form two separate
stacks. Calls go from the outermost wrapper inwards:

    Layout synthesis:                     Circuit (re)synthesis:

    SubarchitectureSynthesizer (opt.)     PeepholeSynthesizer (opt.)
      └─ LayoutSynthesizer                  └─ UnusedQubitsDisabled (opt.)
           └─ backend                            └─ Cnot/CnotRz/CliffordSynthesizer
                                                      └─ backend

**Layout synthesis.**
- `SubarchitectureSynthesizer` (optional, outermost) computes the maximal subarchitectures of the coupling graph that
  fit the circuit (plus the allowed ancillary qubits). It runs the wrapped method on each of them within the shared
  timeout, keeps the best result by the wrapped method's `get_circuit_cost`, and maps it back onto the full coupling
  graph.
- `LayoutSynthesizer` chooses the backend from the metric and search strategy: count-optimal (`LayoutSynthesis/CountOptimal`),
  depth-optimal (`LayoutSynthesis/DepthOptimal`), or the reachability framework (`ReachabilitySolver`). With `metric="cx-count"` and
  `secondary_metric="cx-depth"`, it runs a second, depth-optimal pass that is bounded by the optimal SWAP count.

**Circuit (re)synthesis.**
- `PeepholeSynthesizer` (optional, outermost) is needed when the circuit has gates outside the gate set of the wrapped
  synthesizer. It slices the circuit into subcircuits that only use gates that `gate_set_includes` accepts. It solves
  the slices easiest-first (by `get_circuit_hardness`), splits the remaining time over the remaining slices, retries
  the slices that timed out with the time that is left, and then recomposes the circuit. The CLI only adds this
  wrapper when the input circuit is not already in the gate set.
- `UnusedQubitsDisabled` projects the circuit and coupling graph onto the qubits that the circuit uses, runs the wrapped
  synthesizer, and maps the result back. `PeepholeSynthesizer` adds this wrapper itself, for each slice, unless
  `allow_ancillary_qubits=True`. You normally do not create it yourself.
- `CnotSynthesizer`, `CnotRzSynthesizer` and `CliffordSynthesizer` all subclass `CnotMetricSynthesizer`. Its `run` does
  the shared work: it validates the input and timeout, resolves the `bound_value`, calls the subclass's `_synthesize`
  (which calls the backend), handles `no_plan_found`, and returns the input circuit if the result is not better.
  `CliffordSynthesizer` can also post-process single-qubit gates after the backend has run.

### Internal modules

These modules are internal. They are called by the synthesizers and are not part of the public API.

- `LayoutSynthesis/CountOptimal/`: SWAP-count-optimal layout synthesis via PDDL planning or SAT.
- `LayoutSynthesis/DepthOptimal/`: depth- and cx-depth-optimal layout synthesis via planning or SAT (ported from QuilLS).
- `CnotSynthesis/`: CNOT synthesis via planning (`cnot_synthesis.py`), SAT or QBF (`cnot_synthesis_sat_qbf.py`).
- `CliffordSynthesis/`: Clifford synthesis via SAT or planning, plus single-qubit resynthesis and rewrite rules.
- `ReachabilitySolver/`: a generic SAT framework for reachability problems. It is used by SAT-based CNOT and CNOT+Rz
  synthesis, and by layout synthesis with non-basic search strategies (see the next section).
- `PeepholeSlicing/`: slicing a circuit into subcircuits.
- `Subarchitectures/`: computing maximal subarchitectures, with graph hashing to remove duplicates.
- `Utilities/`: functionality shared by the modules above: circuit metrics, gate-set predicates, coupling graphs and
  platform lookup, solver runners, `MappingResult`, and printing.
- `ThirdParty/`: currently unused.

## Reachability framework:

The SAT-based reachability framework (`src/qsynth/ReachabilitySolver`) has its own developer guide, which describes
how it works and how to add new encodings and search strategies:
[src/qsynth/ReachabilitySolver/README.md](../src/qsynth/ReachabilitySolver/README.md).

## Run tests:

First make sure to activate the venv:

    source QSynth-venv/bin/activate

- If you want instantly running tests (with very low coverage), run `pytest Tests/unit`.
- If you want relatively fast tests (with high coverage), run `pytest -m "not slow"`.
- If you want to run every test with some strategy, run `pytest`.
- If you want to run every test with every strategy, run `pytest --all-strategies`.

## Measure test coverage:

    coverage run -m pytest
    coverage combine  
    coverage report  
    coverage html

Then open `htmlcov/index.html` in your favourite browser.  
(Note: patterns in .coveragerc are excluded from coverage)

For displaying code coverage in your IDE, run `coverage xml` and load the generated XML file.


## Upload new version to PyPI:

To upload a new version to PyPI, run the following commands:

    python3 -m venv upload_venv
    source upload_venv/bin/activate

    pip install -e .

    python3 -m pip install --upgrade build
    python3 -m pip install --upgrade twine
    python3 -m build --sdist
    python3 -m build --wheel
    twine upload dist/*

    deactivate
    rm -rf upload_venv/
    rm -rf dist/
    rm -rf build/
    rm -rf src/*.egg-info

The above commands:
- create a virtual environment
- install the package in editable mode
- run tests
- build source and wheel distributions
- upload them to PyPI
- delete the virtual environment and build artifacts

Note: You need to have an account on PyPI and be added as a maintainer for the Q-Synth package.

For installing from PyPI, use the following command (for stable version):

    python3 -m pip install Q-Synth

For installing from PyPI, use the following command (for beta version):

    python3 -m pip install --pre Q-Synth

## Upload new version to TestPyPI:

Only a single line needs to be changed in the above commands to upload to TestPyPI instead of PyPI:

    python3 -m venv upload_venv
    source upload_venv/bin/activate

    pip install -e .

    python3 -m pip install --upgrade build
    python3 -m pip install --upgrade twine
    python3 -m build --sdist
    python3 -m build --wheel
    twine upload --repository testpypi dist/*

    deactivate
    rm -rf upload_venv/
    rm -rf dist/
    rm -rf build/
    rm -rf src/*.egg-info

For installing from TestPyPI, use the following command (for stable version):

    python3 -m pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple Q-Synth

For installing from TestPyPI, use the following command (for beta version):

    python3 -m pip install --pre -i https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple Q-Synth