OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[11],q[10];
cx q[9],q[8];
cx q[9],q[5];
cx q[2],q[3];
