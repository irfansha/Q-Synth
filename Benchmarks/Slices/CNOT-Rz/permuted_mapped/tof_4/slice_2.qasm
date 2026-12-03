OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[8],q[6];
t q[8];
swap q[5],q[6];
tdg q[5];
