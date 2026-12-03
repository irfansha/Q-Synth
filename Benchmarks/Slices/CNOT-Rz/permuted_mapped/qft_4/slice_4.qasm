OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[13],q[1];
cx q[1],q[2];
tdg q[2];
t q[1];
