OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[10],q[11];
swap q[11],q[12];
cx q[10],q[11];
cx q[3],q[4];
