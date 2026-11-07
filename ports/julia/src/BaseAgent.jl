"""
BaseAgent.jl — the Julia (Route-C) port of the baseAgent POLA core.

This is the frozen public core, ported to idiomatic Julia: the base `Agent`, the
capability/endowment model (POLA by construction of the object graph), the scoped spatial
capability, a private reproducible RNG capability, capability-blind schedulers, and a
hand-rolled `baseagent-trace/v1` JSON emitter (stdlib-only — no `Pkg` dependencies, so it
runs offline).

WHY THIS SHAPE (bindings): the language-neutral contract is `wit/baseagent-abm.wit`. Julia
binds to the invariant spine on **Route C** (native + C-ABI `ccall` + Layer-C OS confinement);
see `Projects/CapabilityArchitecture/09-julia-port-investigation.md`. In this reference port
the WIT interfaces are realized natively as Julia types + generic functions (multiple
dispatch), exactly as the Python reference realizes them as classes. The `plain-agent` world
(imports `locale`, `rng`, `market`; exports `step`) is what the grid/market models use; the
`axtell_firms` model uses the `firm-agent` world (a model-local `firm` capability + `rng`); the
`augmented-agent` world (the one extra `model-access` import) is deliberately NOT provided by any of
the four bundled models (guardrail: plain-agent models only, no LLM/wasm).

HONEST POLA CEILING (doc 01 §2; doc 09 §4/§5, made concrete here). In Julia this POLA is
**discipline + trust, not a runtime boundary** — and Julia is the *strict* case: it is
Route-C-ONLY (no wasm-component path today, doc 09 §2), has **zero native object-capability
support** (a dynamic, GC'd language with a flat FFI — no membranes, no `harden()`, no ownership
types), and therefore **never gets Layer-B unforgeability**. A capability struct seals a world
object in a private field, so an agent cannot reach past its endowment *by name* — but nothing
in the Julia runtime stops a hostile agent from reflecting in (`getfield`, the GC) to reach it.
The confinement of an *augmented* (untrusted-LLM) Julia agent would be **Route C + Layer C
only** — OS mediation + a Capability-Manager as the sole path to authority, with no in-wasm
backstop if that mediation is mis-wired. Plain agents (all three models here) are trusted,
modeler-authored code, which is exactly why they run native/fast and carry no confinement
machinery. See `ports/julia/README.md` for the full ceiling list.
"""
module BaseAgent

export
    # agent + POLA model
    Agent, Capability, Endowment, CapabilityError, NO_ENDOWMENT,
    endow, capof, has_cap, augmented, cap, step!, advance!,
    # rng capability
    RNGStream, rng_from_seed, rng_substream, rand01, int_below, randint, choice, shuffle_inplace!,
    # spatial capability
    Grid, LocaleView, place!, move_agent!, remove_agent!, position_of, occupant,
    neighbourhood, locale_for, here, neighbour_cells, neighbours, empty_cells, move_to!,
    grid_cell, within, tally,
    # schedulers
    Scheduler, RandomActivation, SimultaneousActivation, schedule_step!,
    # trace emitter (baseagent-trace/v1)
    Trace, TraceFrame, add_frame!, add_series!, add_event!, add_legend!, save_trace, trace_string

# =================================================================================================
# Capability & endowment model — the POLA heart (doc 01 §2/§3; capability.py).
# =================================================================================================

"""Marker supertype for an authority-bearing handle. Holding a `Capability` grants exactly the
authority its methods expose and nothing more. Passing one to another holder is the delegation
mechanism (confused-deputy-safe: you hand the handle, not the underlying world object)."""
abstract type Capability end

"""Raised when an agent reaches for a capability it was not endowed with."""
struct CapabilityError <: Exception
    msg::String
end
Base.showerror(io::IO, e::CapabilityError) = print(io, "CapabilityError: ", e.msg)

"""The immutable set of capabilities an agent is granted at construction (its `world`).

POLA: `capof` on an un-endowed name raises rather than silently returning `nothing`, so a
capability an agent was not granted is unreachable *by name*, not merely 'denied'. The stored
dict is copied so a caller cannot mutate our grant after the fact."""
struct Endowment
    caps::Dict{Symbol,Any}
    Endowment(d::AbstractDict) = new(Dict{Symbol,Any}(d))
end
Endowment(; kwargs...) = Endowment(Dict{Symbol,Any}(k => v for (k, v) in kwargs))

"""A shared empty endowment for plain agents that need no granted capabilities."""
const NO_ENDOWMENT = Endowment()

"""Fetch a granted capability by name; raise `CapabilityError` if not endowed (POLA by name)."""
function capof(e::Endowment, name::Symbol)
    haskey(e.caps, name) && return e.caps[name]
    have = isempty(e.caps) ? "none" : join(sort!(string.(keys(e.caps))), ", ")
    throw(CapabilityError("agent is not endowed with capability :$(name) (has: $have)"))
end

has_cap(e::Endowment, name::Symbol) = haskey(e.caps, name)

"""Return a NEW endowment = this one plus `more` (the augmentation grant, doc 01 §4). Never
mutates the original and never removes authority — a monotonic grant."""
function augmented(e::Endowment; more...)
    merged = copy(e.caps)
    for (k, v) in more
        merged[k] = v
    end
    return Endowment(merged)
end

"""Convenience alias: build an endowment from keyword capabilities (the model decides grants)."""
endow(; kwargs...) = Endowment(; kwargs...)

# =================================================================================================
# The base Agent (doc 01 §2; agent.py).
# =================================================================================================

"""Base agent supertype: an identity + an endowment + a `step!`.

Concrete agents are `mutable struct <: Agent` carrying at least `aid` and `endowment` fields
(the endowment is settable after construction, mirroring the Python reference, so a model may
place an agent on the grid and *then* mint a position-bound capability for it). Subclasses reach
the world ONLY through `cap(agent, :name)` — never via a global or a back-reference to the
model. A plain agent holds no adversarial capability and runs native/fast."""
abstract type Agent end

"""Fetch a granted capability by name (raises `CapabilityError` if not endowed)."""
cap(a::Agent, name::Symbol) = capof(a.endowment, name)

"""One activation. Override per concrete agent. Returns still-alive (the WIT `step -> bool`)."""
step!(a::Agent)::Bool = throw(ErrorException("$(typeof(a)) does not implement step!"))

"""Commit phase for two-phase (simultaneous) activation. No-op by default."""
advance!(::Agent) = nothing

# =================================================================================================
# RNG capability — a private, reproducible randomness stream (doc 01 §3; model.py RNGStream).
# Hand-rolled SplitMix64 so the port is stdlib-only AND deterministic across processes and Julia
# versions (Base's default RNG algorithm has changed between versions; this does not).
# =================================================================================================

"""A capability wrapping a private RNG stream: an agent draws randomness through a granted handle
rather than reaching a global RNG (POLA for stochasticity + reproducibility)."""
mutable struct RNGStream <: Capability
    state::UInt64
end

@inline function _mix64(z::UInt64)::UInt64
    z = (z ⊻ (z >> 30)) * 0xBF58476D1CE4E5B9
    z = (z ⊻ (z >> 27)) * 0x94D049BB133111EB
    return z ⊻ (z >> 31)
end

@inline function _next!(s::RNGStream)::UInt64
    s.state += 0x9E3779B97F4A7C15
    return _mix64(s.state)
end

"""Seed a stream from an integer seed alone (the model's top-level RNG)."""
rng_from_seed(seed::Integer) = RNGStream(_mix64(UInt64(seed) ⊻ 0x9E3779B97F4A7C15))

"""A reproducible private substream derived from the model seed + a key (POLA per-agent RNG).
Deterministic across processes (the seed derivation is arithmetic, not a salted `hash`)."""
rng_substream(seed::Integer, key::Integer) =
    RNGStream(_mix64((UInt64(seed) ⊻ 0x9E3779B97F4A7C15) + _mix64(UInt64(key) + 0xD1B54A32D192ED03)))

"""Uniform Float64 in [0, 1) with 53 bits of resolution."""
@inline rand01(s::RNGStream)::Float64 = Float64(_next!(s) >> 11) * (1.0 / 9007199254740992.0)

"""A uniform integer in 0:(n-1)."""
@inline int_below(s::RNGStream, n::Integer)::Int = Int(_next!(s) % UInt64(n))

"""A uniform integer in a:b (inclusive), matching Python's `random.randint`."""
@inline randint(s::RNGStream, a::Integer, b::Integer)::Int = Int(a) + Int(_next!(s) % UInt64(b - a + 1))

"""Pick a uniform element of a non-empty indexable collection."""
choice(s::RNGStream, v) = v[int_below(s, length(v)) + 1]

"""In-place Fisher–Yates shuffle through this stream."""
function shuffle_inplace!(s::RNGStream, v::AbstractVector)
    @inbounds for i in length(v):-1:2
        j = int_below(s, i) + 1
        v[i], v[j] = v[j], v[i]
    end
    return v
end

# =================================================================================================
# Space — a 2D grid the MODEL owns, exposed to agents only as a scoped `LocaleView` capability
# (doc 01 §3; space.py). The grid object itself never crosses to an agent.
# =================================================================================================

const Cell = Tuple{Int,Int}

"""A 2D grid of single-occupancy cells (optionally toroidal). Owned by the model, not by agents.
Occupancy is keyed by object identity (`IdDict`), so distinct agents with equal field values are
still distinguished — the Julia analogue of the Python reference keying on `id(agent)`."""
mutable struct Grid
    width::Int
    height::Int
    torus::Bool
    occ::Dict{Cell,Any}
    pos::IdDict{Any,Cell}
end
Grid(width::Integer, height::Integer; torus::Bool = true) =
    Grid(Int(width), Int(height), torus, Dict{Cell,Any}(), IdDict{Any,Cell}())

function _wrap(g::Grid, x::Int, y::Int)::Union{Cell,Nothing}
    if g.torus
        return (mod(x, g.width), mod(y, g.height))
    end
    (0 <= x < g.width && 0 <= y < g.height) ? (x, y) : nothing
end

"""`cell` as a stored coordinate: a pair of integers, wrapped on a torus. Throws `ArgumentError` for a
malformed cell or one off a bounded grid (since 1.1; KF-01: the grid never stores an unvalidated cell)."""
function grid_cell(g::Grid, cell)::Cell
    (cell isa Tuple && length(cell) == 2 && cell[1] isa Integer && cell[2] isa Integer &&
     !(cell[1] isa Bool) && !(cell[2] isa Bool)) ||
        throw(ArgumentError("not a cell: $(repr(cell)) (expected two integers)"))
    x, y = Int(cell[1]), Int(cell[2])
    w = _wrap(g, x, y)
    w === nothing && throw(ArgumentError("cell $(repr(cell)) is off the $(g.width)x$(g.height) grid"))
    return w
end

function place!(g::Grid, agent, cell)
    cell = grid_cell(g, cell)
    haskey(g.occ, cell) && throw(ArgumentError("cell $cell already occupied"))
    g.occ[cell] = agent
    g.pos[agent] = cell
    return nothing
end

function move_agent!(g::Grid, agent, cell)
    cell = grid_cell(g, cell)
    old = g.pos[agent]
    (cell != old && haskey(g.occ, cell)) && throw(ArgumentError("cell $cell already occupied"))
    delete!(g.occ, old)
    g.occ[cell] = agent
    g.pos[agent] = cell
    return nothing
end

function remove_agent!(g::Grid, agent)
    cell = g.pos[agent]
    delete!(g.pos, agent)
    delete!(g.occ, cell)
    return nothing
end

position_of(g::Grid, agent)::Cell = g.pos[agent]
occupant(g::Grid, cell::Cell) = get(g.occ, cell, nothing)

"""Cells around `cell` out to `radius` (Moore = 8-neighbourhood; von Neumann = diamond)."""
function neighbourhood(g::Grid, cell::Cell; radius::Int = 1, moore::Bool = true)::Vector{Cell}
    cx, cy = cell
    out = Cell[]
    for dx in -radius:radius, dy in -radius:radius
        (dx == 0 && dy == 0) && continue
        (!moore && abs(dx) + abs(dy) > radius) && continue
        w = _wrap(g, cx + dx, cy + dy)
        w !== nothing && push!(out, w)
    end
    return out
end

"""Whether stored cell `b` lies in `neighbourhood(a; radius, moore)` (or is `a`): Chebyshev distance for
Moore, Manhattan for von Neumann, the short way round on a torus. O(1)."""
function within(g::Grid, a::Cell, b::Cell, radius::Int, moore::Bool = true)::Bool
    dx, dy = abs(b[1] - a[1]), abs(b[2] - a[2])
    if g.torus
        dx, dy = min(dx, g.width - dx), min(dy, g.height - dy)
    end
    return (moore ? max(dx, dy) : dx + dy) <= radius
end

"""Mint the scoped spatial capability an agent is endowed with (`locale` in the WIT).

`radius` bounds what the agent perceives; `move_radius` (default `radius`; 0 = perceive but never move)
bounds where it may move. Both are fixed here: the holder cannot widen them (since 1.1, KF-01).

`expose` (opt-in facets, since 1.1): `nothing` (default, DEPRECATED — `neighbours` returns agent objects
and warns once) or a tuple of field `Symbol`s; then `neighbours` returns `NamedTuple`s of `aid` plus those
fields (a value snapshot, never the agent), and `tally` counts a field's values."""
function locale_for(g::Grid, agent; radius::Int = 1, moore::Bool = true,
                    move_radius::Union{Nothing,Int} = nothing, expose = nothing)
    return LocaleView(g, agent, radius, moore, move_radius === nothing ? radius : move_radius,
                      _check_expose(expose))
end

function _check_expose(expose)
    expose === nothing && return nothing
    (expose isa Tuple && all(e -> e isa Symbol, expose)) ||
        throw(ArgumentError("expose must be `nothing` or a tuple of Symbols, got $(repr(expose))"))
    length(unique(expose)) == length(expose) || throw(ArgumentError("expose has duplicate names: $(expose)"))
    for e in expose
        e === :aid && throw(ArgumentError("expose: :aid is always included; do not list it"))
        startswith(String(e), "_") && throw(ArgumentError("expose: private name :$e refused"))
        e === :endowment && throw(ArgumentError("expose: :endowment is authority, not a value"))
    end
    return expose
end

"""A capability: read the neighbourhood of ONE agent's position and request a move — scoped to
the agent it was minted for, with its reach fixed at mint (since 1.1):
  * perception (`neighbour_cells`, `neighbours`, `tally`) up to `radius`;
  * move options (`empty_cells`) up to `max(radius, move_radius)`;
  * `move_to!` only to the current cell or an EMPTY cell within `move_radius` (wrapped on a torus).
Anything beyond throws `ArgumentError` and changes nothing. This is the agent's entire spatial
authority; it cannot query arbitrary cells or other agents' locales. (Julia: discipline, not a
runtime boundary — the fields are reachable by reflection; see the module docstring.)"""
struct LocaleView <: Capability
    grid::Grid
    agent::Any
    radius::Int
    moore::Bool
    move_radius::Int
    expose::Union{Nothing,Tuple{Vararg{Symbol}}}
    function LocaleView(grid::Grid, agent, radius::Int, moore::Bool, move_radius::Int = radius,
                        expose = nothing)
        (radius < 0 || move_radius < 0) &&
            throw(ArgumentError("radius and move_radius must be non-negative"))
        new(grid, agent, radius, moore, move_radius, _check_expose(expose))
    end
end

here(lv::LocaleView)::Cell = position_of(lv.grid, lv.agent)

function _bounded(radius::Integer, limit::Int, what::String)::Int
    (radius < 0 || radius > limit) &&
        throw(ArgumentError("$what radius $radius is outside this view's reach (0..$limit, fixed at mint)"))
    return Int(radius)
end

"""The cells around this agent, out to `radius` (default and maximum: the perception radius)."""
neighbour_cells(lv::LocaleView, radius::Integer = lv.radius)::Vector{Cell} =
    neighbourhood(lv.grid, here(lv); radius = _bounded(radius, lv.radius, "perception"), moore = lv.moore)

const _FacetScalar = Union{Base.BitInteger,Bool,Float16,Float32,Float64,String,Nothing}
_facet_value_ok(v) = v isa _FacetScalar || (v isa Tuple && all(_facet_value_ok, v))

function _facet_field(o, name::Symbol)
    hasfield(typeof(o), name) ||
        throw(ArgumentError("neighbour of type $(typeof(o)) has no field :$name to expose"))
    v = getfield(o, name)                       # the field itself, never an overloaded getproperty
    _facet_value_ok(v) ||
        throw(ArgumentError("field :$name holds a $(typeof(v)); facets carry only Int/Float/String/Bool/nothing (or tuples of these)"))
    return v
end

function _facet(o, expose::Tuple{Vararg{Symbol}})
    names = (:aid, expose...)
    return NamedTuple{names}(Tuple(_facet_field(o, n) for n in names))
end

"""Set by the first object-returning `neighbours` call (the one-time deprecation warning); tests reset it."""
const _warned_object_neighbours = Ref(false)

"""Occupants in reach. On a faceted view (`expose` set at mint) each is a `NamedTuple` of `aid` plus the
exposed fields — a value snapshot, never the agent. On an un-faceted view (DEPRECATED since 1.1; the
default flips in 3.0) the occupant OBJECTS are returned and a one-time warning is emitted."""
function neighbours(lv::LocaleView, radius::Integer = lv.radius)
    if lv.expose === nothing
        if !_warned_object_neighbours[]
            _warned_object_neighbours[] = true
            @warn "LocaleView.neighbours() returns agent objects: this is deprecated since 1.1 and the default " *
                  "changes in 3.0; mint the view with locale_for(...; expose=(:field, ...)) for facets, or use tally"
        end
        out = Any[]
        for c in neighbour_cells(lv, radius)
            o = occupant(lv.grid, c)
            o !== nothing && push!(out, o)
        end
        return out
    end
    out = NamedTuple[]
    for c in neighbour_cells(lv, radius)
        o = occupant(lv.grid, c)
        o !== nothing && push!(out, _facet(o, lv.expose))
    end
    return out
end

"""Counts of the values of exposed field `name` among the occupants in reach: `Dict(value => count)`.
Counts only — no agent and no aid leaves. `name` must be in the view's `expose` (an un-faceted view
refuses)."""
function tally(lv::LocaleView, name::Symbol, radius::Integer = lv.radius)
    (lv.expose !== nothing && name in lv.expose) ||
        throw(ArgumentError("tally(:$name): not an exposed field of this view (expose = $(repr(lv.expose)))"))
    counts = Dict{Any,Int}()
    for c in neighbour_cells(lv, radius)
        o = occupant(lv.grid, c)
        if o !== nothing
            v = _facet_field(o, name)
            counts[v] = get(counts, v, 0) + 1
        end
    end
    return counts
end

"""Empty cells out to `radius` (default: the perception radius; maximum: max(radius, move_radius)), in
the neighbourhood's order. They disclose which cells are EMPTY that far, not who occupies the others."""
function empty_cells(lv::LocaleView, radius::Integer = lv.radius)::Vector{Cell}
    r = _bounded(radius, max(lv.radius, lv.move_radius), "move-option")
    return [c for c in neighbourhood(lv.grid, here(lv); radius = r, moore = lv.moore)
            if occupant(lv.grid, c) === nothing]
end

"""Move to `cell`: the current cell (no move) or an EMPTY cell within the move radius (wrapped on a
torus). Throws `ArgumentError` for anything else (too far, off a bounded grid, malformed, occupied);
state is unchanged on refusal."""
function move_to!(lv::LocaleView, cell)
    h = here(lv)
    cell == h && return nothing
    target = grid_cell(lv.grid, cell)
    target == h && return nothing
    within(lv.grid, h, target, lv.move_radius, lv.moore) ||
        throw(ArgumentError("cell $(repr(cell)) is outside this view's move radius $(lv.move_radius)"))
    return move_agent!(lv.grid, lv.agent, target)
end

# =================================================================================================
# Schedulers — capability-blind activation (doc 01 §6; scheduler.py). Deliberately blind to what
# capabilities agents hold: a plain and an augmented agent are both just objects with `step!`.
# =================================================================================================

abstract type Scheduler end

"""Activate every agent once per tick in a fresh random order (MESA's default regime)."""
struct RandomActivation <: Scheduler end

"""Two-phase: every agent stages via `step!`, then all commit via `advance!`."""
struct SimultaneousActivation <: Scheduler end

function schedule_step!(::RandomActivation, agents::AbstractVector, rng::RNGStream)
    order = collect(agents)
    shuffle_inplace!(rng, order)
    for a in order
        step!(a)
    end
    return nothing
end

function schedule_step!(::SimultaneousActivation, agents::AbstractVector, ::RNGStream)
    for a in agents
        step!(a)
    end
    for a in agents
        advance!(a)
    end
    return nothing
end

# =================================================================================================
# Trace emitter — `baseagent-trace/v1` (viz/trace-schema.md). Hand-rolled JSON, stdlib only, so
# every Julia model emits the language-neutral data spine the shared D3 template renders.
# =================================================================================================

const TRACE_SCHEMA = "baseagent-trace/v1"

"""One recorded tick. `cells` are `(x, y, value)` for the cells worth drawing (occupied /
non-zero); `value` keys into the legend (categorical) or is ramped (scalar). `agents` are
`(x, y)` marker positions, emitted only when non-empty (e.g. sugarscape overlays movers on
a sugar heatmap). `scalars` are per-tick metrics."""
struct TraceFrame
    t::Int
    cells::Vector{Tuple{Int,Int,Int}}
    scalars::Vector{Pair{String,Float64}}
    agents::Vector{Tuple{Int,Int}}                 # optional (spatial): [x,y] agent markers
end
TraceFrame(t::Integer; cells = Tuple{Int,Int,Int}[], scalars = Pair{String,Float64}[],
           agents = Tuple{Int,Int}[]) =
    TraceFrame(Int(t), collect(cells), [String(k) => Float64(v) for (k, v) in scalars], collect(agents))

"""A single JSON trace document conforming to `baseagent-trace/v1`."""
mutable struct Trace
    model::String
    seed::Union{Nothing,Int}
    grid::Union{Nothing,Tuple{Int,Int}}
    cell_kind::Union{Nothing,String}
    legend::Vector{Tuple{Int,String,String}}       # (value, label, color)
    frames::Vector{TraceFrame}
    series::Vector{Pair{String,Vector{Float64}}}
    events::Vector{Tuple{Int,String,Float64}}       # (t, kind, price)
end
function Trace(model::AbstractString; seed = nothing,
              grid::Union{Nothing,Tuple{<:Integer,<:Integer}} = nothing,
              cell_kind = nothing)
    Trace(String(model),
          seed === nothing ? nothing : Int(seed),
          grid === nothing ? nothing : (Int(grid[1]), Int(grid[2])),
          cell_kind === nothing ? nothing : String(cell_kind),
          Tuple{Int,String,String}[], TraceFrame[],
          Pair{String,Vector{Float64}}[], Tuple{Int,String,Float64}[])
end

add_legend!(tr::Trace, value::Integer, label::AbstractString, color::AbstractString) =
    (push!(tr.legend, (Int(value), String(label), String(color))); tr)
add_frame!(tr::Trace, f::TraceFrame) = (push!(tr.frames, f); tr)
add_series!(tr::Trace, name::AbstractString, values::AbstractVector) =
    (push!(tr.series, String(name) => Float64.(values)); tr)
add_event!(tr::Trace, t::Integer, kind::AbstractString, price::Real) =
    (push!(tr.events, (Int(t), String(kind), Float64(price))); tr)

function _wstr(io::IO, s::AbstractString)
    print(io, '"')
    for c in s
        if c == '"'
            print(io, "\\\"")
        elseif c == '\\'
            print(io, "\\\\")
        elseif c == '\n'
            print(io, "\\n")
        elseif c == '\r'
            print(io, "\\r")
        elseif c == '\t'
            print(io, "\\t")
        elseif c < ' '
            print(io, "\\u", lpad(string(UInt16(c), base = 16), 4, '0'))
        else
            print(io, c)
        end
    end
    print(io, '"')
end

_wnum(io::IO, x::Integer) = print(io, x)
_wnum(io::IO, x::AbstractFloat) = isfinite(x) ? print(io, x) : print(io, "null")

function _write_frame(io::IO, f::TraceFrame)
    print(io, "{\"t\":", f.t)
    if !isempty(f.cells)
        print(io, ",\"cells\":[")
        for (i, (x, y, v)) in enumerate(f.cells)
            i > 1 && print(io, ",")
            print(io, "[", x, ",", y, ",", v, "]")
        end
        print(io, "]")
    end
    if !isempty(f.agents)
        print(io, ",\"agents\":[")
        for (i, (x, y)) in enumerate(f.agents)
            i > 1 && print(io, ",")
            print(io, "[", x, ",", y, "]")
        end
        print(io, "]")
    end
    if !isempty(f.scalars)
        print(io, ",\"scalars\":{")
        for (i, (k, v)) in enumerate(f.scalars)
            i > 1 && print(io, ",")
            _wstr(io, k); print(io, ":"); _wnum(io, v)
        end
        print(io, "}")
    end
    print(io, "}")
end

"""Write the trace as JSON to `io`."""
function write_trace(io::IO, tr::Trace)
    print(io, "{\"schema\":"); _wstr(io, TRACE_SCHEMA)
    print(io, ",\"model\":"); _wstr(io, tr.model)
    tr.seed !== nothing && print(io, ",\"seed\":", tr.seed)
    if tr.grid !== nothing
        print(io, ",\"grid\":{\"width\":", tr.grid[1], ",\"height\":", tr.grid[2], "}")
    end
    tr.cell_kind !== nothing && (print(io, ",\"cell_kind\":"); _wstr(io, tr.cell_kind))
    if !isempty(tr.legend)
        print(io, ",\"legend\":{")
        for (i, (val, label, color)) in enumerate(tr.legend)
            i > 1 && print(io, ",")
            _wstr(io, string(val)); print(io, ":{\"label\":"); _wstr(io, label)
            print(io, ",\"color\":"); _wstr(io, color); print(io, "}")
        end
        print(io, "}")
    end
    if !isempty(tr.frames)
        print(io, ",\"frames\":[")
        for (i, f) in enumerate(tr.frames)
            i > 1 && print(io, ",")
            _write_frame(io, f)
        end
        print(io, "]")
    end
    if !isempty(tr.series)
        print(io, ",\"series\":{")
        for (i, (name, arr)) in enumerate(tr.series)
            i > 1 && print(io, ",")
            _wstr(io, name); print(io, ":[")
            for (j, v) in enumerate(arr)
                j > 1 && print(io, ",")
                _wnum(io, v)
            end
            print(io, "]")
        end
        print(io, "}")
    end
    if !isempty(tr.events)
        print(io, ",\"events\":[")
        for (i, (t, kind, price)) in enumerate(tr.events)
            i > 1 && print(io, ",")
            print(io, "{\"t\":", t, ",\"kind\":"); _wstr(io, kind)
            print(io, ",\"price\":"); _wnum(io, price); print(io, "}")
        end
        print(io, "]")
    end
    print(io, "}")
    return nothing
end

"""Return the trace as a JSON `String`."""
function trace_string(tr::Trace)::String
    io = IOBuffer()
    write_trace(io, tr)
    return String(take!(io))
end

"""Write the trace to `path` (creating parent dirs)."""
function save_trace(path::AbstractString, tr::Trace)
    mkpath(dirname(path))
    open(path, "w") do io
        write_trace(io, tr)
    end
    return path
end

end # module BaseAgent
