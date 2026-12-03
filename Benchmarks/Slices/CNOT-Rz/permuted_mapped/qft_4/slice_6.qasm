OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[2],q[12];
s q[12];
t q[12];
