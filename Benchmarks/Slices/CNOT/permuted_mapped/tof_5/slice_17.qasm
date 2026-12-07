OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[5],q[4];
swap q[5],q[9];
cx q[9],q[10];
cx q[6],q[5];
