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
using Printf: @sprintf                            # %.4f option-context formatting (rich augmented prompt)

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

"""Rich-context variant: emit "ASK <n> <ctx0> <ctx1> ... <ctx_{n-1}>" so the HOST can build a prompt
listing each option with its pre-computed value (schelling same-kind fraction), IDENTICAL to the WASM
host's rich prompt. The host still replies a single index; fail-closed to the rule. `ctx` has `n`
doubles (one per option). Mirrors ports/c/core/ba_augmented.h::ba_augmented_pick_ctx."""
function ba_augmented_pick_ctx(n::Int, rule::Int, ctx::Vector{Float64})::Int
    (!_BA_AUG[] || n <= 0) && return rule
    print("ASK $n")
    for v in ctx
        print(@sprintf(" %.4f", v))
    end
    println(" rule $rule"); flush(stdout)   # rule pick (0-based wire): host accuracy score only, never prompted
    line = readline(stdin)
    isempty(line) && return rule                       # EOF -> fail closed
    v = tryparse(Int, strip(line))
    (v === nothing || v < 0 || v >= n) && return rule  # -1 / out-of-range / bad -> fail closed
    return v
end

# -------------------------------------------------------------------------------------------------
# The POLA-faithful capability: answer the agent's two questions, expose no neighbours.
# -------------------------------------------------------------------------------------------------
"""Minted by the model for ONE agent, bound to that agent's own `LocaleView` and kind. It
deliberately does not expose the underlying `LocaleView` nor any neighbour object — only
kind-counts, nearby empty cells, and a move request. Reading each neighbour's public `.kind`
happens inside this trusted, model-side capability."""
struct NeighbourCensus <: Capability
    locale::LocaleView     # minted with expose=(:kind,) and the model's move radius (fixed at mint)
    own_kind::Int
end

"""Count occupied neighbours by kind, returning `(same, other)`. Only integer counts leave this
method: the faceted view's `tally(:kind)` counts kinds and never returns a neighbour object."""
function same_other_counts(c::NeighbourCensus)::Tuple{Int,Int}
    counts = tally(c.locale, :kind)
    total = sum(values(counts); init = 0)
    same = get(counts, c.own_kind, 0)
    return same, total - same
end

# Extend the core capability interface (multiple dispatch) for the census's attenuated authority.
empty_cells(c::NeighbourCensus) = empty_cells(c.locale, c.locale.move_radius)   # reach fixed at mint
move_to!(c::NeighbourCensus, cell::Tuple{Int,Int}) = move_to!(c.locale, cell)

"""Same-kind fraction the owner would see AT an arbitrary `cell` (the option value the rich augmented
prompt lists; mirrors the WASM host's fracAt and ports/c/schelling.c::frac_at). Censuses the neighbours
of `cell` at the locale's radius through the trusted, model-side capability (reads only `.kind`). Empty
neighbourhood → 1.0 (content), matching the host convention."""
function frac_at(c::NeighbourCensus, cell::Tuple{Int,Int})::Float64
    # Bounded like the move (since 1.1): only the current cell or a cell within the move radius.
    lv = c.locale
    target = grid_cell(lv.grid, cell)
    within(lv.grid, here(lv), target, lv.move_radius, lv.moore) ||
        throw(ArgumentError("frac_at: cell $(repr(cell)) is outside the move radius $(lv.move_radius)"))
    cell = target
    same = 0
    total = 0
    for nb in neighbourhood(c.locale.grid, cell; radius = c.locale.radius, moore = c.locale.moore)
        occ = occupant(c.locale.grid, nb)
        if occ !== nothing
            total += 1
            occ.kind == c.own_kind && (same += 1)
        end
    end
    return total > 0 ? same / total : 1.0
end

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
        length(empties) > 8 && (empties = empties[1:8])   # cap 8 to match the WASM host
        n = length(empties)
        if n > 0
            # UNIFORM DECISION (matches the WASM host): options = {wire 0: STAY, wire 1..n: move to one of
            # up to 8 nearby empty cells}, each labelled with its pre-computed same-kind fraction. The rich
            # prompt is built host-side from the emitted fractions.
            ctx = Vector{Float64}(undef, n + 1)
            same, other = same_other_counts(census)       # wire 0 = STAY: the agent's current fraction
            total = same + other
            ctx[1] = total > 0 ? same / total : 1.0
            for k in 1:n
                ctx[k + 1] = frac_at(census, empties[k])
            end
            # PARITY: the rule moves to a RANDOM empty (never stays) — draw int_below(n) exactly as before
            # and map to wire option index 1..n. The augmented seam may override to any of the n+1 options
            # (incl. STAY = wire 0), fail-closed to this rule when the host is absent. Wire 1..n -> Julia
            # 1-based empties[pick]; wire 0 -> STAY (no move).
            rule_idx = 1 + int_below(cap(a, :rng), n)     # wire index in 1..n
            pick = ba_augmented_pick_ctx(n + 1, rule_idx, ctx)
            pick > 0 && move_to!(census, empties[pick])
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
        # Reach fixed at mint (since 1.1): perceive at `radius`, move within `move_radius`; the view is
        # faceted on `:kind` so the census counts kinds and never handles a neighbour object.
        locale = locale_for(grid, a; radius = radius, moore = true, move_radius = move_radius,
                            expose = (:kind,))
        # POLA endowment: a narrow neighbour census (NOT the raw locale) + a private RNG stream.
        a.endowment = endow(census = NeighbourCensus(locale, kind),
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

# AUGMENTED mode: run with the stdio decision seam armed; clean stdout (only "ASK <n>" lines + one final
# "END seg0=.. segF=.." metrics line — no human summary), so the host driver parses it unambiguously.
function run_augmented_schelling()
    seed = _sint("--seed", 42); steps = _sint("--steps", 40)
    ba_augmented_set(true)
    m, tr, seg, unhappy = run_schelling(steps = steps, seed = seed)
    println("END seg0=$(round(seg[1], digits=6)) segF=$(round(seg[end], digits=6))")
    flush(stdout)
    return 0
end

function main()
    "--augmented" in ARGS && return run_augmented_schelling()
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
