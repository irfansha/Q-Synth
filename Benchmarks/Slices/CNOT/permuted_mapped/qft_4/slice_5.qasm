OPENQASM 2.0;
include "qelib1.inc";
qreg q[14];
creg c[14];
cx q[1],q[13];
swap q[1],q[0];
cx q[13],q[1];
