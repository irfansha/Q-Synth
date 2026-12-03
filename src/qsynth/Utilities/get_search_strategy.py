# Search strategy based on coupling graph:
from qsynth.Utilities.coupling_graph import is_compatible_with_coupling_graph


def get_forward_search_strategy(circuit, coupling_graph):
    """
    Determines the search strategy based on the coupling graph.
    If coupling graph is provided and the circuit is not compatible, we use 'unbounded-forward' search strategy.
    Else we use 'forward' search strategy.
    """
    if coupling_graph is not None and not is_compatible_with_coupling_graph(circuit, coupling_graph):
        search_strategy = "unbounded-forward"
    else:
        search_strategy = "forward"
    return search_strategy


