OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[11],q[10];
cx q[11],q[3];
cx q[1],q[2];
cx q[1],q[0];
