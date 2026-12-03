OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[10],q[11];
cx q[2],q[3];
cx q[2],q[12];
