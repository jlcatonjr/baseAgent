"""
Axtell firm-formation model (Axtell 1999/2018) — the Julia (Route-C) port on the baseAgent POLA core.

Reproduces the central Axtell result: **firms emerge, grow, and perish** in a population of
heterogeneous, self-interested agents with **local increasing returns to effort**, and the
*aggregate* firm-size distribution becomes **right-skewed / heavy-tailed** even though every firm is
perpetually churning. The mechanism is free-riding: equal profit sharing makes a large firm's
per-member payoff nearly insensitive to any one member's effort, so effort collapses and agents
migrate away — the large firm declines while new singletons are founded.

This is the Julia sibling of `models/axtell_firms.py` (the reference oracle) — a FAITHFUL port of
John Schuler's continuous-effort semantic baseline (`github.com/jsschuler/firmsAgents`, commit
9ec1b58). Every economic primitive matches the oracle in meaning:

  * production(E) = a·E + b·E^β                                   (Production.jl)
  * income_i     = firm_output / |members|   (EQUAL sharing)      (Production.jl)
  * U_i(e)       = (income)^θ_i · (1 − e)^(1 − θ_i)               (Utility.jl)
  * optimal_effort: golden-section on [0,1], then argmax over {0, interior, 1}   (BestResponse.jl)
  * candidates   = {current firm} ∪ {neighbours' firms} ∪ {one new startup}      (Candidates.jl)
  * choose       : max welfare; ties within `utility_tolerance` broken by a private draw

POLA / capability structure (doc 01; mirrors `zi_traders.jl`, which likewise owns its world object —
there `Market`, here `FirmRegistry` — OUTSIDE the frozen `BaseAgent.jl` core). An `AxtellAgent` is a
*plain* agent ENDOWED with exactly a `FirmView` (its attenuated window on firm formation — enumerate
the firms it may join, read each candidate's aggregate conditions as COUNTS not objects, and COMMIT
its chosen (effort, firm); no registry handle, no other agent object, no neighbour's private θ — the
Schelling census pattern applied to firms) and a private `rng`. θ is private agent state.

Honest ceiling (doc 01 §2/§8; doc 09 §4/§5): in Julia this POLA is discipline + trust, not a runtime
boundary — Julia is Route-C-only with no native ocap, so `getfield(view, :registry)` would reach past
the endowment. Plain agents (this model) are trusted, modeler-authored code, which is why they run
native/fast and carry no confinement machinery. The Rust port makes this compile-time; Endo.js/SES
makes it a runtime boundary. NB: exact numeric parity with the Python oracle is NOT expected — each
port has its own RNG; the EMERGENT result (heavy-tailed firms + free-riding) is the cross-port bar.

Agentic extension (Schuler's Layer-AI): the nine feature flags + the nine-operator dispatch chain are
present but INERT identities (faithful to upstream `Extensions.jl`), so the exact-pathwise-recovery
invariant holds by construction. "extension included" = scaffolding + recovery, NOT invented ON-path
economics (Schuler specifies none; any ON economics would be unverified author extrapolation).

Run:  julia --project=ports/julia ports/julia/models/axtell_firms.jl
"""

include(joinpath(@__DIR__, "..", "src", "BaseAgent.jl"))
using .BaseAgent
import .BaseAgent: step!            # the only capability-interface method we extend

# =================================================================================================
# Parameters and feature configuration (mirror Schuler Params.jl / Config.jl).
# =================================================================================================
struct ModelParams
    n_max::Int
    a::Float64
    b::Float64
    beta::Float64
    neighbors_per_agent::Int
    activations_per_period::Int          # <= 0 means "default to n_max"
    initial_effort::Float64
    optimization_tolerance::Float64
    utility_tolerance::Float64
end
ModelParams(; n_max = 1000, a = 1.0, b = 1.0, beta = 2.0, neighbors_per_agent = 2,
            activations_per_period = 0, initial_effort = 0.5,
            optimization_tolerance = 1e-10, utility_tolerance = 1e-12) =
    ModelParams(n_max, a, b, beta, neighbors_per_agent, activations_per_period,
                initial_effort, optimization_tolerance, utility_tolerance)
activations(p::ModelParams) = p.activations_per_period > 0 ? p.activations_per_period : p.n_max

"""The nine agentic feature switches (Schuler Config.jl). All default OFF = exact Axtell."""
struct ModelConfig
    flags::NTuple{9,Bool}
end
ModelConfig(; allow_compute = false, allow_spawn = false, allow_termination = false,
            allow_delegation = false, allow_specialization = false, allow_hierarchy = false,
            allow_compute_market = false, allow_compute_inheritance = false,
            allow_agent_mutation = false) =
    ModelConfig((allow_compute, allow_spawn, allow_termination, allow_delegation,
                 allow_specialization, allow_hierarchy, allow_compute_market,
                 allow_compute_inheritance, allow_agent_mutation))
all_extensions_enabled() = ModelConfig(ntuple(_ -> true, 9))

# =================================================================================================
# Pure economic primitives — verbatim-equivalent to the Python oracle / Schuler's Julia.
# =================================================================================================
"""Firm output O(E) = a·E + b·E^β  (Production.jl)."""
production(total_effort::Float64, p::ModelParams) = p.a * total_effort + p.b * total_effort^p.beta

"""U = (O(e + E₋ᵢ)/N)^θ · (1 − e)^(1 − θ), with Schuler's domain guards (Utility.jl)."""
function utility(theta::Float64, effort::Float64, others_effort::Float64, firm_size::Int, p::ModelParams)
    (0.0 <= theta <= 1.0) || return -Inf
    (0.0 <= effort <= 1.0) || return -Inf
    firm_size > 0 || return -Inf
    candidate_income = production(effort + others_effort, p) / firm_size
    candidate_income < 0 && return -Inf
    return candidate_income^theta * (1.0 - effort)^(1.0 - theta)
end

"""Golden-section search on [0,1] to `optimization_tolerance`, then argmax over {0, interior, 1}
(BestResponse.jl: the utility can peak at a corner or the interior)."""
function optimal_effort(theta::Float64, others_effort::Float64, firm_size::Int, p::ModelParams)
    left, right = 0.0, 1.0
    ratio = (sqrt(5.0) - 1.0) / 2.0
    x1 = right - ratio * (right - left)
    x2 = left + ratio * (right - left)
    obj(e) = utility(theta, e, others_effort, firm_size, p)
    while right - left > p.optimization_tolerance
        if obj(x1) < obj(x2)
            left = x1; x1 = x2; x2 = left + ratio * (right - left)
        else
            right = x2; x2 = x1; x1 = right - ratio * (right - left)
        end
    end
    choices = (0.0, (left + right) / 2.0, 1.0)
    vals = (obj(choices[1]), obj(choices[2]), obj(choices[3]))
    best = argmax(collect(vals))
    return choices[best]
end

# =================================================================================================
# The world object (authority root): a firm registry over the population. MODEL-owned, kept out of
# BaseAgent.jl exactly as zi_traders keeps its Market out of the frozen core.
# =================================================================================================
"""Canonical membership store (Schuler: membership is canonical in the agent, not the firm)."""
mutable struct AgentRecord
    aid::Int
    theta::Float64
    effort::Float64
    firm_id::Int
    neighbors::Vector{Int}
    compute::Float64                # inert extension scaffolding
    parent::Int                     # inert extension scaffolding (0 = none)
    specialization::Int             # inert extension scaffolding
end
AgentRecord(aid, theta, effort, firm_id, neighbors) =
    AgentRecord(aid, theta, effort, firm_id, neighbors, 0.0, 0, 0)

"""The authority-bearing world object: indexes which agents belong to which firm, computes firm-level
aggregates, and mints new firm ids. Agents never hold it — the model wraps it in a per-agent
`FirmView`; it never surfaces a neighbour's private θ or an agent object across the boundary."""
mutable struct FirmRegistry
    records::Dict{Int,AgentRecord}
    next_firm_id::Int
end

record(r::FirmRegistry, aid::Int) = r.records[aid]
firm_members(r::FirmRegistry, firm_id::Int) =
    [aid for (aid, rec) in r.records if rec.firm_id == firm_id]
firm_effort(r::FirmRegistry, firm_id::Int) =
    sum(rec.effort for rec in values(r.records) if rec.firm_id == firm_id; init = 0.0)
active_firm_ids(r::FirmRegistry) = sort!(collect(Set(rec.firm_id for rec in values(r.records))))
peek_next_firm_id(r::FirmRegistry) = r.next_firm_id
function commit!(r::FirmRegistry, owner_aid::Int, firm_id::Int, effort::Float64, startup::Bool)
    rec = r.records[owner_aid]
    rec.effort = effort
    rec.firm_id = firm_id
    startup && (r.next_firm_id += 1)
    return nothing
end

struct FirmCandidate
    firm_id::Int
    startup::Bool
end

"""A trader's-eye view of firm formation, bound to ONE owner agent (POLA). Attenuates the
`FirmRegistry` to exactly: enumerate my candidate firms, read a candidate's aggregate conditions
(others' effort, resulting size) as COUNTS, and commit my chosen (effort, firm)."""
struct FirmView <: Capability
    registry::FirmRegistry
    owner::Int
end

"""Current firm + each distinct neighbour's firm + one fresh startup (Candidates.jl)."""
function candidate_firms(v::FirmView)
    me = record(v.registry, v.owner)
    cands = FirmCandidate[FirmCandidate(me.firm_id, false)]
    seen = Set{Int}((me.firm_id,))
    for nb in me.neighbors
        nb_firm = record(v.registry, nb).firm_id
        if nb_firm ∉ seen
            push!(cands, FirmCandidate(nb_firm, false))
            push!(seen, nb_firm)
        end
    end
    push!(cands, FirmCandidate(peek_next_firm_id(v.registry), true))
    return cands
end

"""(others_effort, size) for a candidate (candidate_conditions in Candidates.jl). Startup ⇒ (0,1);
otherwise others_effort excludes me and size = members (+1 if I am joining a firm I am not in)."""
function conditions(v::FirmView, c::FirmCandidate)
    c.startup && return (0.0, 1)
    me = record(v.registry, v.owner)
    members = firm_members(v.registry, c.firm_id)
    others = sum(record(v.registry, m).effort for m in members if m != v.owner; init = 0.0)
    size = length(members) + (me.firm_id == c.firm_id ? 0 : 1)
    return (others, size)
end

commit!(v::FirmView, c::FirmCandidate, effort::Float64) =
    commit!(v.registry, v.owner, c.firm_id, effort, c.startup)

# =================================================================================================
# The agent: a plain, POLA-endowed Axtell agent.
# =================================================================================================
mutable struct AxtellAgent <: Agent
    aid::Int
    endowment::Endowment
    theta::Float64
    params::ModelParams
end
AxtellAgent(aid::Integer, theta::Float64, params::ModelParams) =
    AxtellAgent(Int(aid), NO_ENDOWMENT, theta, params)

"""On activation: evaluate each candidate firm, compute optimal effort + resulting welfare there, and
commit the welfare-maximizing option (Schuler `choose_alternative`); ties (≤ `utility_tolerance`)
broken by a private random draw."""
function step!(a::AxtellAgent)::Bool
    view = cap(a, :firm)::FirmView     # raises if not endowed — POLA by name
    rng = cap(a, :rng)
    p = a.params
    cands = candidate_firms(view)
    best_effort = fill(0.0, length(cands))
    welfare = fill(-Inf, length(cands))
    for (i, c) in enumerate(cands)
        others, size = conditions(view, c)
        e = optimal_effort(a.theta, others, size, p)
        best_effort[i] = e
        welfare[i] = utility(a.theta, e, others, size, p)
    end
    max_w = maximum(welfare)
    tied = [i for i in eachindex(welfare) if max_w - welfare[i] <= p.utility_tolerance]
    pick = tied[int_below(rng, length(tied)) + 1]   # private draw; ties are astronomically rare
    commit!(view, cands[pick], best_effort[pick])
    return true
end

# =================================================================================================
# The model (authority root): owns the registry + population; event-based asynchronous activation;
# the nine inert extension operators; the trace.
# =================================================================================================
mutable struct AxtellModel
    seed::Int
    rng::RNGStream
    params::ModelParams
    config::ModelConfig
    registry::FirmRegistry
    by_id::Dict{Int,AxtellAgent}
    ticks::Int
end

function AxtellModel(; seed::Int = 0, params::ModelParams = ModelParams(),
                     config::ModelConfig = ModelConfig())
    rng = rng_from_seed(seed)
    n = params.n_max
    records = Dict{Int,AgentRecord}()
    for aid in 1:n
        pool = [i for i in 1:n if i != aid]
        neighbors = Int[]
        for _ in 1:params.neighbors_per_agent
            idx = int_below(rng, length(pool)) + 1          # sample WITHOUT replacement
            push!(neighbors, pool[idx]); deleteat!(pool, idx)
        end
        records[aid] = AgentRecord(aid, rand01(rng), params.initial_effort, aid, neighbors)
    end
    registry = FirmRegistry(records, n + 1)
    by_id = Dict{Int,AxtellAgent}()
    for aid in 1:n
        agent = AxtellAgent(aid, records[aid].theta, params)
        agent.endowment = endow(firm = FirmView(registry, aid),
                                rng = rng_substream(seed, aid))
        by_id[aid] = agent
    end
    return AxtellModel(seed, rng, params, config, registry, by_id, 0)
end

"""The nine agentic extension operators (Transition.jl order). Each is an INERT identity, faithful to
Schuler's Extensions.jl (inert even when the flag is true): present for exact-pathwise recovery +
future milestones, NOT invented economics."""
function apply_extensions!(m::AxtellModel, activated_aid::Int)
    for flag in m.config.flags
        flag && nothing        # inert placeholder ("remain inert until their milestone is active")
    end
    return nothing
end

"""One reporting period = `activations` asynchronous single-agent events (an agent chosen uniformly
at random WITH replacement), each applying that agent's choice + the nine inert operators."""
function run_period!(m::AxtellModel)
    for _ in 1:activations(m.params)
        aid = randint(m.rng, 1, m.params.n_max)     # uniform activated agent (Draws.jl)
        step!(m.by_id[aid])                          # baseline_transition
        apply_extensions!(m, aid)                    # nine inert operators
    end
    m.ticks += 1
    return nothing
end

# -- diagnostics (Diagnostics.jl) -----------------------------------------------------------------
function firm_sizes(m::AxtellModel)
    sizes = Dict{Int,Int}()
    for rec in values(m.registry.records)
        sizes[rec.firm_id] = get(sizes, rec.firm_id, 0) + 1
    end
    return sizes
end
firm_outputs(m::AxtellModel) =
    Dict(fid => production(firm_effort(m.registry, fid), m.params) for fid in active_firm_ids(m.registry))
mean_effort(m::AxtellModel) =
    sum(rec.effort for rec in values(m.registry.records)) / length(m.registry.records)
free_rider_share(m::AxtellModel; threshold = 0.05) =
    count(rec -> rec.effort <= threshold, values(m.registry.records)) / length(m.registry.records)
largest_firm_size(m::AxtellModel) = (s = firm_sizes(m); isempty(s) ? 0 : maximum(values(s)))

# =================================================================================================
# Trace emission + a headline run.
# =================================================================================================
function run_simulation(; seed::Int = 0, periods::Int = 40, n_max::Int = 1000,
                        config::ModelConfig = ModelConfig())
    m = AxtellModel(seed = seed, params = ModelParams(n_max = n_max), config = config)
    snap() = (sizes = firm_sizes(m);
              (n_firms = length(sizes),
               mean_firm_size = m.params.n_max / length(sizes),
               largest_firm_size = largest_firm_size(m),
               mean_effort = mean_effort(m),
               free_rider_share = free_rider_share(m),
               total_output = sum(values(firm_outputs(m)))))
    snaps = [snap()]
    for _ in 1:periods
        run_period!(m)
        push!(snaps, snap())
    end

    tr = Trace("axtell_firms"; seed = seed)         # non-spatial: a network model, no grid/cells
    add_series!(tr, "n_firms", Float64[s.n_firms for s in snaps])
    add_series!(tr, "mean_firm_size", Float64[s.mean_firm_size for s in snaps])
    add_series!(tr, "largest_firm_size", Float64[s.largest_firm_size for s in snaps])
    add_series!(tr, "mean_effort", Float64[s.mean_effort for s in snaps])
    add_series!(tr, "free_rider_share", Float64[s.free_rider_share for s in snaps])
    add_series!(tr, "total_output", Float64[s.total_output for s in snaps])

    final_sizes = sort!(collect(values(firm_sizes(m))); rev = true)
    return (m = m, trace = tr, snapshots = snaps,
            final_firm_size_distribution = final_sizes,
            final_n_firms = length(final_sizes),
            final_largest_firm = isempty(final_sizes) ? 0 : final_sizes[1],
            final_mean_effort = snaps[end].mean_effort,
            final_free_rider_share = snaps[end].free_rider_share,
            seed = seed, n_max = n_max, periods = periods)
end

# -------------------------------------------------------------------------------------------------
# --stream live-execution mode (ADDITIVE — see viz/stream_model.py, the working Python reference).
# Non-spatial: one frame per PERIOD, scalars only. Prints NDJSON (one compact JSON object per line,
# flushed) and NOTHING else on stdout. Without --stream the script behaves exactly as before.
# -------------------------------------------------------------------------------------------------
_sval(name) = (i = findfirst(==(name), ARGS); (i === nothing || i == length(ARGS)) ? nothing : ARGS[i + 1])
_sint(name, default) = (v = _sval(name); v === nothing ? default : parse(Int, v))
_jnum(x::Integer) = string(x)
_jnum(x::Real) = isfinite(x) ? string(x) : "null"
_emitln(s) = (println(s); flush(stdout))

function run_stream_axtell()
    seed = _sint("--seed", 42)
    steps = _sint("--steps", 40)
    n_max = _sint("--n", 1000)
    m = AxtellModel(seed = seed, params = ModelParams(n_max = n_max))
    _emitln("{\"kind\":\"meta\",\"model\":\"axtell\",\"cell_kind\":\"categorical\"}")
    scalars() = begin
        sizes = firm_sizes(m); nf = max(length(sizes), 1)
        "{\"n_firms\":$(length(sizes)),\"mean_firm_size\":$(_jnum(m.params.n_max / nf))," *
        "\"largest_firm_size\":$(largest_firm_size(m)),\"mean_effort\":$(_jnum(mean_effort(m)))," *
        "\"free_rider_share\":$(_jnum(free_rider_share(m)))," *
        "\"total_output\":$(_jnum(sum(values(firm_outputs(m)); init = 0.0)))}"
    end
    total = 0
    _emitln("{\"kind\":\"frame\",\"t\":0,\"dt_us\":0,\"scalars\":$(scalars())}")
    for t in 1:steps
        t0 = time_ns(); run_period!(m); dt = Int((time_ns() - t0) ÷ 1000); total += dt
        _emitln("{\"kind\":\"frame\",\"t\":$t,\"dt_us\":$dt,\"scalars\":$(scalars())}")
    end
    _emitln("{\"kind\":\"done\",\"ticks\":$steps,\"total_us\":$total}")
    return 0
end

function main()
    "--stream" in ARGS && return run_stream_axtell()
    r = run_simulation(seed = 0, periods = 40, n_max = 1000)
    path = joinpath(@__DIR__, "..", "out", "axtell_firms.trace.json")
    save_trace(path, r.trace)
    println("="^78)
    println("Axtell firm-formation model (continuous-effort baseline) — baseAgent Julia Route-C port")
    println("="^78)
    println("population = $(r.n_max)   periods = $(r.periods)   seed = $(r.seed)")
    println("firms at start: $(r.n_max) singletons  ->  firms at end: $(r.final_n_firms)")
    println("largest firm (end): $(r.final_largest_firm) members")
    println("mean effort (end):  $(round(r.final_mean_effort, digits=3))    " *
            "free-rider share (e<=0.05): $(round(r.final_free_rider_share, digits=3))")
    println("top-10 firm sizes:  $(r.final_firm_size_distribution[1:min(10, end)])")
    println("-"^78)
    println("EXPECT: many singletons + a right-skewed tail of larger firms (heavy-tailed size dist);")
    println("        mean effort well below 1 and a non-trivial free-rider share (large-firm shirking).")
    println("trace -> $(relpath(path))")
    println("="^78)
end

abspath(PROGRAM_FILE) == abspath(@__FILE__) && main()
