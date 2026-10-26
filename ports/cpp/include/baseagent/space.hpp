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
#include <algorithm>
#include <cstdlib>
#include <memory>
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

  /// `cell` as a stored coordinate: wrapped on a torus; throws `std::out_of_range` off a bounded grid.
  /// (Since 1.1, KF-01: every cell the grid stores is validated.)
  Cell cell(const Cell& c) const {
    auto w = wrap(c.x, c.y);
    if (!w) BA_INVARIANT_FAIL(std::out_of_range, "cell is off the bounded grid");
    return *w;
  }

  /// Throws `std::out_of_range` (off a bounded grid) or `std::invalid_argument` (occupied); the grid
  /// is unchanged on a refusal.
  void place(Agent* agent, const Cell& at, int tag = 0) {
    Cell cell = this->cell(at);
    if (occupant(cell) != nullptr) BA_INVARIANT_FAIL(std::invalid_argument, "cell already occupied");
    occupant_[cell_key(cell)] = agent;
    tag_[cell_key(cell)] = tag;
    pos_[agent] = cell;
  }

  /// Throws `std::out_of_range` (off a bounded grid) or `std::invalid_argument` (occupied); the grid
  /// is unchanged on a refusal.
  void move(Agent* agent, const Cell& to) {
    Cell cell = this->cell(to);
    Cell old = pos_.at(agent);
    if (!(cell == old) && occupant(cell) != nullptr) {
      BA_INVARIANT_FAIL(std::invalid_argument, "cell already occupied");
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

  /// The per-axis distance (|dx|, |dy|) between stored cells `a` and `b`, the short way round on a torus.
  std::pair<int, int> offset(const Cell& a, const Cell& b) const {
    int dx = std::abs(b.x - a.x), dy = std::abs(b.y - a.y);
    if (torus_) {
      dx = std::min(dx, width_ - dx);
      dy = std::min(dy, height_ - dy);
    }
    return {dx, dy};
  }

  /// Whether stored cell `b` lies in `neighbourhood(a, radius, moore)` or is `a`: Chebyshev distance
  /// for Moore, Manhattan for von Neumann, wrapped on a torus.
  bool within(const Cell& a, const Cell& b, int radius, bool moore = true) const {
    auto d = offset(a, b);
    return (moore ? std::max(d.first, d.second) : d.first + d.second) <= radius;
  }

  /// Mint the scoped capability an agent is endowed with for spatial interaction (a borrow).
  /// `radius` bounds what the agent perceives; `move_radius` (negative = default = `radius`; 0 =
  /// perceive but never move) bounds where it may move. Both are fixed here: the agent cannot widen
  /// them (since 1.1, KF-01).
  std::unique_ptr<LocaleView> locale_for(Agent* agent, int radius = 1, bool moore = true,
                                         int move_radius = -1);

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
///
/// Since 1.1 (KF-01) its reach is fixed at mint: perception (`neighbour_cells`, `census`) up to
/// `radius`; move options (`empty_cells`) up to max(radius, move_radius); `move_to` only to the
/// current cell or an empty cell within `move_radius` (wrapped Chebyshev for Moore, Manhattan for von
/// Neumann); `frac_at` only within `move_radius`. A wider request throws `std::out_of_range`; an
/// occupied target throws `std::invalid_argument`; nothing changes on a refusal.
class LocaleView : public Capability {
 public:
  LocaleView(Grid* grid, Agent* agent, int radius, bool moore, int move_radius = -1)
      : grid_(grid), agent_(agent), radius_(radius), moore_(moore),
        move_radius_(move_radius < 0 ? radius : move_radius) {
    if (radius < 0) BA_INVARIANT_FAIL(std::out_of_range, "radius must be non-negative");
  }

  Cell here() const { return grid_->position_of(agent_); }
  int radius() const { return radius_; }
  int move_radius() const { return move_radius_; }

  /// The cells around this agent out to `radius` (negative = default = the perception radius; the
  /// maximum is the perception radius fixed at mint).
  std::vector<Cell> neighbour_cells(int radius = -1) const {
    return grid_->neighbourhood(here(), bounded(radius, radius_), moore_);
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

  /// Empty cells out to `radius` (negative = default = the perception radius; maximum:
  /// max(radius, move_radius)), in neighbourhood order.
  std::vector<Cell> empty_cells(int radius = -1) const {
    std::vector<Cell> out;
    int r = bounded(radius, std::max(radius_, move_radius_));
    for (const Cell& c : grid_->neighbourhood(here(), r, moore_)) {
      if (grid_->occupant(c) == nullptr) out.push_back(c);
    }
    return out;
  }

  /// Same-kind fraction the owner would see AT `cell` (the option value the rich augmented prompt
  /// lists; mirrors the WASM host's fracAt and ports/c/schelling.c::frac_at). Uses this locale's
  /// census radius. Empty neighbourhood → 1.0 (content), matching the host convention. `cell` must lie
  /// within the move radius (a move option), else `std::out_of_range`.
  double frac_at(const Cell& cell, int my_tag) const {
    Cell target = grid_->cell(cell);
    if (!grid_->within(here(), target, move_radius_, moore_)) {
      BA_INVARIANT_FAIL(std::out_of_range, "frac_at: cell is outside this view's move radius");
    }
    int same = 0, other = 0;
    for (const Cell& c : grid_->neighbourhood(target, radius_, moore_)) {
      auto tag = grid_->tag_at(c);
      if (tag) { if (*tag == my_tag) ++same; else ++other; }
    }
    int t = same + other;
    return t ? static_cast<double>(same) / t : 1.0;
  }

  /// Move to `cell`: the current cell (no move) or an empty cell within the move radius. Throws
  /// `std::out_of_range` (too far, off a bounded grid) or `std::invalid_argument` (occupied); the
  /// grid is unchanged on a refusal.
  void move_to(const Cell& cell) {
    Cell h = here();
    if (cell == h) return;                                   // staying put
    Cell target = grid_->cell(cell);
    if (target == h) return;
    if (!grid_->within(h, target, move_radius_, moore_)) {
      BA_INVARIANT_FAIL(std::out_of_range, "move_to: cell is outside this view's move radius");
    }
    grid_->move(agent_, target);
  }

 private:
  /// A requested radius: negative → the perception radius (default); above `limit` → refused.
  int bounded(int requested, int limit) const {
    if (requested < 0) return radius_;
    if (requested > limit) {
      BA_INVARIANT_FAIL(std::out_of_range, "radius is outside this view's reach (fixed at mint)");
    }
    return requested;
  }

  Grid* grid_;    // BORROW — non-owning; valid only within the grid's lifetime
  Agent* agent_;  // BORROW — the one agent this locale is scoped to
  int radius_;
  bool moore_;
  int move_radius_;  // fixed at mint (default: radius_)
};

inline std::unique_ptr<LocaleView> Grid::locale_for(Agent* agent, int radius, bool moore,
                                                    int move_radius) {
  return std::make_unique<LocaleView>(this, agent, radius, moore, move_radius);
}

}  // namespace baseagent

#endif  // BASEAGENT_SPACE_HPP
