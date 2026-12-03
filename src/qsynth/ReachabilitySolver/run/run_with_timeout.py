import argparse
import json
import os
import sys

from qiskit import qpy

from qsynth.ReachabilitySolver.framework.reachability_encoding import ReachabilityEncoding
from qsynth.ReachabilitySolver.framework.reachability_solution import ReachabilitySolution
from qsynth.ReachabilitySolver.run.encoding_spec import EncodingSpec, make_encoding
from qsynth.ReachabilitySolver.strategies.registry import make_search_strategy


EXIT_NO_SOLUTION = 10


def get_encoding_from_path(encoding_path) -> ReachabilityEncoding:
    with open(encoding_path) as f:
        encoding_spec = EncodingSpec(**json.load(f))
    with open(encoding_spec.circuit_path, "rb") as f:
        circuit = qpy.load(f)[0]
    return make_encoding(encoding_spec.encoding_type, circuit, encoding_spec.params)


def write_solution(encoding: ReachabilityEncoding, solution: ReachabilitySolution, result_path: str):
    """
    Decodes the solution and writes it as a MappingResult to result_path. The write is atomic, so the file never holds
    incomplete JSON if the process is killed on a timeout.
    """
    mapping_result = encoding.decode_reachability_solution(solution)
    temporary_result_path = f"{result_path}.tmp"
    with open(temporary_result_path, "w") as f:
        f.write(mapping_result.to_json())
    os.replace(temporary_result_path, result_path)


if __name__ == "__main__":
    text = "Solves a reachability problem with a search strategy"
    parser = argparse.ArgumentParser(
        description=text, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--encoding_path", help="EncodingSpec input path")
    parser.add_argument("--result_path", help="MappingResult output path")
    parser.add_argument(
        "--strategy",
        help="search strategy to use",
    )
    parser.add_argument("--minimize", help="Minimization target, either 'time_steps' or 'action_vars'")
    parser.add_argument("--solver", help="PySAT solver to use")
    args = parser.parse_args()

    encoding = get_encoding_from_path(args.encoding_path)

    # Write every solution the strategy finds, so the best solution so far can be returned on a timeout. The last one
    # written is the solution that solve returns.
    search_strategy = make_search_strategy(args.strategy, args.solver, minimize=args.minimize,
                                           on_solution=lambda solution: write_solution(encoding, solution,
                                                                                       args.result_path))
    if search_strategy.solve(encoding) is None:
        sys.exit(EXIT_NO_SOLUTION)
