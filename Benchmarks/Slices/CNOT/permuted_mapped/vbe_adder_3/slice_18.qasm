OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[12],q[13];
cx q[1],q[13];
cx q[2],q[1];
