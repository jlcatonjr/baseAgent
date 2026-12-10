# Check the Julia MT19937 against every case of docs/specs/rng/rng-vectors.json.
#   julia --startup-file=no ports/julia/cda_v15/rng_check.jl [path/to/rng-vectors.json]
# Exit 0 when every result matches (integers as decimal strings; floats by float.hex AND repr).

include(joinpath(@__DIR__, "mt19937.jl"))
include(joinpath(@__DIR__, "pyjson.jl"))

"Python's float.hex for normal binary64 values (and zero)."
function pyhex(x::Float64)
    x == 0 && return signbit(x) ? "-0x0.0p+0" : "0x0.0p+0"
    u = reinterpret(UInt64, x)
    sgn = (u >> 63) != 0 ? "-" : ""
    e = Int((u >> 52) & 0x7ff)
    f = u & 0x000fffffffffffff
    e == 0 && error("subnormal not covered")
    ex = e - 1023
    return string(sgn, "0x1.", string(f; base=16, pad=13), "p", ex < 0 ? "-" : "+", abs(ex))
end

fmt(v::Float64) = Dict("hex" => pyhex(v), "repr" => pyrepr(v))
fmt(v::Integer) = string(v)

function main(path)
    V = jparse(read(path, String))
    nok, nbad = 0, 0
    cur_ok = true
    check(label, got, want) = if got == want
        nok += 1
    else
        nbad += 1; cur_ok = false; println("MISMATCH $label: got $got want $want")
    end
    cases_ok, pats_ok = 0, 0
    for c in V["cases"]
        cur_ok = true
        sd = c["seed"]
        r = sd["type"] == "int" ? PyRandom(parse(BigInt, sd["value"])) : PyRandom(sd["value"])
        for (n, op) in enumerate(c["ops"])
            o, args, want = op["op"], op["args"], op["result"]
            label = "seed=$(repr(sd["value"])) op#$n $o$(args)"
            if o == "getrandbits"
                check(label, fmt(getrandbits(r, Int(args[1]))), want)
            elseif o == "random"
                check(label, fmt(random(r)), want)
            elseif o == "randint"
                a, b = parse(BigInt, args[1]), parse(BigInt, args[2])
                v = (typemin(Int) <= a <= typemax(Int) && typemin(Int) <= b <= typemax(Int) &&
                     b - a < typemax(Int)) ? randint(r, Int(a), Int(b)) : randint(r, a, b)
                check(label, fmt(v), want)
            elseif o == "choice"
                check(label, choice(r, args[1]), want)
            elseif o == "shuffle"
                x = collect(0:parse(Int, args[1])-1)
                shuffle!(r, x)
                check(label, string.(x), want)
            else
                error("unknown op $o")
            end
        end
        cur_ok && (cases_ok += 1)
    end
    for sc in V["experiment1_pattern"]
        cur_ok = true
        ms = parse(Int, sc["model_seed"])
        m = PyRandom(ms)
        subs = Dict(aid => PyRandom(substream_seed(ms, aid)) for aid in 0:parse(Int, sc["n_traders"])-1)
        for (n, st) in enumerate(sc["steps"])
            o, args, want = st["op"], st["args"], st["result"]
            label = "pattern seed=$ms step#$n $o$(args)"
            if o == "substream"
                r = subs[parse(Int, args[1])]
                check(label, [fmt(random(r)) for _ in 1:3], want)
            elseif o == "model.shuffle"
                x = collect(0:parse(Int, sc["n_traders"])-1)
                shuffle!(m, x)
                check(label, string.(x), want)
            elseif o == "substream.randint"
                r = subs[parse(Int, args[1])]
                check(label, fmt(randint(r, parse(Int, args[2]), parse(Int, args[3]))), want)
            else
                error("unknown op $o")
            end
        end
        cur_ok && (pats_ok += 1)
    end
    nc, np = length(V["cases"]), length(V["experiment1_pattern"])
    println("cases $cases_ok/$nc, ops $nok/$(nok + nbad), patterns $pats_ok/$np")
    return (nbad == 0 && cases_ok == nc && pats_ok == np) ? 0 : 1
end

exit(main(length(ARGS) >= 1 ? ARGS[1] : joinpath(@__DIR__, "..", "..", "..", "docs", "specs", "rng", "rng-vectors.json")))
