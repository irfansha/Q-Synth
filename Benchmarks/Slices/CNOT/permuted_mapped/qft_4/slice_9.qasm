OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[13],q[1];
swap q[13],q[12];
cx q[2],q[12];
cx q[1],q[2];
