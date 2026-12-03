OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[3],q[4];
swap q[4],q[3];
cx q[4],q[10];
