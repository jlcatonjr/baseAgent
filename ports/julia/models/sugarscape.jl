"""
Sugarscape (Epstein & Axtell 1996, *Growing Artificial Societies*) on the Julia baseAgent core.

Implements the two classic rules of the "Animation II-2" carrying-capacity model:

  - Rule G (growback): every site regrows sugar toward its fixed capacity by `growback` each tick.
  - Rule M (movement): each agent looks out to `vision` sites in the four principal (von Neumann /
    cardinal) directions, moves to the nearest *unoccupied* visible site holding the most sugar
    (staying put is a candidate), harvests ALL the sugar there, then pays its `metabolism`. An
    agent whose sugar stock falls below zero dies and is removed.

With no replacement, these reproduce the textbook emergent results: a population seeded ABOVE the
environment's carrying capacity suffers a die-off and then STABILIZES on a plateau (population
non-increasing to a fixed point), and the surviving wealth distribution is strongly SKEWED (a
Gini well above zero) — inequality emerging from agents that differ only in vision/metabolism.

POLA (doc 01 §2/§3). The agents are plain — no LLM, native/fast. Each `SugarAgent` reaches the
world through a per-agent `SugarView` capability, minted by the model and scoped to that agent's
own position + vision, plus a private `RNGStream` substream (used only for the rule-M random
tie-break). The agent never holds the `SugarField` (every cell's value, every capacity, the
growback) nor the model. Honest ceiling (doc 01 §2; doc 09 §4/§5): in Julia this
POLA is discipline + trust, not a runtime boundary — Julia is Route-C-only, no native ocap, so a
hostile agent could `getfield` past the view. Plain agents are trusted modeler code by design.
"""

include(joinpath(@__DIR__, "..", "src", "BaseAgent.jl"))
using .BaseAgent
import .BaseAgent: step!, move_to!, here      # capability-interface methods we extend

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
# NODE-UP described-index seam: emit "ASK <n> <tag> <f...>" so the HOST builds python's encode_choices
# prompt; replies a 0-based index. Fail-closed to `rule`.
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

const Cell = Tuple{Int,Int}

# -------------------------------------------------------------------------------------------------
# The environment the MODEL owns (never handed to an agent): a per-cell sugar value grid.
# -------------------------------------------------------------------------------------------------
"""The resource layer under the core `Grid` (which tracks occupancy). Authority over every cell's
sugar — so, POLA, it is NEVER endowed to an agent; the model hands each agent a `SugarView`."""
mutable struct SugarField
    width::Int
    height::Int
    growback::Int
    capacity::Dict{Cell,Int}
    sugar::Dict{Cell,Int}
end
SugarField(width::Integer, height::Integer; growback::Integer = 1) =
    SugarField(Int(width), Int(height), Int(growback), Dict{Cell,Int}(), Dict{Cell,Int}())

function set_capacity!(f::SugarField, cell::Cell, cap::Int)
    f.capacity[cell] = cap
    f.sugar[cell] = cap        # sites begin fully grown (the classic initial condition)
end
sugar_at(f::SugarField, cell::Cell)::Int = get(f.sugar, cell, 0)

"""Remove and return ALL sugar at a cell (rule M's collection step)."""
function harvest_at!(f::SugarField, cell::Cell)::Int
    amount = get(f.sugar, cell, 0)
    f.sugar[cell] = 0
    return amount
end

"""Rule G: every site regrows toward capacity by `growback`, once per tick."""
function grow!(f::SugarField)
    gb = f.growback
    for (cell, cap) in f.capacity
        s = f.sugar[cell]
        s < cap && (f.sugar[cell] = min(cap, s + gb))
    end
end

# -------------------------------------------------------------------------------------------------
# The scoped capability an agent IS endowed with (its entire authority over the world).
# -------------------------------------------------------------------------------------------------
"""See sugar + occupancy within THIS agent's vision (four principal directions, out to `vision`),
and move + harvest from THIS agent's position — nothing else (POLA, like `LocaleView`)."""
struct SugarView <: Capability
    grid::Grid
    field::SugarField
    agent::Any
    vision::Int
end

function _wrap(g::Grid, x::Int, y::Int)::Union{Cell,Nothing}
    if g.torus
        return (mod(x, g.width), mod(y, g.height))
    end
    (0 <= x < g.width && 0 <= y < g.height) ? (x, y) : nothing
end

here(v::SugarView)::Cell = position_of(v.grid, v.agent)

function _visible_axis_cells(v::SugarView)::Vector{Tuple{Cell,Int}}
    cx, cy = here(v)
    out = Tuple{Cell,Int}[]
    for d in 1:v.vision
        for (dx, dy) in ((d, 0), (-d, 0), (0, d), (0, -d))
            w = _wrap(v.grid, cx + dx, cy + dy)
            w !== nothing && push!(out, (w, d))
        end
    end
    return out
end

"""The rule-M candidate set: the own site (distance 0, so "stay put" competes) plus every
UNOCCUPIED visible site, as `(cell, sugar, distance)`."""
function look(v::SugarView)::Vector{Tuple{Cell,Int,Int}}
    h = here(v)
    candidates = Tuple{Cell,Int,Int}[(h, sugar_at(v.field, h), 0)]
    for (cell, dist) in _visible_axis_cells(v)
        if cell != h && occupant(v.grid, cell) === nothing
            push!(candidates, (cell, sugar_at(v.field, cell), dist))
        end
    end
    return candidates
end

"""Move to `cell`: only the current cell (no move) or an UNOCCUPIED cell on one of the four N/S/E/W
rays within `vision` (wrapped on the torus) — the rule-M candidate set. Anything else throws
`ArgumentError` and changes nothing (since 1.1, KF-01)."""
function move_to!(v::SugarView, cell)
    h = here(v)
    cell == h && return nothing
    target = grid_cell(v.grid, cell)
    target == h && return nothing
    any(cd -> cd[1] == target, _visible_axis_cells(v)) ||
        throw(ArgumentError("cell $(repr(cell)) is not on a N/S/E/W ray within vision $(v.vision)"))
    occupant(v.grid, target) === nothing || throw(ArgumentError("cell $target already occupied"))
    return move_agent!(v.grid, v.agent, target)
end
harvest!(v::SugarView)::Int = harvest_at!(v.field, here(v))

# -------------------------------------------------------------------------------------------------
# The plain agent (no LLM): state + rule-M step, acting only through its SugarView.
# -------------------------------------------------------------------------------------------------
mutable struct SugarAgent <: Agent
    aid::Int
    endowment::Endowment
    vision::Int
    metabolism::Int
    sugar::Int
    alive::Bool
end
SugarAgent(aid::Integer, vision::Integer, metabolism::Integer, sugar::Integer) =
    SugarAgent(Int(aid), NO_ENDOWMENT, Int(vision), Int(metabolism), Int(sugar), true)

function step!(a::SugarAgent)::Bool
    a.alive || return false
    v = cap(a, :sugar)

    # Rule M (Epstein & Axtell): the MOST sugar, the NEAREST among those, then — critically — a
    # RANDOM pick among the remaining ties. A deterministic (sugar, -dist, cell) tie-break instead
    # biases every ambiguous move one fixed way: on the concentric equal-sugar rings around each peak
    # many candidates tie on BOTH sugar and distance, so agents systematically drift toward one corner
    # (the up-left bias this replaces). A random tie-break keeps the population symmetric around the
    # peaks (still reproducible: the RNG is the agent's own seeded substream). Own site is distance 0,
    # so an agent still stays put unless a strictly-higher-sugar visible cell exists.
    candidates = look(v)
    max_sugar = maximum(c[2] for c in candidates)
    min_dist = minimum(c[3] for c in candidates if c[2] == max_sugar)
    winners = [c[1] for c in candidates if c[2] == max_sugar && c[3] == min_dist]
    # PARITY: keep the len==1 fast path (which drew NO rng, as `choice` was never called). On a real tie
    # draw the rule index exactly as `choice` did (int_below over the winners), then let the augmented seam
    # override it (fail-closed to the rule; the seam consumes no rng). 0-based wire index -> 1-based Julia.
    # PARITY: draw the rule cell (no rng on the len==1 fast path). NODE-UP: the LLM then chooses among ALL
    # candidates (described sugar/distance), byte-identical to python; fail-closed to the rule.
    rule_cell = length(winners) == 1 ? winners[1] : winners[int_below(cap(a, :rng), length(winners)) + 1]
    rule_idx = findfirst(c -> c[1] == rule_cell, candidates) - 1   # 0-based wire
    feats = Int[]
    for c in candidates; push!(feats, c[2], c[3]); end
    idx = ba_augmented_pick_desc(length(candidates), rule_idx, "sugdesc", feats)
    best_cell = candidates[idx + 1][1]

    best_cell != here(v) && move_to!(v, best_cell)
    a.sugar += harvest!(v)          # harvest all sugar at the destination ...
    a.sugar -= a.metabolism         # ... then pay metabolism
    a.sugar < 0 && (a.alive = false)   # starved — the model removes it at end of tick
    return a.alive
end

# -------------------------------------------------------------------------------------------------
# The model: builds the sugar landscape, endows each agent with its scoped view, runs G then M.
# -------------------------------------------------------------------------------------------------
const _RINGS = ((6, 4), (12, 3), (18, 2), (24, 1))    # (radius, capacity) — concentric rings

mutable struct SugarscapeModel
    seed::Int
    rng::RNGStream
    grid::Grid
    field::SugarField
    agents::Vector{SugarAgent}
    sched::RandomActivation
    ticks::Int
end

function SugarscapeModel(; n::Int = 400, width::Int = 50, height::Int = 50, growback::Int = 1,
                         vision_max::Int = 6, metabolism_max::Int = 4,
                         sugar_min::Int = 5, sugar_max::Int = 25, seed::Int = 0)
    rng = rng_from_seed(seed)
    grid = Grid(width, height; torus = true)
    field = SugarField(width, height; growback = growback)
    _build_landscape!(field, width, height)

    cells = [(x, y) for x in 0:width-1 for y in 0:height-1]
    shuffle_inplace!(rng, cells)
    n > length(cells) && throw(ArgumentError("more agents than cells"))

    agents = SugarAgent[]
    for i in 0:n-1
        vision = randint(rng, 1, vision_max)
        metabolism = randint(rng, 1, metabolism_max)
        sugar = randint(rng, sugar_min, sugar_max)
        a = SugarAgent(i, vision, metabolism, sugar)
        place!(grid, a, cells[i + 1])                     # place (view binds to position) ...
        # ... then endow the scoped view + a private RNG substream (for the rule-M random tie-break).
        a.endowment = endow(sugar = SugarView(grid, field, a, vision),
                            rng = rng_substream(seed, i))
        push!(agents, a)
    end
    return SugarscapeModel(seed, rng, grid, field, agents, RandomActivation(), 0)
end

function _build_landscape!(field::SugarField, width::Int, height::Int)
    peaks = ((round(Int, 0.70 * width), round(Int, 0.30 * height)),
             (round(Int, 0.30 * width), round(Int, 0.70 * height)))
    for x in 0:width-1, y in 0:height-1
        cap = 0
        for (px, py) in peaks
            d = sqrt((x - px)^2 + (y - py)^2)
            for (radius, ring_cap) in _RINGS
                if d <= radius
                    cap = max(cap, ring_cap)
                    break
                end
            end
        end
        set_capacity!(field, (x, y), cap)
    end
end

function _reap!(m::SugarscapeModel)
    dead = [a for a in m.agents if !a.alive]
    for a in dead
        remove_agent!(m.grid, a)
    end
    isempty(dead) || (m.agents = [a for a in m.agents if a.alive])
end

function step!(m::SugarscapeModel)
    grow!(m.field)                              # Rule G
    schedule_step!(m.sched, m.agents, m.rng)    # Rule M (per agent)
    _reap!(m)                                   # remove the starved
    m.ticks += 1
    return nothing
end

"""Gini coefficient of non-negative wealth values (0 = equal, →1 = concentrated)."""
function gini(values::AbstractVector)::Float64
    xs = sort(collect(values))
    n = length(xs)
    total = sum(xs)
    (n == 0 || total == 0) && return 0.0
    cum = 0.0
    for (i, x) in enumerate(xs)
        cum += i * x
    end
    return (2.0 * cum) / (n * total) - (n + 1.0) / n
end

"""Run the model, building a `baseagent-trace/v1` trace (agent-position dot frames +
population/total-sugar series)."""
function run_sugarscape(; steps::Int = 150, kwargs...)
    m = SugarscapeModel(; kwargs...)
    # Canonical Sugarscape viz (matches the Python oracle + the schema): the CELLS are the sugar
    # HEATMAP (scalar, value = current sugar level), and the agents are their own MARKER layer — not
    # cells. This shows the sugar LANDSCAPE (the whole point of the model) plus where the agents sit.
    tr = Trace("sugarscape"; seed = m.seed, grid = (m.grid.width, m.grid.height),
               cell_kind = "scalar")

    population = Float64[]
    total_sugar = Float64[]
    record!(t) = begin
        cells = Tuple{Int,Int,Int}[]
        for ((x, y), s) in m.field.sugar
            s > 0 && push!(cells, (x, y, s))          # sugar heatmap: [x, y, level]
        end
        agents = Tuple{Int,Int}[position_of(m.grid, a) for a in m.agents]   # agent markers
        add_frame!(tr, TraceFrame(t; cells = cells, agents = agents,
                   scalars = ["population" => Float64(length(m.agents)),
                              "total_sugar" => Float64(sum(a.sugar for a in m.agents; init = 0))]))
        push!(population, length(m.agents))
        push!(total_sugar, sum(a.sugar for a in m.agents; init = 0))
    end

    record!(0)
    for t in 1:steps
        step!(m)
        record!(t)
    end
    add_series!(tr, "population", population)
    add_series!(tr, "total_sugar", total_sugar)
    return m, tr, population
end

# -------------------------------------------------------------------------------------------------
# --stream live-execution mode (ADDITIVE — see viz/stream_model.py, the working Python reference).
# Prints NDJSON (one compact JSON object per line, flushed) and NOTHING else on stdout; the viz
# "live native" tier relays it as SSE. Without --stream the script behaves exactly as before.
# -------------------------------------------------------------------------------------------------
_sval(name) = (i = findfirst(==(name), ARGS); (i === nothing || i == length(ARGS)) ? nothing : ARGS[i + 1])
_sint(name, default) = (v = _sval(name); v === nothing ? default : parse(Int, v))
_jnum(x::Integer) = string(x)
_jnum(x::Real) = isfinite(x) ? string(x) : "null"
_emitln(s) = (println(s); flush(stdout))

function run_stream_sugarscape()
    seed = _sint("--seed", 42)
    steps = _sint("--steps", 60)
    n = _sint("--n", 400)
    m = SugarscapeModel(n = n, width = 50, height = 50, seed = seed)
    maxcap = isempty(m.field.capacity) ? 1 : maximum(values(m.field.capacity))
    maxcap == 0 && (maxcap = 1)
    _emitln("{\"kind\":\"meta\",\"model\":\"sugarscape\",\"grid\":{\"width\":$(m.grid.width),\"height\":$(m.grid.height)}," *
            "\"cell_kind\":\"scalar\",\"legend\":{\"max\":[\"sugar\",\"$(maxcap)\"]}}")
    frame(t, dt) = begin
        io = IOBuffer(); print(io, "[")
        first = true
        for ((x, y), s) in m.field.sugar
            s > 0 || continue
            first || print(io, ","); first = false
            print(io, "[", x, ",", y, ",", s, "]")
        end
        print(io, "]"); cells = String(take!(io))
        ao = IOBuffer(); print(ao, "[")
        first = true
        for a in m.agents
            (x, y) = position_of(m.grid, a)
            first || print(ao, ","); first = false
            print(ao, "[", x, ",", y, "]")
        end
        print(ao, "]"); agents = String(take!(ao))
        wealth = [a.sugar for a in m.agents]
        _emitln("{\"kind\":\"frame\",\"t\":$t,\"dt_us\":$dt,\"cells\":$cells,\"agents\":$agents," *
                "\"scalars\":{\"population\":$(length(m.agents))," *
                "\"total_sugar_held\":$(sum(wealth; init = 0)),\"gini\":$(_jnum(gini(wealth)))}}")
    end
    total = 0
    frame(0, 0)
    local t
    for outer t in 1:steps
        t0 = time_ns(); step!(m); dt = Int((time_ns() - t0) ÷ 1000); total += dt
        frame(t, dt)
        isempty(m.agents) && break
    end
    _emitln("{\"kind\":\"done\",\"ticks\":$t,\"total_us\":$total}")
    return 0
end

# AUGMENTED mode: run with the stdio decision seam armed; clean stdout (only "ASK <n>" lines + one final
# "END population=.. gini=.." metrics line — no human summary), so the host driver parses it unambiguously.
function run_augmented_sugarscape()
    seed = _sint("--seed", 42); steps = _sint("--steps", 40); n = _sint("--n", 400)
    ba_augmented_set(true)
    m, tr, population = run_sugarscape(steps = steps, n = n, seed = seed)
    wealth = [a.sugar for a in m.agents]
    println("END population=$(Int(population[end])) gini=$(round(gini(wealth), digits=6))")
    flush(stdout)
    return 0
end

function main()
    "--augmented" in ARGS && return run_augmented_sugarscape()
    "--stream" in ARGS && return run_stream_sugarscape()
    m, tr, population = run_sugarscape(steps = 150, n = 400, seed = 42)
    path = joinpath(@__DIR__, "..", "out", "sugarscape.trace.json")
    save_trace(path, tr)
    wealth = [a.sugar for a in m.agents]
    println("="^72)
    println("Sugarscape (Epstein & Axtell 1996) — plain POLA agents, Julia Route-C port")
    println("="^72)
    println("grid $(m.grid.width)x$(m.grid.height)  seed $(m.seed)")
    println("population:  start=$(Int(population[1]))  peak=$(Int(maximum(population)))  " *
            "final=$(Int(population[end]))  min_after_dieoff=$(Int(minimum(population)))")
    println("carrying capacity (final plateau) ~= $(Int(population[end]))")
    println("final Gini (surviving wealth) = $(round(gini(wealth), digits=3))")
    println("EMERGENT: a population seeded above carrying capacity dies off to a plateau, and the")
    println("          surviving wealth distribution is strongly skewed (Gini well above zero).")
    println("trace -> $(relpath(path))")
    println("="^72)
end

abspath(PROGRAM_FILE) == abspath(@__FILE__) && main()
