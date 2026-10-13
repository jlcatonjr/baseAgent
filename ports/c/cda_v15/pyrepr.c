/* pyrepr.c -- Python float repr: the shortest correctly rounded decimal that round-trips (CPython's 'r' format,
 * float_repr_style "short"), laid out as CPython does: plain decimal when -4 <= exponent < 16 (always with a
 * fractional part), else d[.ddd]e(+|-)XX with at least two exponent digits.
 *
 * The digits come from printf's correctly rounded %.*e at increasing precision, stopping at the first precision
 * that round-trips through strtod (both are correctly rounded in the C library used here). */
#include "pyrepr.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int py_float_repr(double x, char *out) {
    if (x == 0.0) { strcpy(out, signbit(x) ? "-0.0" : "0.0"); return (int)strlen(out); }
    char buf[40];
    int prec;
    for (prec = 1; prec <= 17; prec++) {
        snprintf(buf, sizeof buf, "%.*e", prec - 1, x);
        if (strtod(buf, NULL) == x) break;
    }
    /* buf: [-]d[.ddd]e(+|-)XX */
    char digits[24]; int nd = 0, neg = 0;
    const char *p = buf;
    if (*p == '-') { neg = 1; p++; }
    while (*p && *p != 'e') { if (*p != '.') digits[nd++] = *p; p++; }
    int e = atoi(p + 1);
    while (nd > 1 && digits[nd - 1] == '0') nd--;      /* shortest: no trailing zeros */
    digits[nd] = 0;
    char *o = out;
    if (neg) *o++ = '-';
    if (e < -4 || e >= 16) {
        *o++ = digits[0];
        if (nd > 1) { *o++ = '.'; memcpy(o, digits + 1, (size_t)(nd - 1)); o += nd - 1; }
        o += snprintf(o, 8, "e%c%02d", e < 0 ? '-' : '+', e < 0 ? -e : e);   /* |e| <= 324 */
    } else if (e >= 0) {
        for (int i = 0; i <= e; i++) *o++ = i < nd ? digits[i] : '0';
        *o++ = '.';
        if (nd > e + 1) { memcpy(o, digits + e + 1, (size_t)(nd - e - 1)); o += nd - e - 1; }
        else *o++ = '0';
    } else {
        *o++ = '0'; *o++ = '.';
        for (int i = 0; i < -e - 1; i++) *o++ = '0';
        memcpy(o, digits, (size_t)nd); o += nd;
    }
    *o = 0;
    return (int)(o - out);
}
