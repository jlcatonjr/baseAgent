"""
Zero-Intelligence Traders (Gode & Sunder 1993) on the Julia baseAgent POLA core.

Reproduces the central Gode–Sunder result: ZI-C (Zero-Intelligence-Constrained) traders in a
continuous double auction (CDA) — agents that post *random* prices subject only to a no-loss
budget constraint (a buyer never bids above its redemption value; a seller never asks below its
cost) — nonetheless drive the market to HIGH allocative efficiency and transaction prices that
CONVERGE toward the competitive-equilibrium (CE) price. The intelligence lives in the market
institution (the CDA + the budget constraint), not in the traders.

    Gode, D. K., & Sunder, S. (1993). "Allocative Efficiency of Markets with Zero-Intelligence
    Traders." Journal of Political Economy 101(1), 119–137.

POLA / capability structure (doc 01; `src/BaseAgent.jl`). A `ZITrader` is a plain agent (trusted,
native, no LLM augmentation), ENDOWED with exactly:

  * `:market` — a `MarketHandle` capability: post_bid / post_ask + observe best bid/ask + read the
    ceiling + check its own fill. It exposes NO order book, market object, other traders, or
    anyone's private value/cost.
  * `:rng` — a private `RNGStream` (reproducibility + POLA for stochasticity).
  * its own private valuation — the buyer's redemption VALUE or the seller's COST, held as agent
    state, never surfaced to the market or to other agents.

A trader therefore cannot touch the order book directly, cannot see another trader's private
value, and cannot reach the model — it acts only through the handle it was granted. Honest
ceiling (doc 01 §2; doc 09 §4/§5): in Julia this POLA is discipline + trust, not a runtime
boundary — Julia is Route-C-only with no native ocap. Plain agents are trusted modeler code.
"""

include(joinpath(@__DIR__, "..", "src", "BaseAgent.jl"))
using .BaseAgent
import .BaseAgent: step!            # the only capability-interface method we extend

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
# Map a rule PRICE in the inclusive range [lo,hi] to the index protocol (choice space hi-lo+1, rule index
# value-lo). Returns the host's chosen price, else the rule price (parity: inert => returns `value`).
function ba_augmented_pick_range(lo::Int, hi::Int, value::Int)::Int
    hi < lo && return value
    n = hi - lo + 1
    idx = value - lo
    idx < 0 && (idx = 0)
    idx >= n && (idx = n - 1)
    return lo + ba_augmented_pick(n, idx)
end

# NODE-UP zi conformity: emit "ASK <n> zi <role> <lo> <hi> <bid> <ask> <ceiling>" so the HOST builds the
# SAME role-framed price prompt python does (models/zi_traders.py::_choose_price); the host replies
# index = price-lo, so this returns the chosen PRICE. bid/ask are -1 when no standing order (host renders
# "None"). Fail-closed to `value`. Mirrors ba_augmented_pick_zi across the C/C++/Rust/endojs ports.
function ba_augmented_pick_zi(role::String, lo::Int, hi::Int, bid::Int, ask::Int, ceil::Int, value::Int)::Int
    (!_BA_AUG[] || hi < lo) && return value
    n = hi - lo + 1
    println("ASK $n zi $role $lo $hi $bid $ask $ceil"); flush(stdout)
    line = readline(stdin)
    isempty(line) && return value
    v = tryparse(Int, strip(line))
    (v === nothing || v < 0 || v >= n) && return value
    return lo + v
end

# -------------------------------------------------------------------------------------------------
# The market institution (order book) — owned by the MODEL, never handed to an agent directly.
# -------------------------------------------------------------------------------------------------
"""A continuous double auction order book (single outstanding bid + single outstanding ask). It
records only prices and *which* agents were filled — never a trader's private value or cost.

Matching (Gode–Sunder CDA): a newly posted bid that crosses the standing ask executes at the
STANDING ask price; a newly posted ask that crosses the standing bid executes at the STANDING bid
price. On execution both sides fill and the book clears. A non-crossing order updates the book
only if it improves it (raises the bid / lowers the ask)."""
mutable struct Market
    ceiling::Int
    best_bid::Union{Nothing,Tuple{Int,Any}}   # (price, buyer)
    best_ask::Union{Nothing,Tuple{Int,Any}}   # (price, seller)
    fills::IdDict{Any,Int}                     # agent -> execution price
    transactions::Vector{Int}                  # execution prices, in order
end
Market(ceiling::Integer) = Market(Int(ceiling), nothing, nothing, IdDict{Any,Int}(), Int[])

function reset_period!(m::Market)
    m.best_bid = nothing
    m.best_ask = nothing
    m.fills = IdDict{Any,Int}()
    m.transactions = Int[]
end

best_bid_price(m::Market)::Union{Nothing,Int} = m.best_bid === nothing ? nothing : m.best_bid[1]
best_ask_price(m::Market)::Union{Nothing,Int} = m.best_ask === nothing ? nothing : m.best_ask[1]
fill_for(m::Market, agent)::Union{Nothing,Int} = get(m.fills, agent, nothing)

function _execute!(m::Market, buyer, seller, price::Int)
    m.fills[buyer] = price
    m.fills[seller] = price
    push!(m.transactions, price)
    m.best_bid = nothing         # clear the book after a trade
    m.best_ask = nothing
end

"""Post a buyer's bid. Returns the execution price if it trades now, else `nothing`."""
function submit_bid!(m::Market, agent, price::Int)::Union{Nothing,Int}
    if m.best_ask !== nothing && price >= m.best_ask[1]
        exec_price = m.best_ask[1]                 # execute at the STANDING ask
        seller = m.best_ask[2]
        _execute!(m, agent, seller, exec_price)
        return exec_price
    end
    if m.best_bid === nothing || price > m.best_bid[1]
        m.best_bid = (price, agent)                # improve the book
    end
    return nothing
end

"""Post a seller's ask. Returns the execution price if it trades now, else `nothing`."""
function submit_ask!(m::Market, agent, price::Int)::Union{Nothing,Int}
    if m.best_bid !== nothing && price <= m.best_bid[1]
        exec_price = m.best_bid[1]                 # execute at the STANDING bid
        buyer = m.best_bid[2]
        _execute!(m, buyer, agent, exec_price)
        return exec_price
    end
    if m.best_ask === nothing || price < m.best_ask[1]
        m.best_ask = (price, agent)                # improve the book
    end
    return nothing
end

# -------------------------------------------------------------------------------------------------
# The capability: a narrow, per-trader handle onto the market (POLA — the only market authority).
# -------------------------------------------------------------------------------------------------
"""Bound to ONE owner agent; attenuates the `Market` to exactly: post my own bid/ask, observe the
best bid/ask price, read the ceiling, and check whether *I* was filled. No way to read the book,
reach the market object, see other traders, or read anyone's valuation."""
struct MarketHandle <: Capability
    market::Market
    owner::Any
end

post_bid!(h::MarketHandle, price::Int) = submit_bid!(h.market, h.owner, price)
post_ask!(h::MarketHandle, price::Int) = submit_ask!(h.market, h.owner, price)
best_bid(h::MarketHandle) = best_bid_price(h.market)
best_ask(h::MarketHandle) = best_ask_price(h.market)
ceiling(h::MarketHandle) = h.market.ceiling
my_fill(h::MarketHandle) = fill_for(h.market, h.owner)

# -------------------------------------------------------------------------------------------------
# The agent: a plain, POLA-endowed Zero-Intelligence-Constrained trader.
# -------------------------------------------------------------------------------------------------
mutable struct ZITrader <: Agent
    aid::Int
    endowment::Endowment
    role::Symbol          # :buyer or :seller
    valuation::Int        # PRIVATE: buyer value or seller cost — never passed to the market
    active::Bool          # holds an untraded unit this period
    surplus::Int          # realized this period
end
ZITrader(aid::Integer, role::Symbol, valuation::Integer) =
    ZITrader(Int(aid), NO_ENDOWMENT, role, Int(valuation), true, 0)

function reset_trader!(a::ZITrader)
    a.active = true
    a.surplus = 0
end

function _settle!(a::ZITrader, price::Int)
    a.surplus = a.role === :buyer ? (a.valuation - price) : (price - a.valuation)
    a.active = false
end

function step!(a::ZITrader)::Bool
    a.active || return false
    market = cap(a, :market)       # raises if not endowed — POLA by name
    rng = cap(a, :rng)

    # Was I filled while standing in the book (by someone else's crossing order)?
    fill = my_fill(market)
    if fill !== nothing
        _settle!(a, fill)
        return false
    end

    # ZI-C: post a RANDOM price inside the no-loss budget constraint. PARITY: draw the rule price exactly
    # as before, then route it through the augmented seam (fail-closed to the rule price; consumes no rng).
    # NODE-UP zi conformity: pass the market state so the host builds python's role-framed price prompt.
    bidq = something(best_bid(market), -1); askq = something(best_ask(market), -1)   # -1 => host "None"
    if a.role === :buyer
        rule_price = randint(rng, 1, a.valuation)         # buyer never bids above its value
        price = ba_augmented_pick_zi("buyer", 1, a.valuation, bidq, askq, ceiling(market), rule_price)
        result = post_bid!(market, price)
    else
        ceil = ceiling(market)
        rule_price = randint(rng, a.valuation, ceil)      # seller never asks below its cost
        price = ba_augmented_pick_zi("seller", a.valuation, ceil, bidq, askq, ceil, rule_price)
        result = post_ask!(market, price)
    end
    if result !== nothing                                # my own order crossed and executed now
        _settle!(a, result)
        return false
    end
    return true
end

# -------------------------------------------------------------------------------------------------
# The model: builds the demand/supply schedule, endows the traders, runs trading periods.
# -------------------------------------------------------------------------------------------------
"""A symmetric linear demand/supply schedule with a clean, known competitive equilibrium.
Buyer k value = 200 - 10k (200,190,…,10); seller k cost = 10 + 10k (10,20,…,200) for k = 0..19.
Demand meets supply at q*=10, CE price band [100,110], CE price = 105, max surplus/period = 1000."""
function make_schedule()
    n = 20
    values = [200 - 10 * k for k in 0:n-1]
    costs = [10 + 10 * k for k in 0:n-1]
    return values, costs
end

"""(CE price, CE quantity, max surplus): pair highest values with lowest costs; the marginal unit
is the last where value ≥ cost."""
function competitive_equilibrium(values::Vector{Int}, costs::Vector{Int})
    dem = sort(values; rev = true)
    sup = sort(costs)
    q = 0
    while q < length(dem) && q < length(sup) && dem[q + 1] >= sup[q + 1]
        q += 1
    end
    max_surplus = sum(dem[k] - sup[k] for k in 1:q)
    lo = sup[q]
    hi = dem[q]
    q < length(dem) && (lo = max(lo, dem[q + 1]))
    q < length(sup) && (hi = min(hi, sup[q + 1]))
    ce_price = (lo + hi) / 2.0
    return ce_price, q, max_surplus
end

mutable struct ZIMarketModel
    seed::Int
    rng::RNGStream
    ceiling::Int
    market::Market
    agents::Vector{ZITrader}
    sched::RandomActivation
    ce_price::Float64
    ce_quantity::Int
    max_surplus::Int
    ticks::Int
end

function ZIMarketModel(; seed::Int = 0, ceiling::Int = 200)
    values, costs = make_schedule()
    ce_price, ce_quantity, max_surplus = competitive_equilibrium(values, costs)
    market = Market(ceiling)                       # the model owns the order book
    m = ZIMarketModel(seed, rng_from_seed(seed), ceiling, market, ZITrader[],
                      RandomActivation(), ce_price, ce_quantity, max_surplus, 0)
    for (k, value) in enumerate(values)
        _make_trader!(m, k - 1, :buyer, value)
    end
    for (k, cost) in enumerate(costs)
        _make_trader!(m, length(values) + k - 1, :seller, cost)
    end
    return m
end

function _make_trader!(m::ZIMarketModel, aid::Int, role::Symbol, valuation::Int)
    trader = ZITrader(aid, role, valuation)
    # POLA endowment: ONLY a market handle (bound to this trader) + a private RNG substream.
    trader.endowment = endow(market = MarketHandle(m.market, trader),
                             rng = rng_substream(m.seed, aid))
    push!(m.agents, trader)
end

"""Run one trading period until the market goes quiet (no trade for `quiescence` ticks)."""
function run_period!(m::ZIMarketModel; max_ticks::Int = 200, quiescence::Int = 8)::Vector{Int}
    reset_period!(m.market)
    for a in m.agents
        reset_trader!(a)
    end
    stale = 0
    for _ in 1:max_ticks
        before = length(m.market.transactions)
        schedule_step!(m.sched, m.agents, m.rng)
        m.ticks += 1
        if length(m.market.transactions) == before
            stale += 1
            if stale >= quiescence && m.market.best_bid === nothing && m.market.best_ask === nothing
                break
            end
        else
            stale = 0
        end
    end
    return copy(m.market.transactions)
end

"""Run `periods` trading periods; return efficiency + price-convergence metrics + a trace."""
function run_simulation(; seed::Int = 0, periods::Int = 25)
    m = ZIMarketModel(seed = seed)
    tr = Trace("zi_traders"; seed = seed)          # non-spatial: no grid / cells
    period_prices = Vector{Int}[]
    period_surplus = Int[]
    for p in 1:periods
        prices = run_period!(m)
        push!(period_prices, prices)
        push!(period_surplus, sum(a.surplus for a in m.agents; init = 0))
        for price in prices
            add_event!(tr, p, "trade", price)      # scatter of transaction prices over time
        end
    end

    all_prices = reduce(vcat, period_prices; init = Int[])
    realized = sum(period_surplus)
    max_possible = m.max_surplus * periods
    last = something(findlast(!isempty, period_prices), 0)
    last_prices = last == 0 ? Int[] : period_prices[last]

    mean_price_per_period = [isempty(p) ? NaN : sum(p) / length(p) for p in period_prices]
    add_series!(tr, "mean_price_per_period", mean_price_per_period)
    add_series!(tr, "ce_price", fill(m.ce_price, periods))
    add_series!(tr, "trades_per_period", Float64[length(p) for p in period_prices])

    return (m = m, trace = tr,
            ce_price = m.ce_price, ce_quantity = m.ce_quantity,
            max_surplus_per_period = m.max_surplus, periods = periods,
            efficiency = realized / max_possible,
            realized_surplus = realized, max_possible_surplus = max_possible,
            mean_price_all = isempty(all_prices) ? NaN : sum(all_prices) / length(all_prices),
            mean_price_last_period = isempty(last_prices) ? NaN : sum(last_prices) / length(last_prices),
            trades_per_period_mean = sum(length(p) for p in period_prices) / periods)
end

# -------------------------------------------------------------------------------------------------
# --stream live-execution mode (ADDITIVE — see viz/stream_model.py, the working Python reference).
# Non-spatial: one frame per PERIOD, carrying that period's trade events (global tick) + scalars.
# Prints NDJSON (one compact JSON object per line, flushed) and NOTHING else on stdout. The period
# loop is inlined (mirroring run_period!) so each trade can be tagged with its global tick.
# -------------------------------------------------------------------------------------------------
_sval(name) = (i = findfirst(==(name), ARGS); (i === nothing || i == length(ARGS)) ? nothing : ARGS[i + 1])
_sint(name, default) = (v = _sval(name); v === nothing ? default : parse(Int, v))
_emitln(s) = (println(s); flush(stdout))

function run_stream_zi()
    seed = _sint("--seed", 42)
    periods = _sint("--steps", 25)
    m = ZIMarketModel(seed = seed)
    _emitln("{\"kind\":\"meta\",\"model\":\"zi\",\"cell_kind\":\"categorical\"}")
    total = 0
    gt = 0
    for k in 0:periods-1
        t0 = time_ns()
        reset_period!(m.market)
        for a in m.agents
            reset_trader!(a)
        end
        io = IOBuffer(); print(io, "[")
        first = true
        prices = Int[]
        stale = 0
        for _tick in 1:200
            before = length(m.market.transactions)
            schedule_step!(m.sched, m.agents, m.rng); m.ticks += 1; gt += 1
            for price in m.market.transactions[before+1:end]
                first || print(io, ","); first = false
                print(io, "{\"t\":", gt, ",\"kind\":\"trade\",\"price\":", price, "}")
                push!(prices, price)
            end
            if length(m.market.transactions) == before
                stale += 1
                if stale >= 8 && m.market.best_bid === nothing && m.market.best_ask === nothing
                    break
                end
            else
                stale = 0
            end
        end
        print(io, "]"); evts = String(take!(io))
        dt = Int((time_ns() - t0) ÷ 1000); total += dt
        mean_p = isempty(prices) ? "null" : string(sum(prices) / length(prices))
        _emitln("{\"kind\":\"frame\",\"t\":$k,\"dt_us\":$dt,\"events\":$evts," *
                "\"scalars\":{\"ce_price\":$(m.ce_price),\"mean_price_per_period\":$mean_p}}")
    end
    _emitln("{\"kind\":\"done\",\"ticks\":$periods,\"total_us\":$total}")
    return 0
end

# AUGMENTED mode: run with the stdio decision seam armed; clean stdout (only "ASK <n>" lines + one final
# "END ce_price=.. mean_price=.. efficiency=.. trades=.." metrics line), so the host driver parses it.
function run_augmented_zi()
    seed = _sint("--seed", 42); periods = _sint("--steps", 25)
    ba_augmented_set(true)
    r = run_simulation(seed = seed, periods = periods)
    # Normalize non-finite mean (zero trades under a degenerate stub) to 0 so the END line always parses.
    mean_price = isfinite(r.mean_price_all) ? r.mean_price_all : 0.0
    println("END ce_price=$(round(r.ce_price, digits=6)) mean_price=$(round(mean_price, digits=6)) " *
            "efficiency=$(round(r.efficiency, digits=6)) trades=$(round(r.trades_per_period_mean, digits=6))")
    flush(stdout)
    return 0
end

function main()
    "--augmented" in ARGS && return run_augmented_zi()
    "--stream" in ARGS && return run_stream_zi()
    r = run_simulation(seed = 0, periods = 25)
    path = joinpath(@__DIR__, "..", "out", "zi_traders.trace.json")
    save_trace(path, r.trace)
    println("="^72)
    println("Zero-Intelligence Traders (Gode & Sunder 1993) — ZI-C in a continuous double auction")
    println("Julia Route-C port — plain POLA agents")
    println("="^72)
    println("Competitive equilibrium:  price = $(round(r.ce_price, digits=1))   " *
            "quantity = $(r.ce_quantity)   max surplus/period = $(r.max_surplus_per_period)")
    println("Periods run: $(r.periods)   mean trades/period: $(round(r.trades_per_period_mean, digits=2))")
    println("-"^72)
    println("ALLOCATIVE EFFICIENCY  = $(round(r.efficiency, digits=4))   " *
            "(realized $(r.realized_surplus) / max $(r.max_possible_surplus))")
    println("PRICE CONVERGENCE      : CE = $(round(r.ce_price, digits=1))   " *
            "mean(all trades) = $(round(r.mean_price_all, digits=2))   " *
            "mean(last period) = $(round(r.mean_price_last_period, digits=2))")
    println("EMERGENT: zero-intelligence agents + the CDA institution + the no-loss constraint")
    println("          yield near-maximal efficiency and prices converging to CE.")
    println("trace -> $(relpath(path))")
    println("="^72)
end

abspath(PROGRAM_FILE) == abspath(@__FILE__) && main()
