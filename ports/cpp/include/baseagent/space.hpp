// baseagent/space.hpp — a 2D grid the MODEL owns, exposed to agents only as a scoped capability.
//
// POLA in the spatial dimension (doc 01 §3): an agent is NOT handed the whole grid (that would be
// ambient authority over every cell and every other agent). It is handed a `LocaleView` capability
// BORROWING the grid and BOUND to its own position, through which it can see its neighbourhood (as
// *counts*, not neighbour objects — the WIT `locale.census` pattern) and request moves — nothing
// else. The `Grid` stays with the model (an `own`); the `LocaleView` is a `borrow` valid only within
// the grid's lifetime.
#ifndef BASEAGENT_SPACE_HPP
#define BASEAGENT_SPACE_HPP

#include <cstdint>
#include <cstdlib>
#include <optional>
#include <stdexcept>
#include <unordered_map>
#include <utility>
#include <vector>

#include "agent.hpp"
#include "invariant.hpp"
#include "capability.hpp"

namespace baseagent {

/// A grid coordinate.
struct Cell {
  int x;
  int y;
  bool operator==(const Cell& o) const { return x == o.x && y == o.y; }
};

/// Pack a cell into a 64-bit key for hashing (grid coords are small non-negative after wrapping).
inline std::uint64_t cell_key(const Cell& c) {
  return (static_cast<std::uint64_t>(static_cast<std::uint32_t>(c.x)) << 32) |
         static_cast<std::uint32_t>(c.y);
}

class LocaleView;  // forward

/// A 2D grid of single-occupancy cells (optionally toroidal). Owned by the model, not by agents.
///
/// The model uses `place`, `move`, `remove`, and reads occupancy; it hands each agent a `LocaleView`
/// (a capability) rather than the grid. Each occupied cell also carries an integer *tag* (a public
/// categorical label, e.g. a Schelling kind) so that a locale can answer census questions by count
/// without ever exposing the neighbour objects themselves.
class Grid {
 public:
  Grid(int width, int height, bool torus = true)
      : width_(width), height_(height), torus_(torus) {}

  int width() const { return width_; }
  int height() const { return height_; }
  bool torus() const { return torus_; }

  std::optional<Cell> wrap(int x, int y) const {
    if (torus_) {
      int wx = ((x % width_) + width_) % width_;
      int wy = ((y % height_) + height_) % height_;
      return Cell{wx, wy};
    }
    if (x >= 0 && x < width_ && y >= 0 && y < height_) return Cell{x, y};
    return std::nullopt;
  }

  void place(Agent* agent, const Cell& cell, int tag = 0) {
    if (occupant(cell) != nullptr) BA_INVARIANT_FAIL(std::runtime_error, "cell already occupied");
    occupant_[cell_key(cell)] = agent;
    tag_[cell_key(cell)] = tag;
    pos_[agent] = cell;
  }

  void move(Agent* agent, const Cell& cell) {
    Cell old = pos_.at(agent);
    if (!(cell == old) && occupant(cell) != nullptr) {
      BA_INVARIANT_FAIL(std::runtime_error, "cell already occupied");
    }
    int tag = tag_.at(cell_key(old));
    occupant_.erase(cell_key(old));
    tag_.erase(cell_key(old));
    occupant_[cell_key(cell)] = agent;
    tag_[cell_key(cell)] = tag;
    pos_[agent] = cell;
  }

  void remove(Agent* agent) {
    Cell c = pos_.at(agent);
    occupant_.erase(cell_key(c));
    tag_.erase(cell_key(c));
    pos_.erase(agent);
  }

  Cell position_of(const Agent* agent) const { return pos_.at(const_cast<Agent*>(agent)); }

  Agent* occupant(const Cell& cell) const {
    auto it = occupant_.find(cell_key(cell));
    return it == occupant_.end() ? nullptr : it->second;
  }

  std::optional<int> tag_at(const Cell& cell) const {
    auto it = tag_.find(cell_key(cell));
    if (it == tag_.end()) return std::nullopt;
    return it->second;
  }

  std::vector<Cell> neighbourhood(const Cell& cell, int radius = 1, bool moore = true) const {
    std::vector<Cell> out;
    for (int dx = -radius; dx <= radius; ++dx) {
      for (int dy = -radius; dy <= radius; ++dy) {
        if (dx == 0 && dy == 0) continue;
        if (!moore && std::abs(dx) + std::abs(dy) > radius) continue;
        auto w = wrap(cell.x + dx, cell.y + dy);
        if (w) out.push_back(*w);
      }
    }
    return out;
  }

  /// Mint the scoped capability an agent is endowed with for spatial interaction (a borrow).
  std::unique_ptr<LocaleView> locale_for(Agent* agent, int radius = 1, bool moore = true);

 private:
  int width_;
  int height_;
  bool torus_;
  std::unordered_map<std::uint64_t, Agent*> occupant_;  // cell -> agent (borrow)
  std::unordered_map<std::uint64_t, int> tag_;          // cell -> categorical tag
  std::unordered_map<Agent*, Cell> pos_;                // agent -> cell
};

/// A capability: read the neighbourhood of ONE agent's position (as counts), and request a move.
///
/// Scoped to the agent it was minted for — it cannot query arbitrary cells or reach other agents'
/// objects. This is the agent's ENTIRE spatial authority. It BORROWS the grid (non-owning pointer);
/// it is valid only while the grid lives. `census` realizes the WIT `locale.census` pattern
/// (neighbour COUNTS by categorical tag, never neighbour objects) — a narrower authority than
/// handing back neighbour references.
class LocaleView : public Capability {
 public:
  LocaleView(Grid* grid, Agent* agent, int radius, bool moore)
      : grid_(grid), agent_(agent), radius_(radius), moore_(moore) {}

  Cell here() const { return grid_->position_of(agent_); }

  std::vector<Cell> neighbour_cells(int radius = -1) const {
    return grid_->neighbourhood(here(), radius < 0 ? radius_ : radius, moore_);
  }

  /// The Schelling census: over occupied neighbours, return (same, other) relative to `my_tag`.
  /// Only the two integer counts leave this method; the neighbour objects never cross to the caller.
  std::pair<int, int> census(int my_tag) const {
    int same = 0, other = 0;
    for (const Cell& c : neighbour_cells()) {
      auto tag = grid_->tag_at(c);
      if (tag) {
        if (*tag == my_tag) ++same;
        else ++other;
      }
    }
    return {same, other};
  }

  std::vector<Cell> empty_cells(int radius = -1) const {
    std::vector<Cell> out;
    for (const Cell& c : neighbour_cells(radius)) {
      if (grid_->occupant(c) == nullptr) out.push_back(c);
    }
    return out;
  }

  /// Same-kind fraction the owner would see AT an arbitrary cell `cell` (the option value the rich
  /// augmented prompt lists; mirrors the WASM host's fracAt and ports/c/schelling.c::frac_at). Uses
  /// this locale's census radius. Empty neighbourhood → 1.0 (content), matching the host convention.
  double frac_at(const Cell& cell, int my_tag) const {
    int same = 0, other = 0;
    for (const Cell& c : grid_->neighbourhood(cell, radius_, moore_)) {
      auto tag = grid_->tag_at(c);
      if (tag) { if (*tag == my_tag) ++same; else ++other; }
    }
    int t = same + other;
    return t ? static_cast<double>(same) / t : 1.0;
  }

  void move_to(const Cell& cell) { grid_->move(agent_, cell); }

 private:
  Grid* grid_;    // BORROW — non-owning; valid only within the grid's lifetime
  Agent* agent_;  // BORROW — the one agent this locale is scoped to
  int radius_;
  bool moore_;
};

inline std::unique_ptr<LocaleView> Grid::locale_for(Agent* agent, int radius, bool moore) {
  return std::make_unique<LocaleView>(this, agent, radius, moore);
}

}  // namespace baseagent

#endif  // BASEAGENT_SPACE_HPP
