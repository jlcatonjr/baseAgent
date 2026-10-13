// pyrepr.hpp -- Python's repr(float) and float.hex() for finite IEEE-754 binary64 values.
//
// repr: the shortest digit string that round-trips (std::to_chars, C++17 <charconv>), laid out as CPython's
// float_repr_style 'short' does: plain decimal when 1e-4 <= |x| < 1e16, always with a fractional part ("1.0");
// otherwise exponent notation with an explicit sign and at least two exponent digits ("1e-05", "2.5e+20").
// -0.0 keeps its sign. Non-finite values do not occur in v15 streams and are refused.
#pragma once

#include <charconv>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <stdexcept>
#include <string>

namespace v15 {

inline void append_py_repr(std::string& out, double x) {
    if (!std::isfinite(x)) throw std::domain_error("non-finite float in the event stream");
    if (x == 0.0) { out += std::signbit(x) ? "-0.0" : "0.0"; return; }
    char buf[64];
    auto res = std::to_chars(buf, buf + sizeof buf, x, std::chars_format::scientific);
    if (res.ec != std::errc()) throw std::runtime_error("to_chars failed");
    // buf: [-]d[.ddd]e[+-]XX
    const char* p = buf;
    const char* end = res.ptr;
    bool neg = false;
    if (*p == '-') { neg = true; ++p; }
    std::string digits;
    while (p < end && *p != 'e') { if (*p != '.') digits += *p; ++p; }
    int exp10 = std::atoi(std::string(p + 1, end).c_str());   // value = 0.d1d2... * 10^(exp10+1)
    while (digits.size() > 1 && digits.back() == '0') digits.pop_back();
    int decpt = exp10 + 1;                                   // digits d1 d2 ... with the point after decpt digits
    if (neg) out += '-';
    if (decpt > -4 && decpt <= 16) {
        if (decpt <= 0) {
            out += "0.";
            out.append(size_t(-decpt), '0');
            out += digits;
        } else if (size_t(decpt) >= digits.size()) {
            out += digits;
            out.append(size_t(decpt) - digits.size(), '0');
            out += ".0";
        } else {
            out.append(digits, 0, size_t(decpt));
            out += '.';
            out.append(digits, size_t(decpt), std::string::npos);
        }
    } else {
        out += digits[0];
        if (digits.size() > 1) { out += '.'; out.append(digits, 1, std::string::npos); }
        out += 'e';
        int e = decpt - 1;
        out += e < 0 ? '-' : '+';
        int ae = e < 0 ? -e : e;
        if (ae < 10) out += '0';
        out += std::to_string(ae);
    }
}

inline std::string py_repr(double x) { std::string s; append_py_repr(s, x); return s; }

// float.hex(): "0x1.<13 hex digits>p<exp>" for normal numbers (trailing zeros kept, as CPython does),
// "0x0.0p+0" for zero, "0x0.<13>p-1022" for subnormals.
inline std::string py_float_hex(double x) {
    if (!std::isfinite(x)) throw std::domain_error("non-finite");
    uint64_t bits;
    std::memcpy(&bits, &x, 8);
    std::string s = (bits >> 63) ? "-" : "";
    int e = int((bits >> 52) & 0x7FF);
    uint64_t m = bits & ((uint64_t(1) << 52) - 1);
    if (e == 0 && m == 0) return s + "0x0.0p+0";
    static const char* H = "0123456789abcdef";
    std::string frac(13, '0');
    for (int i = 0; i < 13; ++i) frac[12 - i] = H[(m >> (4 * i)) & 15];
    int ex = e == 0 ? -1022 : e - 1023;
    s += e == 0 ? "0x0." : "0x1.";
    s += frac;
    s += 'p';
    s += ex < 0 ? "-" : "+";
    s += std::to_string(ex < 0 ? -ex : ex);
    return s;
}

}  // namespace v15
