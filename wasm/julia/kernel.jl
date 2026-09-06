# wasm/julia/kernel.jl — Julia numeric kernel(s) that WebAssemblyCompiler.jl lowers to core wasm
# (Route J1-numeric). Kept to the numeric surface for the *achieved* component. NOTE (corrected
# 2026-09-06): the agent's decision/actuation logic is NOT inexpressible in Julia-wasm — the Julia
# `String` TYPE fails to compile, but the same parsing/dispatch/reply logic DOES compile over
# `Vector{UInt8}`, and WAC emits host-import calls (compiled, not run) (FEASIBILITY §2a). The real blocker to a full
# `augmented-agent` guest is the missing Component-Model ABI shim (resources + Canonical-ABI strings),
# not the logic — see FEASIBILITY §4 (Route J1-agent / J1b).
#
# Reproduce (see BUILD.md for the full env, incl. the sandbox TLS/git workaround):
#   using WebAssemblyCompiler
#   include("kernel.jl")
#   compile((bench, Int);  filepath="bench.wasm",  optimize=true)
#   compile((poly,  Float64); filepath="poly.wasm", optimize=true)

"""A trivial type-stable polynomial — the smoke test. Compiles to `x*x + (x+x) + 1.0`."""
poly(x) = x * x + 2.0 * x + 1.0

"""The ABM `y N` benchmark hot-loop as a Julia numeric kernel: N iterations of a float accumulate.
This is the SAME role the inline u32-mix loop plays in wasm/rust/src/lib.rs, wasm/ccpp/src/guest.c,
and wasm/python/guest.py — a non-elidable compute sink. It is type-stable (Int -> Float64), no GC,
no tasks, no strings, so WebAssemblyCompiler lowers it to core wasm. Kept in Float64 (WAC's strongest
numeric surface); a u32-mix parity port is possible. This is the kernel used for the *achieved*
numeric component (J1-numeric); the agent's own logic is separately expressible over `Vector{UInt8}`
(see the boundary note below and FEASIBILITY §2a) — it is not shown here only because this file backs
the numeric artifact, not because it cannot compile."""
function bench(n::Int)
    h = 0.0
    for i in 1:n
        h = h + Float64(i) * 1.000001
    end
    return h
end

# ── DOCUMENTED BOUNDARY (the empirical ceiling marker) ───────────────────────────────────────────
# The Julia `String` TYPE does not compile — it fails with `KeyError` at compile time
# (Julia 1.10.5 / WAC @ MqjfR):
#
#     strlen(s::String) = length(s)
#     compile((strlen, String); filepath="str.wasm")   # ERROR — the String type is unsupported
#
# BUT the same text handling over BYTES compiles fine (FEASIBILITY §2a):
#
#     parse_first_int(b::Vector{UInt8}) = ...    # ✅ compiles — the agent's integer parse
#     action_code(b::Vector{UInt8})     = ...    # ✅ compiles — the action dispatch
#     make_action(x::Int)::Vector{UInt8}         # ✅ compiles — building a byte reply
#     host_double(x) = @jscall("host_double", Float64, Tuple{Float64}, x)   # ✅ emits a wasm import
#
# So this reproduces doc 09 §2.3's restricted-subset boundary for the String *type* only — NOT for the
# agent's logic (expressible over Vector{UInt8}) and NOT §2.4's performance argument (unmeasured). The
# remaining wall to a full augmented-agent guest is the Component-Model ABI shim (FEASIBILITY §4).
