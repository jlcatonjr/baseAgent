#=
zt_array.jl: z-Tree array index round-to-nearest + clamp [ZT §3.12.5], the Julia port of `ZtArray`
and `test_array_clamp` from examples/zt_semantics.py. Standalone semantics self-test; no baseAgent
port needed. Built and run by the "semantics kernel" section of run_all.sh.

Run (repo root):  julia Projects/ZTreeTranslation/examples/semantics/zt_array.jl
=#

# z-Tree round(x,y), ties away from zero [ZT §9.1.11]. Julia's default `round` is ties-to-even.
zt_round(x, y) = round(x / y, RoundNearestTiesAway) * y

# z-Tree `array v[lo, hi, step]`: indices round to the nearest slot and clamp [ZT §3.12.5].
mutable struct ZtArray
    lo::Float64
    step::Float64
    n::Int
    v::Vector{Float64}
end
ZtArray(lo, hi, step) = ZtArray(lo, step, Int(zt_round((hi - lo) / step, 1)) + 1,
                                zeros(Int(zt_round((hi - lo) / step, 1)) + 1))  # zero-initialized

# index tie rule is [UNSPECIFIED] (01 U5); current default: zt_round ties-away-from-zero (pending P4b).
# 0-based z-Tree slot clamped to [0, n-1], then mapped to Julia's 1-based storage.
function _slot(a::ZtArray, idx)
    k = Int(zt_round((idx - a.lo) / a.step, 1))
    clamp(k, 0, a.n - 1) + 1
end
Base.getindex(a::ZtArray, idx) = a.v[_slot(a, idx)]
Base.setindex!(a::ZtArray, val, idx) = (a.v[_slot(a, idx)] = val)

function main()
    # [ZT §3.12.5, 01 §5.2-5.3, 02 §4.4]: array p[10,20,5]; p[30]=3 lands in p[20]; p[10]+p[20] == 4.
    p = ZtArray(10, 20, 5)
    p[10] = 1; p[15] = 5; p[20] = 2
    p[30] = 3   # write above hi clamps to the top slot p[20]
    ok = p[20] == 3.0 && p[10] + p[20] == 4.0
    if !ok
        println("zt_array julia   FAIL test_array_clamp")
        exit(1)
    end
    println("zt_array julia   PASS test_array_clamp")
end

main()
