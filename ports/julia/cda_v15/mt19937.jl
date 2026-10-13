# CPython-semantics MT19937 (docs/specs/rng-cpython-mt19937.spec.md; executable pseudocode in
# docs/specs/rng/rng_reference.py). Julia's own `Random` is deliberately NOT used: its seeding and
# integer sampling differ from CPython's. Covered operations only: integer and string seeding
# (CPython version-2), genrand_uint32, getrandbits (any k, BigInt above 64 bits), random,
# _randbelow (rejection sampling), randint, choice and shuffle.

using SHA

const MT_N = 624
const MT_M = 397
const MATRIX_A = 0x9908b0df
const UPPER_MASK = 0x80000000
const LOWER_MASK = 0x7fffffff

mutable struct PyRandom
    mt::Vector{UInt32}
    mti::Int
end

function init_genrand!(r::PyRandom, s::UInt32)
    mt = r.mt
    mt[1] = s
    for i in 1:(MT_N - 1)                      # Python index i == Julia index i+1
        prev = mt[i]
        mt[i + 1] = UInt32(1812433253) * (prev ⊻ (prev >> 30)) + UInt32(i)   # wraps mod 2^32
    end
    r.mti = MT_N
    return r
end

function init_by_array!(r::PyRandom, key::Vector{UInt32})
    init_genrand!(r, UInt32(19650218))
    mt = r.mt
    i, j = 1, 0                                # Python indices
    klen = length(key)
    for _ in 1:max(MT_N, klen)
        prev = mt[i]                           # mt[i-1] (Python) is Julia mt[i]
        mt[i + 1] = (mt[i + 1] ⊻ ((prev ⊻ (prev >> 30)) * UInt32(1664525))) + key[j + 1] + UInt32(j)
        i += 1; j += 1
        if i >= MT_N
            mt[1] = mt[MT_N]; i = 1
        end
        if j >= klen
            j = 0
        end
    end
    for _ in 1:(MT_N - 1)
        prev = mt[i]
        mt[i + 1] = (mt[i + 1] ⊻ ((prev ⊻ (prev >> 30)) * UInt32(1566083941))) - UInt32(i)
        i += 1
        if i >= MT_N
            mt[1] = mt[MT_N]; i = 1
        end
    end
    mt[1] = 0x80000000
    return r
end

"Split a non-negative integer into 32-bit words, least significant first ([0] for zero)."
function int_words(a::Integer)
    a = big(a)
    key = UInt32[]
    while a != 0
        push!(key, UInt32(a & 0xffffffff)); a >>= 32
    end
    isempty(key) && push!(key, 0x00000000)
    return key
end

"Words of the big-endian integer whose bytes are `b` (least significant word first, high zero words dropped)."
function bytes_words(b::Vector{UInt8})
    key = UInt32[]
    n = length(b)
    hi = n
    while hi >= 1
        lo = max(1, hi - 3)
        w = UInt32(0)
        for k in lo:hi
            w = (w << 8) | UInt32(b[k])
        end
        push!(key, w)
        hi = lo - 1
    end
    while !isempty(key) && key[end] == 0
        pop!(key)
    end
    isempty(key) && push!(key, 0x00000000)
    return key
end

PyRandom(seed::Integer) = init_by_array!(PyRandom(zeros(UInt32, MT_N), MT_N + 1), int_words(abs(big(seed))))

function PyRandom(seed::AbstractString)
    b = Vector{UInt8}(codeunits(String(seed)))
    return init_by_array!(PyRandom(zeros(UInt32, MT_N), MT_N + 1), bytes_words(vcat(b, sha512(b))))
end

"baseAgent's substream seed for an integer key: f\"{seed}\\x00{aid!r}\"."
substream_seed(seed::Integer, aid::Integer) = string(seed, '\0', aid)

function genrand_uint32(r::PyRandom)::UInt32
    mt = r.mt
    if r.mti >= MT_N
        @inbounds for k in 0:(MT_N - 1)
            y = (mt[k + 1] & UPPER_MASK) | (mt[mod(k + 1, MT_N) + 1] & LOWER_MASK)
            mt[k + 1] = mt[mod(k + MT_M, MT_N) + 1] ⊻ (y >> 1) ⊻ ((y & 0x1) != 0 ? MATRIX_A : 0x00000000)
        end
        r.mti = 0
    end
    @inbounds y = mt[r.mti + 1]
    r.mti += 1
    y ⊻= y >> 11
    y ⊻= (y << 7) & 0x9d2c5680
    y ⊻= (y << 15) & 0xefc60000
    y ⊻= y >> 18
    return y
end

"getrandbits(k): an Int when the value fits Int64, else a BigInt (never truncated)."
function getrandbits(r::PyRandom, k::Integer)
    k < 0 && throw(ArgumentError("k must be non-negative"))
    k == 0 && return 0
    k <= 32 && return Int(genrand_uint32(r) >> (32 - k))
    acc = big(0)
    shift = 0
    while k > 0
        w = genrand_uint32(r)
        if k < 32
            w >>= (32 - k)
        end
        acc |= big(w) << shift
        shift += 32; k -= 32
    end
    return acc <= typemax(Int) ? Int(acc) : acc
end

function random(r::PyRandom)::Float64
    a = genrand_uint32(r) >> 5
    b = genrand_uint32(r) >> 6
    return (Float64(a) * 67108864.0 + Float64(b)) * (1.0 / 9007199254740992.0)
end

bit_length(n::Integer) = n == 0 ? 0 : (n isa BigInt ? ndigits(n; base=2) : 64 - leading_zeros(Int64(n)))

function randbelow(r::PyRandom, n::Integer)
    n >= 1 || throw(ArgumentError("n must be positive"))
    k = bit_length(n)
    x = getrandbits(r, k)
    while x >= n
        x = getrandbits(r, k)
    end
    return x
end

"Fast path for the small n Experiment 1 uses (bit length ≤ 32)."
function randbelow_small(r::PyRandom, n::Int)::Int
    k = 64 - leading_zeros(n)
    if k > 32
        return Int(randbelow(r, n))
    end
    x = Int(genrand_uint32(r) >> (32 - k))
    while x >= n
        x = Int(genrand_uint32(r) >> (32 - k))
    end
    return x
end

randint(r::PyRandom, a::Int, b::Int) = a + randbelow_small(r, b - a + 1)
randint(r::PyRandom, a::Integer, b::Integer) = a + randbelow(r, big(b) - big(a) + 1)

choice(r::PyRandom, seq::AbstractVector) =
    isempty(seq) ? throw(ArgumentError("cannot choose from an empty sequence")) : seq[randbelow_small(r, length(seq)) + 1]

function shuffle!(r::PyRandom, x::AbstractVector)
    for i in (length(x) - 1):-1:1             # Python index i
        j = randbelow_small(r, i + 1)
        x[i + 1], x[j + 1] = x[j + 1], x[i + 1]
    end
    return x
end
