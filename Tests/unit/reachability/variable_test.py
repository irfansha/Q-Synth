from qsynth.ReachabilitySolver.framework.variable import Variable


def test_variable_equality():
    # Variables should only be equivalent to identical Variable objects
    v1 = Variable(name="m", params=[1, 2], time_step=0)
    v2 = Variable(name="m", params=[1, 2], time_step=0)

    v3 = Variable(name="m", params=[1, 2], time_step=1)
    v4 = Variable(name="q", params=[1, 2], time_step=0)
    v5 = f"m 1 2 0"

    assert v1 == v2
    assert v1 != v3
    assert v1 != v4
    assert v1 != v5

def test_variable_string():
    v1 = Variable(name="m", params=[1, 2], time_step=0)
    v2 = Variable(name="ctrl", params=[0], time_step=2)

    assert str(v1) == "m 1 2 0"
    assert str(v2) == "ctrl 0 2"
