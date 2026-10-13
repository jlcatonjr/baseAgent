"""A self-contained reference implementation of the CPython random-number operations baseAgent's Python models use.

It imports nothing from `random`; ports read it as executable pseudocode for docs/specs/rng-cpython-mt19937.spec.md,
and `make_rng_vectors.py` checks it against CPython draw for draw. Only the operations the spec covers are here:
integer and string seeding (version 2), getrandbits, random, _randbelow, randint, choice and shuffle.
"""
from hashlib import sha512

N, M = 624, 397
MATRIX_A, UPPER, LOWER, MASK32 = 0x9908B0DF, 0x80000000, 0x7FFFFFFF, 0xFFFFFFFF


class MT19937:
    def __init__(self, seed):
        self.mt = [0] * N
        self.mti = N + 1
        self.seed(seed)

    # ---------------------------------------------------------------- seeding (CPython Modules/_randommodule.c)
    def _init_genrand(self, s):
        mt = self.mt
        mt[0] = s & MASK32
        for i in range(1, N):
            mt[i] = (1812433253 * (mt[i - 1] ^ (mt[i - 1] >> 30)) + i) & MASK32
        self.mti = N

    def _init_by_array(self, key):
        self._init_genrand(19650218)
        mt, i, j = self.mt, 1, 0
        for _ in range(max(N, len(key))):
            mt[i] = ((mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1664525)) + key[j] + j) & MASK32
            i += 1; j += 1
            if i >= N:
                mt[0] = mt[N - 1]; i = 1
            if j >= len(key):
                j = 0
        for _ in range(N - 1):
            mt[i] = ((mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1566083941)) - i) & MASK32
            i += 1
            if i >= N:
                mt[0] = mt[N - 1]; i = 1
        mt[0] = 0x80000000

    def seed(self, a):
        if isinstance(a, str):                       # version 2: the bytes followed by their SHA-512 digest
            b = a.encode("utf-8")
            a = int.from_bytes(b + sha512(b).digest(), "big")
        elif isinstance(a, int):
            a = abs(a)
        else:
            raise TypeError("the spec covers int and str seeds only")
        key = []
        while a:                                     # 32-bit words, least significant first
            key.append(a & MASK32); a >>= 32
        self._init_by_array(key or [0])

    # ---------------------------------------------------------------- generation
    def genrand_uint32(self):
        mt = self.mt
        if self.mti >= N:
            for k in range(N):
                y = (mt[k] & UPPER) | (mt[(k + 1) % N] & LOWER)
                mt[k] = mt[(k + M) % N] ^ (y >> 1) ^ (MATRIX_A if y & 1 else 0)
            self.mti = 0
        y = mt[self.mti]; self.mti += 1
        y ^= y >> 11
        y ^= (y << 7) & 0x9D2C5680
        y ^= (y << 15) & 0xEFC60000
        y ^= y >> 18
        return y & MASK32

    def getrandbits(self, k):
        if k < 0:
            raise ValueError("k must be non-negative")
        if k == 0:
            return 0
        if k <= 32:
            return self.genrand_uint32() >> (32 - k)
        r, shift = 0, 0
        while k > 0:                                 # words least significant first; the last one truncated
            w = self.genrand_uint32()
            if k < 32:
                w >>= 32 - k
            r |= w << shift
            shift += 32; k -= 32
        return r

    def random(self):
        a, b = self.genrand_uint32() >> 5, self.genrand_uint32() >> 6
        return (a * 67108864.0 + b) * (1.0 / 9007199254740992.0)

    def _randbelow(self, n):
        k = n.bit_length()
        r = self.getrandbits(k)
        while r >= n:                                # rejection sampling: no modulo bias
            r = self.getrandbits(k)
        return r

    def randint(self, a, b):
        return a + self._randbelow(b - a + 1)

    def choice(self, seq):
        if not seq:
            raise IndexError("cannot choose from an empty sequence")
        return seq[self._randbelow(len(seq))]

    def shuffle(self, x):
        for i in reversed(range(1, len(x))):
            j = self._randbelow(i + 1)
            x[i], x[j] = x[j], x[i]


def substream_seed(model_seed, key):
    """baseAgent's substream seed string at v0.1.0 (281a8de, baseagent/model.py:72): f"{seed}\\x00{key!r}"."""
    return f"{model_seed}\x00{key!r}"
