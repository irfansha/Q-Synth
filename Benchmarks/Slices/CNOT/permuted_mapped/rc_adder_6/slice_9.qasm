OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[8],q[9];
cx q[4],q[5];
swap q[5],q[9];
cx q[9],q[10];
