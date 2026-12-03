from qsynth.ReachabilitySolver.framework.variable import Variable


def m(r, c, t):
    """
    Entry (r, c) of the parity matrix at time step t.
    """
    return Variable(name="m", params=[r, c], time_step=t)


def p(j, k, t):
    """
    Column j of the parity matrix maps to column k of the goal matrix (GoalPermutation).
    """
    return Variable(name="p", params=[j, k], time_step=t)


def ctrl(i, t):
    """
    Qubit i is the control of the CNOT at time step t (SingleCnotTransitions).
    """
    return Variable(name="ctrl", params=[i], time_step=t)


def trg(i, t):
    """
    Qubit i is the target of a CNOT at time step t.
    """
    return Variable(name="trg", params=[i], time_step=t)


def cnot(i, j, t):
    """
    There is a CNOT with control i and target j at time step t (CnotLayerTransitions).
    """
    return Variable(name="cnot", params=[i, j], time_step=t)


def extr(i, t):
    """
    Entry i of the control column, copied for the column addition at time step t (QuadraticColumnAddition).
    """
    return Variable(name="extr", params=[i], time_step=t)
