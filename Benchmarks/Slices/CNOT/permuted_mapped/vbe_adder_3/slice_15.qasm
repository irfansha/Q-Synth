OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[11],q[10];
swap q[11],q[10];
cx q[3],q[11];
cx q[12],q[11];
