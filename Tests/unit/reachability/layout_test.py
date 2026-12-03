from qsynth.ReachabilitySolver.encodings.layout_synthesis.layout_reachability_utils import \
    make_predecessor_and_successor_dictionaries, get_initial_mapping, swap_mapping, m


def test_predecessors_successors():
    cnots = [(2, 1), (0, 1), (2, 0), (2, 1), (2, 0), (0, 1)]
    pre, suc = make_predecessor_and_successor_dictionaries(cnots)

    assert pre == {
        0: set(),
        1: {0},
        2: {0, 1},
        3: {1, 2},
        4: {2, 3},
        5: {3, 4},
    }
    assert suc == {
        0: {1, 2},
        1: {2, 3},
        2: {3, 4},
        3: {4, 5},
        4: {5},
        5: set()
    }
    init_state = [ m(0, 1, 0), m(1, 3, 0), m(2, 2, 0), m(3, 0, 0)]

    l_to_p, p_to_l = get_initial_mapping(init_state, 4, 5)

    assert l_to_p == {
        0: 1,
        1: 3,
        2: 2,
        3: 0
    }

    swap_mapping(0, 1, l_to_p, p_to_l)

    swap_mapping(3, 4, l_to_p, p_to_l)

    assert l_to_p == {
        0: 0,
        1: 4,
        2: 2,
        3: 1
    }
