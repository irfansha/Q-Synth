OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[9],q[5];
cx q[5],q[4];
cx q[10],q[4];
swap q[11],q[10];
