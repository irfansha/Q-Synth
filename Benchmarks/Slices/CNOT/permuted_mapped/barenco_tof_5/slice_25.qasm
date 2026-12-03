OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[3],q[2];
swap q[12],q[2];
cx q[12],q[11];
