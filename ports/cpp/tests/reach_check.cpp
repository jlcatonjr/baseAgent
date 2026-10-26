// ports/cpp/tests/reach_check.cpp — exercises every reach refusal and permitted path of the C++
// port's spatial views (KF-01, since 1.1): Grid::place/move, LocaleView, Sugarscape's SugarView and
// DGA's view_move. Prints ONE JSON line {"case": "ok" | "out_of_range" | "invalid_argument" |
// "other" | true/false, ...}; tests/test_port_reach_cpp.py compiles it and asserts each case.
//
//   clang++ -std=c++17 -O0 -I ports/cpp/include ports/cpp/tests/reach_check.cpp -o reach_check
//
// The two model translation units are included inside their own namespaces (their `main` renamed),
// so their file-local view types can be driven directly. Every standard/library header they use is
// included first, at global scope, so the include guards keep the nested includes empty.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <memory>
#include <stdexcept>
#include <string>
#include <tuple>
#include <unordered_map>
#include <utility>
#include <vector>

#include "baseagent/baseagent.hpp"
#include "baseagent/augmented.hpp"
#include "baseagent/invariant.hpp"
#include "baseagent/trace.hpp"

#define main sugarscape_main
namespace sug_tu {
#include "../src/sugarscape.cpp"
}
#undef main
#define main dga_main
namespace dga_tu {
#include "../src/dga.cpp"
}
#undef main

using baseagent::Agent;
using baseagent::Cell;
using baseagent::Grid;
using baseagent::LocaleView;

namespace {

struct Dummy : Agent {
  explicit Dummy(std::uint64_t id) : Agent(id) {}
  bool step() override { return true; }
};

template <class F>
std::string run(F f) {
  try {
    f();
    return "ok";
  } catch (const std::out_of_range&) {
    return "out_of_range";
  } catch (const std::invalid_argument&) {
    return "invalid_argument";
  } catch (...) {
    return "other";
  }
}

std::vector<std::pair<std::string, std::string>> out;
void rec(const std::string& k, const std::string& v) { out.push_back({k, "\"" + v + "\""}); }
void recb(const std::string& k, bool v) { out.push_back({k, v ? "true" : "false"}); }
bool at(const Cell& c, int x, int y) { return c.x == x && c.y == y; }

}  // namespace

int main() {
  // ---- core LocaleView, Moore, torus 10x10 --------------------------------------------------------
  {
    Grid g(10, 10, true);
    Dummy a(1), b(2);
    g.place(&a, Cell{5, 5}, 0);
    g.place(&b, Cell{6, 6}, 1);
    auto v = g.locale_for(&a, /*radius=*/1, /*moore=*/true, /*move_radius=*/3);
    recb("view_radii", v->radius() == 1 && v->move_radius() == 3);
    rec("neighbour_cells_default", run([&] { if (v->neighbour_cells().size() != 8) throw 0; }));
    rec("neighbour_cells_at_radius", run([&] { v->neighbour_cells(1); }));
    rec("neighbour_cells_wider", run([&] { v->neighbour_cells(2); }));
    rec("empty_cells_default", run([&] { if (v->empty_cells().size() != 7) throw 0; }));
    rec("empty_cells_move_radius", run([&] { if (v->empty_cells(3).size() != 47) throw 0; }));
    rec("empty_cells_wider", run([&] { v->empty_cells(4); }));
    rec("frac_at_within", run([&] { v->frac_at(Cell{8, 5}, 0); }));
    rec("frac_at_beyond", run([&] { v->frac_at(Cell{9, 5}, 0); }));
    rec("move_to_here", run([&] { v->move_to(Cell{5, 5}); }));
    rec("move_to_occupied", run([&] { v->move_to(Cell{6, 6}); }));
    recb("occupied_unchanged", at(v->here(), 5, 5) && g.occupant(Cell{6, 6}) == &b);
    rec("move_to_beyond", run([&] { v->move_to(Cell{9, 5}); }));
    recb("beyond_unchanged", at(v->here(), 5, 5) && g.occupant(Cell{9, 5}) == nullptr);
    rec("move_to_within", run([&] { v->move_to(Cell{8, 8}); }));
    recb("within_moved", at(v->here(), 8, 8) && g.occupant(Cell{5, 5}) == nullptr);
    // (11, 8) wraps to (1, 8): wrapped Chebyshev distance 3 from (8, 8) — permitted.
    rec("move_to_wrapped_within", run([&] { v->move_to(Cell{11, 8}); }));
    recb("wrapped_moved", at(v->here(), 1, 8));
    // (5, 8) is 4 away from (1, 8) either way round — refused.
    rec("move_to_wrapped_beyond", run([&] { v->move_to(Cell{5, 8}); }));
    auto d = g.locale_for(&b, 2);
    recb("move_radius_default", d->move_radius() == 2);
    auto z = g.locale_for(&b, 2, true, 0);
    rec("move_radius_zero", run([&] { z->move_to(Cell{6, 7}); }));
    rec("place_occupied", run([&] { Dummy c(3); g.place(&c, Cell{6, 6}, 0); }));
  }
  // ---- core LocaleView, von Neumann (Manhattan) ---------------------------------------------------
  {
    Grid g(10, 10, true);
    Dummy a(1);
    g.place(&a, Cell{2, 2});
    auto v = g.locale_for(&a, 1, /*moore=*/false, 2);
    rec("vn_move_diagonal_beyond", run([&] { v->move_to(Cell{4, 3}); }));
    rec("vn_move_within", run([&] { v->move_to(Cell{3, 3}); }));
  }
  // ---- bounded grid -------------------------------------------------------------------------------
  {
    Grid g(5, 5, /*torus=*/false);
    Dummy a(1), b(2);
    rec("bounded_place_off", run([&] { g.place(&a, Cell{5, 0}); }));
    rec("bounded_place_negative", run([&] { g.place(&a, Cell{-1, 0}); }));
    rec("bounded_place_on", run([&] { g.place(&a, Cell{0, 0}); }));
    rec("bounded_grid_move_off", run([&] { g.move(&a, Cell{0, -1}); }));
    recb("bounded_unchanged", at(g.position_of(&a), 0, 0));
    auto v = g.locale_for(&a, 1, true, 2);
    rec("bounded_view_move_off", run([&] { v->move_to(Cell{-1, 0}); }));
    rec("bounded_frac_off", run([&] { v->frac_at(Cell{-1, 0}, 0); }));
    rec("bounded_view_move_on", run([&] { v->move_to(Cell{2, 2}); }));
  }
  // ---- Sugarscape SugarView: N/S/E/W rays within vision (torus) -----------------------------------
  {
    Grid g(20, 20, true);
    sug_tu::SugarField field(1);
    Dummy a(1), b(2);
    g.place(&a, Cell{5, 5});
    g.place(&b, Cell{5, 7});
    sug_tu::SugarView v(&g, &field, &a, /*vision=*/3);
    rec("sug_move_here", run([&] { v.move_to(Cell{5, 5}); }));
    rec("sug_move_diagonal", run([&] { v.move_to(Cell{6, 6}); }));
    rec("sug_move_beyond", run([&] { v.move_to(Cell{9, 5}); }));
    rec("sug_move_occupied", run([&] { v.move_to(Cell{5, 7}); }));
    recb("sug_unchanged", at(v.here(), 5, 5));
    rec("sug_move_ray", run([&] { v.move_to(Cell{8, 5}); }));
    recb("sug_moved", at(v.here(), 8, 5));
    Dummy c(3);
    g.place(&c, Cell{1, 1});
    sug_tu::SugarView w(&g, &field, &c, 3);
    rec("sug_move_wrapped_ray", run([&] { w.move_to(Cell{-1, 1}); }));  // wraps to (19, 1), 2 away
    recb("sug_wrapped_moved", at(w.here(), 19, 1));
  }
  // ---- DGA view_move: rays within vision; torus wraps, --split (bounded) does not ----------------
  {
    using dga_tu::DgaAgent;
    dga_tu::Grid g{10, 10, std::vector<DgaAgent*>(100, nullptr)};
    DgaAgent a{}, b{};
    a.vision = 2; a.x = 0; a.y = 0; a.grid = &g; g.occ[0] = &a;
    b.vision = 2; b.x = 0; b.y = 1; b.grid = &g; g.occ[1 * 10 + 0] = &b;
    rec("dga_move_occupied", run([&] { dga_tu::view_move(&a, 0, 1, false); }));
    rec("dga_move_diagonal", run([&] { dga_tu::view_move(&a, 1, 1, false); }));
    rec("dga_move_beyond", run([&] { dga_tu::view_move(&a, 3, 0, false); }));
    // (0, 5) -> (-1, 5) is one step west, on a ray, and its raw index 5*10-1 is still inside occ:
    // only the off-map check refuses it (no wrap on --split). (A target such as (-1, 0) would index
    // occ[-1] were the check missing, so it is not used.)
    DgaAgent c{};
    c.vision = 2; c.x = 0; c.y = 5; c.grid = &g; g.occ[5 * 10 + 0] = &c;
    rec("dga_split_off_map", run([&] { dga_tu::view_move(&c, -1, 5, true); }));
    recb("dga_split_off_map_unchanged", c.x == 0 && c.y == 5 && g.occ[50] == &c && g.occ[49] == nullptr);
    rec("dga_split_no_wrap", run([&] { dga_tu::view_move(&a, 9, 0, true); }));
    recb("dga_unchanged", a.x == 0 && a.y == 0 && g.occ[0] == &a && g.occ[9] == nullptr);
    rec("dga_split_ray", run([&] { dga_tu::view_move(&a, 2, 0, true); }));
    recb("dga_split_moved", a.x == 2 && a.y == 0 && g.occ[2] == &a && g.occ[0] == nullptr);
    rec("dga_torus_wrapped_ray", run([&] { dga_tu::view_move(&a, 2, -2, false); }));  // (2, 8)
    recb("dga_torus_moved", a.x == 2 && a.y == 8 && g.occ[8 * 10 + 2] == &a);
  }

  std::string s = "{";
  for (std::size_t i = 0; i < out.size(); ++i) {
    if (i) s += ", ";
    s += "\"" + out[i].first + "\": " + out[i].second;
  }
  s += "}";
  std::puts(s.c_str());
  return 0;
}
