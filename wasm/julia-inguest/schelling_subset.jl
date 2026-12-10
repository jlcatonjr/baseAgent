# schelling_subset.jl — a "Julia-subset port" of ports/julia/models/schelling.jl (with the BaseAgent.jl Grid,
# LocaleView, RNG and RandomActivation it uses) that compiles to a linear-memory wasm32 core with NO Julia runtime.
# Route J-c of P0-JULIA-SPIKE; same rules and toolchain as zi_subset.jl (see wasm/julia-inguest/README.md).
#
# Fixed configuration: run_augmented_schelling's defaults. The model is a 30x30 torus, density 0.80, minority share
# 0.5, two kinds, threshold 0.55, census radius 1 (Moore), move radius 6, and at most 8 candidate cells.
#
# Decision seam: $root."ask-ctx"(agent, n, rule) -> index in [0,n), or anything else to fall back to the rule. It mirrors
# ba_augmented_pick_ctx; the n option values (wire 0 = STAY) are in the arena at S_CTX as Float64 bit patterns,
# and the host renders them as "%.4f".
#
# Floating-point order matters for the END line. mean_same_kind_fraction is `sum(fracs) / length(fracs)`, and
# Julia's `sum` over a Vector{Float64} is vectorised, so its additions are reassociated. `sum_like_base`
# reproduces the order that the native reference (Julia 1.12, LLVM 18, aarch64 NEON) uses, bit for bit. That
# order was verified against Base.sum on 20,440 random vectors of length 2..1023. Native Julia on a CPU with a
# different vector width (e.g. x86-64 AVX2) sums in another order, so the native reference itself can differ
# there in the last bit.

include(joinpath(@__DIR__, "subset_rt.jl"))   # arena access, RNG, round6 (shared by the subset ports)

const W = 30
const H = 30
const NC = W * H                # cells
const NA = 720                  # round(Int, 30*30*0.80)
const N_MINORITY = 360          # round(Int, NA*0.5)
const THRESHOLD = 0.55
const MOVE_R = 6
const MAX_CAND = 8

# ---- Arena layout (Int64 slots; arena.c ARENA[16384]) ------------------------------------------------------
const S_MODEL_RNG = 0
const S_FN = 1                  # number of fractions in S_FRACS (mean_same_kind_fraction)
const M_OUT = 8                 # 2 Float64 results (bit patterns): seg0, segF — read by run-inguest.mjs
const S_CTX = 16                # up to MAX_CAND+1 Float64 option values (bit patterns) for the seam
const S_CAND = 32               # up to MAX_CAND candidate cells for the current decision
const A_POS = 64                # agent -> cell index (x*H + y)
const A_KIND = A_POS + NA
const A_RNG = A_KIND + NA
const A_ORDER = A_RNG + NA
const C_OCC = A_ORDER + NA      # cell -> agent, -1 = empty
const C_CELLS = C_OCC + NC      # the initial shuffled cell list
const S_FRACS = C_CELLS + NC    # up to NA Float64 fractions (bit patterns)
@assert NA < 1024                # sum_like_base restates Base's single-block (< 1024) summation only
@assert M_OUT + 2 <= S_CTX && S_CTX + MAX_CAND + 1 <= S_CAND && S_CAND + MAX_CAND <= A_POS &&
        S_FRACS + NA <= ARENA_SLOTS

@inline ask_ctx(agent::Int32, n::Int32, rule::Int32) = Base.llvmcall(("""declare i32 @i_ask_ctx(i32,i32,i32) #1
  define i32 @e(i32 %a,i32 %n,i32 %r) #0 { %v=call i32 @i_ask_ctx(i32 %a,i32 %n,i32 %r) ret i32 %v }
  attributes #0={alwaysinline}
  attributes #1={"wasm-import-module"="\$root" "wasm-import-name"="ask-ctx"}""", "e"), Int32, Tuple{Int32,Int32,Int32}, agent, n, rule)



# ---- Grid (BaseAgent.jl Grid on a torus; cells (x, y) stored as x*H + y) -----------------------------------
@inline wrapx(x::Int) = mod(x, W)            # _wrap: mod(x, width), mod(y, height)
@inline wrapy(y::Int) = mod(y, H)
@inline cell(x::Int, y::Int) = wrapx(x) * H + wrapy(y)
@inline cx(c::Int) = div(c, H)
@inline cy(c::Int) = c - div(c, H) * H

"""(same, other) over the occupied Moore radius-1 neighbours of cell `c`, judged against `kind`
(same_other_counts / frac_at; neighbourhood order dx outer, dy inner, the centre skipped)."""
@inline function census(c::Int, kind::Int64)
    same = 0; total = 0
    x0 = cx(c); y0 = cy(c)
    for dx in -1:1, dy in -1:1
        (dx == 0 && dy == 0) && continue
        o = ld(C_OCC + cell(x0 + dx, y0 + dy))
        if o >= 0
            total += 1
            ld(A_KIND + Int(o)) == kind && (same += 1)
        end
    end
    return same, total
end

# ---- Agent (happy, step!) -----------------------------------------------------------------------------------
@inline function agent_step!(a::Int)
    kind = ld(A_KIND + a); here = Int(ld(A_POS + a))
    same, total = census(here, kind)
    (total == 0 || Float64(same) / Float64(total) >= THRESHOLD) && return       # happy
    # empty_cells(census): neighbour cells at the move radius, in neighbourhood order; cap 8
    n = 0
    x0 = cx(here); y0 = cy(here)
    for dx in -MOVE_R:MOVE_R, dy in -MOVE_R:MOVE_R
        (dx == 0 && dy == 0) && continue
        n >= MAX_CAND && break
        c = cell(x0 + dx, y0 + dy)
        if ld(C_OCC + c) < 0
            st!(S_CAND + n, c); n += 1
        end
    end
    n == 0 && return
    stf!(S_CTX, Float64(same) / Float64(total))                  # wire 0 = STAY (total > 0 here)
    for k in 1:n
        fs, ft = census(Int(ld(S_CAND + k - 1)), kind)           # frac_at(empties[k])
        stf!(S_CTX + k, ft > 0 ? Float64(fs) / Float64(ft) : 1.0)
    end
    rule = 1 + int_below(A_RNG + a, n)                           # wire index in 1..n
    v = Int(ask_ctx(a % Int32, (n + 1) % Int32, rule % Int32))   # agent id = creation index
    pick = (v >= 0 && v < n + 1) ? v : rule                      # ba_augmented_pick_ctx: fail closed
    if pick > 0                                                  # move_to!(empties[pick])
        dest = Int(ld(S_CAND + pick - 1))
        st!(C_OCC + here, -1); st!(C_OCC + dest, a); st!(A_POS + a, dest)
    end
    return
end

# ---- sum(fracs) in Base's order on the reference machine (see the header) ------------------------------------
@inline function sum_like_base(base::Int, n::Int)::Float64
    n == 0 && return 0.0
    n == 1 && return ldf(base)
    if n < 16                                                    # Base._mapreduce short-array loop
        acc = ldf(base) + ldf(base + 1)
        for i in 2:n-1; acc += ldf(base + i); end
        return acc
    end
    v = ldf(base) + ldf(base + 1)                                # mapreduce_impl: a1 + a2, then the @simd loop
    m = n - 2; nvec = div(m, 8) * 8
    if nvec == 0
        for i in 2:n-1; v += ldf(base + i); end
        return v
    end
    a1 = v; a2 = -0.0; a3 = -0.0; a4 = -0.0; a5 = -0.0; a6 = -0.0; a7 = -0.0; a8 = -0.0
    k = 0
    while k < nvec                                               # 4 x <2 x double> accumulators
        b = base + 2 + k
        a1 += ldf(b); a2 += ldf(b + 1); a3 += ldf(b + 2); a4 += ldf(b + 3)
        a5 += ldf(b + 4); a6 += ldf(b + 5); a7 += ldf(b + 6); a8 += ldf(b + 7)
        k += 8
    end
    r1 = a3 + a1; r2 = a4 + a2                                   # ((acc1 + acc0) + acc2) + acc3, lane-wise
    r1 = a5 + r1; r2 = a6 + r2
    r1 = a7 + r1; r2 = a8 + r2
    acc = r1 + r2
    for i in 2+nvec:n-1; acc += ldf(base + i); end
    return acc
end

"""mean_same_kind_fraction: over agents in order, the same-kind share of occupied neighbours (agents with none
omitted), summed as Base.sum does, divided by the count."""
@inline function mean_same_kind_fraction()::Float64
    nf = 0
    for a in 0:NA-1
        same, total = census(Int(ld(A_POS + a)), ld(A_KIND + a))
        if total > 0
            stf!(S_FRACS + nf, Float64(same) / Float64(total)); nf += 1
        end
    end
    return nf == 0 ? 0.0 : sum_like_base(S_FRACS, nf) / Float64(nf)
end

# ---- Model (SchellingModel constructor, step!, run_schelling via run_augmented_schelling) -------------------
@inline function init!(seed::Int)
    st!(S_MODEL_RNG, s(rng_from_seed(seed)))
    k = 0
    for x in 0:W-1, y in 0:H-1                                   # cells = [(x, y) for x .. for y ..]
        st!(C_CELLS + k, x * H + y); st!(C_OCC + k, -1); k += 1
    end
    for i in NC:-1:2                                             # shuffle_inplace!(rng, cells)
        j = int_below(S_MODEL_RNG, i) + 1
        t = ld(C_CELLS + i - 1); st!(C_CELLS + i - 1, ld(C_CELLS + j - 1)); st!(C_CELLS + j - 1, t)
    end
    for i in 0:NA-1
        c = Int(ld(C_CELLS + i))
        st!(A_KIND + i, i < N_MINORITY ? 0 : 1)
        st!(A_POS + i, c); st!(C_OCC + c, i)                     # place!(grid, a, cells[i + 1])
        st!(A_RNG + i, s(rng_substream(seed, i)))
    end
end
@inline function model_step!()                                 # schedule_step!(RandomActivation, agents, m.rng)
    for k in 0:NA-1; st!(A_ORDER + k, k); end
    for i in NA:-1:2
        j = int_below(S_MODEL_RNG, i) + 1
        t = ld(A_ORDER + i - 1); st!(A_ORDER + i - 1, ld(A_ORDER + j - 1)); st!(A_ORDER + j - 1, t)
    end
    for k in 0:NA-1
        agent_step!(Int(ld(A_ORDER + k)))
    end
end

"""Run `steps` ticks from `seed` (run_augmented_schelling). Writes round(seg[1], digits=6) and
round(seg[end], digits=6) to M_OUT, M_OUT+1. Seeds are non-negative Int32."""
function schelling_run(seed::Int32, steps::Int32)::Int32
    init!(Int(seed))
    seg0 = mean_same_kind_fraction()
    segf = seg0
    for _ in 1:Int(steps)
        model_step!()
    end
    Int(steps) > 0 && (segf = mean_same_kind_fraction())
    stf!(M_OUT, round6(seg0)); stf!(M_OUT + 1, round6(segf))
    return Int32(0)
end

import InteractiveUtils
InteractiveUtils.code_llvm(stdout, schelling_run, (Int32, Int32); debuginfo = :none, raw = false, dump_module = true)
