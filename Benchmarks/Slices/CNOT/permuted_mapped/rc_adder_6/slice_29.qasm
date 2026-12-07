OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[10],q[9];
cx q[10],q[4];
cx q[3],q[2];
swap q[2],q[3];
