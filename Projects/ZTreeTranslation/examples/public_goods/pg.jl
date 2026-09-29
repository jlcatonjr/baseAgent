#=
pg.jl: public-goods game [ZT §3.2.9] translated to the baseAgent Julia port (SPEC.md, guide §7.5).

Run (repo root):  julia Projects/ZTreeTranslation/examples/public_goods/pg.jl [replay|rule]

BUILD STATUS: NOT BUILT. Julia was not installed in the authoring session (2026-09-29). This file
follows the port's own idiom (ports/julia/models/zi_traders.jl: `include` + `using .BaseAgent` +
extending `step!`), but it has not been executed. Treat it as a specification until an operator runs
it and diffs its replay output against the Python output (03 §2).
=#
include(joinpath(@__DIR__, "..", "..", "..", "..", "ports", "julia", "src", "BaseAgent.jl"))
using .BaseAgent
import .BaseAgent: step!

const N_SUBJECTS = 8
const GROUP_SIZE = 4
const PERIODS = 10
const ENDOWMENT = 20.0
const EFFICIENCY = 1.6

# z-Tree round(x,y), ties away from zero [ZT §9.1.11]. Julia's default `round` is ties-to-even.
zt_round(x, y) = round(x / y, RoundNearestTiesAway) * y
zt_rounddown(x, y) = floor(x / y) * y
zt_roundup(x, y) = ceil(x / y) * y
# [UNSPECIFIED] sign for negative operands (01 U3); documented default: truncated (`rem`, not `mod`).
zt_mod(x, y) = rem(x, y)

# Model-owned subjects table: 1-based like z-Tree (and Julia), zero-initialized [ZT §3.2.2].
mutable struct Table
    period::Int
    group::Vector{Float64}
    contribution::Vector{Float64}
    profit::Vector{Float64}
    total_profit::Vector{Float64}
end
Table() = Table(0, zeros(N_SUBJECTS), zeros(N_SUBJECTS), zeros(N_SUBJECTS), zeros(N_SUBJECTS))

# Read-only screen view and the OK-button handle, each bound to ONE subject at mint time.
struct Screen <: Capability
    t::Table
end
screen_period(v::Screen) = v.t.period
screen_endowment(::Screen) = ENDOWMENT

struct Act <: Capability
    t::Table
    s::Int
end
function submit!(h::Act, x::Float64)::Bool
    (0.0 <= x <= ENDOWMENT && abs(x - zt_round(x, 1.0)) <= 1e-9) || return false
    h.t.contribution[h.s] = x          # only the owner's own cell
    return true
end

mutable struct Subject <: Agent
    aid::Int
    endowment::Endowment
    replay::Bool
end

function step!(a::Subject)::Bool
    screen = cap(a, :screen)
    act = cap(a, :act)
    x = a.replay ? Float64(mod(7 * a.aid + 3 * screen_period(screen), 21)) :   # RNG-free script
                   Float64(randint(cap(a, :rng), 0, Int(screen_endowment(screen))))
    submit!(act, x) || error("inadmissible input")
    return true
end

function run_period!(t::Table, subjects::Vector{Subject})
    t.period += 1
    for s in 1:N_SUBJECTS                         # period start: Group; Profit reset [ZT §3.1.6]
        t.group[s] = zt_roundup(s / GROUP_SIZE, 1.0)
        t.profit[s] = 0.0
    end
    foreach(step!, subjects)                      # Stage 1: Wait-for-all barrier
    for s in 1:N_SUBJECTS                         # Stage 2 program, record by record [ZT §3.2.2]
        sum_c = 0.0; n = 0.0
        for r in 1:N_SUBJECTS
            if t.group[r] == t.group[s]
                sum_c += t.contribution[r]; n += 1.0
            end
        end
        t.profit[s] = ENDOWMENT - t.contribution[s] + EFFICIENCY * sum_c / n
        t.total_profit[s] += t.profit[s]
    end
end

function main(policy::String)
    # explicit check, not @assert (which may be disabled at higher optimization levels)
    (zt_round(345.67, 20) == 340 && zt_round(2.5, 1) == 3 && zt_round(-2.5, 1) == -3 &&
     zt_rounddown(-3.6, 1) == -4 && zt_roundup(-3.6, 1) == -3 &&
     zt_mod(7, 3) == 1 && zt_mod(-7, 3) == -1) || (println("numerics=FAIL"); exit(1))
    println("numerics=PASS")
    replay = policy != "rule"
    t = Table()
    subjects = Subject[]
    for s in 1:N_SUBJECTS
        e = replay ? endow(screen = Screen(t), act = Act(t, s)) :
                     endow(screen = Screen(t), act = Act(t, s), rng = rng_substream(0, 1000 + s))
        push!(subjects, Subject(s, e, replay))
    end
    for _ in 1:PERIODS
        run_period!(t, subjects)
    end
    checksum = 0.0
    for s in 1:N_SUBJECTS   # explicit sequential order (SPEC); Base.sum may reorder pairwise
        checksum += t.total_profit[s]
    end
    if replay
        for s in 1:N_SUBJECTS
            # Printf is stdlib; the format matches the other ports' "%.6f"
            println("S$(s) group=$(Int(t.group[s])) TotalProfit=", _fmt6(t.total_profit[s]))
        end
        println("checksum=", _fmt6(checksum))
        println("checksum_bits=0x", string(reinterpret(UInt64, checksum), base = 16, pad = 16))
    else
        println("rule_mean_TotalProfit=", _fmt6(checksum / N_SUBJECTS))
    end
end

using Printf
_fmt6(x) = @sprintf("%.6f", x)

main(length(ARGS) > 0 ? ARGS[1] : "replay")
