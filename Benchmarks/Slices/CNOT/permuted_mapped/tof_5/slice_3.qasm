OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[3],q[11];
cx q[5],q[9];
swap q[5],q[4];
cx q[4],q[10];
