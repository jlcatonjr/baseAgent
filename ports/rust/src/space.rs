//! Space — a 2D grid the MODEL owns, exposed to agents only as a scoped `Locale` capability.
//!
//! Rust counterpart of `baseagent/space.py`, realizing the WIT `locale` interface:
//!
//! ```wit
//! interface locale {
//!     record cell { x: u32, y: u32 }
//!     resource view {
//!         here: func() -> cell;
//!         census: func(tag: u32) -> tuple<u32, u32>;   // (same, other) — COUNTS, not objects
//!         empty-cells: func() -> list<cell>;
//!         resource-at: func(c: cell) -> f64;
//!         move-to: func(c: cell);
//!     }
//! }
//! ```
//!
//! POLA in the spatial dimension (doc 01 §3): an agent is NOT handed the whole grid (that would be
//! ambient authority over every cell and every other agent). It is handed a `Locale` bound to its
//! own position, through which it can see its neighbourhood and request a move — and nothing else.
//!
//! Crucially — and matching the WIT `census(tag) -> (same, other)` signature — the grid stores each
//! occupant only as a lightweight **`(id, tag)`** record, never the agent object. So `census` counts
//! neighbours by a public categorical `tag` and **the neighbour objects never cross to the agent**.
//! (This is even stricter than the Python `LocaleView.neighbours()` default, which returns agent objects (deprecated;
//! facets with `expose` since 1.1); it
//! is the narrowing the WIT contract asks for, made structural here.)

use std::cell::RefCell;
use std::collections::HashMap;
use std::rc::Rc;

use crate::capability::Capability;

/// A cell coordinate. WIT `cell { x: u32, y: u32 }`; stored as i64 for wrap arithmetic.
pub type Cell = (i64, i64);

/// Why a move (or a placement, or a `frac_at` query) was refused. Every refusal leaves the grid
/// unchanged; no refusal path panics.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum MoveRefused {
    /// The cell is on the grid but outside the capability's reach (move radius, or a model view's rays).
    OutOfReach,
    /// Another occupant holds the cell.
    Occupied,
    /// The cell is off a bounded grid (or the mover is not on the grid).
    OffGrid,
}

impl std::fmt::Display for MoveRefused {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(match self {
            MoveRefused::OutOfReach => "move refused: cell outside this capability's reach",
            MoveRefused::Occupied => "move refused: cell occupied",
            MoveRefused::OffGrid => "move refused: cell off the grid",
        })
    }
}

impl std::error::Error for MoveRefused {}

/// What the grid records at an occupied cell: a stable id + a public categorical tag. NOT the agent.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Occupant {
    pub id: usize,
    pub tag: u32,
}

/// A 2D grid of single-occupancy cells (optionally toroidal). Owned by the MODEL, never by agents.
///
/// Shared with agents only through `Rc<RefCell<Grid>>`-backed `Locale` handles (see `capability.rs`
/// residual #2 on why the sharing is interior-mutable). The model uses the full API below; an agent
/// sees only the attenuated `Locale`.
#[derive(Debug)]
pub struct Grid {
    pub width: i64,
    pub height: i64,
    pub torus: bool,
    occupant: HashMap<Cell, Occupant>,
    pos: HashMap<usize, Cell>,
}

impl Grid {
    pub fn new(width: i64, height: i64, torus: bool) -> Self {
        Grid {
            width,
            height,
            torus,
            occupant: HashMap::new(),
            pos: HashMap::new(),
        }
    }

    /// Normalize a coordinate: wrap on a torus, or return `None` if off a bounded grid.
    pub fn wrap(&self, x: i64, y: i64) -> Option<Cell> {
        if self.torus {
            Some((x.rem_euclid(self.width), y.rem_euclid(self.height)))
        } else if 0 <= x && x < self.width && 0 <= y && y < self.height {
            Some((x, y))
        } else {
            None
        }
    }

    /// Place a new occupant. The cell is validated and wrapped exactly as [`Grid::wrap`]: refused with
    /// `OffGrid` off a bounded grid and `Occupied` when taken. Never panics; nothing changes on refusal.
    pub fn place(&mut self, id: usize, tag: u32, cell: Cell) -> Result<(), MoveRefused> {
        let cell = self.wrap(cell.0, cell.1).ok_or(MoveRefused::OffGrid)?;
        if self.occupant.contains_key(&cell) {
            return Err(MoveRefused::Occupied);
        }
        self.occupant.insert(cell, Occupant { id, tag });
        self.pos.insert(id, cell);
        Ok(())
    }

    /// Relocate a placed occupant (the model's full-authority move: no reach bound here — reach is the
    /// `Locale`'s attenuation). The cell is validated and wrapped: `OffGrid` off a bounded grid (or for an
    /// id that is not on the grid), `Occupied` when another occupant holds it. Never panics; nothing
    /// changes on refusal.
    pub fn move_agent(&mut self, id: usize, cell: Cell) -> Result<(), MoveRefused> {
        let cell = self.wrap(cell.0, cell.1).ok_or(MoveRefused::OffGrid)?;
        let old = *self.pos.get(&id).ok_or(MoveRefused::OffGrid)?;
        if cell == old {
            return Ok(());
        }
        if self.occupant.contains_key(&cell) {
            return Err(MoveRefused::Occupied);
        }
        let occ = match self.occupant.remove(&old) {
            Some(o) => o,
            None => return Err(MoveRefused::OffGrid), // unreachable while `pos`/`occupant` agree
        };
        self.occupant.insert(cell, occ);
        self.pos.insert(id, cell);
        Ok(())
    }

    /// The per-axis distance `(|dx|, |dy|)` between stored cells `a` and `b`, the short way round on a
    /// torus. Mirrors `Grid.offset` in `baseagent/space.py`.
    pub fn offset(&self, a: Cell, b: Cell) -> (i64, i64) {
        let (mut dx, mut dy) = ((b.0 - a.0).abs(), (b.1 - a.1).abs());
        if self.torus {
            dx = dx.min(self.width - dx);
            dy = dy.min(self.height - dy);
        }
        (dx, dy)
    }

    /// Whether stored cell `b` lies within `radius` of `a`: wrapped Chebyshev distance for Moore,
    /// wrapped Manhattan for von Neumann. Mirrors `Grid.within` in `baseagent/space.py`.
    pub fn within(&self, a: Cell, b: Cell, radius: i64, moore: bool) -> bool {
        let (dx, dy) = self.offset(a, b);
        (if moore { dx.max(dy) } else { dx + dy }) <= radius
    }

    pub fn remove(&mut self, id: usize) {
        let cell = self.pos.remove(&id).expect("removing an unplaced agent");
        self.occupant.remove(&cell);
    }

    pub fn position_of(&self, id: usize) -> Cell {
        self.pos[&id]
    }

    /// `position_of` without the panic: `None` for an id that is not on the grid.
    pub fn try_position_of(&self, id: usize) -> Option<Cell> {
        self.pos.get(&id).copied()
    }

    pub fn occupant(&self, cell: Cell) -> Option<Occupant> {
        self.occupant.get(&cell).copied()
    }

    pub fn is_empty(&self, cell: Cell) -> bool {
        !self.occupant.contains_key(&cell)
    }

    /// Every occupied cell as `(cell, tag)` — used by the model (authority root) to build a trace
    /// frame. Deterministic order (sorted by cell) so the emitted trace is stable across runs.
    pub fn occupied(&self) -> Vec<(Cell, u32)> {
        let mut v: Vec<(Cell, u32)> =
            self.occupant.iter().map(|(&c, o)| (c, o.tag)).collect();
        v.sort_by_key(|&((x, y), _)| (x, y));
        v
    }

    /// The Moore (or von Neumann) neighbourhood of a cell out to `radius`, wrapped/clipped.
    pub fn neighbourhood(&self, cell: Cell, radius: i64, moore: bool) -> Vec<Cell> {
        let (cx, cy) = cell;
        let mut out = Vec::new();
        for dx in -radius..=radius {
            for dy in -radius..=radius {
                if dx == 0 && dy == 0 {
                    continue;
                }
                if !moore && dx.abs() + dy.abs() > radius {
                    continue;
                }
                if let Some(w) = self.wrap(cx + dx, cy + dy) {
                    out.push(w);
                }
            }
        }
        out
    }

    /// Count occupied neighbours of `cell` by tag: `(same_as own_tag, other)`. The WIT `census`.
    pub fn census_at(&self, cell: Cell, own_tag: u32, radius: i64, moore: bool) -> (u32, u32) {
        let (mut same, mut other) = (0u32, 0u32);
        for nb in self.neighbourhood(cell, radius, moore) {
            if let Some(occ) = self.occupant(nb) {
                if occ.tag == own_tag {
                    same += 1;
                } else {
                    other += 1;
                }
            }
        }
        (same, other)
    }

    /// Empty neighbour cells within `radius` (move candidates).
    pub fn empty_cells_at(&self, cell: Cell, radius: i64, moore: bool) -> Vec<Cell> {
        self.neighbourhood(cell, radius, moore)
            .into_iter()
            .filter(|&c| self.is_empty(c))
            .collect()
    }
}

/// A `Locale` capability: read ONE agent's neighbourhood + request a move — the WIT `locale.view`.
///
/// Scoped to the agent it was minted for (`id`, `own_tag`) and to fixed radii. It OWNS a shared
/// handle to the model's grid (an `Rc<RefCell<Grid>>` clone) but exposes only attenuated,
/// self-scoped authority: no way to query arbitrary cells, no way to reach another agent's locale,
/// no way to reach the `Grid` type itself. This is the agent's entire spatial authority.
#[derive(Clone)]
pub struct Locale {
    grid: Rc<RefCell<Grid>>,
    id: usize,
    own_tag: u32,
    radius: i64,
    move_radius: i64,
    moore: bool,
}

impl Capability for Locale {}

impl Locale {
    /// Minted by the model (the authority root) for one agent. `grid` is a *clone of the `Rc`* — the
    /// model keeps its own handle; authority flows down without the model losing its root.
    pub fn new(
        grid: Rc<RefCell<Grid>>,
        id: usize,
        own_tag: u32,
        radius: i64,
        move_radius: i64,
        moore: bool,
    ) -> Self {
        Locale { grid, id, own_tag, radius, move_radius, moore }
    }

    /// WIT `here`.
    pub fn here(&self) -> Cell {
        self.grid.borrow().position_of(self.id)
    }

    /// WIT `census(tag) -> (same, other)`. `tag` is bound to this locale's own tag at mint time
    /// (further attenuation — the agent cannot census against an arbitrary tag).
    pub fn census(&self) -> (u32, u32) {
        let g = self.grid.borrow();
        g.census_at(g.position_of(self.id), self.own_tag, self.radius, self.moore)
    }

    /// WIT `empty-cells` — bounded by this locale's move radius (never the whole grid; POLA-positive).
    pub fn empty_cells(&self) -> Vec<Cell> {
        let g = self.grid.borrow();
        g.empty_cells_at(g.position_of(self.id), self.move_radius, self.moore)
    }

    /// Same-kind fraction the owner would see AT `cell` (the option value the rich augmented prompt
    /// lists; mirrors the WASM host's fracAt and ports/c/schelling.c::frac_at). Uses this locale's census
    /// radius + own tag. Empty neighbourhood → 1.0 (content), matching the host convention.
    ///
    /// Bounded (since 1.1, ABM audit KF-01): only the current cell or a cell within `move_radius`
    /// (wrapped distance) may be queried — the option values of moves this locale could make, never an
    /// arbitrary cell's census. `OffGrid` off a bounded grid, `OutOfReach` beyond the move radius.
    pub fn frac_at(&self, cell: Cell) -> Result<f64, MoveRefused> {
        let g = self.grid.borrow();
        let here = g.try_position_of(self.id).ok_or(MoveRefused::OffGrid)?;
        let target = g.wrap(cell.0, cell.1).ok_or(MoveRefused::OffGrid)?;
        if !g.within(here, target, self.move_radius, self.moore) {
            return Err(MoveRefused::OutOfReach);
        }
        let (same, other) = g.census_at(target, self.own_tag, self.radius, self.moore);
        let total = same + other;
        Ok(if total == 0 { 1.0 } else { same as f64 / total as f64 })
    }

    /// WIT `move-to`. Requires `&mut self`: relocating mutates shared world state, so the borrow
    /// checker serializes it through this single owner (the endowment discipline, mechanically).
    ///
    /// Bounded (since 1.1, ABM audit KF-01; mirrors `LocaleView.move_to` in `baseagent/space.py`): the
    /// target is the current cell (`Ok`, no move) or an EMPTY cell within `move_radius` — wrapped
    /// Chebyshev distance for Moore, wrapped Manhattan otherwise. Anything else is refused with
    /// `OffGrid`, `OutOfReach` or `Occupied`; a refusal never panics and leaves the grid unchanged.
    pub fn move_to(&mut self, cell: Cell) -> Result<(), MoveRefused> {
        let mut g = self.grid.borrow_mut();
        let here = g.try_position_of(self.id).ok_or(MoveRefused::OffGrid)?;
        if cell == here {
            return Ok(()); // staying put
        }
        let target = g.wrap(cell.0, cell.1).ok_or(MoveRefused::OffGrid)?;
        if target == here {
            return Ok(());
        }
        if !g.within(here, target, self.move_radius, self.moore) {
            return Err(MoveRefused::OutOfReach);
        }
        g.move_agent(self.id, target)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A 10x10 grid (torus or bounded) with agent 0 at (5,5) and agent 1 at (6,5).
    fn setup(torus: bool, move_radius: i64, moore: bool) -> (Rc<RefCell<Grid>>, Locale) {
        let grid = Rc::new(RefCell::new(Grid::new(10, 10, torus)));
        grid.borrow_mut().place(0, 0, (5, 5)).unwrap();
        grid.borrow_mut().place(1, 1, (6, 5)).unwrap();
        let loc = Locale::new(Rc::clone(&grid), 0, 0, 1, move_radius, moore);
        (grid, loc)
    }

    #[test]
    fn move_to_current_cell_is_ok_and_no_move() {
        let (g, mut loc) = setup(true, 1, true);
        assert_eq!(loc.move_to((5, 5)), Ok(()));
        assert_eq!(loc.move_to((15, -5)), Ok(())); // wraps to (5,5) on the torus
        assert_eq!(g.borrow().position_of(0), (5, 5));
    }

    #[test]
    fn move_to_empty_cell_within_radius_moves() {
        let (g, mut loc) = setup(true, 2, true);
        assert_eq!(loc.move_to((7, 7)), Ok(())); // Chebyshev 2
        assert_eq!(g.borrow().position_of(0), (7, 7));
        assert!(g.borrow().is_empty((5, 5)));
    }

    #[test]
    fn move_to_wraps_on_torus_within_radius() {
        let grid = Rc::new(RefCell::new(Grid::new(10, 10, true)));
        grid.borrow_mut().place(0, 0, (0, 0)).unwrap();
        let mut loc = Locale::new(Rc::clone(&grid), 0, 0, 1, 1, true);
        assert_eq!(loc.move_to((-1, -1)), Ok(())); // wrapped Chebyshev 1
        assert_eq!(grid.borrow().position_of(0), (9, 9));
        assert_eq!(loc.move_to((0, 9)), Ok(())); // (9,9)->(0,9): wrapped dx 1
        assert_eq!(grid.borrow().position_of(0), (0, 9));
    }

    #[test]
    fn move_to_out_of_reach_refused() {
        let (g, mut loc) = setup(true, 1, true);
        assert_eq!(loc.move_to((7, 5)), Err(MoveRefused::OutOfReach));
        assert_eq!(loc.move_to((0, 0)), Err(MoveRefused::OutOfReach));
        assert_eq!(g.borrow().position_of(0), (5, 5));
    }

    #[test]
    fn move_to_von_neumann_uses_manhattan() {
        let (g, mut loc) = setup(true, 1, false);
        assert_eq!(loc.move_to((4, 4)), Err(MoveRefused::OutOfReach)); // Manhattan 2 > 1
        assert_eq!(loc.move_to((4, 5)), Ok(()));
        assert_eq!(g.borrow().position_of(0), (4, 5));
    }

    #[test]
    fn move_to_occupied_refused() {
        let (g, mut loc) = setup(true, 1, true);
        assert_eq!(loc.move_to((6, 5)), Err(MoveRefused::Occupied));
        assert_eq!(g.borrow().position_of(0), (5, 5));
        assert_eq!(g.borrow().position_of(1), (6, 5));
    }

    #[test]
    fn move_to_off_bounded_grid_refused() {
        let grid = Rc::new(RefCell::new(Grid::new(10, 10, false)));
        grid.borrow_mut().place(0, 0, (0, 0)).unwrap();
        let mut loc = Locale::new(Rc::clone(&grid), 0, 0, 1, 3, true);
        assert_eq!(loc.move_to((-1, 0)), Err(MoveRefused::OffGrid));
        assert_eq!(loc.move_to((i64::MIN, i64::MAX)), Err(MoveRefused::OffGrid));
        assert_eq!(grid.borrow().position_of(0), (0, 0));
    }

    #[test]
    fn move_radius_zero_never_moves() {
        let (g, mut loc) = setup(true, 0, true);
        assert_eq!(loc.move_to((4, 5)), Err(MoveRefused::OutOfReach));
        assert_eq!(loc.move_to((5, 5)), Ok(()));
        assert_eq!(g.borrow().position_of(0), (5, 5));
    }

    #[test]
    fn move_to_unplaced_mover_refused_not_panic() {
        let (g, mut loc) = setup(true, 1, true);
        g.borrow_mut().remove(0);
        assert_eq!(loc.move_to((4, 5)), Err(MoveRefused::OffGrid));
        assert_eq!(loc.frac_at((4, 5)), Err(MoveRefused::OffGrid));
    }

    #[test]
    fn frac_at_within_move_radius() {
        let (_g, loc) = setup(true, 1, true);
        // (5,4) sees (6,5) [tag 1] and (5,5) [own, tag 0] → 1 same, 1 other.
        assert_eq!(loc.frac_at((5, 4)), Ok(0.5));
        assert_eq!(loc.frac_at((5, 5)), Ok(0.0)); // here: only (6,5), tag 1
    }

    #[test]
    fn frac_at_out_of_reach_and_off_grid_refused() {
        let (_g, loc) = setup(true, 1, true);
        assert_eq!(loc.frac_at((8, 8)), Err(MoveRefused::OutOfReach));
        let grid = Rc::new(RefCell::new(Grid::new(10, 10, false)));
        grid.borrow_mut().place(0, 0, (0, 0)).unwrap();
        let b = Locale::new(Rc::clone(&grid), 0, 0, 1, 1, true);
        assert_eq!(b.frac_at((-1, 0)), Err(MoveRefused::OffGrid));
    }

    #[test]
    fn grid_place_validates_and_wraps() {
        let mut t = Grid::new(10, 10, true);
        assert_eq!(t.place(0, 0, (12, -1)), Ok(()));
        assert_eq!(t.position_of(0), (2, 9));
        assert_eq!(t.place(1, 0, (2, 9)), Err(MoveRefused::Occupied));
        let mut b = Grid::new(10, 10, false);
        assert_eq!(b.place(0, 0, (10, 0)), Err(MoveRefused::OffGrid));
        assert_eq!(b.place(0, 0, (0, -1)), Err(MoveRefused::OffGrid));
        assert!(b.occupied().is_empty());
    }

    #[test]
    fn grid_move_validates_and_wraps() {
        let mut t = Grid::new(10, 10, true);
        t.place(0, 0, (0, 0)).unwrap();
        t.place(1, 0, (1, 1)).unwrap();
        assert_eq!(t.move_agent(0, (-1, 11)), Ok(()));
        assert_eq!(t.position_of(0), (9, 1));
        assert_eq!(t.move_agent(0, (1, 1)), Err(MoveRefused::Occupied));
        assert_eq!(t.move_agent(7, (3, 3)), Err(MoveRefused::OffGrid)); // not placed
        let mut b = Grid::new(10, 10, false);
        b.place(0, 0, (0, 0)).unwrap();
        assert_eq!(b.move_agent(0, (-1, 0)), Err(MoveRefused::OffGrid));
        assert_eq!(b.position_of(0), (0, 0));
        assert_eq!(b.occupied().len(), 1);
    }
}
