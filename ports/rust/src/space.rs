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
//! (This is even stricter than the Python `LocaleView.neighbours()`, which returns agent objects; it
//! is the narrowing the WIT contract asks for, made structural here.)

use std::cell::RefCell;
use std::collections::HashMap;
use std::rc::Rc;

use crate::capability::Capability;

/// A cell coordinate. WIT `cell { x: u32, y: u32 }`; stored as i64 for wrap arithmetic.
pub type Cell = (i64, i64);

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

    pub fn place(&mut self, id: usize, tag: u32, cell: Cell) {
        assert!(!self.occupant.contains_key(&cell), "cell {cell:?} already occupied");
        self.occupant.insert(cell, Occupant { id, tag });
        self.pos.insert(id, cell);
    }

    pub fn move_agent(&mut self, id: usize, cell: Cell) {
        let old = self.pos[&id];
        if cell != old {
            assert!(!self.occupant.contains_key(&cell), "cell {cell:?} already occupied");
        }
        let occ = self.occupant.remove(&old).expect("mover was not placed");
        self.occupant.insert(cell, occ);
        self.pos.insert(id, cell);
    }

    pub fn remove(&mut self, id: usize) {
        let cell = self.pos.remove(&id).expect("removing an unplaced agent");
        self.occupant.remove(&cell);
    }

    pub fn position_of(&self, id: usize) -> Cell {
        self.pos[&id]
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

    /// Same-kind fraction the owner would see AT an arbitrary `cell` (the option value the rich augmented
    /// prompt lists; mirrors the WASM host's fracAt and ports/c/schelling.c::frac_at). Uses this locale's
    /// census radius + own tag. Empty neighbourhood → 1.0 (content), matching the host convention.
    pub fn frac_at(&self, cell: Cell) -> f64 {
        let g = self.grid.borrow();
        let (same, other) = g.census_at(cell, self.own_tag, self.radius, self.moore);
        let total = same + other;
        if total == 0 { 1.0 } else { same as f64 / total as f64 }
    }

    /// WIT `move-to`. Requires `&mut self`: relocating mutates shared world state, so the borrow
    /// checker serializes it through this single owner (the endowment discipline, mechanically).
    pub fn move_to(&mut self, cell: Cell) {
        self.grid.borrow_mut().move_agent(self.id, cell);
    }
}
