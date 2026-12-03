OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[8],q[9];
swap q[6],q[8];
cx q[8],q[7];
cx q[6],q[5];
