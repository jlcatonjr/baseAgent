# sugarscape_subset.jl — a "Julia-subset port" of ports/julia/models/sugarscape.jl (SugarField, SugarView, the
# rule-M agent, the model, gini; with the BaseAgent.jl Grid, RNG and RandomActivation it uses) that compiles to a
# linear-memory wasm32 core with NO Julia runtime. Route J-c of P0-JULIA-SPIKE; same rules and toolchain as
# zi_subset.jl (see wasm/julia-inguest/README.md).
#
# Fixed configuration: run_augmented_sugarscape's defaults (SugarscapeModel defaults). It is a 50x50 torus,
# n = 400 agents, growback 1, vision 1..6, metabolism 1..4, initial sugar 5..25, and two peaks with concentric
# capacity rings.
#
# Decision seam: $root."ask-desc"(agent, n, rule) -> index in [0,n), or anything else to fall back to the rule. It mirrors
# ba_augmented_pick_desc(n, rule, "sugdesc", feats); the 2n integer features (sugar, distance per option) are in
# the arena at S_FEAT.
#
# Timing that the port must keep: an agent that starves in its step stays on the grid (and so blocks moves into
# its cell) until the model reaps the dead at the end of the tick.

include(joinpath(@__DIR__, "subset_rt.jl"))   # arena access, RNG, round6 (shared by the subset ports)

const W = 50
const H = 50
const NC = W * H
const N0 = 400                  # SugarscapeModel n
const MAX_CAND = 25             # own site + 4 directions x vision 6

# ---- Arena layout (Int64 slots; arena.c ARENA[16384]) -----------------------------------------------------
const S_MODEL_RNG = 0
const S_NLIVE = 1               # length(m.agents)
const M_OUT = 8                 # results: population (Int), gini (Float64 bit pattern) — read by run-inguest.mjs
const S_FEAT = 16               # 2 per candidate: sugar, distance (the "sugdesc" features)
const S_CCELL = S_FEAT + 2 * MAX_CAND   # candidate cells
const S_WIN = S_CCELL + MAX_CAND        # winners (candidate indices)
const A_LIST = 128              # m.agents: the live agents, in order
const A_ORDER = A_LIST + N0     # schedule_step! activation order
const A_POS = A_ORDER + N0
const A_VIS = A_POS + N0
const A_MET = A_VIS + N0
const A_SUG = A_MET + N0
const A_ALIVE = A_SUG + N0
const A_RNG = A_ALIVE + N0
const S_SORT = A_RNG + N0       # gini's sorted wealth
const C_OCC = S_SORT + N0       # cell -> agent, -1 = empty
const C_CAP = C_OCC + NC
const C_SUGAR = C_CAP + NC
const C_CELLS = C_SUGAR + NC    # the initial shuffled cell list
@assert M_OUT + 2 <= S_FEAT && S_WIN + MAX_CAND <= A_LIST && C_CELLS + NC <= ARENA_SLOTS

@inline ask_desc(agent::Int32, n::Int32, rule::Int32) = Base.llvmcall(("""declare i32 @i_ask_desc(i32,i32,i32) #1
  define i32 @e(i32 %a,i32 %n,i32 %r) #0 { %v=call i32 @i_ask_desc(i32 %a,i32 %n,i32 %r) ret i32 %v }
  attributes #0={alwaysinline}
  attributes #1={"wasm-import-module"="\$root" "wasm-import-name"="ask-desc"}""", "e"), Int32, Tuple{Int32,Int32,Int32}, agent, n, rule)



# ---- Grid + SugarField (cells (x, y) stored as x*H + y; torus) ---------------------------------------------
@inline cell(x::Int, y::Int) = mod(x, W) * H + mod(y, H)
@inline cx(c::Int) = div(c, H)
@inline cy(c::Int) = c - div(c, H) * H

@inline function build_landscape!()                          # _build_landscape!
    p1x = 35; p1y = 15; p2x = 15; p2y = 35                   # round(Int, 0.70*50), round(Int, 0.30*50)
    for x in 0:W-1, y in 0:H-1
        cap = 0
        for p in 1:2
            px = p == 1 ? p1x : p2x; py = p == 1 ? p1y : p2y
            d = Core.Intrinsics.sqrt_llvm(Float64((x - px)^2 + (y - py)^2))
            for r in 1:4                                     # _RINGS = (6,4), (12,3), (18,2), (24,1)
                radius = 6 * r; ring_cap = 5 - r
                if d <= radius
                    cap = max(cap, ring_cap)
                    break
                end
            end
        end
        c = x * H + y
        st!(C_CAP + c, cap); st!(C_SUGAR + c, cap)           # set_capacity!: sites begin fully grown
    end
end
@inline function grow!()                                     # Rule G, growback 1
    for c in 0:NC-1
        sg = ld(C_SUGAR + c); cp = ld(C_CAP + c)
        sg < cp && st!(C_SUGAR + c, min(cp, sg + 1))
    end
end

# ---- Agent (look, step!) ------------------------------------------------------------------------------------
@inline function agent_step!(a::Int)
    ld(A_ALIVE + a) == 0 && return
    h = ldi(A_POS + a)
    # look: own site (distance 0) + every unoccupied visible axis site, as (cell, sugar, distance)
    n = 1
    st!(S_CCELL, h); st!(S_FEAT, ld(C_SUGAR + h)); st!(S_FEAT + 1, 0)
    x0 = cx(h); y0 = cy(h)
    for d in 1:ldi(A_VIS + a), dir in 1:4                    # ((d,0), (-d,0), (0,d), (0,-d))
        c = dir == 1 ? cell(x0 + d, y0) : dir == 2 ? cell(x0 - d, y0) : dir == 3 ? cell(x0, y0 + d) : cell(x0, y0 - d)
        if c != h && ld(C_OCC + c) < 0
            st!(S_CCELL + n, c); st!(S_FEAT + 2n, ld(C_SUGAR + c)); st!(S_FEAT + 2n + 1, d); n += 1
        end
    end
    # Rule M: max sugar, then min distance among those, then the agent's own random tie-break
    maxs = ld(S_FEAT)
    for k in 1:n-1; maxs = max(maxs, ld(S_FEAT + 2k)); end
    mind = typemax(Int64)
    for k in 0:n-1; ld(S_FEAT + 2k) == maxs && (mind = min(mind, ld(S_FEAT + 2k + 1))); end
    nw = 0
    for k in 0:n-1
        if ld(S_FEAT + 2k) == maxs && ld(S_FEAT + 2k + 1) == mind
            st!(S_WIN + nw, k); nw += 1
        end
    end
    rule = nw == 1 ? ldi(S_WIN) : ldi(S_WIN + int_below(A_RNG + a, nw))   # len==1 fast path draws nothing
    v = Int(ask_desc(a % Int32, n % Int32, rule % Int32))     # agent id = creation index
    idx = (v >= 0 && v < n) ? v : rule                       # ba_augmented_pick_desc: fail closed
    best = ldi(S_CCELL + idx)
    if best != h                                             # move_to!
        st!(C_OCC + h, -1); st!(C_OCC + best, a); st!(A_POS + a, best)
    end
    sg = ld(A_SUG + a) + ld(C_SUGAR + best); st!(C_SUGAR + best, 0)        # harvest everything ...
    sg -= ld(A_MET + a); st!(A_SUG + a, sg)                  # ... then pay metabolism
    sg < 0 && st!(A_ALIVE + a, 0)                            # starved: reaped at the end of the tick
    return
end

# ---- Model --------------------------------------------------------------------------------------------------
@inline function init!(seed::Int)
    st!(S_MODEL_RNG, s(rng_from_seed(seed)))
    build_landscape!()
    k = 0
    for x in 0:W-1, y in 0:H-1                               # cells = [(x, y) for x .. for y ..]
        st!(C_CELLS + k, x * H + y); st!(C_OCC + k, -1); k += 1
    end
    shuffle_slots!(S_MODEL_RNG, C_CELLS, NC)
    for i in 0:N0-1
        st!(A_VIS + i, randint(S_MODEL_RNG, 1, 6))
        st!(A_MET + i, randint(S_MODEL_RNG, 1, 4))
        st!(A_SUG + i, randint(S_MODEL_RNG, 5, 25))
        c = ldi(C_CELLS + i)
        st!(A_POS + i, c); st!(C_OCC + c, i); st!(A_ALIVE + i, 1)
        st!(A_RNG + i, s(rng_substream(seed, i)))
        st!(A_LIST + i, i)
    end
    st!(S_NLIVE, N0)
end
@inline function model_step!()                             # step!(m): grow, schedule, reap
    grow!()
    L = ldi(S_NLIVE)
    for k in 0:L-1; st!(A_ORDER + k, ld(A_LIST + k)); end
    shuffle_slots!(S_MODEL_RNG, A_ORDER, L)
    for k in 0:L-1; agent_step!(ldi(A_ORDER + k)); end
    m = 0                                                    # _reap!: off the grid, out of the list (order kept)
    for k in 0:L-1
        a = ldi(A_LIST + k)
        if ld(A_ALIVE + a) == 0
            st!(C_OCC + ldi(A_POS + a), -1)
        else
            st!(A_LIST + m, a); m += 1
        end
    end
    st!(S_NLIVE, m)
end

"""gini(wealth) over the live agents: sorted ascending, cum = sum(i * x) as Float64, then
2cum/(n*total) - (n+1)/n; 0.0 when n == 0 or total == 0."""
@inline function gini()::Float64
    n = ldi(S_NLIVE)
    for k in 0:n-1                                           # insertion sort (same sorted values as sort)
        x = ld(A_SUG + ldi(A_LIST + k)); j = k
        while j > 0 && ld(S_SORT + j - 1) > x
            st!(S_SORT + j, ld(S_SORT + j - 1)); j -= 1
        end
        st!(S_SORT + j, x)
    end
    total = 0
    for k in 0:n-1; total += ld(S_SORT + k); end
    (n == 0 || total == 0) && return 0.0
    cum = 0.0
    for k in 0:n-1; cum += Float64((k + 1) * ld(S_SORT + k)); end
    return (2.0 * cum) / Float64(n * total) - (Float64(n) + 1.0) / Float64(n)
end

"""Run `steps` ticks from `seed` (run_augmented_sugarscape). Writes the final population (Int) and
round(gini(wealth), digits=6) to M_OUT, M_OUT+1. Seeds are non-negative Int32."""
function sugarscape_run(seed::Int32, steps::Int32)::Int32
    init!(Int(seed))
    for _ in 1:Int(steps)
        model_step!()
    end
    st!(M_OUT, ld(S_NLIVE))
    st!(M_OUT + 1, reinterpret(Int64, round6(gini())))
    return Int32(0)
end

import InteractiveUtils
InteractiveUtils.code_llvm(stdout, sugarscape_run, (Int32, Int32); debuginfo = :none, raw = false, dump_module = true)
