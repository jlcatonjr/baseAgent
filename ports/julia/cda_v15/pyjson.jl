# Python-compatible text: float `repr` (shortest round-trip digits, CPython's notation rules) and a
# minimal JSON reader (enough for docs/specs/rng/rng-vectors.json; stdlib only, no package registry).

"""
    pyrepr(x::Float64) -> String

CPython's `repr(float)`: the shortest digit string that round-trips (Julia's `string` gives the same
digits, by Ryu), laid out as Python does: plain decimal when 1e-4 <= |x| < 1e16, always with a
fractional part; otherwise `d[.ddd]e±XX` with at least two exponent digits. `-0.0` stays `-0.0`.
"""
function pyrepr(x::Float64)::String
    isnan(x) && return "NaN"
    isinf(x) && return x > 0 ? "Infinity" : "-Infinity"
    s = string(x)                                   # e.g. "0.25", "1.0e-5", "1.2345e16", "-0.0"
    neg = startswith(s, '-')
    neg && (s = s[2:end])
    mant, ex = occursin('e', s) ? (split(s, 'e')[1], parse(Int, split(s, 'e')[2])) : (s, 0)
    ip, fp = occursin('.', mant) ? (split(mant, '.')[1], split(mant, '.')[2]) : (mant, "")
    digits = ip * fp
    decpt = length(ip) + ex                         # value = 0.<digits> × 10^decpt
    # strip leading zeros
    nz = findfirst(c -> c != '0', digits)
    if nz === nothing
        return neg ? "-0.0" : "0.0"
    end
    decpt -= nz - 1
    digits = digits[nz:end]
    digits = rstrip(digits, '0')
    nd = length(digits)
    sign = neg ? "-" : ""
    if -4 < decpt <= 16
        if decpt <= 0
            return sign * "0." * "0"^(-decpt) * digits
        elseif decpt >= nd
            return sign * digits * "0"^(decpt - nd) * ".0"
        else
            return sign * digits[1:decpt] * "." * digits[decpt+1:end]
        end
    end
    e = decpt - 1
    m = nd == 1 ? digits : digits[1:1] * "." * digits[2:end]
    es = string(abs(e))
    length(es) < 2 && (es = "0" * es)
    return sign * m * "e" * (e < 0 ? "-" : "+") * es
end

# ---------------------------------------------------------------- minimal JSON reader
mutable struct JReader
    s::String
    i::Int
end

function jskip!(r::JReader)
    while r.i <= ncodeunits(r.s) && r.s[r.i] in (' ', '\n', '\r', '\t')
        r.i += 1
    end
end

function jparse(s::AbstractString)
    r = JReader(String(s), 1)
    v = jvalue!(r)
    return v
end

function jvalue!(r::JReader)
    jskip!(r)
    c = r.s[r.i]
    if c == '{'
        r.i += 1
        d = Dict{String,Any}()
        jskip!(r)
        if r.s[r.i] == '}'
            r.i += 1; return d
        end
        while true
            jskip!(r); k = jstring!(r); jskip!(r)
            r.s[r.i] == ':' || error("JSON: expected ':' at $(r.i)")
            r.i += 1
            d[k] = jvalue!(r); jskip!(r)
            if r.s[r.i] == ','
                r.i += 1
            elseif r.s[r.i] == '}'
                r.i += 1; return d
            else
                error("JSON: expected ',' or '}' at $(r.i)")
            end
        end
    elseif c == '['
        r.i += 1
        a = Any[]
        jskip!(r)
        if r.s[r.i] == ']'
            r.i += 1; return a
        end
        while true
            push!(a, jvalue!(r)); jskip!(r)
            if r.s[r.i] == ','
                r.i += 1
            elseif r.s[r.i] == ']'
                r.i += 1; return a
            else
                error("JSON: expected ',' or ']' at $(r.i)")
            end
        end
    elseif c == '"'
        return jstring!(r)
    elseif startswith(SubString(r.s, r.i), "true")
        r.i += 4; return true
    elseif startswith(SubString(r.s, r.i), "false")
        r.i += 5; return false
    elseif startswith(SubString(r.s, r.i), "null")
        r.i += 4; return nothing
    else
        j = r.i
        while r.i <= ncodeunits(r.s) && (r.s[r.i] in "+-.eE" || isdigit(r.s[r.i]))
            r.i += 1
        end
        t = r.s[j:r.i-1]
        return occursin(r"[.eE]", t) ? parse(Float64, t) : parse(BigInt, t)
    end
end

function jstring!(r::JReader)
    r.s[r.i] == '"' || error("JSON: expected string at $(r.i)")
    r.i += 1
    io = IOBuffer()
    while true
        c = r.s[r.i]
        if c == '"'
            r.i += 1; break
        elseif c == '\\'
            e = r.s[r.i+1]
            if e == 'u'
                cp = parse(UInt16, r.s[r.i+2:r.i+5]; base=16)
                r.i += 6
                if 0xd800 <= cp <= 0xdbff && r.s[r.i] == '\\' && r.s[r.i+1] == 'u'
                    lo = parse(UInt16, r.s[r.i+2:r.i+5]; base=16)
                    r.i += 6
                    print(io, Char(0x10000 + ((UInt32(cp) - 0xd800) << 10) + (UInt32(lo) - 0xdc00)))
                else
                    print(io, Char(cp))
                end
                continue
            end
            print(io, e == 'n' ? '\n' : e == 't' ? '\t' : e == 'r' ? '\r' : e == 'b' ? '\b' : e == 'f' ? '\f' : e)
            r.i += 2
        else
            print(io, c)
            r.i = nextind(r.s, r.i)
        end
    end
    return String(take!(io))
end
