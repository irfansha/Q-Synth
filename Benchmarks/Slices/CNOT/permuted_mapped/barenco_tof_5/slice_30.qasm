OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[10],q[9];
swap q[4],q[10];
cx q[11],q[10];
cx q[4],q[5];
