OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
t q[9];
cx q[9],q[8];
swap q[9],q[10];
cx q[4],q[10];
