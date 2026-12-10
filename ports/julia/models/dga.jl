"""
dga.jl — the two-good Sugarscape-with-exchange DISTRIBUTED GENETIC ALGORITHM (DGA) on the Julia
baseAgent core. A FAITHFUL TRANSLATION of the verified systems-language reference port `ports/c/dga.c`
(itself VERBATIM from models/sugarscape_agents.py + models/sugarscape.py; Epstein & Axtell 1996 ch.4
"Sugar and Spice"; Johnson, Caton, Miljkovic & Rayamajhee, *The Market Algorithm as Distributed
Genetic Algorithm*).

SOURCE OF RECORD: `ports/c/dga.c`. The economics — two-good field, scoped two-good view, Cobb-Douglas
welfare / MRS valuation, the BASIC heuristic breed (holdings-sensitive `(spice/sugar)/gamma` reservation,
`would_cross_target` satiation; gamma GA-DETERMINED — `reservation_check!` is a no-op, no clamp; audit
§5e/§5i), the model-owned Market (`trade_pair`: retrade unit-by-unit
at the geometric-mean price, mutual-benefit gate, per-breed satiation stop), reproduction (gift = crit/2
with int() sugar truncation + parent debit), and `apply_crossover` (herding) — is TRANSLATED, not
re-derived. Orchestration (landscape peaks, step() order, the 13 collectors) mirrors sugarscape.py.

CANONICAL CONFIG (plan tmp/by-week/2026-W37/dga-all-languages.plan.md, DA1/DA9): exchange +
reproduction + herding, decisions="rule", breeds="evolve". decisions="rule" ⇒ every reservation markup
stays 1.0. BREED is GA-DETERMINED, not fixed (mirrors sugarscape.py breeds="evolve"): gen-0 is seeded
MIXED (per-agent Bernoulli 0.5), breed FLIPS at each birth at the parent's mutation rate (breed_mutation
ON), and selection acts via market exit. Both breeds carry the full genome — an Optimizer's gamma/delta
are LATENT (drawn/inherited so a flip to Basic inherits accumulated values). basic_share therefore
evolves off ~0.5. The Optimizer valuation is now a live participant, not only a self-test primitive.

FIDELITY, NOT bit-exactness (DA4/DA7): cross-language RNG differs (SplitMix64 here vs Python SHA-512),
so an emitted run never numerically matches Python — only its emergent bands do. Fidelity rests on the
`--selftest` deterministic primitives (RNG-free, fixed inputs), which viz/check_dga_native.mjs asserts
against the real Python modules. Within-run structure is preserved by reusing the C's substream scheme
(SplitMix64 + the GENOME/HERD namespaces via BaseAgent.rng_substream).

POLA / honest ceiling: the Market is model-owned (agents never hold it); each agent reaches the world
through its own position + vision + a private rng substream. In Julia this is discipline, not a runtime
boundary (Route-C only; see ports/julia/README.md).

Two modes:
  dga [--split] [--basic] [output_path]
                      emit a run (50x50, seed 42, 100 steps) as baseagent-trace/v1 → output_path.
                      The two OPT-IN flags select one of a 2x2 matrix {peaks,split} x {evolve,basic}:
                        --split  supply-chain split landscape (n=2000), else canonical peaks (n=250).
                        --basic  breeds="basic" — every agent is the Basic heuristic breed and breed
                                 never evolves; else breeds="evolve" (default) — breed is GA-determined
                                 (gen-0 Bernoulli mix + per-birth breed-flip mutation + market-exit).
                      Flags combine in any order; the default fixture path gains a "-split"/"-basic"
                      suffix per active flag (default repo-root viz/samples/julia-dga.trace.json).
                      With NEITHER flag the run is byte-identical to the canonical fixture (parity).
  dga --selftest      print the deterministic primitive values as JSON (RNG-free), for the driver.
"""

include(joinpath(@__DIR__, "..", "src", "BaseAgent.jl"))
using .BaseAgent
import .BaseAgent: RNGStream, rng_from_seed, rng_substream, rand01, int_below, randint,
                   shuffle_inplace!

# Route-C AUGMENTED decision seam (native-LLM mediation over stdio). Mirrors ports/c/core/ba_augmented.h
# and the WASM model-access seam: when `--augmented` is set, each discrete choice is mediated by a host
# (stdout "ASK <n>" / stdin "<idx>"), fail-closed to the rule on any error. Inert otherwise. Indices are
# 0-based on the wire (matching int_below), converted to Julia's 1-based indexing at the call site.
const _BA_AUG = Ref(false)
ba_augmented_set(on::Bool) = (_BA_AUG[] = on)
function ba_augmented_pick(n::Int, rule::Int)::Int
    (!_BA_AUG[] || n <= 0) && return rule
    println("ASK $n"); flush(stdout)
    line = readline(stdin)
    isempty(line) && return rule                       # EOF -> fail closed
    v = tryparse(Int, strip(line))
    (v === nothing || v < 0 || v >= n) && return rule  # -1 / out-of-range / bad -> fail closed
    return v
end
# Map a rule VALUE in the inclusive range [lo,hi] to the index protocol (choice space hi-lo+1, rule index
# value-lo). Returns the host's chosen value, else the rule value (parity: inert => returns `value`).
function ba_augmented_pick_range(lo::Int, hi::Int, value::Int)::Int
    hi < lo && return value
    n = hi - lo + 1
    idx = value - lo
    idx < 0 && (idx = 0)
    idx >= n && (idx = n - 1)
    return lo + ba_augmented_pick(n, idx)
end
# NODE-UP described-index seam (dga/sugarscape): emit "ASK <n> <tag> <f...>" with the flat feature list
# so the HOST builds python's encode_choices prompt; replies a 0-based index. Fail-closed to `rule`.
function ba_augmented_pick_desc(n::Int, rule::Int, tag::String, feats::Vector{Int})::Int
    (!_BA_AUG[] || n <= 0) && return rule
    print("ASK $n $tag")
    for v in feats; print(" $v"); end
    println(" rule $rule"); flush(stdout)   # rule pick (0-based wire): host accuracy score only, never prompted
    line = readline(stdin)
    isempty(line) && return rule
    v = tryparse(Int, strip(line))
    (v === nothing || v < 0 || v >= n) && return rule
    return v
end

# substream namespaces so genome / movement / herd keys never collide (mirrors dga.c). RNG differs
# from Python; only within-run independence + the key STRUCTURE matter.
const GENOME_NS = 0x4000000000000000
const HERD_NS   = 0x2000000000000000

const THETA_MIN = 1.25
const THETA_MAX = 5.0

# =================================================================================================
# Distributed-GA operator library (translated from models/sugarscape_genetics.py via dga.c).
# `rng.random()` is rand01 (uniform [0,1)); `rng.randint(a,b)` INCLUSIVE is randint.
# =================================================================================================
function mutate_continuous(value::Float64, r::Float64, rng::RNGStream)::Float64
    (r <= 0.0 || value <= 0.0) && return value
    if rand01(rng) < r
        phi = (rand01(rng) < 0.5) ? 1.0 : -1.0
        value = value * (1.0 + r)^phi
    end
    return value
end
function mutate_boolean(value::Bool, r::Float64, rng::RNGStream)::Bool
    r <= 0.0 && return value
    return (rand01(rng) < r) ? (!value) : value
end
draw_mut_rate(rng::RNGStream)::Float64 = 1.0 / Float64(randint(rng, 2, 50))   # r = 1/u, u ~ U[2,50]
draw_theta(rng::RNGStream)::Float64 = exp(rand01(rng) * (log(THETA_MAX) - log(THETA_MIN)) + log(THETA_MIN))
draw_gamma(rng::RNGStream)::Float64 = exp(rand01(rng) * (log(2.0) - log(0.5)) + log(0.5))
draw_delta(rng::RNGStream)::Float64 = exp(rand01(rng) * (log(2.0) - log(0.5)) + log(0.5))
inherit_theta(parent_theta::Float64, child_r::Float64, rng::RNGStream)::Float64 =
    mutate_continuous(parent_theta, child_r, rng)

# =================================================================================================
# Model-owned world: an occupancy grid (agent refs) + a two-good resource field. Flat arrays keyed
# occ[y*w+x] (1-based), exactly as dga.c indexes them.
# =================================================================================================
mutable struct Grid
    w::Int
    h::Int
    occ::Vector{Any}          # occ[y*w+x + 1] — an agent ref or nothing
end
Grid(w::Integer, h::Integer) = Grid(Int(w), Int(h), Any[nothing for _ in 1:(Int(w) * Int(h))])

mutable struct Field
    w::Int
    h::Int
    growback::Int
    cap_s::Vector{Int}
    val_s::Vector{Int}
    cap_t::Vector{Int}
    val_t::Vector{Int}
end
function Field(w::Integer, h::Integer, growback::Integer)
    n = Int(w) * Int(h)
    Field(Int(w), Int(h), Int(growback), zeros(Int, n), zeros(Int, n), zeros(Int, n), zeros(Int, n))
end

@inline wrap(v::Int, m::Int)::Int = mod(v, m)          # matches dga.c wrap() (always non-negative)
@inline gidx(w::Int, x::Int, y::Int)::Int = y * w + x + 1

"""Rule G — both goods regrow toward capacity."""
function field_grow!(f::Field)
    gb = f.growback
    @inbounds for i in eachindex(f.val_s)
        if f.val_s[i] < f.cap_s[i]
            f.val_s[i] += gb
            f.val_s[i] > f.cap_s[i] && (f.val_s[i] = f.cap_s[i])
        end
        if f.val_t[i] < f.cap_t[i]
            f.val_t[i] += gb
            f.val_t[i] > f.cap_t[i] && (f.val_t[i] = f.cap_t[i])
        end
    end
end

# =================================================================================================
# The agent. Sugar is an integer stock; spice is a float stock (trade prices are irrational). `breed`
# selects the active valuation (Optimizer MRS vs Basic gamma). :optimizer | :basic.
# =================================================================================================
mutable struct DgaAgent
    aid::Int
    alive::Bool
    breed::Symbol
    vision::Int
    m_sugar::Int
    m_spice::Int
    good_sugar::Int
    good_spice::Float64
    x::Int
    y::Int
    # distributed-GA genome
    theta::Float64
    mut_rate::Float64
    gamma::Float64
    delta::Float64
    init_sugar::Float64
    init_spice::Float64
    n_children::Int
    # herding / crossover
    herder::Bool
    herd_metric::Int          # 0 = wealth, 1 = children
    has_best::Bool
    best_aid::Int
    best_fitness::Float64
    bp_theta::Float64
    bp_gamma::Float64
    bp_delta::Float64
    bp_mut_rate::Float64
    bp_herder::Bool
    bp_herd_metric::Int
    # scoped-view backing refs + private rng (POLA)
    grid::Union{Nothing,Grid}
    field::Union{Nothing,Field}
    rng::Union{Nothing,RNGStream}
    traded::Bool
end

"""Bare agent with defaults (fields set by the model / self-test after)."""
function DgaAgent(; aid::Int = 0, breed::Symbol = :basic)
    DgaAgent(aid, true, breed, 0, 0, 0, 0, 0.0, 0, 0,
             0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0,
             false, 0, false, 0, 0.0, 0.0, 0.0, 0.0, 0.0, false, 0,
             nothing, nothing, nothing, false)
end

# -- valuation (computed from OWN state only) -----------------------------------------------------
function cobb_douglas_welfare(sugar::Float64, spice::Float64, m_sugar::Int, m_spice::Int)::Float64
    mt = m_sugar + m_spice
    ws = m_sugar != 0 ? (sugar / m_sugar) : sugar
    wt = m_spice != 0 ? (spice / m_spice) : spice
    (ws <= 0.0 || wt <= 0.0) && return 0.0
    return ws^(m_sugar / mt) * wt^(m_spice / mt)
end
function agent_mrs(a::DgaAgent)::Float64
    a.good_sugar <= 0 && return Inf              # out of sugar — maximal willingness to buy
    a.good_spice <= 0.0 && return 1e-9           # out of spice — effectively a seller
    return (a.good_spice / a.m_spice) / (a.good_sugar / a.m_sugar)
end
function reservation_mrs(a::DgaAgent)::Float64   # markup fixed at 1.0 (decisions="rule")
    base = agent_mrs(a)
    !isfinite(base) && return base
    v = base * 1.0
    return v > 1e-6 ? v : 1e-6
end
"""DIRECTION indicator: reservation price for sugar in spice (higher ⇒ more eager to buy sugar)."""
function sugar_reservation(a::DgaAgent)::Float64
    if a.breed == :basic
        # Holdings-sensitive reservation (spice/sugar)/gamma so Basic trades self-limit at the
        # target (fixes the Basic retrade whipsaw; see
        # Projects/DistributedGeneticAlgorithms/05-reservation-controller-reconciliation-audit.md §5e).
        a.good_sugar <= 0 && return Inf
        a.good_spice <= 0.0 && return 1e-6
        g = a.gamma > 0.0 ? a.gamma : 1e-6
        return (a.good_spice / a.good_sugar) / g
    end
    return reservation_mrs(a)
end
"""Per-breed satiation STOP. Optimizer: none. Basic: refuse a unit crossing its gamma."""
function would_cross_target(a::DgaAgent, after_sugar::Float64, after_spice::Float64)::Bool
    a.breed != :basic && return false
    (after_sugar <= 0.0 || after_spice <= 0.0) && return true   # undefined post-trade ratio
    a.good_sugar <= 0 && return false                           # was zero (ratio ≫ gamma) → helps
    before = a.good_spice / a.good_sugar
    after = after_spice / after_sugar
    return (before - a.gamma) * (after - a.gamma) < 0.0
end
herd_fitness(a::DgaAgent)::Float64 = a.herd_metric == 1 ? Float64(a.n_children) : Float64(a.good_sugar) + a.good_spice

# =================================================================================================
# Scoped two-good view helpers — see sugar+spice within vision, move+harvest from own site.
# =================================================================================================
const DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))

"""Candidate set: own site (dist 0) + every UNOCCUPIED visible axis site, as (x, y, sugar, spice, dist)."""
function view_look(a::DgaAgent, bounded::Bool = false)::Vector{NTuple{5,Int}}
    g = a.grid::Grid
    f = a.field::Field
    cx, cy = a.x, a.y
    idx = gidx(f.w, cx, cy)
    out = NTuple{5,Int}[(cx, cy, f.val_s[idx], f.val_t[idx], 0)]
    for d in 1:a.vision
        for (ddx, ddy) in DIRS
            rx = cx + ddx * d
            ry = cy + ddy * d
            local nx, ny
            if bounded
                # BOUNDED (--split): a candidate whose RAW coord is off-grid is SKIPPED, not wrapped.
                (rx < 0 || rx >= g.w || ry < 0 || ry >= g.h) && continue
                nx = rx; ny = ry
            else
                nx = wrap(rx, g.w)                                    # toroidal (default/peaks) — unchanged
                ny = wrap(ry, g.h)
            end
            (nx == cx && ny == cy) && continue
            g.occ[gidx(g.w, nx, ny)] === nothing || continue     # occupied sites excluded
            j = gidx(f.w, nx, ny)
            push!(out, (nx, ny, f.val_s[j], f.val_t[j], d))
        end
    end
    return out
end
"""Move to (nx, ny): only the current cell (no move) or an UNOCCUPIED cell on one of the four axis
rays within `vision` — the `view_look` candidate set (wrapped on the torus; on a bounded --split map an
off-grid ray cell does not exist). Anything else throws `ArgumentError` and changes nothing (since 1.1,
KF-01). Births are placed model-side, not through this view."""
function view_move!(a::DgaAgent, nx::Int, ny::Int, bounded::Bool = false)
    g = a.grid::Grid
    (nx == a.x && ny == a.y) && return nothing
    (0 <= nx < g.w && 0 <= ny < g.h) ||
        throw(ArgumentError("cell ($nx, $ny) is off the $(g.w)x$(g.h) grid"))
    _on_ray(a, g, nx, ny, bounded) ||
        throw(ArgumentError("cell ($nx, $ny) is not on an axis ray within vision $(a.vision)"))
    g.occ[gidx(g.w, nx, ny)] === nothing || throw(ArgumentError("cell ($nx, $ny) already occupied"))
    g.occ[gidx(g.w, a.x, a.y)] = nothing
    a.x = nx
    a.y = ny
    g.occ[gidx(g.w, nx, ny)] = a
end
function _on_ray(a::DgaAgent, g::Grid, nx::Int, ny::Int, bounded::Bool)::Bool
    for d in 1:a.vision, (ddx, ddy) in DIRS
        rx = a.x + ddx * d
        ry = a.y + ddy * d
        if bounded
            (rx < 0 || rx >= g.w || ry < 0 || ry >= g.h) && continue
        else
            rx = wrap(rx, g.w); ry = wrap(ry, g.h)
        end
        (rx == nx && ry == ny) && return true
    end
    return false
end
function view_harvest_both!(a::DgaAgent)
    f = a.field::Field
    idx = gidx(f.w, a.x, a.y)
    a.good_sugar += f.val_s[idx]; f.val_s[idx] = 0
    a.good_spice += f.val_t[idx]; f.val_t[idx] = 0
end

# =================================================================================================
# Movement — the welfare/gamma-weighted generalization of Rule M, then harvest. NO metabolism here.
# =================================================================================================
function dga_move_step!(a::DgaAgent, bounded::Bool = false)
    cand = view_look(a, bounded)
    n = length(cand)
    scored = Vector{Float64}(undef, n)
    if a.breed == :basic
        # Basic movement valuation: calibrated gamma-weighted CES (rho=0.6, sigma=2.5),
        # deficiency-seeking — replaces the paper's linear Eq. 8. The CES curvature makes a
        # candidate patch more attractive as the agent's holding of that good is scarcer,
        # so Basic agents balance sugar/spice instead of plowing to the patch margin
        # (fixes the split-map collapse) while mean_r self-regulation is preserved.
        g = a.gamma > 0.0 ? a.gamma : 1e-6
        aw = 1.0 / (1.0 + g); bw = g / (1.0 + g); rho = 0.6   # CES, sigma=2.5
        @inbounds for i in 1:n
            x = Float64(a.good_sugar + cand[i][3]); y = Float64(a.good_spice + cand[i][4])
            scored[i] = (aw * x^rho + bw * y^rho)^(1.0 / rho)
        end
    else
        @inbounds for i in 1:n
            scored[i] = cobb_douglas_welfare(Float64(a.good_sugar + cand[i][3]),
                                             a.good_spice + cand[i][4], a.m_sugar, a.m_spice)
        end
    end
    best = scored[1]
    @inbounds for i in 2:n
        scored[i] > best && (best = scored[i])
    end
    min_dist = typemax(Int)
    @inbounds for i in 1:n
        (scored[i] == best && cand[i][5] < min_dist) && (min_dist = cand[i][5])
    end
    win = Int[]
    @inbounds for i in 1:n
        (scored[i] == best && cand[i][5] == min_dist) && push!(win, i)
    end
    nw = length(win)
    # PARITY: keep the nw==1 fast path (which drew NO rng); on a real tie draw the rule winner exactly as
    # before. `rule_idx` is a 1-based index into ALL n candidates; the augmented seam may route to any of
    # them (fail-closed to the rule; the seam consumes no rng). 0-based wire <-> 1-based Julia.
    rule_idx = win[nw == 1 ? 1 : (int_below(a.rng::RNGStream, nw) + 1)]
    # NODE-UP: emit each option's sugar/spice/distance so the host builds python's described-index prompt.
    feats = Int[]
    for c in cand; push!(feats, c[3], c[4], c[5]); end
    idx = ba_augmented_pick_desc(n, rule_idx - 1, "dgadesc", feats)
    pick = cand[idx + 1]
    (pick[1] != a.x || pick[2] != a.y) && view_move!(a, pick[1], pick[2], bounded)
    view_harvest_both!(a)
    return true
end

# -- reservation_check is a NO-OP (gamma is GA-determined; audit §5i) ---------------------------------
function reservation_check!(a::DgaAgent)
    # NO-OP: gamma is GA-determined; no within-life update, no clamp (audit §5i).
    return nothing
end

# -- metabolism / death (single fixed LEONTIEF rule) ----------------------------------------------
# Survival is unconditional Leontief: die if EITHER good depletes below zero. Strict survival
# complements — no subsistence tolerance, no per-agent survival trait.
function pay_metabolism!(a::DgaAgent)
    a.good_sugar -= a.m_sugar
    a.good_spice -= a.m_spice
    (a.good_sugar < 0 || a.good_spice < 0.0) && (a.alive = false)
end

# =================================================================================================
# The MODEL's bilateral exchange institution (Market). Retrade unit-by-unit at the geometric-mean
# price until reservations cross, the mutual-benefit gate binds, holdings bind, or a breed's satiation
# stop fires. Translated from Market._trade_pair. Returns (did_any_trade, unit_prices).
# =================================================================================================
function trade_pair!(a::DgaAgent, b::DgaAgent, max_units::Int)
    did = false
    prices = Float64[]
    for _ in 1:max_units
        ra = sugar_reservation(a)
        rb = sugar_reservation(b)
        (ra > rb || rb > ra) || break                        # equal → no gains
        buyer = (ra > rb) ? a : b
        seller = (ra > rb) ? b : a
        vb = sugar_reservation(buyer)
        vs = sugar_reservation(seller)
        price = sqrt(vb * vs)                                 # geometric mean (one scale)
        (vs < price && price < vb) || break                  # mutual-benefit gate
        (seller.good_sugar < 1 || buyer.good_spice < price) && break   # legality
        if would_cross_target(buyer, Float64(buyer.good_sugar + 1), buyer.good_spice - price) ||
           would_cross_target(seller, Float64(seller.good_sugar - 1), seller.good_spice + price)
            break
        end
        buyer.good_sugar += 1; buyer.good_spice -= price
        seller.good_sugar -= 1; seller.good_spice += price
        push!(prices, price)
        did = true
    end
    return did, prices
end

"""von-Neumann trade neighbours (living, untraded, not self)."""
function mkt_neighbours(g::Grid, a::DgaAgent, bounded::Bool = false)::Vector{DgaAgent}
    out = DgaAgent[]
    for (dx, dy) in DIRS
        rx = a.x + dx
        ry = a.y + dy
        local nx, ny
        if bounded
            (rx < 0 || rx >= g.w || ry < 0 || ry >= g.h) && continue   # BOUNDED — skip off-grid
            nx = rx; ny = ry
        else
            nx = wrap(rx, g.w)                                          # toroidal — unchanged
            ny = wrap(ry, g.h)
        end
        occ = g.occ[gidx(g.w, nx, ny)]
        if occ !== nothing && (occ::DgaAgent).alive && occ !== a && !(occ::DgaAgent).traded
            push!(out, occ::DgaAgent)
        end
    end
    return out
end

# =================================================================================================
# Model / authority root.
# =================================================================================================
mutable struct Model
    grid::Grid
    field::Field
    mkt_max_units::Int
    period_price::Float64
    period_exchanges::Int        # units settled this tick (transactions time)
    period_dispersion::Float64   # population SD of this tick's unit prices; NaN when none traded
    pop::Vector{DgaAgent}
    model_rng::RNGStream
    seed::Int
    crossover_rate::Float64
    births::Int
    next_aid::Int
    ticks::Int
    breed_evolve::Bool        # true = GA-determined breed (evolve, default); false = all-Basic (--basic)
    bounded::Bool             # true = split map is BOUNDED (non-toroidal): raw off-grid neighbour/candidate cells are SKIPPED, not wrapped (kills the diagonal edge-seam teleport). Set = split; default/peaks stay toroidal.
end

function build_two_good_landscape!(m::Model, w::Int, h::Int)
    rings = ((6, 4), (12, 3), (18, 2), (24, 1))
    sugar_peaks = ((round(Int, 0.70 * w), round(Int, 0.30 * h)),
                   (round(Int, 0.30 * w), round(Int, 0.70 * h)))
    spice_peaks = ((round(Int, 0.30 * w), round(Int, 0.30 * h)),
                   (round(Int, 0.70 * w), round(Int, 0.70 * h)))
    f = m.field
    for x in 0:w-1, y in 0:h-1
        cs = 0
        ct = 0
        for (px, py) in sugar_peaks
            dd = sqrt(Float64((x - px)^2 + (y - py)^2))
            for (radius, cap) in rings
                if dd <= radius
                    cap > cs && (cs = cap)
                    break
                end
            end
        end
        for (px, py) in spice_peaks
            dd = sqrt(Float64((x - px)^2 + (y - py)^2))
            for (radius, cap) in rings
                if dd <= radius
                    cap > ct && (ct = cap)
                    break
                end
            end
        end
        idx = gidx(w, x, y)
        f.cap_s[idx] = cs; f.val_s[idx] = cs        # sites begin fully grown
        f.cap_t[idx] = ct; f.val_t[idx] = ct
    end
end

"""SUPPLY-CHAIN map (--split): the field is cut along the SW->NE anti-diagonal (`sx+sy==1`, bottom-left
to top-right in the viewer's y-DOWN frame), but the two mountains sit ON that line so it runs through
the MIDDLE of each.

Translated from SugarscapeModel._build_split_landscape. Two mountains sit at the SW quadrant
(round(0.30w), round(0.70h)) and the NE quadrant (round(0.70w), round(0.30h)) — both ON the line. The
line bisects each: its NW face (`sx+sy<1`) yields SUGAR, its SE face (`sx+sy>=1`, INCLUDING the line
itself) yields SPICE. Both goods thus sit within a step or two of every hilltop, so an agent on a mountain
reaches sugar AND spice locally — no forced long migration, no unnecessary die-offs — yet each patch still
yields at most ONE good (supply chain kept). Each patch's cap is the STRONGER of the two mountains (max
over both peaks); the line runs through the peaks, so it is the richest ground (no empty seam), and only
the far valleys off the line are empty. Ring bands are the SAME concentric `rings` as
`build_two_good_landscape!`. The split is by the NORMALIZED diagonal — patch centers `sy=(y+0.5)/h`,
`sx=(x+0.5)/w` — so it is correct for non-square grids too. rng-free + per-patch independent (no
draw-order/determinism effect)."""
function build_split_landscape!(m::Model, w::Int, h::Int)
    rings = ((6, 4), (12, 3), (18, 2), (24, 1))
    hill_sw = (round(Int, 0.30 * w), round(Int, 0.70 * h))   # SW quadrant, ON the line
    hill_ne = (round(Int, 0.70 * w), round(Int, 0.30 * h))   # NE quadrant, ON the line
    function ring_cap(x::Int, y::Int, peak::Tuple{Int,Int})::Int
        px, py = peak
        dd = sqrt(Float64((x - px)^2 + (y - py)^2))
        for (radius, cap) in rings
            dd <= radius && return cap
        end
        return 0
    end
    f = m.field
    for x in 0:w-1, y in 0:h-1
        idx = gidx(w, x, y)
        sy = (y + 0.5) / h
        sx = (x + 0.5) / w
        r = max(ring_cap(x, y, hill_sw), ring_cap(x, y, hill_ne))   # elevation = stronger mountain
        cs = 0
        ct = 0
        if sx + sy < 1.0                             # NW face of the ridge -> sugar
            cs = r
        else                                         # SE face incl. the line -> spice
            ct = r
        end
        f.cap_s[idx] = cs; f.val_s[idx] = cs         # sites begin fully grown
        f.cap_t[idx] = ct; f.val_t[idx] = ct
    end
end

function agent_new(m::Model, aid::Int, breed::Symbol)::DgaAgent
    a = DgaAgent(; aid = aid, breed = breed)
    a.grid = m.grid
    a.field = m.field
    a.rng = rng_substream(m.seed, aid)           # private movement/child-creation stream (POLA)
    a.gamma = 1.0
    a.herd_metric = 0
    return a
end

function model_new(; n::Int, w::Int, h::Int, growback::Int, vision_max::Int, metab_max::Int,
                   spice_metab_max::Int, sugar_min::Int, sugar_max::Int, spice_min::Int,
                   spice_max::Int, crossover_rate::Float64, seed::Int,
                   split::Bool = false, basic::Bool = false)
    grid = Grid(w, h)
    field = Field(w, h, growback)
    m = Model(grid, field, 50, NaN, 0, NaN, DgaAgent[], rng_from_seed(seed), seed, crossover_rate, 0, n, 0, !basic, split)
    # LANDSCAPE (opt-in --split): the SW->NE diagonal single-good split, else the canonical opposed
    # peak-pairs. Both are rng-free, so the split never perturbs the agent draw order (parity firewall).
    if split
        build_split_landscape!(m, w, h)
    else
        build_two_good_landscape!(m, w, h)
    end

    # cells = [(x,y) for x in range(w) for y in range(h)]; model_rng.shuffle(cells) — flat i = x*h+y
    ncells = w * h
    cells = collect(0:ncells-1)
    shuffle_inplace!(m.model_rng, cells)

    for i in 0:n-1
        vision  = randint(m.model_rng, 1, vision_max)
        m_sugar = randint(m.model_rng, 1, metab_max)
        m_spice = randint(m.model_rng, 1, spice_metab_max)
        sugar   = randint(m.model_rng, sugar_min, sugar_max)
        spice   = randint(m.model_rng, spice_min, spice_max)
        # breeds="evolve" (default): BREED is GA-DETERMINED. gen-0 is seeded MIXED via a per-agent
        # model-rng Bernoulli (mirrors sugarscape.py _select_basic() "evolve" → self.rng.random() <
        # 0.5), drawn HERE — after the five randints, before the genome substream — to match Python's
        # per-agent draw order. Competition + breed-flip mutation + market-exit selection take over.
        # breeds="basic" (--basic): every gen-0 agent is Basic and NO model-rng Bernoulli is drawn
        # (the ternary short-circuits, so the basic branch never perturbs the model-rng draw order).
        is_basic = m.breed_evolve ? (rand01(m.model_rng) < 0.5) : true
        a = agent_new(m, i, is_basic ? :basic : :optimizer)
        a.vision = vision; a.m_sugar = m_sugar; a.m_spice = m_spice
        a.good_sugar = sugar; a.good_spice = Float64(spice)
        a.init_sugar = Float64(sugar); a.init_spice = Float64(spice)
        # genome from a DISTINCT ("genome", i) substream (never correlates with movement/model rng).
        # FULL genome is drawn for EVERY agent regardless of breed: an Optimizer carries LATENT
        # gamma/delta so a later breed flip to Basic inherits accumulated values (mirrors evolve/
        # breed_mutation gen-0: `if is_basic or self._breed_mutation:` draws gamma/delta for both).
        sub = rng_substream(m.seed, GENOME_NS + UInt64(i))
        a.theta = draw_theta(sub)
        a.mut_rate = draw_mut_rate(sub)
        a.gamma = draw_gamma(sub)          # both breeds carry gamma/delta (latent for an Optimizer)
        a.delta = draw_delta(sub)
        a.herder = rand01(sub) < 0.5                     # herding=True: initial herder mix
        a.herd_metric = (rand01(sub) < 0.5) ? 1 : 0
        cell = cells[i + 1]
        a.x = cell ÷ h                                   # inverse of x*h+y
        a.y = cell % h
        grid.occ[gidx(w, a.x, a.y)] = a
        push!(m.pop, a)
    end
    return m
end

# Rule T — one trade phase. Mirrors Market.run: shuffle a copy (model rng), each living agent may
# trade with one neighbour; period_price = geometric mean of this tick's unit prices (NaN if none).
function market_run!(m::Model)
    order = DgaAgent[]
    for a in m.pop
        a.traded = false
        a.alive && push!(order, a)
    end
    shuffle_inplace!(m.model_rng, order)
    all_prices = Float64[]
    for a in order
        (!a.alive || a.traded) && continue
        partners = mkt_neighbours(m.grid, a, m.bounded)
        np = length(partners)
        np == 0 && continue
        b = (np == 1) ? partners[1] : partners[int_below(m.model_rng, np) + 1]
        did, prices = trade_pair!(a, b, m.mkt_max_units)
        if did
            a.traded = true; b.traded = true
            append!(all_prices, prices)
        end
    end
    if !isempty(all_prices)
        s = 0.0
        for p in all_prices
            s += log(p)
        end
        m.period_price = exp(s / length(all_prices))
    else
        m.period_price = NaN
    end
    m.period_exchanges = length(all_prices)
    m.period_dispersion = price_dispersion(all_prices)
end

# Population standard deviation of one tick's unit prices (arithmetic mean); NaN when none traded.
# Translated from sugarscape.py `_price_dispersion`.
function price_dispersion(prices::Vector{Float64})::Float64
    isempty(prices) && return NaN
    n = length(prices)
    mean = 0.0
    for p in prices
        mean += p
    end
    mean /= n
    ss = 0.0
    for p in prices
        d = p - mean
        ss += d * d
    end
    return sqrt(ss / n)
end

# Crossover phase (= herding) — model-mediated. Translated from SugarscapeModel._herd.
function find_by_aid(m::Model, aid::Int)::Union{Nothing,DgaAgent}
    for a in m.pop
        (a.alive && a.aid == aid) && return a
    end
    return nothing
end
function snapshot_best!(h::DgaAgent, src::DgaAgent)
    h.has_best = true; h.best_aid = src.aid; h.best_fitness = herd_fitness(src)
    h.bp_theta = src.theta; h.bp_gamma = src.gamma; h.bp_delta = src.delta
    h.bp_mut_rate = src.mut_rate; h.bp_herder = src.herder; h.bp_herd_metric = src.herd_metric
end
function model_herd!(m::Model)
    for hh in m.pop
        (!hh.alive || !hh.herder) && continue
        # refresh tracked-best from the live agent if it survives; drop it if it died.
        if hh.has_best
            live = find_by_aid(m, hh.best_aid)
            if live === nothing || live === hh
                hh.has_best = false
            else
                snapshot_best!(hh, live)
            end
        end
        for (dx, dy) in DIRS
            rx = hh.x + dx
            ry = hh.y + dy
            local nx, ny
            if m.bounded
                (rx < 0 || rx >= m.grid.w || ry < 0 || ry >= m.grid.h) && continue   # BOUNDED — skip off-grid
                nx = rx; ny = ry
            else
                nx = wrap(rx, m.grid.w)                                               # toroidal — unchanged
                ny = wrap(ry, m.grid.h)
            end
            occ = m.grid.occ[gidx(m.grid.w, nx, ny)]
            (occ === nothing || occ === hh || !(occ::DgaAgent).alive) && continue
            f = herd_fitness(occ::DgaAgent)
            (!hh.has_best || f > hh.best_fitness) && snapshot_best!(hh, occ::DgaAgent)
        end
        if hh.has_best
            key = HERD_NS ⊻ (UInt64(hh.aid) << 20) ⊻ UInt64(m.ticks)
            rng = rng_substream(m.seed, key)
            # apply_crossover: Basic keys (theta,gamma,delta,mut_rate,herder,herd_metric), each copied
            # independently with probability crossover_rate. Draw order matches Python's key tuple.
            k = m.crossover_rate
            rand01(rng) < k && (hh.theta = hh.bp_theta)
            rand01(rng) < k && (hh.gamma = hh.bp_gamma)
            rand01(rng) < k && (hh.delta = hh.bp_delta)
            rand01(rng) < k && (hh.mut_rate = hh.bp_mut_rate)
            rand01(rng) < k && (hh.herder = hh.bp_herder)
            rand01(rng) < k && (hh.herd_metric = hh.bp_herd_metric)
        end
    end
end

function model_reap!(m::Model)
    keep = DgaAgent[]
    for a in m.pop
        if a.alive
            push!(keep, a)
        else
            m.grid.occ[gidx(m.grid.w, a.x, a.y)] = nothing
        end
    end
    m.pop = keep
end

# Distributed-GA reproduction — model-mediated. Translated from SugarscapeModel._reproduce.
function model_reproduce!(m::Model)
    snap = length(m.pop)                          # snapshot — children appended but do not act
    for i in 1:snap
        p = m.pop[i]
        (!p.alive || p.theta <= 0.0) && continue
        crit_s = p.theta * p.init_sugar
        crit_t = p.theta * p.init_spice
        (Float64(p.good_sugar) > crit_s && p.good_spice > crit_t) || continue   # can_reproduce
        ex = Int[]
        for (dx, dy) in DIRS
            rx = p.x + dx
            ry = p.y + dy
            local nx, ny
            if m.bounded
                (rx < 0 || rx >= m.grid.w || ry < 0 || ry >= m.grid.h) && continue   # BOUNDED — skip off-grid
                nx = rx; ny = ry
            else
                nx = wrap(rx, m.grid.w)                                               # toroidal — unchanged
                ny = wrap(ry, m.grid.h)
            end
            m.grid.occ[gidx(m.grid.w, nx, ny)] === nothing && push!(ex, gidx(m.grid.w, nx, ny))
        end
        isempty(ex) && continue                   # no room this tick
        rng = p.rng::RNGStream                     # ALL child-creation draws from the parent's stream
        ne = length(ex)
        bc = (ne == 1) ? ex[1] : ex[int_below(rng, ne) + 1]
        # gift = crit/2; sugar int()-truncated toward zero; parent-debited (goods conserved).
        gift_sugar = trunc(Int, crit_s / 2.0)
        gift_spice = crit_t / 2.0
        p.good_sugar -= gift_sugar; p.good_spice -= gift_spice
        child_aid = m.next_aid; m.next_aid += 1
        # make_child (breeds="evolve" ⇒ breed_mutation ON, r_scale 1.0). Draw order EXACT, mirroring
        # sugarscape_agents.py TwoGoodSugarAgent.make_child: (1) breed-flip draw FIRST at the parent's
        # mut_rate; (2) child_r — a Basic child inherits+mutates r, an Optimizer child draws fresh;
        # (3) theta; (4) gamma/delta ONLY when the child is Basic (an Optimizer child carries latent,
        # no draw); (5) herder; (6) herd_metric.
        # evolve (default): breed FLIPS at the parent's mut_rate. basic (--basic): child is always
        # Basic and NO flip draw fires (ternary short-circuits — keeps the parent-stream draw order
        # of the evolve path byte-identical, since --basic children stay Basic anyway).
        child_is_basic = m.breed_evolve ? mutate_boolean(p.breed == :basic, p.mut_rate, rng) : true
        child_r = child_is_basic ? mutate_continuous(p.mut_rate, p.mut_rate, rng) : draw_mut_rate(rng)
        eff_r = child_r
        child_theta = inherit_theta(p.theta, eff_r, rng)
        child_gamma = p.gamma; child_delta = p.delta          # carry latent (Optimizer child: no draw)
        if child_is_basic                                     # only a Basic child mutates gamma/delta
            child_gamma = mutate_continuous(p.gamma, eff_r, rng)
            child_delta = mutate_continuous(p.delta, eff_r, rng)
        end
        child_herder = mutate_boolean(p.herder, child_r, rng)
        metric_flip = mutate_boolean(p.herd_metric == 1, child_r, rng)
        child_metric = metric_flip ? 1 : 0

        c = agent_new(m, child_aid, child_is_basic ? :basic : :optimizer)
        c.vision = p.vision; c.m_sugar = p.m_sugar; c.m_spice = p.m_spice
        c.good_sugar = gift_sugar; c.good_spice = gift_spice
        c.init_sugar = Float64(gift_sugar); c.init_spice = gift_spice
        c.theta = child_theta; c.mut_rate = child_r; c.gamma = child_gamma; c.delta = child_delta
        c.herder = child_herder; c.herd_metric = child_metric
        # bc is a 1-based occ index: bc-1 == y*w + x
        flat = bc - 1
        c.x = flat % m.grid.w
        c.y = flat ÷ m.grid.w
        m.grid.occ[bc] = c
        push!(m.pop, c)
        p.n_children += 1; m.births += 1
    end
end

# step() order (SugarscapeModel.step, two-good path): G → M → trade → herd → basic-adjust →
# metabolism/death → reap → reproduce.
function model_step!(m::Model)
    field_grow!(m.field)                                   # Rule G
    order = copy(m.pop)                                    # Rule M (move + harvest), shuffled copy
    shuffle_inplace!(m.model_rng, order)
    for a in order
        a.alive && dga_move_step!(a, m.bounded)
    end
    market_run!(m)                                         # Rule T
    model_herd!(m)                                         # crossover = herding
    for a in m.pop                                         # Basic end-of-period Δγ
        a.alive && reservation_check!(a)
    end
    for a in m.pop
        a.alive && pay_metabolism!(a)
    end
    model_reap!(m)                                         # remove the starved FIRST
    model_reproduce!(m)                                    # then births into freed cells
    m.ticks += 1
end

# -- telemetry (the 13 DGA metrics) ---------------------------------------------------------------
function dbl_gini(xs::Vector{Float64})::Float64
    n = length(xs)
    n == 0 && return 0.0
    sort!(xs)
    total = 0.0
    for v in xs
        total += v
    end
    total == 0.0 && return 0.0
    cum = 0.0
    for (i, v) in enumerate(xs)
        cum += i * v
    end
    return (2.0 * cum) / (n * total) - (n + 1.0) / n
end

# =================================================================================================
# Emit mode — the canonical run → baseagent-trace/v1. Cells pack sugar*1000 + spice (DA9); the agent
# overlay is [x,y]; all 13 metrics are per-frame scalars (DA1); NO legend (DA2). Non-finite scalars
# serialize as JSON null (BaseAgent trace writer).
# =================================================================================================
function emit_frame!(m::Model, tr::Trace, t::Int)
    w = m.field.w
    h = m.field.h
    cells = Tuple{Int,Int,Int}[]
    for y in 0:h-1, x in 0:w-1
        idx = gidx(w, x, y)
        s = m.field.val_s[idx]
        p = m.field.val_t[idx]
        (s + p > 0) && push!(cells, (x, y, s * 1000 + p))       # spice < 1000
    end
    agents = Tuple{Int,Int}[(a.x, a.y) for a in m.pop]

    pop = length(m.pop)
    wealth = Float64[]
    sum_theta = 0.0; sum_r = 0.0; sum_gamma_basic = 0.0; y_total = 0.0
    n_basic = 0; n_herder = 0
    for a in m.pop
        wl = Float64(a.good_sugar) + a.good_spice
        push!(wealth, wl)
        sum_theta += a.theta; sum_r += a.mut_rate; y_total += wl
        if a.breed == :basic
            n_basic += 1; sum_gamma_basic += a.gamma
        end
        a.herder && (n_herder += 1)
    end
    gini_wealth = dbl_gini(wealth)
    tfp = pop > 0 ? y_total / pop : 0.0
    mean_r = pop > 0 ? sum_r / pop : 0.0
    mean_theta = pop > 0 ? sum_theta / pop : 0.0
    basic_share = pop > 0 ? n_basic / pop : 0.0
    mean_gamma = n_basic > 0 ? sum_gamma_basic / n_basic : 0.0
    herder_share = pop > 0 ? n_herder / pop : 0.0

    # order mirrors make_samples.make_dga's scalar dict
    scalars = ["population" => Float64(pop),
               "average_price" => m.period_price,        # NaN before/without a trade → null
               "gini_wealth" => gini_wealth,
               "tfp" => tfp,
               "capital" => Float64(pop),                # GA-framing alias of population
               "mean_r" => mean_r,
               "mean_theta" => mean_theta,
               "births" => Float64(m.births),
               "basic_share" => basic_share,
               "mean_gamma" => mean_gamma,
               "herder_share" => herder_share,
               "exchanges" => Float64(m.period_exchanges),     # units settled this tick
               "price_dispersion" => m.period_dispersion]      # NaN → null
    add_frame!(tr, TraceFrame(t; cells = cells, agents = agents, scalars = scalars))
end

function run_emit(out_path::AbstractString; split::Bool = false, basic::Bool = false)
    N = split ? 2000 : 250; W, H, STEPS = 50, 50, 100   # --split uses a large start (supply chain)
    SEED = 42
    # --split is OPT-IN: it swaps in the supply-chain split landscape ONLY (no survival GA). breeds
    # already "evolve" in the canonical config. Without --split OR --basic every argument below is
    # exactly the canonical run ⇒ byte-identical trace (parity).
    # --basic is OPT-IN and orthogonal: it sets breeds="basic" (every agent Basic, no breed evolution),
    # gated so the evolve draw path is untouched when off (parity firewall — see model_new/reproduce).
    m = model_new(; n = N, w = W, h = H, growback = 1, vision_max = 6, metab_max = 4,
                  spice_metab_max = 4, sugar_min = 5, sugar_max = 25, spice_min = 5, spice_max = 25,
                  crossover_rate = 0.5, seed = SEED, split = split, basic = basic)
    tr = Trace("dga"; seed = SEED, grid = (W, H), cell_kind = "scalar")   # NO legend (DA2)

    emit_frame!(m, tr, 0)
    for t in 1:STEPS
        model_step!(m)
        emit_frame!(m, tr, t)
    end

    save_trace(String(out_path), tr)
    breedtag = basic ? " [--basic all-Basic breed]" : " [evolve breed]"
    println("== DGA (Julia)$(split ? " [--split supply-chain split map]" : "")$(breedtag) ==")
    println("grid=$(W)x$(H) start=$(N) final=$(length(m.pop)) births=$(m.births) steps=$(STEPS)")
    println("trace: $(out_path) (written)")
    return 0
end

# =================================================================================================
# --selftest — deterministic primitives (RNG-free, FIXED inputs) as JSON. viz/check_dga_native.mjs
# asserts these against the real Python modules. stdout MUST be pure JSON.
# =================================================================================================
mkopt(ms::Int, mt::Int, sugar::Int, spice::Float64) = begin
    a = DgaAgent(; breed = :optimizer)
    a.m_sugar = ms; a.m_spice = mt; a.good_sugar = sugar; a.good_spice = spice; a.gamma = 1.0
    a
end
mkbasic(sugar::Int, spice::Float64, gamma::Float64) = begin
    a = DgaAgent(; breed = :basic)
    a.m_sugar = 1; a.m_spice = 1; a.good_sugar = sugar; a.good_spice = spice; a.gamma = gamma
    a
end

"""JSON number: valid literals for finite values, `null` for non-finite (never a bare NaN)."""
jnum(x::AbstractFloat)::String = isfinite(x) ? string(x) : "null"
jnum(x::Integer)::String = string(x)
jbool(b::Bool)::String = b ? "true" : "false"

function run_selftest()
    io = IOBuffer()
    print(io, "{\n")

    # 1 cobb_douglas_welfare(10,5,2,3)
    print(io, "  \"welfare_10_5_2_3\": ", jnum(cobb_douglas_welfare(10.0, 5.0, 2, 3)), ",\n")

    # 2 mrs / reservation_mrs (ms=2, mt=3, sugar=10, spice=5)
    mo = mkopt(2, 3, 10, 5.0)
    print(io, "  \"mrs_10_5_2_3\": ", jnum(agent_mrs(mo)), ",\n")
    print(io, "  \"reservation_mrs_10_5_2_3\": ", jnum(reservation_mrs(mo)), ",\n")

    # 3 Optimizer SYMMETRIC settlement
    let A = mkopt(1, 1, 2, 20.0), B = mkopt(1, 1, 20, 2.0)
        did, px = trade_pair!(A, B, 50)
        s = 0.0
        for p in px
            s += log(p)
        end
        gmean = exp(s / length(px))
        print(io, "  \"sym\": {\"did\": ", jbool(did), ", \"units\": ", length(px),
              ", \"gmean\": ", jnum(gmean),
              ", \"a_sugar\": ", A.good_sugar, ", \"a_spice\": ", jnum(A.good_spice),
              ", \"b_sugar\": ", B.good_sugar, ", \"b_spice\": ", jnum(B.good_spice), "},\n")
    end

    # 4 Optimizer ASYMMETRIC first unit (max_units = 1)
    let A = mkopt(1, 2, 3, 30.0), B = mkopt(2, 1, 25, 4.0)
        did, px = trade_pair!(A, B, 1)
        print(io, "  \"asy\": {\"did\": ", jbool(did),
              ", \"price0\": ", isempty(px) ? "null" : jnum(px[1]),
              ", \"a_sugar\": ", A.good_sugar, ", \"a_spice\": ", jnum(A.good_spice),
              ", \"b_sugar\": ", B.good_sugar, ", \"b_spice\": ", jnum(B.good_spice), "},\n")
    end

    # 5 BASIC settlement (holdings-sensitive (spice/sugar)/gamma reservation + would_cross_target; result unchanged)
    let A = mkbasic(5, 20.0, 0.5), B = mkbasic(20, 5.0, 2.0)
        did, px = trade_pair!(A, B, 50)
        print(io, "  \"basic\": {\"did\": ", jbool(did), ", \"units\": ", length(px),
              ", \"a_sugar\": ", A.good_sugar, ", \"a_spice\": ", jnum(A.good_spice),
              ", \"b_sugar\": ", B.good_sugar, ", \"b_spice\": ", jnum(B.good_spice), "},\n")
    end

    # 6 reservation_check NO-OP (gamma GA-determined; gamma_after == gamma_before == 1.0)
    let b = mkbasic(10, 20.0, 1.0)
        b.delta = 0.5; b.init_sugar = 10.0; b.init_spice = 8.0
        before = b.gamma
        reservation_check!(b)
        print(io, "  \"reservation_check\": {\"gamma_before\": ", jnum(before),
              ", \"gamma_after\": ", jnum(b.gamma), "},\n")
    end

    # 7 reproduction gift-split (theta=2, init={10,8}, good={25,20}) — RNG-free split + debit
    let theta = 2.0, init_s = 10.0, init_t = 8.0
        good_s = 25; good_t = 20.0
        crit_s = theta * init_s; crit_t = theta * init_t
        gift_s = trunc(Int, crit_s / 2.0)               # int() truncation
        gift_t = crit_t / 2.0
        parent_s = good_s - gift_s; parent_t = good_t - gift_t
        print(io, "  \"reproduction\": {\"crit_sugar\": ", jnum(crit_s), ", \"crit_spice\": ", jnum(crit_t),
              ", \"gift_sugar\": ", gift_s, ", \"gift_spice\": ", jnum(gift_t),
              ", \"parent_sugar\": ", parent_s, ", \"parent_spice\": ", jnum(parent_t),
              ", \"child_sugar\": ", gift_s, ", \"child_spice\": ", jnum(gift_t), "},\n")
    end

    # 8 mutual-benefit refuse: Optimizer buyer out of sugar (mrs=inf) ⇒ price=inf ⇒ vs<price<vb fails
    let A = mkopt(1, 1, 0, 20.0), B = mkopt(1, 1, 20, 2.0)
        did, px = trade_pair!(A, B, 50)
        print(io, "  \"refuse\": {\"did\": ", jbool(did), ", \"units\": ", length(px),
              ", \"a_sugar\": ", A.good_sugar, ", \"a_spice\": ", jnum(A.good_spice),
              ", \"b_sugar\": ", B.good_sugar, ", \"b_spice\": ", jnum(B.good_spice), "}\n")
    end

    print(io, "}\n")
    print(String(take!(io)))
    return 0
end

# =================================================================================================
# --stream live-execution mode (ADDITIVE — see viz/stream_model.py, the working Python reference).
# Re-emits the SAME numbers emit_frame! computes, as NDJSON (one compact JSON object per line,
# flushed); NOTHING else on stdout. Non-finite scalars are OMITTED (never a bare NaN). Without
# --stream the script's canonical trace-emit / --split / --basic paths are byte-for-byte unchanged.
#
# Breed mapping (the Julia model carries only a bool `basic`: all-Basic vs GA-determined "evolve";
# it has no fractional or all-Optimizer breed like the Python oracle). Mirroring run_dga in
# stream_model.py as closely as that allows: --evolve-breed ⇒ evolve; no breed flag ⇒ all-Basic
# (the Python default); --basic / --basic-frac>=1 ⇒ all-Basic; --basic-frac<1 ⇒ evolve (mixed,
# the closest representable of a partial/optimizer fraction).
# =================================================================================================
_sval(name) = (i = findfirst(==(name), ARGS); (i === nothing || i == length(ARGS)) ? nothing : ARGS[i + 1])
_sint(name, default) = (v = _sval(name); v === nothing ? default : parse(Int, v))
_emitln(s) = (println(s); flush(stdout))

function stream_frame_dga(m::Model, t::Int, dt::Int)
    w = m.field.w; h = m.field.h
    io = IOBuffer(); print(io, "[")
    first = true
    for y in 0:h-1, x in 0:w-1
        idx = gidx(w, x, y)
        s = m.field.val_s[idx]; p = m.field.val_t[idx]
        (s + p > 0) || continue
        first || print(io, ","); first = false
        print(io, "[", x, ",", y, ",", s * 1000 + p, "]")
    end
    print(io, "]"); cells = String(take!(io))

    ao = IOBuffer(); print(ao, "[")
    first = true
    for a in m.pop
        first || print(ao, ","); first = false
        print(ao, "[", a.x, ",", a.y, "]")
    end
    print(ao, "]"); agents = String(take!(ao))

    pop = length(m.pop)
    wealth = Float64[]
    sum_theta = 0.0; sum_r = 0.0; sum_gamma_basic = 0.0; y_total = 0.0
    n_basic = 0; n_herder = 0
    for a in m.pop
        wl = Float64(a.good_sugar) + a.good_spice
        push!(wealth, wl)
        sum_theta += a.theta; sum_r += a.mut_rate; y_total += wl
        if a.breed == :basic
            n_basic += 1; sum_gamma_basic += a.gamma
        end
        a.herder && (n_herder += 1)
    end
    gini_wealth = dbl_gini(wealth)
    tfp = pop > 0 ? y_total / pop : 0.0
    mean_r = pop > 0 ? sum_r / pop : 0.0
    mean_theta = pop > 0 ? sum_theta / pop : 0.0
    basic_share = pop > 0 ? n_basic / pop : 0.0
    mean_gamma = n_basic > 0 ? sum_gamma_basic / n_basic : 0.0
    herder_share = pop > 0 ? n_herder / pop : 0.0

    pairs = ["population" => Float64(pop), "average_price" => m.period_price,
             "gini_wealth" => gini_wealth, "tfp" => tfp, "capital" => Float64(pop),
             "mean_r" => mean_r, "mean_theta" => mean_theta, "births" => Float64(m.births),
             "basic_share" => basic_share, "mean_gamma" => mean_gamma,
             "herder_share" => herder_share,
             "exchanges" => Float64(m.period_exchanges), "price_dispersion" => m.period_dispersion]
    so = IOBuffer(); print(so, "{")
    first = true
    for (k, v) in pairs
        isfinite(v) || continue                       # OMIT non-finite (never a bare NaN)
        first || print(so, ","); first = false
        print(so, "\"", k, "\":", v)
    end
    print(so, "}"); scalars = String(take!(so))
    _emitln("{\"kind\":\"frame\",\"t\":$t,\"dt_us\":$dt,\"cells\":$cells,\"agents\":$agents,\"scalars\":$scalars}")
end

function run_stream_dga()
    seed = _sint("--seed", 42)
    split = "--split" in ARGS
    steps = _sint("--steps", 100)
    n = _sint("--n", split ? 2000 : 250)
    crossover = (v = _sval("--crossover"); v === nothing ? 0.5 : parse(Float64, v))
    bf = _sval("--basic-frac")
    basic = if "--evolve-breed" in ARGS
        false
    elseif "--basic" in ARGS
        true
    elseif bf === nothing
        true
    else
        parse(Float64, bf) >= 1
    end
    m = model_new(; n = n, w = 50, h = 50, growback = 1, vision_max = 6, metab_max = 4,
                  spice_metab_max = 4, sugar_min = 5, sugar_max = 25, spice_min = 5, spice_max = 25,
                  crossover_rate = crossover, seed = seed, split = split, basic = basic)
    _emitln("{\"kind\":\"meta\",\"model\":\"dga\",\"grid\":{\"width\":50,\"height\":50}," *
            "\"cell_kind\":\"scalar\",\"legend\":{\"max\":[\"sugar+spice\",\"4\"]}}")
    total = 0
    stream_frame_dga(m, 0, 0)
    local t
    for outer t in 1:steps
        t0 = time_ns(); model_step!(m); dt = Int((time_ns() - t0) ÷ 1000); total += dt
        stream_frame_dga(m, t, dt)
        isempty(m.pop) && break
    end
    _emitln("{\"kind\":\"done\",\"ticks\":$t,\"total_us\":$total}")
    return 0
end

# =================================================================================================
# AUGMENTED mode: run the model with the stdio decision seam armed; clean stdout (only "ASK <n>" lines +
# one final "END population=.." metrics line — no human summary). Takes --split like the stream/emit paths.
function run_augmented_dga()
    seed = _sint("--seed", 42)
    split = "--split" in ARGS
    steps = _sint("--steps", 100)
    n = _sint("--n", split ? 2000 : 250)
    ba_augmented_set(true)
    m = model_new(; n = n, w = 50, h = 50, growback = 1, vision_max = 6, metab_max = 4,
                  spice_metab_max = 4, sugar_min = 5, sugar_max = 25, spice_min = 5, spice_max = 25,
                  crossover_rate = 0.5, seed = seed, split = split, basic = false)
    local t
    for outer t in 1:steps
        model_step!(m)
        isempty(m.pop) && break
    end
    println("END population=$(length(m.pop))")
    flush(stdout)
    return 0
end

function main()
    "--augmented" in ARGS && return run_augmented_dga()
    "--stream" in ARGS && return run_stream_dga()
    if length(ARGS) >= 1 && ARGS[1] == "--selftest"
        return run_selftest()
    end
    # --split and --basic are OPT-IN flags, consumed here in ANY order; the remaining positional arg
    # (if any) is still [output_path]. So `dga.sh --split`, `dga.sh --basic`, `dga.sh --split --basic`,
    # `dga.sh --basic --split path`, and the canonical `dga.sh [path]` all work. dga.sh forwards all
    # args verbatim, so no shell change is required. Neither flag when absent perturbs anything (parity).
    args = collect(ARGS)
    split = false
    basic = false
    while length(args) >= 1 && (args[1] == "--split" || args[1] == "--basic")
        args[1] == "--split" && (split = true)
        args[1] == "--basic" && (basic = true)
        args = args[2:end]
    end
    # Each flag adds a suffix so a run never clobbers another variant's fixture (2x2: peaks/split ×
    # evolve/basic). Path is still built via joinpath off the script dir, exactly as before.
    fixture = "julia-dga" * (split ? "-split" : "") * (basic ? "-basic" : "") * ".trace.json"
    default_out = joinpath(@__DIR__, "..", "..", "..", "viz", "samples", fixture)
    out = length(args) >= 1 ? args[1] : default_out
    return run_emit(out; split = split, basic = basic)
end

abspath(PROGRAM_FILE) == abspath(@__FILE__) && main()
