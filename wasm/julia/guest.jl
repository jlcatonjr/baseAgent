# wasm/julia/guest.jl — the Julia augmented-agent `step` as a WasmGC guest (Route J1b).
#
# SCOPE (read wasm/julia/FEASIBILITY.md first). This is NOT a Component-Model / Route-W guest — it is
# a separate Julia-WasmGC track. WebAssemblyCompiler.jl emits WasmGC (no linear memory), which the
# linear-memory Canonical ABI cannot bind, so this guest runs under a JS host (`run-julia.mjs`), not
# the frozen Phase-0 component harness. Confinement is the wasm sandbox + the trusted JS host shim
# (authority = the imports the host wires in); it has no Component-Model Layer-B ceiling.
#
# Same generic confined actuator as wasm/rust/src/lib.rs & wasm/ccpp/src/guest.c, over BYTES
# (`Vector{UInt8}`; the Julia `String` type does not compile under WAC, byte logic does). Action
# protocol: "m X Y" move · "b P" bid · "a P" ask · "y N" bench · "d" die · else stay. Fail-closed:
# an empty/refused answer -> stay.
#
# NB (WAC relooper limit): the parse logic is factored into small standalone helpers — WAC's relooper
# rejects a single function with many inline loops + a long branch chain (KeyError in compile_block),
# but compiles each simple helper and a branch-only `step` fine.
using WebAssemblyCompiler

# ── host imports (the guest's entire authority) ──────────────────────────────────────────────────
_here_x() = @jscall("here_x", Int32, Tuple{})
_here_y() = @jscall("here_y", Int32, Tuple{})
_ask(p::Vector{UInt8}) = @jscall("ask", Vector{UInt8}, Tuple{Vector{UInt8}}, p)   # MEDIATED
_move_to(x::Int32, y::Int32) = @jscall("move_to", Nothing, Tuple{Int32,Int32}, x, y)
_post_bid(p::Float64) = @jscall("post_bid", Nothing, Tuple{Float64}, p)
_post_ask(p::Float64) = @jscall("post_ask", Nothing, Tuple{Float64}, p)

# ── exported helpers so the JS host can BUILD an answer byte-array (JS can't make a WasmGC array) ──
alloc_bytes(n::Int32) = Vector{UInt8}(undef, n)
function set_byte!(v::Vector{UInt8}, i::Int32, b::UInt8)
    @inbounds v[i + Int32(1)] = b
    return nothing
end

# ── parse helpers (each a simple standalone CFG; the shapes proven to compile earlier) ────────────
function first_action_byte(v::Vector{UInt8})
    i = 1; n = length(v)
    while i <= n && v[i] == 0x20
        i += 1
    end
    return i <= n ? v[i] : 0x73          # 's' if all space/empty
end
function parse_first_int(v::Vector{UInt8})
    i = 1; n = length(v); val = 0
    while i <= n && !(0x30 <= v[i] <= 0x39); i += 1; end
    while i <= n && 0x30 <= v[i] <= 0x39; val = val * 10 + Int(v[i] - 0x30); i += 1; end
    return val
end
function parse_second_int(v::Vector{UInt8})
    i = 1; n = length(v)
    while i <= n && !(0x30 <= v[i] <= 0x39); i += 1; end   # to 1st digit
    while i <= n && 0x30 <= v[i] <= 0x39; i += 1; end       # past 1st run
    while i <= n && !(0x30 <= v[i] <= 0x39); i += 1; end    # to 2nd digit
    val = 0
    while i <= n && 0x30 <= v[i] <= 0x39; val = val * 10 + Int(v[i] - 0x30); i += 1; end
    return val
end
# "y N" benchmark cap. N comes from the untrusted reply, so every guest (C, C++, Rust, Endo.js, Python, Julia)
# runs at most Y_MAX_ITERS iterations: 50x the benchmark's W = 20,000 (wasm/bench/bench-compute.mjs), so the
# benchmark is unchanged. A liveness bound; tests/test_guest_y_cap.py checks that the guests agree.
const Y_MAX_ITERS = 1_000_000

# NB: the other guests' `y N` sink is a 32-bit integer-mix loop; WAC rejects that u32 bit-mix
# (`Unsupported trunc_int (UInt8, Int32)`), so the Julia guest uses a Float64-accumulate loop of the
# same iteration count — a documented deviation (it is a compute sink for parity, not agent logic).
function bench(iters::Int)
    h = 0.0
    k = 0
    while k < iters
        h += 1.000001
        k += 1
    end
    return h
end

# ── the confined actuator: branches + calls only (no inline loops) ────────────────────────────────
function step()::Int32
    hx = _here_x(); hy = _here_y()          # POLA locale read
    prompt = UInt8[0x61, 0x63, 0x74]        # "act" — deterministic mock backend; content unused
    ans = _ask(prompt)                      # MEDIATED: the only path to the model
    c = first_action_byte(ans)
    if c == 0x6d                            # 'm' move
        _move_to(Int32(parse_first_int(ans)), Int32(parse_second_int(ans)))
        return Int32(1)
    elseif c == 0x62                        # 'b' bid
        _post_bid(Float64(parse_first_int(ans)))
        return Int32(1)
    elseif c == 0x61                        # 'a' ask
        _post_ask(Float64(parse_first_int(ans)))
        return Int32(1)
    elseif c == 0x79                        # 'y' benchmark (compute sink; Float64 loop, see bench())
        _post_bid(bench(min(parse_first_int(ans), Y_MAX_ITERS)))   # cap N at Y_MAX_ITERS (see its declaration)
        return Int32(1)
    elseif c == 0x64                        # 'd' die
        return Int32(0)
    else                                    # 's' / unknown / empty -> stay (fail-closed)
        return Int32(1)
    end
end

compile(
    (step,),
    (alloc_bytes, Int32),
    (set_byte!, Vector{UInt8}, Int32, UInt8);
    filepath = "guest.wasm",
    optimize = false,   # optimize=true trips a Binaryen LocalCSE assertion on this module
)
