// mt19937.hpp -- CPython's random.Random (MT19937, version-2 seeding), as docs/specs/rng-cpython-mt19937.spec.md
// specifies it and docs/specs/rng/rng_reference.py implements it. Only the operations that spec covers:
// integer and string seeding, getrandbits, random, _randbelow, randint, choice and shuffle.
#pragma once

#include <cstdint>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#include "hashes.hpp"

namespace v15 {

class PyRandom {
public:
    static constexpr int N = 624, M = 397;

    // An integer seed: abs(a) split into 32-bit words, least significant first ([0] for zero).
    static PyRandom from_int(int64_t a) {
        uint64_t u = a < 0 ? uint64_t(0) - uint64_t(a) : uint64_t(a);
        return from_magnitude(u);
    }
    static PyRandom from_magnitude(uint64_t u) {
        std::vector<uint32_t> key;
        while (u) { key.push_back(uint32_t(u & 0xFFFFFFFFu)); u >>= 32; }
        return from_words(key);
    }
    // A string seed (version 2): int.from_bytes(b + sha512(b).digest(), "big"), b the UTF-8 bytes.
    static PyRandom from_string(const std::string& utf8) {
        std::vector<uint8_t> b(utf8.begin(), utf8.end());
        Sha512 h;
        h.update(b.data(), b.size());
        uint8_t d[64];
        h.digest(d);
        b.insert(b.end(), d, d + 64);
        // Big-endian bytes -> 32-bit words, least significant first.
        std::vector<uint32_t> key;
        size_t n = b.size();
        for (size_t end = n; end > 0;) {
            size_t start = end >= 4 ? end - 4 : 0;
            uint32_t w = 0;
            for (size_t i = start; i < end; ++i) w = (w << 8) | b[i];
            key.push_back(w);
            end = start;
        }
        while (!key.empty() && key.back() == 0) key.pop_back();   // Python's `while a:` stops at the top word
        return from_words(key);
    }
    // The key as init_by_array receives it (an empty key means the integer 0, i.e. [0]).
    static PyRandom from_words(std::vector<uint32_t> key) {
        while (!key.empty() && key.back() == 0) key.pop_back();
        if (key.empty()) key.push_back(0);
        PyRandom r;
        r.init_by_array(key);
        return r;
    }

    uint32_t genrand_uint32() {
        static const uint32_t MATRIX_A = 0x9908B0DFu, UPPER = 0x80000000u, LOWER = 0x7FFFFFFFu;
        if (mti_ >= N) {
            int k;
            for (k = 0; k < N - M; ++k) {
                uint32_t y = (mt_[k] & UPPER) | (mt_[k + 1] & LOWER);
                mt_[k] = mt_[k + M] ^ (y >> 1) ^ ((y & 1u) ? MATRIX_A : 0u);
            }
            for (; k < N - 1; ++k) {
                uint32_t y = (mt_[k] & UPPER) | (mt_[k + 1] & LOWER);
                mt_[k] = mt_[k + (M - N)] ^ (y >> 1) ^ ((y & 1u) ? MATRIX_A : 0u);
            }
            uint32_t y = (mt_[N - 1] & UPPER) | (mt_[0] & LOWER);
            mt_[N - 1] = mt_[M - 1] ^ (y >> 1) ^ ((y & 1u) ? MATRIX_A : 0u);
            mti_ = 0;
        }
        uint32_t y = mt_[mti_++];
        y ^= y >> 11;
        y ^= (y << 7) & 0x9D2C5680u;
        y ^= (y << 15) & 0xEFC60000u;
        y ^= y >> 18;
        return y;
    }

    // getrandbits(k) for any k >= 0: words least significant first; the last one truncated.
    std::vector<uint32_t> getrandbits_words(unsigned k) {
        std::vector<uint32_t> out;
        if (k == 0) { out.push_back(0); return out; }
        if (k <= 32) { out.push_back(genrand_uint32() >> (32 - k)); return out; }
        while (k > 0) {
            uint32_t w = genrand_uint32();
            if (k < 32) w >>= (32 - k);
            out.push_back(w);
            k = k >= 32 ? k - 32 : 0;
        }
        return out;
    }
    // getrandbits(k) for k <= 64 as an integer.
    uint64_t getrandbits64(unsigned k) {
        if (k > 64) throw std::invalid_argument("getrandbits64: k > 64");
        std::vector<uint32_t> w = getrandbits_words(k);
        uint64_t r = 0;
        for (size_t i = w.size(); i-- > 0;) r = (r << 32) | w[i];
        return r;
    }

    // random(): (a * 2^26 + b) / 2^53, exact in binary64.
    double random() {
        uint32_t a = genrand_uint32() >> 5, b = genrand_uint32() >> 6;
        return (double(a) * 67108864.0 + double(b)) * (1.0 / 9007199254740992.0);
    }

    // _randbelow(n) for 1 <= n < 2^64: rejection sampling on getrandbits(n.bit_length()).
    uint64_t randbelow(uint64_t n) {
        if (n == 0) throw std::invalid_argument("randbelow(0)");
        unsigned k = 0;
        for (uint64_t t = n; t; t >>= 1) ++k;
        uint64_t r = getrandbits64(k);
        while (r >= n) r = getrandbits64(k);
        return r;
    }
    // randint(a, b) = a + _randbelow(b - a + 1), for ranges that fit 64 bits.
    int64_t randint(int64_t a, int64_t b) {
        if (b < a) throw std::invalid_argument("randint: empty range");
        return a + int64_t(randbelow(uint64_t(b - a) + 1));
    }
    template <class T>
    void shuffle(std::vector<T>& x) {
        for (size_t i = x.size(); i-- > 1;) {
            size_t j = size_t(randbelow(uint64_t(i) + 1));
            std::swap(x[i], x[j]);
        }
    }
    template <class T>
    const T& choice(const std::vector<T>& seq) {
        if (seq.empty()) throw std::out_of_range("choice from an empty sequence");
        return seq[size_t(randbelow(seq.size()))];
    }

private:
    PyRandom() = default;
    void init_genrand(uint32_t s) {
        mt_[0] = s;
        for (int i = 1; i < N; ++i) mt_[i] = 1812433253u * (mt_[i - 1] ^ (mt_[i - 1] >> 30)) + uint32_t(i);
        mti_ = N;
    }
    void init_by_array(const std::vector<uint32_t>& key) {
        init_genrand(19650218u);
        int i = 1;
        size_t j = 0;
        size_t klen = key.size();
        for (size_t k = (size_t(N) > klen ? size_t(N) : klen); k; --k) {
            mt_[i] = (mt_[i] ^ ((mt_[i - 1] ^ (mt_[i - 1] >> 30)) * 1664525u)) + key[j] + uint32_t(j);
            ++i; ++j;
            if (i >= N) { mt_[0] = mt_[N - 1]; i = 1; }
            if (j >= klen) j = 0;
        }
        for (int k = N - 1; k; --k) {
            mt_[i] = (mt_[i] ^ ((mt_[i - 1] ^ (mt_[i - 1] >> 30)) * 1566083941u)) - uint32_t(i);
            ++i;
            if (i >= N) { mt_[0] = mt_[N - 1]; i = 1; }
        }
        mt_[0] = 0x80000000u;
    }
    uint32_t mt_[N];
    int mti_ = N + 1;
};

}  // namespace v15
