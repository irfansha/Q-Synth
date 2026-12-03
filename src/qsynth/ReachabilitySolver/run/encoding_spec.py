from dataclasses import dataclass

from qiskit import QuantumCircuit

from qsynth.ReachabilitySolver.encodings.cnot_rz_synthesis.cnot_rz_reachability_encoding import \
    CnotRzReachabilityEncoding
from qsynth.ReachabilitySolver.encodings.cnot_synthesis.cnot_reachability_encoding import CnotReachabilityEncoding
from qsynth.ReachabilitySolver.encodings.layout_synthesis.layout_reachability_encoding import \
    LayoutSynthesisReachabilityEncoding
from qsynth.ReachabilitySolver.framework.reachability_encoding import ReachabilityEncoding


@dataclass
class EncodingSpec:
    """
    Specification of a reachability problem encoding, which is passed as JSON to a solver running in a subprocess.

    Attributes:
        encoding_type: The type of encoding: "cnot", "cnot_rz" or "layout".
        circuit_path: Path to a QPY file containing the circuit to encode.
        params: The keyword arguments for making the encoding, besides the circuit (see `make_encoding`).
    """
    encoding_type: str
    circuit_path: str
    params: dict


def make_encoding(encoding_type: str, circuit: QuantumCircuit, params: dict) -> ReachabilityEncoding:
    """
    Makes a reachability encoding of the given type for the circuit, using params as keyword arguments.
    """
    if encoding_type == "cnot":
        return CnotReachabilityEncoding(circuit, **params)
    elif encoding_type == "cnot_rz":
        return CnotRzReachabilityEncoding(circuit, **params)
    elif encoding_type == "layout":
        return LayoutSynthesisReachabilityEncoding(circuit, **params)
    raise ValueError(f"Unknown encoding type: {encoding_type}")
