OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[7],q[8];
cx q[5],q[6];
cx q[5],q[9];
