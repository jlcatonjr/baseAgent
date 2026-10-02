# subset_rt.jl — the shared runtime of the Julia-subset ports (zi_subset.jl, schelling_subset.jl,
# sugarscape_subset.jl): arena access, the BaseAgent.jl SplitMix64 RNG, and Julia's round(x, digits=6). Each port
# `include`s it; everything here is @inline, so it compiles into the port's entry with no runtime calls.
# See wasm/julia-inguest/README.md for the subset rules.

const ARENA_SLOTS = 16384       # arena.c ARENA[16384]

@inline arena_base() = Base.llvmcall(("""declare i32 @arena_base()
  define i32 @e() #0 { %r=call i32 @arena_base() ret i32 %r }
  attributes #0={alwaysinline}""", "e"), Int32, Tuple{})

@inline P() = Ptr{Int64}(Int(arena_base()))
@inline ld(i::Int) = unsafe_load(P(), i + 1)
@inline ldi(i::Int) = Int(ld(i))
@inline st!(i::Int, v::Int64) = unsafe_store!(P(), v, i + 1)
@inline ldf(i::Int) = reinterpret(Float64, ld(i))
@inline stf!(i::Int, x::Float64) = st!(i, reinterpret(Int64, x))
@inline u(x::Int64) = reinterpret(UInt64, x)
@inline s(x::UInt64) = reinterpret(Int64, x)

# ---- RNG: BaseAgent.jl SplitMix64 (_mix64, _next!, rng_from_seed, rng_substream, int_below, randint) ---------
@inline function mix64(z::UInt64)::UInt64
    z = (z ⊻ (z >> 30)) * 0xBF58476D1CE4E5B9
    z = (z ⊻ (z >> 27)) * 0x94D049BB133111EB
    return z ⊻ (z >> 31)
end
@inline function next!(slot::Int)::UInt64           # the stream's state lives in arena slot `slot`
    st = u(ld(slot)) + 0x9E3779B97F4A7C15
    st!(slot, s(st))
    return mix64(st)
end
@inline urem(a::UInt64, b::UInt64) = Core.Intrinsics.urem_int(a, b)   # `%` would emit a DivideError throw
@inline int_below(slot::Int, n::Int)::Int = s(urem(next!(slot), u(n)))
@inline randint(slot::Int, a::Int, b::Int)::Int = a + s(urem(next!(slot), u(b - a + 1)))
@inline rng_from_seed(seed::Int)::UInt64 = mix64(u(seed) ⊻ 0x9E3779B97F4A7C15)
@inline rng_substream(seed::Int, key::Int)::UInt64 =
    mix64((u(seed) ⊻ 0x9E3779B97F4A7C15) + mix64(u(key) + 0xD1B54A32D192ED03))
"""shuffle_inplace!(rng, v) for v at arena slots base..base+n-1, drawing from the stream in slot `rng`."""
@inline function shuffle_slots!(rng::Int, base::Int, n::Int)
    for i in n:-1:2
        j = int_below(rng, i) + 1
        t = ld(base + i - 1); st!(base + i - 1, ld(base + j - 1)); st!(base + j - 1, t)
    end
end

# round(x, digits=6) exactly as Base._round_digits -> _round_invstep does it for RoundNearest (Julia 1.12
# floatfuncs.jl:76-82,110-115): y = rint(x * 10.0^6) / 10.0^6, and x itself if y is not finite. 10.0^6 is exact.
@inline function round6(x::Float64)::Float64
    y = Core.Intrinsics.rint_llvm(x * 1.0e6) / 1.0e6
    return isfinite(y) ? y : x
end
