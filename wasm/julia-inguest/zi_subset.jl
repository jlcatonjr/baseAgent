# zi_subset.jl — a "Julia-subset port" of ports/julia/models/zi_traders.jl that compiles to a linear-memory
# wasm32 core with NO Julia runtime (route J-c of P0-JULIA-SPIKE; tmp/by-week/2026-W40/wasm-in-guest-models).
#
# Why a subset: Julia's own zi model uses Vector, IdDict, Union{Nothing,Int} and abstract-type dispatch, all of
# which need the Julia runtime and GC, which do not exist in the guest. This file restates the SAME model with
# only scalar code: every piece of state is an Int64 slot in a static arena (arena.c), reached by raw pointer.
# It must stay a faithful restatement. Each function below names the native function it mirrors, and the
# equivalence check (run-zi.mjs) compares the END line with native Julia for the same seed and stub.
#
# Rules that keep the IR free of runtime calls (checked by build-inguest-julia.sh: the core may import only
# $root."ask-zi"):
#   - no arrays, tuples of variable size, strings, Symbols, Dicts or `Union{Nothing,...}`;
#   - unsigned remainder via the raw intrinsic (`%` on integers emits a DivideError throw);
#   - integer<->unsigned via `reinterpret` (UInt64(::Int) emits an InexactError throw), and narrowing via
#     `x % Int32` (Int32(::Int) also throws).
#
# Decision seam: the scalar import $root."ask-zi"(role, lo, hi, bid, ask, ceiling, rule) -> index in [0,n),
# or anything else to fall back to the rule (mirrors ba_augmented_pick_zi in the native port; bid/ask = -1 when
# no standing order). Wiring it to the typed decider of wit-model/ waits on P0-WIT/P0-HOST.

const N_BUYERS = 20
const N_AGENTS = 40
const CEILING = 200
const MAX_TICKS = 200          # run_period! max_ticks
const QUIESCENCE = 8           # run_period! quiescence

# ---- Arena layout (Int64 slots; arena.c) ------------------------------------------------------------------
const S_MODEL_RNG = 0          # ZIMarketModel.rng
const S_BID_P = 1; const S_BID_A = 2       # Market.best_bid (price, agent); agent -1 = none
const S_ASK_P = 3; const S_ASK_A = 4       # Market.best_ask
const S_TX = 5                 # length(m.market.transactions) this period
const S_TRADES = 6             # trades over all periods
const S_PRICE_SUM = 7          # sum of all execution prices
const S_REALIZED = 8           # realized surplus over all periods
const S_TICKS = 9              # ZIMarketModel.ticks
const A_ROLE = 16              # per-agent arrays, 40 slots each: role 0 buyer / 1 seller
const A_VAL = 56               # valuation
const A_ACTIVE = 96
const A_SURPLUS = 136
const A_RNG = 176              # private RNGStream state
const A_FILL = 216             # Market.fills[agent]; -1 = none
const A_ORDER = 256            # schedule_step! activation order
const M_OUT = 300              # 4 Float64 results (bit patterns): ce_price, mean_price, efficiency, trades
const ARENA_SLOTS = 1024       # arena.c ARENA[1024]
# Layout checks, evaluated when the IR is emitted: blocks in order, no overlap, all inside the arena.
@assert S_TICKS < A_ROLE && A_ROLE + N_AGENTS <= A_VAL && A_VAL + N_AGENTS <= A_ACTIVE &&
        A_ACTIVE + N_AGENTS <= A_SURPLUS && A_SURPLUS + N_AGENTS <= A_RNG && A_RNG + N_AGENTS <= A_FILL &&
        A_FILL + N_AGENTS <= A_ORDER && A_ORDER + N_AGENTS <= M_OUT && M_OUT + 4 <= ARENA_SLOTS

@inline arena_base() = Base.llvmcall(("""declare i32 @arena_base()
  define i32 @e() #0 { %r=call i32 @arena_base() ret i32 %r }
  attributes #0={alwaysinline}""", "e"), Int32, Tuple{})
@inline ask_zi(role::Int32, lo::Int32, hi::Int32, bid::Int32, ask::Int32, ceil::Int32, rule::Int32) =
  Base.llvmcall(("""declare i32 @i_ask_zi(i32,i32,i32,i32,i32,i32,i32) #1
  define i32 @e(i32 %a,i32 %b,i32 %c,i32 %d,i32 %f,i32 %g,i32 %h) #0 {
    %r=call i32 @i_ask_zi(i32 %a,i32 %b,i32 %c,i32 %d,i32 %f,i32 %g,i32 %h) ret i32 %r }
  attributes #0={alwaysinline}
  attributes #1={"wasm-import-module"="\$root" "wasm-import-name"="ask-zi"}""", "e"),
  Int32, Tuple{Int32,Int32,Int32,Int32,Int32,Int32,Int32}, role, lo, hi, bid, ask, ceil, rule)

@inline P() = Ptr{Int64}(Int(arena_base()))
@inline ld(i::Int) = unsafe_load(P(), i + 1)
@inline st!(i::Int, v::Int64) = unsafe_store!(P(), v, i + 1)
@inline u(x::Int64) = reinterpret(UInt64, x)
@inline s(x::UInt64) = reinterpret(Int64, x)

# ---- RNG: BaseAgent.jl SplitMix64 (_mix64, _next!, rng_from_seed, rng_substream, randint) -----------------
@inline function mix64(z::UInt64)::UInt64
    z = (z ⊻ (z >> 30)) * 0xBF58476D1CE4E5B9
    z = (z ⊻ (z >> 27)) * 0x94D049BB133111EB
    return z ⊻ (z >> 31)
end
@inline function next!(slot::Int)::UInt64
    st = u(ld(slot)) + 0x9E3779B97F4A7C15
    st!(slot, s(st))
    return mix64(st)
end
@inline urem(a::UInt64, b::UInt64) = Core.Intrinsics.urem_int(a, b)
@inline int_below(slot::Int, n::Int)::Int = s(urem(next!(slot), u(n)))
@inline randint(slot::Int, a::Int, b::Int)::Int = a + s(urem(next!(slot), u(b - a + 1)))
@inline rng_from_seed(seed::Int)::UInt64 = mix64(u(seed) ⊻ 0x9E3779B97F4A7C15)
@inline rng_substream(seed::Int, key::Int)::UInt64 =
    mix64((u(seed) ⊻ 0x9E3779B97F4A7C15) + mix64(u(key) + 0xD1B54A32D192ED03))

# ---- Market (reset_period!, _execute!, submit_bid!, submit_ask!) ------------------------------------------
@inline function execute!(buyer::Int, seller::Int, price::Int)
    st!(A_FILL + buyer, price); st!(A_FILL + seller, price)
    st!(S_TX, ld(S_TX) + 1); st!(S_TRADES, ld(S_TRADES) + 1); st!(S_PRICE_SUM, ld(S_PRICE_SUM) + price)
    st!(S_BID_A, -1); st!(S_ASK_A, -1)        # clear the book after a trade
end
@inline function submit_bid!(a::Int, price::Int)::Int
    if ld(S_ASK_A) >= 0 && price >= ld(S_ASK_P)
        exec = ld(S_ASK_P)                     # execute at the STANDING ask
        execute!(a, ld(S_ASK_A), exec)
        return exec
    end
    if ld(S_BID_A) < 0 || price > ld(S_BID_P)
        st!(S_BID_P, price); st!(S_BID_A, a)   # improve the book
    end
    return -1
end
@inline function submit_ask!(a::Int, price::Int)::Int
    if ld(S_BID_A) >= 0 && price <= ld(S_BID_P)
        exec = ld(S_BID_P)                     # execute at the STANDING bid
        execute!(ld(S_BID_A), a, exec)
        return exec
    end
    if ld(S_ASK_A) < 0 || price < ld(S_ASK_P)
        st!(S_ASK_P, price); st!(S_ASK_A, a)
    end
    return -1
end

# ---- Trader (_settle!, step!, ba_augmented_pick_zi) --------------------------------------------------------
@inline function settle!(a::Int, price::Int)
    v = ld(A_VAL + a)
    st!(A_SURPLUS + a, ld(A_ROLE + a) == 0 ? v - price : price - v)
    st!(A_ACTIVE + a, 0)
end
@inline function pick_zi(role::Int, lo::Int, hi::Int, bid::Int, ask::Int, rule::Int)::Int
    hi < lo && return rule
    n = hi - lo + 1
    # `x % Int32` is a wrapping (unchecked) narrowing; every value here fits in 32 bits, so it is exact.
    v = Int(ask_zi(role % Int32, lo % Int32, hi % Int32, bid % Int32, ask % Int32, CEILING % Int32, (rule - lo) % Int32))
    return (v >= 0 && v < n) ? lo + v : rule   # fail closed to the rule price
end
@inline function trader_step!(a::Int)
    ld(A_ACTIVE + a) == 0 && return
    fill = ld(A_FILL + a)
    if fill >= 0                               # filled while standing in the book
        settle!(a, fill); return
    end
    bidq = ld(S_BID_A) >= 0 ? ld(S_BID_P) : -1
    askq = ld(S_ASK_A) >= 0 ? ld(S_ASK_P) : -1
    v = ld(A_VAL + a)
    if ld(A_ROLE + a) == 0
        rule = randint(A_RNG + a, 1, v)        # buyer never bids above its value
        res = submit_bid!(a, pick_zi(0, 1, v, bidq, askq, rule))
    else
        rule = randint(A_RNG + a, v, CEILING)  # seller never asks below its cost
        res = submit_ask!(a, pick_zi(1, v, CEILING, bidq, askq, rule))
    end
    res >= 0 && settle!(a, res)
    return
end

# ---- Model (ZIMarketModel, run_period!, schedule_step!(RandomActivation), run_simulation) -----------------
@inline function init!(seed::Int)
    st!(S_MODEL_RNG, s(rng_from_seed(seed)))
    for k in 0:N_AGENTS-1
        buyer = k < N_BUYERS
        st!(A_ROLE + k, buyer ? 0 : 1)
        st!(A_VAL + k, buyer ? 200 - 10k : 10 + 10 * (k - N_BUYERS))   # make_schedule
        st!(A_RNG + k, s(rng_substream(seed, k)))                        # aid = k
    end
    st!(S_TRADES, 0); st!(S_PRICE_SUM, 0); st!(S_REALIZED, 0); st!(S_TICKS, 0)
end
@inline function run_period!()
    st!(S_BID_A, -1); st!(S_ASK_A, -1); st!(S_TX, 0)
    for k in 0:N_AGENTS-1
        st!(A_FILL + k, -1); st!(A_ACTIVE + k, 1); st!(A_SURPLUS + k, 0)
    end
    stale = 0
    for _ in 1:MAX_TICKS
        before = ld(S_TX)
        for k in 0:N_AGENTS-1                  # order = collect(agents); shuffle_inplace!(m.rng, order)
            st!(A_ORDER + k, k)
        end
        for i in N_AGENTS:-1:2
            j = int_below(S_MODEL_RNG, i) + 1
            t = ld(A_ORDER + i - 1); st!(A_ORDER + i - 1, ld(A_ORDER + j - 1)); st!(A_ORDER + j - 1, t)
        end
        for k in 0:N_AGENTS-1
            trader_step!(Int(ld(A_ORDER + k)))
        end
        st!(S_TICKS, ld(S_TICKS) + 1)
        if ld(S_TX) == before
            stale += 1
            (stale >= QUIESCENCE && ld(S_BID_A) < 0 && ld(S_ASK_A) < 0) && break
        else
            stale = 0
        end
    end
    sur = 0
    for k in 0:N_AGENTS-1
        sur += ld(A_SURPLUS + k)
    end
    st!(S_REALIZED, ld(S_REALIZED) + sur)
end
@inline put_f64!(i::Int, x::Float64) = st!(M_OUT + i, reinterpret(Int64, x))
# round(x, digits=6) exactly as Base._round_digits -> _round_invstep does it for RoundNearest (Julia 1.12
# floatfuncs.jl:76-82,110-115): y = rint(x * 10.0^6) / 10.0^6, and x itself if y is not finite. 10.0^6 is exact.
@inline function round6(x::Float64)::Float64
    y = Core.Intrinsics.rint_llvm(x * 1.0e6) / 1.0e6
    return isfinite(y) ? y : x
end

"""Run `periods` trading periods from `seed` (run_augmented_zi). Seeds are non-negative Int32 (native Julia
throws on a negative seed via UInt64(seed); here `reinterpret` would accept it, so callers must not pass one). Writes the END-line values, already rounded
as Julia's round(·, digits=6) does (round6) and with a NaN mean normalized to 0.0, to arena slots M_OUT..M_OUT+3."""
function zi_run(seed::Int32, periods::Int32)::Int32
    init!(Int(seed))
    for _ in 1:Int(periods)
        run_period!()
    end
    trades = ld(S_TRADES)
    mean = trades > 0 ? Float64(ld(S_PRICE_SUM)) / Float64(trades) : 0.0
    # competitive_equilibrium(make_schedule()...) is fixed for the symmetric 20+20 schedule: CE price 105.0
    # (band [100,110]), q* = 10, max surplus per period 1000 (= 190+170+...+10). Hardcoded, as the schedule is.
    eff = Float64(ld(S_REALIZED)) / Float64(1000 * Int(periods))
    put_f64!(0, round6(105.0))
    put_f64!(1, round6(mean))
    put_f64!(2, round6(eff))
    put_f64!(3, round6(Float64(trades) / Float64(Int(periods))))
    return Int32(0)
end

import InteractiveUtils
InteractiveUtils.code_llvm(stdout, zi_run, (Int32, Int32); debuginfo = :none, raw = false, dump_module = true)
