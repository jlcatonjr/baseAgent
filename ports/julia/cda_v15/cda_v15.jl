# The v15 continuous double auction (Experiment 1's market), natively in Julia.
# Normative: docs/specs/cda-v15.spec.md; reference: baseagent/markets/cda/ (model.py `_period_kevin` and
# `_observed_step`, market.py, strategies.py, v15.py), matched event for event. Arithmetic is plain IEEE-754
# binary64 in the order the reference writes it (no @fastmath, no muladd/fma).
#
# POLA note (honest ceiling): this is a plain-agent port; traders are structs the model owns, and the
# per-trader authority split of the Python reference (MarketHandle, ShoutFeed, private rng) is kept as
# discipline in the code paths below (a trader's draws come only from its own substream; learners read only
# public shout data), not as a runtime boundary. No LLM arm is implemented (control arms only, D9).

include(joinpath(@__DIR__, "mt19937.jl"))
include(joinpath(@__DIR__, "pyjson.jl"))

const PERIODS, TURNS, QUIESCENCE, GRID_LOW, INITIAL_WEALTH = 5, 20, 8, 10, 100
const C_MIN, V_MAX = 10, 110

const WORLDS = Dict(
    "symmetric" => ([110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12],
                    [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108]),
    "steep" => ([110, 95, 80, 65, 50, 47, 44, 41, 38, 35, 32, 29, 26, 23, 20],
                [10, 25, 40, 55, 70, 73, 76, 79, 82, 85, 88, 91, 94, 97, 100]),
    "lopsided" => ([110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12],
                   [10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32, 34, 36, 38]),
)

struct ZipParams
    beta_lo::Float64; beta_hi::Float64; gamma_lo::Float64; gamma_hi::Float64
    m_lo::Float64; m_hi::Float64; cr::Float64; ca::Float64
end
const ZIP_PUBLISHED = ZipParams(0.1, 0.5, 0.0, 0.1, 0.05, 0.35, 0.05, 0.05)
const ZIP_TUNED = ZipParams(0.09931934366455454, 0.15430917194595967, 0.09410636327257658, 0.1420406940239633,
                            0.025620849224528078, 0.11793171767758118, 0.03461330719729248, 4.2764120994758725)

@enum Policy P_ZI P_TAKE P_ZIP P_GD

struct Arm
    label::String
    policy::Policy
    unconstrained::Bool
    zip::Union{Nothing,ZipParams}
    learning_latent::Bool
end
const ARMS = Dict(
    "ZI-C" => Arm("ZI-C", P_ZI, false, nothing, true),
    "ZI-U" => Arm("ZI-U", P_ZI, true, nothing, true),
    "TAKE" => Arm("TAKE", P_TAKE, false, nothing, true),
    "ZIP" => Arm("ZIP", P_ZIP, false, ZIP_PUBLISHED, true),
    "ZIP-posted" => Arm("ZIP-posted", P_ZIP, false, ZIP_PUBLISHED, false),
    "ZIP-tuned" => Arm("ZIP-tuned", P_ZIP, false, ZIP_TUNED, true),
    "GD" => Arm("GD", P_GD, false, nothing, true),
)
policy_name(p::Policy) = p == P_ZI ? "zi" : p == P_TAKE ? "take" : p == P_ZIP ? "zip" : "gd"

const NONE = typemin(Int)          # "None" for integer slots (prices, owners, quote ids, fills)

mutable struct Trader
    aid::Int
    buyer::Bool
    valuation::Int
    active::Bool
    surplus::Int
    lo::Int                         # legal range
    hi::Int
    menu::Vector{Int}
    rng::PyRandom
    # ZIP state
    margin::Float64
    beta::Float64
    gamma::Float64
    prev::Float64
end

mutable struct GDMsg
    side_bid::Bool
    price::Int
    status::Char                    # 'p' pending, 'a' accepted, 'r' rejected
    episode::Int
end

mutable struct Run
    arm::Arm
    Q::Int                          # NONE = no cap
    grid_step::Int
    model_rng::PyRandom
    traders::Vector{Trader}         # id order (index aid+1)
    # the book (Market) and its model-side quote mirror (ObservedMarket)
    bid_price::Int; bid_owner::Int
    ask_price::Int; ask_owner::Int
    fills::Vector{Int}              # per aid, NONE when no fill this period
    ntrans::Int                     # transactions this period
    nquotes::Int                    # quote ids, run-wide
    ntrades::Int                    # trade ids, run-wide
    bid_qid::Int; ask_qid::Int
    oid::Int
    # GD: the shared public message history (every GD trader's copy is identical)
    msgs::Vector{GDMsg}
    msg_by_qid::Dict{Int,Int}
    trades_so_far::Int
    wealth::Vector{Int}
    out::IOBuffer                   # events 1.. (after start), each preceded by ','
    nevents::Int
end

function grid_menu(lo::Int, hi::Int, low::Int, step::Int)
    k0 = cld(lo - low, step)        # ceil for integers (exact)
    k1 = fld(hi - low, step)
    return [low + k * step for k in k0:k1]
end

# ---------------------------------------------------------------- JSON emission (sorted keys, Python text)
# Spec anchor: docs/specs/cda-v15.spec.md §8 (the event stream: fields per kind, canonical encoding, float repr).
@inline jint(io, x::Int) = x == NONE ? print(io, "null") : print(io, x)
function jbook(io, r::Run)
    print(io, '['); jint(io, r.bid_price); print(io, ','); jint(io, r.bid_price == NONE ? NONE : r.bid_owner)
    print(io, ','); jint(io, r.ask_price); print(io, ','); jint(io, r.ask_price == NONE ? NONE : r.ask_owner); print(io, ']')
end
function begin_event!(r::Run)
    print(r.out, ',')
    r.nevents += 1
    return r.nevents - 1            # this event's index e (start is 0)
end

function start_text(r::Run, world::String, seed::Integer, code::String)
    io = IOBuffer()
    a = r.arm
    print(io, "{\"Q\":"); jint(io, r.Q)
    print(io, ",\"arm\":{\"label\":\"", a.label, "\",\"policy\":\"", policy_name(a.policy), "\",\"unconstrained\":",
          a.unconstrained ? "true" : "false")
    if a.zip !== nothing
        z = a.zip
        print(io, ",\"zip_learning\":\"", a.learning_latent ? "latent" : "posted", "\",\"zip_params\":{",
              "\"beta_hi\":", pyrepr(z.beta_hi), ",\"beta_lo\":", pyrepr(z.beta_lo), ",\"ca\":", pyrepr(z.ca),
              ",\"cr\":", pyrepr(z.cr), ",\"gamma_hi\":", pyrepr(z.gamma_hi), ",\"gamma_lo\":", pyrepr(z.gamma_lo),
              ",\"m_hi\":", pyrepr(z.m_hi), ",\"m_lo\":", pyrepr(z.m_lo), "}")
    end
    print(io, "},\"code\":", code, ",\"descending\":false,\"e\":0,\"grid_step\":", r.grid_step,
          ",\"k\":\"start\",\"periods\":", PERIODS, ",\"seed\":", seed, ",\"world\":\"", world, "\"}")
    return String(take!(io))
end

# ---------------------------------------------------------------- construction
# Spec anchor: docs/specs/cda-v15.spec.md §3 (roster, substreams, ZIP initial draws, menus).
function Run(world::String, armlabel::String, Q::Int, seed::Integer, grid_step::Int)
    arm = ARMS[armlabel]
    values, costs = WORLDS[world]
    traders = Trader[]
    roles = vcat([(true, v) for v in values], [(false, c) for c in costs])
    for (i, (buyer, val)) in enumerate(roles)
        aid = i - 1
        lo, hi = arm.unconstrained ? (C_MIN, V_MAX) : (buyer ? (C_MIN, val) : (val, V_MAX))
        menu = grid_menu(lo, hi, GRID_LOW, grid_step)
        isempty(menu) && error("trader $aid: empty price menu")
        t = Trader(aid, buyer, val, true, 0, lo, hi, menu, PyRandom(substream_seed(seed, aid)), 0.0, 0.0, 0.0, 0.0)
        if arm.policy == P_ZIP                 # ZIP initial state: margin, beta, gamma draws, in that order
            z = arm.zip
            mg = z.m_lo + (z.m_hi - z.m_lo) * random(t.rng)
            t.beta = z.beta_lo + (z.beta_hi - z.beta_lo) * random(t.rng)
            t.gamma = z.gamma_lo + (z.gamma_hi - z.gamma_lo) * random(t.rng)
            t.prev = 0.0
            t.margin = buyer ? -mg : mg
        end
        push!(traders, t)
    end
    n = length(traders)
    return Run(arm, Q, grid_step, PyRandom(seed), traders, NONE, NONE, NONE, NONE, fill(NONE, n), 0, 0, 0,
               NONE, NONE, 0, GDMsg[], Dict{Int,Int}(), 0, fill(INITIAL_WEALTH, n), IOBuffer(), 1)
end

# ---------------------------------------------------------------- ZIP
# Spec anchor: docs/specs/cda-v15.spec.md §6.3 (ZIP: latent/posted price, update, feed table, snapshot).
latent(t::Trader) = t.valuation * (1.0 + t.margin)
function posted(t::Trader)::Int
    p = min(max(latent(t), Float64(t.lo)), Float64(t.hi))
    best = t.menu[1]; bd = abs(best - p)
    @inbounds for k in 2:length(t.menu)
        x = t.menu[k]; d = abs(x - p)
        if d < bd                       # ascending menu: an equal distance keeps the lower price
            best, bd = x, d
        end
    end
    return best
end
zprice(r::Run, t::Trader) = r.arm.learning_latent ? latent(t) : Float64(posted(t))

function zalter!(r::Run, t::Trader, target::Float64)
    p = zprice(r, t)
    change = (1.0 - t.gamma) * t.beta * (target - p) + t.gamma * t.prev
    t.prev = change
    new = (p + change) / t.valuation - 1.0
    if t.buyer
        if -1.0 <= new < 0.0
            t.margin = new
        end
    elseif new > 0.0
        t.margin = new
    end
end

function zup(r::Run, t::Trader, x::Float64)
    z = r.arm.zip
    r1 = random(t.rng)
    a = x * (1.0 + z.cr * r1)
    r2 = random(t.rng)
    return a + z.ca * r2
end
function zdown(r::Run, t::Trader, x::Float64)
    z = r.arm.zip
    r1 = random(t.rng)
    a = x * (1.0 - z.cr * r1)
    r2 = random(t.rng)
    return a - z.ca * r2
end

"Kevin's zip_event for every trader in id order. side_bid: the side the event refers to."
function zip_feed!(r::Run, accepted::Bool, side_bid::Bool, q::Float64)
    for t in r.traders
        p = zprice(r, t)
        avail = t.active && r.fills[t.aid + 1] == NONE
        if !t.buyer
            if accepted
                if p <= q
                    zalter!(r, t, zup(r, t, q))
                elseif side_bid && avail && p >= q
                    zalter!(r, t, zdown(r, t, q))
                end
            elseif !side_bid && avail && p >= q
                zalter!(r, t, zdown(r, t, q))
            end
        else
            if accepted
                if p >= q
                    zalter!(r, t, zdown(r, t, q))
                elseif !side_bid && avail && p <= q
                    zalter!(r, t, zup(r, t, q))
                end
            elseif side_bid && avail && p <= q
                zalter!(r, t, zup(r, t, q))
            end
        end
    end
end

# ---------------------------------------------------------------- GD
# Spec anchor: docs/specs/cda-v15.spec.md §6.4 (GD: messages, window, belief, choice, fingerprint).
gd_window(r::Run) = (lo = r.trades_so_far - 5; [m for m in r.msgs if m.episode >= lo && m.status != 'p'])

function gd_belief(buyer::Bool, x::Int, W::Vector{GDMsg})
    num = 0; rej = 0
    if !buyer
        for m in W
            if (!m.side_bid && m.status == 'a' && m.price >= x) || (m.side_bid && m.price >= x)
                num += 1
            end
            if !m.side_bid && m.status == 'r' && m.price <= x
                rej += 1
            end
        end
    else
        for m in W
            if (m.side_bid && m.status == 'a' && m.price <= x) || (!m.side_bid && m.price <= x)
                num += 1
            end
            if m.side_bid && m.status == 'r' && m.price >= x
                rej += 1
            end
        end
    end
    den = num + rej
    return den != 0 ? num / den : 0.0
end

function gd_fp(W::Vector{GDMsg})
    io = IOBuffer()
    for (k, m) in enumerate(W)
        k > 1 && print(io, ',')
        print(io, m.side_bid ? 'b' : 'a', m.price, m.status, m.episode)
    end
    return bytes2hex(sha1(take!(io)))[1:16]
end

# Spec anchor: docs/specs/cda-v15.spec.md §6.1 (ZI-C, ZI-U: menu[randint(0, len(menu) - 1)]).
zi_quote(t::Trader) = t.menu[randint(t.rng, 0, length(t.menu) - 1) + 1]

function gd_quote(r::Run, t::Trader)::Int
    W = gd_window(r)
    bb = r.bid_price; ba = r.ask_price; v = t.valuation
    n = length(t.menu)
    xs = t.menu
    vals = Vector{Float64}(undef, n)
    has = Vector{Bool}(undef, n)
    kind = Vector{Char}(undef, n)       # 'c' cross, 'i' ignored, 's' stand
    for (k, x) in enumerate(xs)
        if t.buyer
            if ba != NONE && x >= ba
                vals[k] = Float64(v - ba); has[k] = true; kind[k] = 'c'
            elseif bb != NONE && x <= bb
                vals[k] = 0.0; has[k] = true; kind[k] = 'i'
            else
                kind[k] = 's'
                if isempty(W)
                    has[k] = false; vals[k] = 0.0
                else
                    has[k] = true; vals[k] = (v - x) * gd_belief(true, x, W)
                end
            end
        else
            if bb != NONE && x <= bb
                vals[k] = Float64(bb - v); has[k] = true; kind[k] = 'c'
            elseif ba != NONE && x >= ba
                vals[k] = 0.0; has[k] = true; kind[k] = 'i'
            else
                kind[k] = 's'
                if isempty(W)
                    has[k] = false; vals[k] = 0.0
                else
                    has[k] = true; vals[k] = (x - v) * gd_belief(false, x, W)
                end
            end
        end
    end
    idx = collect(1:n)
    if isempty(W)
        idx = [k for k in idx if kind[k] == 'c' && vals[k] > 0]
        isempty(idx) && return zi_quote(t)
    end
    t.buyer && reverse!(idx)
    bestx = NONE; bestv = 0.0
    for k in idx
        has[k] || continue
        if bestx == NONE || vals[k] > bestv + 1e-12
            bestx, bestv = xs[k], vals[k]
        end
    end
    return bestx
end

function strategy_quote(r::Run, t::Trader)::Int
    p = r.arm.policy
    # Spec anchors: docs/specs/cda-v15.spec.md §6.1 (ZI), §6.2 (TAKE), §6.3 (ZIP), §6.4 (GD).
    if p == P_ZI
        return zi_quote(t)
    elseif p == P_TAKE
        if t.buyer && r.ask_price != NONE && r.ask_price < t.valuation
            return r.ask_price
        elseif !t.buyer && r.bid_price != NONE && r.bid_price > t.valuation
            return r.bid_price
        end
        return zi_quote(t)
    elseif p == P_ZIP
        return posted(t)
    else
        return gd_quote(r, t)
    end
end

# ---------------------------------------------------------------- the book and the shout feed
gd_resolve!(r::Run, qid::Int, accepted::Bool) =
    (k = get(r.msg_by_qid, qid, 0); k != 0 && (r.msgs[k].status = accepted ? 'a' : 'r'))

settle!(t::Trader, price::Int) = (t.surplus = t.buyer ? t.valuation - price : price - t.valuation; t.active = false)

# Spec anchor: docs/specs/cda-v15.spec.md §5.1 (submitting a quote; order book §4; order of effects on a trade).
"""Submit trader t's quote at `price` (bid for a buyer, ask for a seller). Returns (outcome, qid, info...)."""
function submit!(r::Run, t::Trader, price::Int)
    qid = r.nquotes; r.nquotes += 1
    is_bid = t.buyer
    gd = r.arm.policy == P_GD
    is_zip = r.arm.policy == P_ZIP
    opp_price = is_bid ? r.ask_price : r.bid_price
    if opp_price != NONE && (is_bid ? price >= opp_price : price <= opp_price)
        exec = opp_price
        cp = is_bid ? r.ask_owner : r.bid_owner
        opp_qid = is_bid ? r.ask_qid : r.bid_qid
        same_qid = is_bid ? r.bid_qid : r.ask_qid
        buyer, seller = is_bid ? (t.aid, cp) : (cp, t.aid)
        r.fills[buyer + 1] = exec; r.fills[seller + 1] = exec
        r.ntrans += 1
        r.bid_price = NONE; r.ask_price = NONE; r.bid_owner = NONE; r.ask_owner = NONE
        tid = r.ntrades; r.ntrades += 1
        r.bid_qid = NONE; r.ask_qid = NONE
        # public events: resolve(opp, accepted), resolve(same, rejected), shout(accepted)
        if gd
            opp_qid != NONE && gd_resolve!(r, opp_qid, true)
            same_qid != NONE && gd_resolve!(r, same_qid, false)
            r.trades_so_far += 1
        end
        is_zip && zip_feed!(r, true, !is_bid, Float64(exec))
        return (:trade, qid, tid, opp_qid, buyer, seller, exec)
    end
    same_price = is_bid ? r.bid_price : r.ask_price
    if same_price == NONE || (is_bid ? price > same_price : price < same_price)
        same_qid = is_bid ? r.bid_qid : r.ask_qid
        if is_bid
            r.bid_price = price; r.bid_owner = t.aid; r.bid_qid = qid
        else
            r.ask_price = price; r.ask_owner = t.aid; r.ask_qid = qid
        end
        if gd
            same_qid != NONE && gd_resolve!(r, same_qid, false)
            push!(r.msgs, GDMsg(is_bid, price, 'p', r.trades_so_far))
            r.msg_by_qid[qid] = length(r.msgs)
        end
        is_zip && zip_feed!(r, false, is_bid, Float64(price))
        return (:stand, qid, same_qid, 0, 0, 0, 0)
    end
    return (:ignore, qid, 0, 0, 0, 0, 0)
end

# ---------------------------------------------------------------- one trader's turn (_observed_step)
# Spec anchor: docs/specs/cda-v15.spec.md §5 step 2 (inactive / book at turn / decision opportunity) and §8 (`book`, `opp`).
function observed_step!(r::Run, t::Trader, p::Int, tt::Int, slot::Int)
    t.active || return
    io = r.out
    f = r.fills[t.aid + 1]
    if f != NONE
        settle!(t, f)
        e = begin_event!(r)
        print(io, "{\"a\":", t.aid, ",\"e\":", e, ",\"k\":\"book\",\"p\":", p, ",\"price\":", f, ",\"s\":", slot,
              ",\"t\":", tt, ",\"when\":\"turn\"}")
        return
    end
    r.oid += 1
    oid = r.oid
    bkio = IOBuffer(); jbook(bkio, r); bk = String(take!(bkio))
    n = r.ntrans
    st = ""
    if r.arm.policy == P_ZIP
        st = string("{\"margin\":", pyrepr(t.margin), ",\"prev\":", pyrepr(t.prev), "}")
    elseif r.arm.policy == P_GD
        W = gd_window(r)
        st = string("{\"fp\":\"", gd_fp(W), "\",\"window\":", length(W), "}")
    end
    same_pre = t.buyer ? r.bid_qid : r.ask_qid
    price = strategy_quote(r, t)
    res = submit!(r, t, price)
    if res[1] == :trade
        settle!(t, res[7])
    end
    e = begin_event!(r)
    print(io, "{\"a\":", t.aid, ",\"bk\":", bk, ",\"d\":", price, ",\"e\":", e, ",\"k\":\"opp\",\"n\":", n, ",\"o\":\"",
          res[1] == :trade ? "trade" : res[1] == :stand ? "stand" : "ignore", "\",\"oid\":", oid, ",\"p\":", p,
          ",\"q\":", res[2], ",\"r\":null,\"s\":", slot)
    isempty(st) || print(io, ",\"st\":", st)
    print(io, ",\"t\":", tt)
    if res[1] == :trade
        _, _, tid, sq, buyer, seller, exec = res
        print(io, ",\"tr\":{\"booked_now\":", t.aid, ",\"buyer\":", buyer, ",\"cl\":")
        jint(io, same_pre)
        print(io, ",\"price\":", exec, ",\"seller\":", seller, ",\"sq\":")
        jint(io, sq)
        print(io, ",\"tid\":", tid, "}")
    end
    print(io, ",\"who\":\"rule\"")
    if res[1] == :stand
        print(io, ",\"x\":"); jint(io, same_pre)
    end
    print(io, '}')
end

# ---------------------------------------------------------------- periods
# Spec anchor: docs/specs/cda-v15.spec.md §5 (one period: pstart, turns, capacity and quiet stops, expiry, end bookings, pend).
function run_period!(r::Run, p::Int)
    io = r.out
    e = begin_event!(r); print(io, "{\"e\":", e, ",\"k\":\"pstart\",\"p\":", p, "}")
    # reset the market (the mirror is already empty after the previous period's expiry) and the traders
    r.bid_price = NONE; r.ask_price = NONE; r.bid_owner = NONE; r.ask_owner = NONE
    fill!(r.fills, NONE); r.ntrans = 0
    for t in r.traders
        t.active = true; t.surplus = 0
    end
    stale, ticks, stop = 0, 0, "turn_limit"
    order = Vector{Int}(undef, length(r.traders))
    for tt in 0:(TURNS - 1)
        before = r.ntrans
        for k in eachindex(order)
            order[k] = k - 1
        end
        shuffle!(r.model_rng, order)
        e = begin_event!(r)
        print(io, "{\"e\":", e, ",\"k\":\"turn\",\"order\":[", join(order, ','), "],\"p\":", p, ",\"t\":", tt, "}")
        hit_cap = false
        for (slot0, aid) in enumerate(order)
            observed_step!(r, r.traders[aid + 1], p, tt, slot0 - 1)
            if r.Q != NONE && r.ntrans >= r.Q
                hit_cap = true
                break
            end
        end
        ticks += 1
        if hit_cap
            stop = "capacity"
            break
        end
        if r.ntrans == before
            stale += 1
            if stale >= QUIESCENCE && r.bid_price == NONE && r.ask_price == NONE
                stop = "quiet"
                break
            end
        else
            stale = 0
        end
    end
    prebk = IOBuffer(); jbook(prebk, r); pre = String(take!(prebk))
    expired = Int[]
    r.bid_qid != NONE && push!(expired, r.bid_qid)
    r.ask_qid != NONE && push!(expired, r.ask_qid)
    r.bid_qid = NONE; r.ask_qid = NONE
    r.bid_price = NONE; r.ask_price = NONE; r.bid_owner = NONE; r.ask_owner = NONE
    if r.arm.policy == P_GD
        for q in expired
            gd_resolve!(r, q, false)
        end
    end
    for t in r.traders
        f = r.fills[t.aid + 1]
        if f != NONE && t.active
            settle!(t, f)
            e = begin_event!(r)
            print(io, "{\"a\":", t.aid, ",\"e\":", e, ",\"k\":\"book\",\"p\":", p, ",\"price\":", f,
                  ",\"s\":null,\"t\":null,\"when\":\"end\"}")
        end
    end
    e = begin_event!(r)
    print(io, "{\"bk\":", pre, ",\"e\":", e, ",\"expired\":[", join(expired, ','), "],\"k\":\"pend\",\"p\":", p,
          ",\"stop\":\"", stop, "\",\"ticks\":", ticks, ",\"trades\":", r.ntrans, "}")
    for t in r.traders
        r.wealth[t.aid + 1] += t.surplus
    end
end

"""Run one v15 market. Returns (start_prefix_fn, body, n_events): the stream text is
`"[" * start_text(code) * body`, where body holds events 1.. each preceded by ',' and the closing ']'."""
function run_v15(world::String, arm::String, Q::Int, seed::Integer, grid_step::Int)
    r = Run(world, arm, Q, seed, grid_step)
    for p in 0:(PERIODS - 1)
        run_period!(r, p)
    end
    e = begin_event!(r)
    print(r.out, "{\"e\":", e, ",\"k\":\"end\",\"wealth\":[", join(r.wealth, ','), "]}]")
    return r, String(take!(r.out)), r.nevents
end

# Spec anchor: docs/specs/cda-v15.spec.md §8 (trace hash: SHA-256 of the UTF-8 text; canonical vs recorded-identity hash).
function stream_hash(start::String, body::Vector{UInt8})
    # Hash plain byte vectors: SHA.update! on a CodeUnits view is pathologically slow (per-block aliasing checks).
    ctx = SHA.SHA256_CTX()
    SHA.update!(ctx, UInt8['['])
    SHA.update!(ctx, Vector{UInt8}(start))
    SHA.update!(ctx, body)
    return bytes2hex(SHA.digest!(ctx))
end

"(canonical_sha, recorded_sha, n_events) for one run; `code` is the recorded identity's canonical JSON text."
function hashes(world::String, arm::String, Q::Int, seed::Integer, grid_step::Int, code::String)
    r, body_s, n = run_v15(world, arm, Q, seed, grid_step)
    body = Vector{UInt8}(body_s)
    return stream_hash(start_text(r, world, seed, "null"), body),
           stream_hash(start_text(r, world, seed, code), body), n
end

"The full canonical stream text (start.code = null), for debugging against baseagent.markets.cda.v15.run."
function canonical_text(world::String, arm::String, Q::Int, seed::Integer, grid_step::Int)
    r, body, n = run_v15(world, arm, Q, seed, grid_step)
    return "[" * start_text(r, world, seed, "null") * body
end
