// rng_vectors.cpp -- checks this port's generator (mt19937.hpp) and float text (pyrepr.hpp) against every case of
// docs/specs/rng/rng-vectors.json (integration plan item T4-1; spec docs/specs/rng-cpython-mt19937.spec.md §7).
//
//   rng_vectors docs/specs/rng/rng-vectors.json
//
// Prints one summary line ("cases N/N, ops N/N, patterns N/N ...") and exits 0 only when every result matches: integers as decimal strings (arbitrary
// width: getrandbits(100) and randint(1, 2**70) are compared through a small word-vector integer, never truncated),
// floats by float.hex and by repr.
#include <algorithm>
#include <cctype>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <map>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#include "mt19937.hpp"
#include "pyrepr.hpp"

using namespace v15;

// ------------------------------------------------------------------------------------------- a minimal JSON reader
struct J {
    enum T { NUL, BOOL, NUM, STR, ARR, OBJ } t = NUL;
    bool b = false;
    std::string s;                       // STR, and the raw text of NUM
    std::vector<J> a;
    std::map<std::string, J> o;
    const J& operator[](const std::string& k) const {
        auto it = o.find(k);
        if (t != OBJ || it == o.end()) throw std::runtime_error("missing key " + k);
        return it->second;
    }
};

struct Parser {
    const std::string& x;
    size_t i = 0;
    explicit Parser(const std::string& s) : x(s) {}
    void ws() { while (i < x.size() && (x[i] == ' ' || x[i] == '\n' || x[i] == '\r' || x[i] == '\t')) ++i; }
    [[noreturn]] void fail(const char* m) { throw std::runtime_error(std::string("JSON: ") + m + " at " + std::to_string(i)); }
    static void put_utf8(std::string& s, uint32_t c) {
        if (c < 0x80) s += char(c);
        else if (c < 0x800) { s += char(0xC0 | (c >> 6)); s += char(0x80 | (c & 63)); }
        else if (c < 0x10000) { s += char(0xE0 | (c >> 12)); s += char(0x80 | ((c >> 6) & 63)); s += char(0x80 | (c & 63)); }
        else { s += char(0xF0 | (c >> 18)); s += char(0x80 | ((c >> 12) & 63)); s += char(0x80 | ((c >> 6) & 63)); s += char(0x80 | (c & 63)); }
    }
    uint32_t hex4() {
        if (i + 4 > x.size()) fail("short \\u");
        uint32_t v = std::stoul(x.substr(i, 4), nullptr, 16);
        i += 4;
        return v;
    }
    std::string str() {
        if (x[i] != '"') fail("expected string");
        ++i;
        std::string s;
        while (true) {
            if (i >= x.size()) fail("unterminated string");
            char c = x[i++];
            if (c == '"') break;
            if (c != '\\') { s += c; continue; }
            char e = x[i++];
            switch (e) {
                case '"': s += '"'; break;
                case '\\': s += '\\'; break;
                case '/': s += '/'; break;
                case 'b': s += '\b'; break;
                case 'f': s += '\f'; break;
                case 'n': s += '\n'; break;
                case 'r': s += '\r'; break;
                case 't': s += '\t'; break;
                case 'u': {
                    uint32_t c1 = hex4();
                    if (c1 >= 0xD800 && c1 < 0xDC00 && i + 1 < x.size() && x[i] == '\\' && x[i + 1] == 'u') {
                        i += 2;
                        uint32_t c2 = hex4();
                        c1 = 0x10000 + ((c1 - 0xD800) << 10) + (c2 - 0xDC00);
                    }
                    put_utf8(s, c1);
                    break;
                }
                default: fail("bad escape");
            }
        }
        return s;
    }
    J val() {
        ws();
        J v;
        if (i >= x.size()) fail("eof");
        char c = x[i];
        if (c == '{') {
            v.t = J::OBJ; ++i; ws();
            if (x[i] == '}') { ++i; return v; }
            while (true) {
                ws(); std::string k = str(); ws();
                if (x[i++] != ':') fail("expected :");
                v.o[k] = val(); ws();
                if (x[i] == ',') { ++i; continue; }
                if (x[i] == '}') { ++i; break; }
                fail("expected , or }");
            }
        } else if (c == '[') {
            v.t = J::ARR; ++i; ws();
            if (x[i] == ']') { ++i; return v; }
            while (true) {
                v.a.push_back(val()); ws();
                if (x[i] == ',') { ++i; continue; }
                if (x[i] == ']') { ++i; break; }
                fail("expected , or ]");
            }
        } else if (c == '"') {
            v.t = J::STR; v.s = str();
        } else if (x.compare(i, 4, "null") == 0) { i += 4; }
        else if (x.compare(i, 4, "true") == 0) { v.t = J::BOOL; v.b = true; i += 4; }
        else if (x.compare(i, 5, "false") == 0) { v.t = J::BOOL; i += 5; }
        else {
            v.t = J::NUM;
            size_t st = i;
            while (i < x.size() && (std::isdigit((unsigned char)x[i]) || x[i] == '-' || x[i] == '+' || x[i] == '.' || x[i] == 'e' || x[i] == 'E')) ++i;
            if (st == i) fail("unexpected character");
            v.s = x.substr(st, i - st);
        }
        return v;
    }
};

// ------------------------------------------------------------------------------- wide integers (words, LS first)
using Words = std::vector<uint32_t>;

static void trim(Words& w) { while (w.size() > 1 && w.back() == 0) w.pop_back(); if (w.empty()) w.push_back(0); }

static Words from_decimal(const std::string& s) {
    Words w{0};
    for (char c : s) {
        if (c < '0' || c > '9') throw std::runtime_error("bad decimal " + s);
        uint64_t carry = uint64_t(c - '0');
        for (auto& x : w) { uint64_t v = uint64_t(x) * 10 + carry; x = uint32_t(v); carry = v >> 32; }
        if (carry) w.push_back(uint32_t(carry));
    }
    trim(w);
    return w;
}

static std::string to_decimal(Words w) {
    trim(w);
    if (w.size() == 1 && w[0] == 0) return "0";
    std::string out;
    while (!(w.size() == 1 && w[0] == 0)) {
        uint64_t rem = 0;
        for (size_t i = w.size(); i-- > 0;) { uint64_t v = (rem << 32) | w[i]; w[i] = uint32_t(v / 10); rem = v % 10; }
        out += char('0' + rem);
        trim(w);
    }
    return std::string(out.rbegin(), out.rend());
}

static unsigned bit_length(const Words& w) {
    for (size_t i = w.size(); i-- > 0;)
        if (w[i]) { unsigned b = 0; for (uint32_t t = w[i]; t; t >>= 1) ++b; return unsigned(32 * i) + b; }
    return 0;
}

static int cmp(Words a, Words b) {
    trim(a); trim(b);
    if (a.size() != b.size()) return a.size() < b.size() ? -1 : 1;
    for (size_t i = a.size(); i-- > 0;) if (a[i] != b[i]) return a[i] < b[i] ? -1 : 1;
    return 0;
}

static Words add(const Words& a, const Words& b) {
    Words r(std::max(a.size(), b.size()) + 1, 0);
    uint64_t c = 0;
    for (size_t i = 0; i < r.size(); ++i) {
        uint64_t v = c + (i < a.size() ? a[i] : 0) + (i < b.size() ? b[i] : 0);
        r[i] = uint32_t(v); c = v >> 32;
    }
    trim(r);
    return r;
}

static Words sub(const Words& a, const Words& b) {   // a >= b
    Words r(a.size(), 0);
    int64_t br = 0;
    for (size_t i = 0; i < a.size(); ++i) {
        int64_t v = int64_t(a[i]) - (i < b.size() ? int64_t(b[i]) : 0) - br;
        br = v < 0; if (v < 0) v += (int64_t(1) << 32);
        r[i] = uint32_t(v);
    }
    trim(r);
    return r;
}

// A signed integer as (negative, magnitude).
struct SInt { bool neg = false; Words mag{0}; };
static SInt parse_signed(const std::string& s) {
    SInt r;
    if (!s.empty() && s[0] == '-') { r.neg = true; r.mag = from_decimal(s.substr(1)); }
    else r.mag = from_decimal(s);
    if (r.mag.size() == 1 && r.mag[0] == 0) r.neg = false;
    return r;
}
static std::string show(const SInt& v) { return (v.neg ? "-" : "") + to_decimal(v.mag); }
static SInt s_add(const SInt& a, const SInt& b) {
    SInt r;
    if (a.neg == b.neg) { r.neg = a.neg; r.mag = add(a.mag, b.mag); }
    else if (cmp(a.mag, b.mag) >= 0) { r.neg = a.neg; r.mag = sub(a.mag, b.mag); }
    else { r.neg = b.neg; r.mag = sub(b.mag, a.mag); }
    if (r.mag.size() == 1 && r.mag[0] == 0) r.neg = false;
    return r;
}

static Words randbelow_big(PyRandom& g, const Words& n) {
    unsigned k = bit_length(n);
    Words r = g.getrandbits_words(k);
    while (cmp(r, n) >= 0) r = g.getrandbits_words(k);
    return r;
}

// ----------------------------------------------------------------------------------------------- the checks
static int checked = 0, failed = 0;
static void expect(bool ok, const std::string& what) {
    ++checked;
    if (!ok) { ++failed; if (failed <= 20) std::fprintf(stderr, "MISMATCH: %s\n", what.c_str()); }
}
static void expect_float(double v, const J& want, const std::string& where) {
    expect(py_float_hex(v) == want["hex"].s, where + " hex " + py_float_hex(v) + " != " + want["hex"].s);
    expect(py_repr(v) == want["repr"].s, where + " repr " + py_repr(v) + " != " + want["repr"].s);
}

static PyRandom seed_from(const J& seed) {
    if (seed["type"].s == "str") return PyRandom::from_string(seed["value"].s);
    SInt v = parse_signed(seed["value"].s);   // abs(a): the sign is dropped
    return PyRandom::from_words(v.mag);
}

int main(int argc, char** argv) {
    if (argc != 2) { std::fprintf(stderr, "usage: rng_vectors <rng-vectors.json>\n"); return 2; }
    try {
        std::ifstream f(argv[1], std::ios::binary);
        if (!f) throw std::runtime_error(std::string("cannot open ") + argv[1]);
        std::stringstream ss; ss << f.rdbuf();
        std::string text = ss.str();
        Parser p(text);
        J doc = p.val();
        if (doc["schema"].s != "baseagent-rng-vectors/v1") throw std::runtime_error("unexpected schema");
        int ncases = 0, nops = 0, cases_ok = 0, ops_ok = 0;
        for (const J& c : doc["cases"].a) {
            ++ncases;
            int case_fail0 = failed;
            PyRandom g = seed_from(c["seed"]);
            std::string tag = "seed " + c["seed"]["value"].s;
            for (const J& op : c["ops"].a) {
                ++nops;
                int op_fail0 = failed;
                const std::string& name = op["op"].s;
                const J& args = op["args"];
                const J& res = op["result"];
                std::string where = tag + " " + name;
                if (name == "getrandbits") {
                    unsigned k = unsigned(std::stoul(args.a[0].s));
                    expect(to_decimal(g.getrandbits_words(k)) == res.s, where + "(" + args.a[0].s + ")");
                } else if (name == "random") {
                    expect_float(g.random(), res, where);
                } else if (name == "randint") {
                    SInt a = parse_signed(args.a[0].s), b = parse_signed(args.a[1].s);
                    SInt neg_a = a; neg_a.neg = !a.neg; if (neg_a.mag.size() == 1 && neg_a.mag[0] == 0) neg_a.neg = false;
                    SInt span = s_add(b, neg_a);                     // b - a
                    if (span.neg) throw std::runtime_error("randint: empty range");
                    Words n = add(span.mag, Words{1});
                    SInt r; r.mag = randbelow_big(g, n);
                    expect(show(s_add(a, r)) == res.s, where + "(" + args.a[0].s + "," + args.a[1].s + ")");
                } else if (name == "choice") {
                    std::vector<std::string> seq;
                    for (const J& e : args.a[0].a) seq.push_back(e.s);
                    expect(g.choice(seq) == res.s, where);
                } else if (name == "shuffle") {
                    int n = std::stoi(args.a[0].s);
                    std::vector<int> x(n);
                    for (int i = 0; i < n; ++i) x[i] = i;
                    g.shuffle(x);
                    bool ok = res.a.size() == size_t(n);
                    for (int i = 0; ok && i < n; ++i) ok = std::to_string(x[i]) == res.a[i].s;
                    expect(ok, where + "(" + args.a[0].s + ")");
                } else {
                    throw std::runtime_error("unknown op " + name);
                }
                if (failed == op_fail0) ++ops_ok;
            }
            if (failed == case_fail0) ++cases_ok;
        }
        int nscen = 0, nsteps = 0, scen_ok = 0, steps_ok = 0;
        for (const J& sc : doc["experiment1_pattern"].a) {
            ++nscen;
            int scen_fail0 = failed;
            int64_t ms = std::stoll(sc["model_seed"].s);
            int nt = std::stoi(sc["n_traders"].s);
            PyRandom m = PyRandom::from_int(ms);
            std::vector<PyRandom> subs;
            for (int aid = 0; aid < nt; ++aid) {
                std::string key = std::to_string(ms);
                key += '\0';
                key += std::to_string(aid);                  // f"{seed}\x00{aid!r}" for an integer key
                subs.push_back(PyRandom::from_string(key));
            }
            std::string tag = "pattern seed " + sc["model_seed"].s;
            for (const J& st : sc["steps"].a) {
                ++nsteps;
                int step_fail0 = failed;
                const std::string& name = st["op"].s;
                const J& args = st["args"];
                const J& res = st["result"];
                if (name == "substream") {
                    int aid = std::stoi(args.a[0].s);
                    for (size_t i = 0; i < res.a.size(); ++i)
                        expect_float(subs[size_t(aid)].random(), res.a[i], tag + " substream " + args.a[0].s);
                } else if (name == "model.shuffle") {
                    std::vector<int> order(nt);
                    for (int i = 0; i < nt; ++i) order[i] = i;
                    m.shuffle(order);
                    bool ok = res.a.size() == size_t(nt);
                    for (int i = 0; ok && i < nt; ++i) ok = std::to_string(order[i]) == res.a[i].s;
                    expect(ok, tag + " model.shuffle " + args.a[0].s);
                } else if (name == "substream.randint") {
                    int aid = std::stoi(args.a[0].s);
                    int64_t lo = std::stoll(args.a[1].s), hi = std::stoll(args.a[2].s);
                    expect(std::to_string(subs[size_t(aid)].randint(lo, hi)) == res.s,
                           tag + " substream.randint " + args.a[0].s);
                } else {
                    throw std::runtime_error("unknown pattern op " + name);
                }
                if (failed == step_fail0) ++steps_ok;
            }
            if (failed == scen_fail0) ++scen_ok;
        }
        std::printf("rng-vectors: cases %d/%d, ops %d/%d, patterns %d/%d (pattern steps %d/%d; %d checks, %d "
                    "mismatches): %s\n", cases_ok, ncases, ops_ok, nops, scen_ok, nscen, steps_ok, nsteps, checked, failed,
                    failed ? "FAIL" : "PASS");
        return failed ? 1 : 0;
    } catch (const std::exception& e) {
        std::fprintf(stderr, "ERROR %s\n", e.what());
        return 2;
    }
}
