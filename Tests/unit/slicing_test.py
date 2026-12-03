
#!/usr/bin/env python3
from qsynth.Utilities.slices import get_slices, compute_dag_relaxed
from qiskit import QuantumCircuit

def test_default_slicing():

    """
    Default slicing
    """
    qc = QuantumCircuit(3)
    qc.cx(0,1)
    qc.z(0)
    qc.cx(0, 1)

    # CNOT slicing
    slice1, slice2 = get_slices(qc, lambda g: g.name == "cx", relaxed=False)
    assert [0] == slice1[1]
    assert [] == slice1[0]

    assert [2] == slice2[1]
    assert [1] == slice2[0]


def test_relaxed_slicing1():

    """
    Relaxed slicing commutes Z past control of CX
    """

    qc = QuantumCircuit(3)
    qc.cx(0,1)
    qc.z(0)
    qc.cx(0, 1)

    # CNOT slicing
    slice_generator = get_slices(qc, lambda g: g.name == "cx", relaxed=True)
    slice1 = next(slice_generator)
    assert {0,2} == set(slice1[1])
    assert [1] == slice1[0]


def test_relaxed_slicing2():

    """
    X gate does NOT commute past control of CX
    """

    qc = QuantumCircuit(3)
    qc.cx(0,1)
    qc.x(0)
    qc.cx(0, 1)

    # CNOT slicing
    slice1, slice2 = get_slices(qc, lambda g: g.name == "cx", relaxed=True)
    assert [0] == slice1[1]
    assert [] == slice1[0]

    assert [2] == slice2[1]
    assert [1] == slice2[0]


def test_relaxed_slicing3():

    """
    Multiple T gates commute past control of CX
    """

    qc = QuantumCircuit(3)
    qc.cx(0,1)
    qc.t(0)
    qc.cx(0, 1)
    qc.t(0)
    qc.t(0)
    qc.cx(0, 1)

    # CNOT slicing
    slice_generator = get_slices(qc, lambda g: g.name == "cx", relaxed=True)
    slice = next(slice_generator)
    assert {0, 2, 5} == set(slice[1])
    assert {1, 3, 4} == set(slice[0])


def test_relaxed_slicing4():

    """
    CX control does not commute past CX target
    """

    qc = QuantumCircuit(3)
    qc.cx(0, 1)
    qc.cx(1, 2)

    # CNOT slicing
    slice_generator = get_slices(qc, lambda g: g.name == "cx", relaxed=True)
    slice = next(slice_generator)
    assert [0, 1] == slice[1]
    assert set() == set(slice[0])


def test_relaxed_slicing_swaps_sharing_a_qubit_do_not_commute():

    """
    SWAP gates sharing one qubit do not commute
    """

    qc = QuantumCircuit(3)
    qc.swap(0, 1)
    qc.swap(1, 2)

    assert compute_dag_relaxed(qc)[0] == [1]


def test_relaxed_slicing_unsupported_gates_do_not_commute():

    """
    Gates that the commutation check does not support are assumed not to commute
    """

    qc = QuantumCircuit(2)
    qc.cx(0, 1)
    qc.p(0.5, 0)
    qc.barrier()
    qc.cx(0, 1)

    # CNOT slicing
    slice1, slice2 = get_slices(qc, lambda g: g.name == "cx", relaxed=True)
    assert [0] == slice1[1]
    assert [] == slice1[0]

    assert [3] == slice2[1]
    assert {1, 2} == set(slice2[0])
