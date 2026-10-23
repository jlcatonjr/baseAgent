# Reach bounds (KF-01) and opt-in neighbour facets for the Julia port (since 1.1).
#
#   julia --project=ports/julia ports/julia/test/reach_facets.jl
#
# Exits non-zero on any failure. Driven from tests/test_port_reach_julia.py (skipped when julia is
# absent). Each refusal is checked to leave state unchanged.

using Test
using Logging

module Core1
include(joinpath(@__DIR__, "..", "src", "BaseAgent.jl"))
end
const BA = Core1.BaseAgent
using .Core1.BaseAgent

mutable struct TA <: Agent
    aid::Int
    endowment::Endowment
    kind::Int
    tag::String
    pair::Tuple{Int,Float64}
    ref::Vector{Int}
    _secret::Int
end
TA(aid, kind) = TA(aid, NO_ENDOWMENT, kind, "t$aid", (aid, 0.5), [aid], 99)

# The model files run main() only as a program, so including them in a module is side-effect free.
module SchellingM
include(joinpath(@__DIR__, "..", "models", "schelling.jl"))
end
module SugarM
include(joinpath(@__DIR__, "..", "models", "sugarscape.jl"))
end
module DgaM
include(joinpath(@__DIR__, "..", "models", "dga.jl"))
end

@testset "reach + facets (Julia port)" begin

@testset "mint" begin
    g = Grid(10, 10)
    a = TA(1, 0); place!(g, a, (5, 5))
    @test_throws ArgumentError locale_for(g, a; radius = -1)
    @test_throws ArgumentError locale_for(g, a; radius = 1, move_radius = -1)
    lv = locale_for(g, a; radius = 2)
    @test lv.move_radius == 2                       # default = radius
    @test locale_for(g, a; radius = 1, move_radius = 3).move_radius == 3
end

@testset "perception capped at radius" begin
    g = Grid(10, 10)
    a = TA(1, 0); place!(g, a, (5, 5))
    b = TA(2, 1); place!(g, b, (7, 5))              # distance 2: outside radius 1
    lv = locale_for(g, a; radius = 1, move_radius = 3, expose = (:kind,))
    @test length(neighbour_cells(lv)) == 8
    @test length(neighbour_cells(lv, 1)) == 8
    @test isempty(neighbour_cells(lv, 0))
    @test_throws ArgumentError neighbour_cells(lv, 2)
    @test_throws ArgumentError neighbour_cells(lv, -1)
    @test_throws ArgumentError neighbours(lv, 2)
    @test_throws ArgumentError tally(lv, :kind, 2)
    @test isempty(neighbours(lv))
end

@testset "move options capped at max(radius, move_radius)" begin
    g = Grid(10, 10)
    a = TA(1, 0); place!(g, a, (5, 5))
    lv = locale_for(g, a; radius = 1, move_radius = 3, expose = (:kind,))
    @test length(empty_cells(lv)) == 8                       # default: perception radius
    @test length(empty_cells(lv, 3)) == 48
    @test_throws ArgumentError empty_cells(lv, 4)
    lv2 = locale_for(g, a; radius = 2, move_radius = 1, expose = (:kind,))
    @test length(empty_cells(lv2, 2)) == 24
    @test_throws ArgumentError empty_cells(lv2, 3)
end

@testset "move_to! bounds" begin
    g = Grid(10, 10)
    a = TA(1, 0); place!(g, a, (5, 5))
    b = TA(2, 1); place!(g, b, (6, 5))
    lv = locale_for(g, a; radius = 1, move_radius = 2, expose = (:kind,))
    move_to!(lv, (5, 5)); @test here(lv) == (5, 5)          # staying put
    @test_throws ArgumentError move_to!(lv, (8, 5))         # Chebyshev 3 > 2
    @test here(lv) == (5, 5) && occupant(g, (8, 5)) === nothing
    @test_throws ArgumentError move_to!(lv, (6, 5))         # occupied
    @test here(lv) == (5, 5) && occupant(g, (6, 5)) === b
    @test_throws ArgumentError move_to!(lv, ("a", 1))       # malformed
    @test_throws ArgumentError move_to!(lv, (1.0, 2.0))
    @test_throws ArgumentError move_to!(lv, (1, 2, 3))
    @test_throws ArgumentError move_to!(lv, (true, 5))
    @test here(lv) == (5, 5)
    move_to!(lv, (7, 7)); @test here(lv) == (7, 7)          # empty, Chebyshev 2: permitted
    @test occupant(g, (5, 5)) === nothing && occupant(g, (7, 7)) === a

    # torus: wrapped Chebyshev distance; raw off-grid coordinates wrap
    c = TA(3, 0); place!(g, c, (0, 0))
    lc = locale_for(g, c; radius = 1, expose = (:kind,))
    move_to!(lc, (-1, -1)); @test here(lc) == (9, 9)
    move_to!(lc, (0, 0)); @test here(lc) == (0, 0)
    @test_throws ArgumentError move_to!(lc, (8, 8))         # wrapped distance 2 > 1

    # von Neumann: Manhattan distance
    lvn = locale_for(g, c; radius = 1, moore = false, expose = (:kind,))
    @test_throws ArgumentError move_to!(lvn, (1, 1))
    move_to!(lvn, (1, 0)); @test here(lvn) == (1, 0)

    # move_radius 0: perceive, never move
    l0 = locale_for(g, c; radius = 1, move_radius = 0, expose = (:kind,))
    @test_throws ArgumentError move_to!(l0, (2, 0))
    @test here(l0) == (1, 0)
end

@testset "bounded grid: place/move validate, never wrap" begin
    g = Grid(4, 4; torus = false)
    a = TA(1, 0)
    @test_throws ArgumentError place!(g, a, (4, 0))
    @test_throws ArgumentError place!(g, a, (-1, 0))
    @test isempty(g.occ)
    place!(g, a, (0, 0))
    lv = locale_for(g, a; radius = 1, expose = (:kind,))
    @test_throws ArgumentError move_to!(lv, (-1, 0))
    @test_throws ArgumentError move_agent!(g, a, (0, 4))
    @test here(lv) == (0, 0)
    @test length(neighbour_cells(lv)) == 3                  # corner: no wrap
    gt = Grid(4, 4)                                          # torus: place wraps
    t = TA(2, 0); place!(gt, t, (5, -1)); @test position_of(gt, t) == (1, 3)
end

@testset "facets" begin
    g = Grid(10, 10)
    a = TA(1, 0); place!(g, a, (5, 5))
    b = TA(2, 1); place!(g, b, (6, 5))
    c = TA(3, 1); place!(g, c, (4, 4))
    lv = locale_for(g, a; radius = 1, expose = (:kind, :tag, :pair))
    nbs = neighbours(lv)
    @test length(nbs) == 2
    @test all(n -> n isa NamedTuple{(:aid, :kind, :tag, :pair)}, nbs)
    @test Set(n.aid for n in nbs) == Set([2, 3])
    @test only(filter(n -> n.aid == 2, nbs)) == (aid = 2, kind = 1, tag = "t2", pair = (2, 0.5))
    @test !any(n -> any(v -> v isa Agent, values(n)), nbs)  # no agent reference crosses
    b.kind = 7                                              # a snapshot, not a live view
    @test only(filter(n -> n.aid == 2, nbs)).kind == 1

    # allowlist: names and values
    @test_throws ArgumentError locale_for(g, a; expose = (:endowment,))
    @test_throws ArgumentError locale_for(g, a; expose = (:_secret,))
    @test_throws ArgumentError locale_for(g, a; expose = (:aid,))
    @test_throws ArgumentError locale_for(g, a; expose = (:kind, :kind))
    @test_throws ArgumentError locale_for(g, a; expose = "kind")
    @test_throws ArgumentError locale_for(g, a; expose = (:kind, "tag"))
    @test_throws ArgumentError neighbours(locale_for(g, a; expose = (:ref,)))     # Vector: refused
    @test_throws ArgumentError neighbours(locale_for(g, a; expose = (:nope,)))    # no such field

    # tally: counts only, exposed names only
    lt = locale_for(g, a; radius = 1, expose = (:kind,))
    b.kind = 1
    @test tally(lt, :kind) == Dict(1 => 2)
    d = TA(4, 0); place!(g, d, (5, 6))
    @test tally(lt, :kind) == Dict(0 => 1, 1 => 2)
    @test_throws ArgumentError tally(lt, :tag)
    @test_throws ArgumentError tally(locale_for(g, a; radius = 1), :kind)    # un-faceted view
    @test_throws ArgumentError tally(locale_for(g, a; expose = (:ref,)), :ref)
end

@testset "object default: deprecation warns once" begin
    g = Grid(10, 10)
    a = TA(1, 0); place!(g, a, (5, 5))
    b = TA(2, 1); place!(g, b, (6, 5))
    lv = locale_for(g, a; radius = 1)
    BA._warned_object_neighbours[] = false
    nbs = @test_logs (:warn, r"returns agent objects") neighbours(lv)
    @test only(nbs) === b                                   # unchanged behaviour: the object
    @test_logs min_level = Logging.Warn neighbours(lv)      # second call: silent
    BA._warned_object_neighbours[] = false
    @test_logs min_level = Logging.Warn neighbours(locale_for(g, a; expose = (:kind,)))   # facets: no warning
    @test_logs min_level = Logging.Warn tally(locale_for(g, a; expose = (:kind,)), :kind)
    @test BA._warned_object_neighbours[] == false
end

@testset "Schelling census (mint-time move radius, tally census)" begin
    S = SchellingM
    m = S.SchellingModel(width = 30, height = 30, seed = 1)
    a = m.agents[1]
    census = S.cap(a, :census)
    lv = census.locale
    @test lv.radius == 1 && lv.move_radius == 6 && lv.expose == (:kind,)
    same, other = S.same_other_counts(census)
    objs = [S.occupant(m.grid, c) for c in S.neighbour_cells(lv)]
    objs = filter(!isnothing, objs)
    @test same == count(o -> o.kind == a.kind, objs) && other == length(objs) - same
    h = S.here(lv)
    empties = S.empty_cells(census)
    @test !isempty(empties) && all(c -> S.within(m.grid, h, c, 6), empties)
    far = S.grid_cell(m.grid, (h[1] + 7, h[2]))
    @test_throws ArgumentError S.frac_at(census, far)
    if S.occupant(m.grid, far) === nothing
        @test_throws ArgumentError S.move_to!(census, far)
    end
    occ = first(c for c in S.neighbour_cells(lv) if S.occupant(m.grid, c) !== nothing)
    @test_throws ArgumentError S.move_to!(census, occ)
    @test S.here(lv) == h
    S.move_to!(census, empties[1]); @test S.here(lv) == empties[1]
end

@testset "Sugarscape view: N/S/E/W rays within vision" begin
    U = SugarM
    m = U.SugarscapeModel(n = 30, width = 50, height = 50, seed = 1)
    a = m.agents[1]
    v = U.cap(a, :sugar)
    h = U.here(v)
    W = m.grid.width
    @test_throws ArgumentError U.move_to!(v, (h[1] + 1, h[2] + 1))                 # diagonal
    @test_throws ArgumentError U.move_to!(v, (h[1] + v.vision + 1, h[2]))           # beyond vision
    @test U.here(v) == h
    ray = [c for (c, d) in U._visible_axis_cells(v) if U.occupant(m.grid, c) === nothing]
    @test !isempty(ray)
    # an occupied ray cell: move another agent onto one model-side
    b = m.agents[2]
    U.move_agent!(m.grid, b, ray[1])
    @test_throws ArgumentError U.move_to!(v, ray[1])
    @test U.here(v) == h
    ok = first(c for c in ray[2:end] if U.occupant(m.grid, c) === nothing)
    U.move_to!(v, ok); @test U.here(v) == ok
    U.move_to!(v, ok); @test U.here(v) == ok                                         # staying put
end

@testset "DGA view: its rays, bounded on --split" begin
    D = DgaM
    g = D.Grid(10, 10)
    a = D.DgaAgent(aid = 1); a.grid = g; a.x = 0; a.y = 5; a.vision = 2
    g.occ[D.gidx(10, 0, 5)] = a
    @test_throws ArgumentError D.view_move!(a, 1, 6, false)          # diagonal
    @test_throws ArgumentError D.view_move!(a, 3, 5, false)          # beyond vision
    @test_throws ArgumentError D.view_move!(a, 10, 5, false)         # off-grid raw coordinate
    @test_throws ArgumentError D.view_move!(a, 9, 5, true)           # wrap ray refused on a bounded map
    b = D.DgaAgent(aid = 2); g.occ[D.gidx(10, 2, 5)] = b
    @test_throws ArgumentError D.view_move!(a, 2, 5, false)          # occupied
    @test (a.x, a.y) == (0, 5) && g.occ[D.gidx(10, 0, 5)] === a && count(!isnothing, g.occ) == 2
    D.view_move!(a, 0, 5, true); @test (a.x, a.y) == (0, 5)          # staying put
    D.view_move!(a, 9, 5, false); @test (a.x, a.y) == (9, 5)         # torus wrap ray permitted
    @test g.occ[D.gidx(10, 0, 5)] === nothing && g.occ[D.gidx(10, 9, 5)] === a
    D.view_move!(a, 9, 3, true); @test (a.x, a.y) == (9, 3)          # bounded in-grid ray permitted
end

end
