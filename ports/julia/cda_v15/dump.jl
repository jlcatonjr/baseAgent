# Debug: print one run's canonical stream (start.code = null) as baseagent.markets.cda.v15.run would encode it.
#   julia --startup-file=no ports/julia/cda_v15/dump.jl world arm Q seed grid_step
include(joinpath(@__DIR__, "cda_v15.jl"))
let a = ARGS
    print(canonical_text(a[1], a[2], a[3] == "none" ? NONE : parse(Int, a[3]), parse(Int, a[4]), parse(Int, a[5])))
end
