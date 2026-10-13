/* pyrepr.h -- Python's float repr (the shortest text that round-trips), as the v15 stream and PROTOCOL.md need it. */
#ifndef CDA_V15_PYREPR_H
#define CDA_V15_PYREPR_H

/* Writes repr(x) into out (at least 32 bytes) and returns its length. Finite x only. */
int py_float_repr(double x, char *out);

#endif
