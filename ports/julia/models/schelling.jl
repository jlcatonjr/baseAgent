"""
Schelling segregation (Schelling 1971) — the classic ABM on the Julia baseAgent POLA core.

A population of two kinds occupies a grid; each agent is content while the fraction of its
*same-kind* occupied neighbours meets a happiness threshold, and relocates to a nearby empty
cell otherwise. The famous emergent result: even a *mild* individual same-kind preference (a
threshold well below a majority) drives the whole population into strongly segregated clusters —
segregation rises far above what any single agent "wants".

POLA design (doc 01 §2/§3 — "an agent acts only on what it was handed"). A `SchellingAgent` is
ENDOWED at construction with exactly two capabilities and nothing else:

  * `:census` — a narrow, model-minted `NeighbourCensus` (below). Rather than handing the agent a
    `LocaleView` whose `neighbours()` returns full neighbour *objects* (ambient authority to read
    every neighbour's state), the agent is handed a capability that answers only the two
    questions its rule needs — "how many neighbours are my kind vs. the other?" and "where can I
    move?". Neighbour objects never cross into the agent; the census reads only each neighbour's
    public `.kind` and returns integer counts.
  * `:rng` — a private `RNGStream` substream (reproducible per-agent randomness for move choice).

The agent holds NO reference to the model and NO reference to the whole grid; capabilities flow
strictly downward from the model (the authority root) to each agent at construction.

Honest ceiling (doc 01 §2; doc 09 §4/§5): in Julia this POLA is discipline + trust, not a
runtime boundary — Julia is Route-C-only with no native ocap, so `getfield(census, :locale)`
would still reach the sealed `LocaleView`. Plain agents are trusted modeler code; the (absent
here) augmented tier is where confinement would live, and for Julia that would be Route C +
Layer C only. See `ports/julia/README.md`.
"""

include(joinpath(@__DIR__, "..", "src", "BaseAgent.jl"))
using .BaseAgent
import .BaseAgent: step!, move_to!, empty_cells   # capability-interface methods we extend

# -------------------------------------------------------------------------------------------------
# The POLA-faithful capability: answer the agent's two questions, expose no neighbours.
# -------------------------------------------------------------------------------------------------
"""Minted by the model for ONE agent, bound to that agent's own `LocaleView` and kind. It
deliberately does not expose the underlying `LocaleView` nor any neighbour object — only
kind-counts, nearby empty cells, and a move request. Reading each neighbour's public `.kind`
happens inside this trusted, model-side capability."""
struct NeighbourCensus <: Capability
    locale::LocaleView
    own_kind::Int
    move_radius::Int
end

"""Count occupied neighbours by kind, returning `(same, other)`. Only the integer counts leave
this method; the neighbour objects do not (read only through the public `.kind` field)."""
function same_other_counts(c::NeighbourCensus)::Tuple{Int,Int}
    same = 0
    other = 0
    for nb in neighbours(c.locale)
        if nb.kind == c.own_kind
            same += 1
        else
            other += 1
        end
    end
    return same, other
end

# Extend the core capability interface (multiple dispatch) for the census's attenuated authority.
empty_cells(c::NeighbourCensus) = empty_cells(c.locale, c.move_radius)
move_to!(c::NeighbourCensus, cell::Tuple{Int,Int}) = move_to!(c.locale, cell)

# -------------------------------------------------------------------------------------------------
# The plain (NO-LLM) agent: relocate when too few same-kind neighbours. POLA-endowed only.
# -------------------------------------------------------------------------------------------------
mutable struct SchellingAgent <: Agent
    aid::Int
    endowment::Endowment
    kind::Int         # public: the ONLY field a neighbour census may read
    threshold::Float64
end
SchellingAgent(aid::Integer, kind::Integer, threshold::Real) =
    SchellingAgent(Int(aid), NO_ENDOWMENT, Int(kind), Float64(threshold))

"""Content iff the same-kind fraction of occupied neighbours meets the threshold. An agent with
no occupied neighbours is content (classic Schelling convention — isolation never triggers a
move)."""
function happy(a::SchellingAgent)::Bool
    same, other = same_other_counts(cap(a, :census))
    total = same + other
    total == 0 && return true
    return (same / total) >= a.threshold
end

"""One activation: if unhappy, move to a random nearby empty cell (if any exists)."""
function step!(a::SchellingAgent)::Bool
    if !happy(a)
        census = cap(a, :census)
        empties = empty_cells(census)
        if !isempty(empties)
            move_to!(census, choice(cap(a, :rng), empties))
        end
    end
    return true   # plain Schelling agents never die
end

# -------------------------------------------------------------------------------------------------
# The model: owns the grid + population; endows each agent with its scoped census + private RNG.
# -------------------------------------------------------------------------------------------------
mutable struct SchellingModel
    seed::Int
    rng::RNGStream
    grid::Grid
    agents::Vector{SchellingAgent}
    threshold::Float64
    sched::RandomActivation
    ticks::Int
end

function SchellingModel(; width::Int = 30, height::Int = 30, density::Float64 = 0.80,
                        minority_share::Float64 = 0.5, num_types::Int = 2, threshold::Float64 = 0.55,
                        radius::Int = 1, move_radius::Int = 6, seed::Int = 0)
    rng = rng_from_seed(seed)
    grid = Grid(width, height; torus = true)
    cells = [(x, y) for x in 0:width-1 for y in 0:height-1]
    shuffle_inplace!(rng, cells)
    n_agents = round(Int, width * height * density)
    n_minority = round(Int, n_agents * minority_share)

    agents = SchellingAgent[]
    for i in 0:n_agents-1
        kind = num_types == 2 ? (i < n_minority ? 0 : 1) : (i % num_types)
        a = SchellingAgent(i, kind, threshold)
        place!(grid, a, cells[i + 1])                       # place first — census binds to position
        locale = locale_for(grid, a; radius = radius, moore = true)
        # POLA endowment: a narrow neighbour census (NOT the raw locale) + a private RNG stream.
        a.endowment = endow(census = NeighbourCensus(locale, kind, move_radius),
                            rng = rng_substream(seed, i))
        push!(agents, a)
    end
    return SchellingModel(seed, rng, grid, agents, threshold, RandomActivation(), 0)
end

"""Mean over agents of (same-kind occupied neighbours / all occupied neighbours) — the model-owned
segregation index (uses the grid the model owns, NOT an agent capability). Agents with no occupied
neighbours are omitted (their fraction is undefined), matching the `happy` isolation convention."""
function mean_same_kind_fraction(m::SchellingModel)::Float64
    fracs = Float64[]
    for a in m.agents
        cell = position_of(m.grid, a)
        same = 0
        total = 0
        for nb in neighbourhood(m.grid, cell; radius = 1, moore = true)
            occ = occupant(m.grid, nb)
            if occ !== nothing
                total += 1
                occ.kind == a.kind && (same += 1)
            end
        end
        total > 0 && push!(fracs, same / total)
    end
    return isempty(fracs) ? 0.0 : sum(fracs) / length(fracs)
end

count_unhappy(m::SchellingModel)::Int = count(a -> !happy(a), m.agents)

step!(m::SchellingModel) = (schedule_step!(m.sched, m.agents, m.rng); m.ticks += 1; nothing)

"""Run the model, building a `baseagent-trace/v1` trace as it goes (categorical grid frames +
segregation/unhappy series)."""
function run_schelling(; steps::Int = 60, kwargs...)
    m = SchellingModel(; kwargs...)
    tr = Trace("schelling"; seed = m.seed, grid = (m.grid.width, m.grid.height),
               cell_kind = "categorical")
    add_legend!(tr, 0, "empty", "#eeeeee")
    add_legend!(tr, 1, "type A", "#1f77b4")
    add_legend!(tr, 2, "type B", "#d62728")

    seg = Float64[]
    unhappy = Float64[]
    record!(t) = begin
        cells = Tuple{Int,Int,Int}[]
        for a in m.agents
            (x, y) = position_of(m.grid, a)
            push!(cells, (x, y, a.kind + 1))       # 1 = type A, 2 = type B
        end
        add_frame!(tr, TraceFrame(t; cells = cells,
                   scalars = ["segregation" => mean_same_kind_fraction(m),
                              "unhappy" => Float64(count_unhappy(m))]))
        push!(seg, mean_same_kind_fraction(m))
        push!(unhappy, Float64(count_unhappy(m)))
    end

    record!(0)                                     # tick-0 baseline
    for t in 1:steps
        step!(m)
        record!(t)
    end
    add_series!(tr, "segregation", seg)
    add_series!(tr, "unhappy", unhappy)
    return m, tr, seg, unhappy
end

# -------------------------------------------------------------------------------------------------
# --stream live-execution mode (ADDITIVE — see viz/stream_model.py, the working Python reference).
# Prints NDJSON (one compact JSON object per line, flushed) and NOTHING else on stdout; the viz
# "live native" tier relays it as SSE. Without --stream the script behaves exactly as before.
# -------------------------------------------------------------------------------------------------
_sval(name) = (i = findfirst(==(name), ARGS); (i === nothing || i == length(ARGS)) ? nothing : ARGS[i + 1])
_sint(name, default) = (v = _sval(name); v === nothing ? default : parse(Int, v))
_sfloat(name, default) = (v = _sval(name); v === nothing ? default : parse(Float64, v))
_jnum(x::Integer) = string(x)
_jnum(x::Real) = isfinite(x) ? string(x) : "null"
_emitln(s) = (println(s); flush(stdout))

function run_stream_schelling()
    seed = _sint("--seed", 42)
    steps = _sint("--steps", 60)
    num_types = clamp(_sint("--num-types", 2), 2, 10)
    pct_vacant = clamp(_sfloat("--pct-vacant", 0.2), 0.0, 0.9)
    density = 1.0 - pct_vacant
    thr = _sval("--threshold")
    m = thr === nothing ?
        SchellingModel(width = 30, height = 30, seed = seed, num_types = num_types, density = density) :
        SchellingModel(width = 30, height = 30, seed = seed, num_types = num_types, density = density,
                       threshold = parse(Float64, thr))
    lio = IOBuffer(); print(lio, "{\"0\":[\"empty\",\"#1a1d26\"]")
    for k in 1:num_types
        hue = round(Int, (k - 1) / num_types * 360)
        print(lio, ",\"", k, "\":[\"type ", k - 1, "\",\"hsl(", hue, ",70%,50%)\"]")
    end
    print(lio, "}"); legend = String(take!(lio))
    _emitln("{\"kind\":\"meta\",\"model\":\"schelling\",\"grid\":{\"width\":$(m.grid.width),\"height\":$(m.grid.height)}," *
            "\"cell_kind\":\"categorical\"," *
            "\"legend\":$legend}")
    frame(t, dt) = begin
        io = IOBuffer(); print(io, "[")
        first = true
        for a in m.agents
            (x, y) = position_of(m.grid, a)
            first || print(io, ","); first = false
            print(io, "[", x, ",", y, ",", a.kind + 1, "]")
        end
        print(io, "]"); cells = String(take!(io))
        _emitln("{\"kind\":\"frame\",\"t\":$t,\"dt_us\":$dt,\"cells\":$cells," *
                "\"scalars\":{\"segregation\":$(_jnum(mean_same_kind_fraction(m)))," *
                "\"unhappy\":$(_jnum(count_unhappy(m)))}}")
    end
    total = 0
    frame(0, 0)
    ticks = steps
    for t in 1:steps
        t0 = time_ns(); step!(m); dt = Int((time_ns() - t0) ÷ 1000); total += dt
        frame(t, dt)
        unhappy = count_unhappy(m)
        if t > 3 && unhappy == 0
            ticks = t
            break
        end
    end
    _emitln("{\"kind\":\"done\",\"ticks\":$ticks,\"total_us\":$total}")
    return 0
end

function main()
    "--stream" in ARGS && return run_stream_schelling()
    m, tr, seg, unhappy = run_schelling(steps = 60, seed = 42)
    path = joinpath(@__DIR__, "..", "out", "schelling.trace.json")
    save_trace(path, tr)
    println("="^72)
    println("Schelling segregation (1971) — plain POLA agents, Julia Route-C port")
    println("="^72)
    println("grid $(m.grid.width)x$(m.grid.height)  agents $(length(m.agents))  threshold $(m.threshold)  seed $(m.seed)")
    println("segregation index:  start=$(round(seg[1], digits=3))  final=$(round(seg[end], digits=3))")
    println("unhappy agents:     start=$(Int(unhappy[1]))  final=$(Int(unhappy[end]))")
    println("EMERGENT: a mild same-kind preference drives strong segregation (index rises well")
    println("          above the individual threshold; unhappiness collapses toward zero).")
    println("trace -> $(relpath(path))")
    println("="^72)
end

abspath(PROGRAM_FILE) == abspath(@__FILE__) && main()
