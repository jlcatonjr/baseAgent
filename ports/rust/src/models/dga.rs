//! dga.rs — the two-good Sugarscape-with-exchange DISTRIBUTED GENETIC ALGORITHM (DGA) on the Rust
//! baseAgent core. A FAITHFUL TRANSLATION of the verified systems-language reference `ports/c/dga.c`
//! (which is itself verbatim from models/sugarscape_agents.py + models/sugarscape.py — Epstein &
//! Axtell 1996 ch.4 "Sugar and Spice"; Johnson, Caton, Miljkovic & Rayamajhee, *The Market Algorithm
//! as Distributed Genetic Algorithm*).
//!
//! This port mirrors `ports/c/dga.c` line-for-line in economics, step order, RNG substream STRUCTURE,
//! packing, and the 13-metric set. It is a translation, not a reinterpretation: where C and Python
//! agree, this agrees; nothing is "improved". The only deliberate departures are Rust idiom forced by
//! the borrow checker (documented inline), and RNG values (SplitMix64 keyed the same way, so a run is
//! NOT bit-exact vs C/Python — only the emergent bands match; fidelity rests on the `--selftest`
//! deterministic primitives, which are RNG-free and MUST match Python exactly).
//!
//! CANONICAL CONFIG (plan tmp/by-week/2026-W37/dga-all-languages.plan.md, DA1/DA9): exchange +
//! reproduction + herding, decisions="rule", breeds="evolve". decisions="rule" ⇒ every reservation
//! markup stays 1.0. BREED is GA-DETERMINED (mirrors Python breeds="evolve"): the gen-0 population is
//! seeded MIXED (per-agent Bernoulli 0.5), breed flips at each birth (breed_mutation forced on) via a
//! gated mutate_boolean, and market-exit selection prunes the unfit breed — so which strategy type
//! persists is decided by the distributed GA, not hardcoded. Both breeds carry the full genome
//! (Optimizers hold gamma/delta latently); the Optimizer valuation is exercised in the live run as
//! well as the deterministic self-test.
//!
//! Borrow-checker translation notes (vs the C pointer model):
//!   - C keeps a growable population of heap pointers and an occupancy grid of pointers. Rust cannot
//!     alias like that in safe code, so agents live in a `Vec<DgaAgent>` that is NEVER compacted
//!     (dead agents become tombstones, `alive=false`); the occupancy grid stores stable Vec INDICES
//!     (`i64`, -1 = empty). Reap clears occ only for the just-dead (`occ[cell] == self`), so a
//!     tombstone's stale coords can never wipe a live cell. This is behaviourally identical to C's
//!     free+compact — the same live set, the same iteration order, the same next_aid assignment.
//!   - `trade_pair` mutates BOTH agents. Rust forbids two `&mut` into one `Vec`, so a trade copies the
//!     two agents' trade-relevant state into a `Side` value, runs the settlement on the copies, then
//!     writes back the two mutated fields — exactly what the self-test already does with standalone
//!     structs.
//!
//! Two modes:
//!   dga [--split] [--basic] [output_path]
//!                       emit a run (n=250, or 2000 under --split; 50x50, seed 42, 100 steps) as
//!                       baseagent-trace/v1 → output_path. The flags select the 2x2 breed×landscape
//!                       matrix {peaks,split} × {evolve,basic} (mirrors Python breeds="evolve"/"basic"):
//!                       --split cuts the map into the supply-chain landscape; --basic seeds and keeps
//!                       every agent the Basic breed (no GA breed evolution). Flags combine in any order.
//!                       Default path viz/samples/rust-dga + (--split → -split) + (--basic → -basic) +
//!                       .trace.json. The DEFAULT (no flags = evolve, peaks) and the --split (evolve,
//!                       split) traces are BYTE-IDENTICAL to before: --basic is additive and gated, and
//!                       never perturbs the evolve draw path. The path is resolved from argv (DA5: the
//!                       driver passes an absolute path — no dependence on cwd).
//!   dga --selftest      print the deterministic primitive values as JSON (RNG-free), for the driver.

use std::fs;
use std::io::Write;
use std::time::Instant;

use crate::space::MoveRefused;
use crate::trace::Frame;
use crate::{Rng, Trace};

// substream namespaces so genome / movement / herd keys never collide (RNG differs from Python; only
// within-run independence + the key STRUCTURE matter). Mirrors dga.c GENOME_NS / HERD_NS.
const GENOME_NS: u64 = 0x4000_0000_0000_0000;
const HERD_NS: u64 = 0x2000_0000_0000_0000;

const THETA_MIN: f64 = 1.25;
const THETA_MAX: f64 = 5.0;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Breed {
    Optimizer,
    Basic,
}

// =================================================================================================
// Distributed-GA operator library (VERBATIM from models/sugarscape_genetics.py, via dga.c).
// `rng.random()` is next_f64 (uniform [0,1)); `rng.randint(a,b)` INCLUSIVE is randint.
// =================================================================================================
fn mutate_continuous(value: f64, r: f64, rng: &mut Rng) -> f64 {
    if r <= 0.0 || value <= 0.0 {
        return value;
    }
    if rng.next_f64() < r {
        let phi = if rng.next_f64() < 0.5 { 1.0 } else { -1.0 };
        return value * (1.0 + r).powf(phi);
    }
    value
}
fn mutate_boolean(value: bool, r: f64, rng: &mut Rng) -> bool {
    if r <= 0.0 {
        return value;
    }
    if rng.next_f64() < r {
        !value
    } else {
        value
    }
}
fn draw_mut_rate(rng: &mut Rng) -> f64 {
    // r = 1/u, u ~ U[2,50] inclusive
    let u = rng.randint(2, 50);
    1.0 / u as f64
}
fn draw_theta(rng: &mut Rng) -> f64 {
    // ln theta ~ U(ln 5/4, ln 5)
    (rng.next_f64() * (THETA_MAX.ln() - THETA_MIN.ln()) + THETA_MIN.ln()).exp()
}
fn draw_gamma(rng: &mut Rng) -> f64 {
    // ln gamma ~ U(ln 0.5, ln 2)
    (rng.next_f64() * (2.0_f64.ln() - 0.5_f64.ln()) + 0.5_f64.ln()).exp()
}
fn draw_delta(rng: &mut Rng) -> f64 {
    (rng.next_f64() * (2.0_f64.ln() - 0.5_f64.ln()) + 0.5_f64.ln()).exp()
}
fn inherit_theta(parent_theta: f64, child_r: f64, rng: &mut Rng) -> f64 {
    mutate_continuous(parent_theta, child_r, rng)
}

// =================================================================================================
// Valuation, computed from OWN state only. `Side` carries exactly the fields the valuation and the
// bilateral settlement read — so a trade (which mutates two agents) can run on copies (see notes).
// =================================================================================================
#[derive(Clone, Copy)]
struct Side {
    breed: Breed,
    m_sugar: i64,
    m_spice: i64,
    good_sugar: i64,
    good_spice: f64,
    gamma: f64,
}

fn cobb_douglas_welfare(sugar: f64, spice: f64, m_sugar: i64, m_spice: i64) -> f64 {
    let mt = m_sugar + m_spice;
    let ws = if m_sugar != 0 { sugar / m_sugar as f64 } else { sugar };
    let wt = if m_spice != 0 { spice / m_spice as f64 } else { spice };
    if ws <= 0.0 || wt <= 0.0 {
        return 0.0;
    }
    ws.powf(m_sugar as f64 / mt as f64) * wt.powf(m_spice as f64 / mt as f64)
}

impl Side {
    fn mrs(&self) -> f64 {
        if self.good_sugar <= 0 {
            return f64::INFINITY; // out of sugar — maximal willingness to buy
        }
        if self.good_spice <= 0.0 {
            return 1e-9; // out of spice — effectively a seller
        }
        (self.good_spice / self.m_spice as f64) / (self.good_sugar as f64 / self.m_sugar as f64)
    }
    fn reservation_mrs(&self) -> f64 {
        // markup fixed at 1.0 (decisions="rule")
        let base = self.mrs();
        if !base.is_finite() {
            return base;
        }
        let v = base * 1.0;
        if v > 1e-6 {
            v
        } else {
            1e-6
        }
    }
    /// DIRECTION indicator: reservation price for sugar in spice (higher ⇒ more eager to buy sugar).
    fn sugar_reservation(&self) -> f64 {
        if self.breed == Breed::Basic {
            // holdings-sensitive reservation (spice/sugar)/gamma so trades self-limit at the
            // target (fixes the Basic retrade whipsaw; see
            // Projects/DistributedGeneticAlgorithms/05-reservation-controller-reconciliation-audit.md §5e).
            if self.good_sugar <= 0 {
                return f64::INFINITY;
            } else if self.good_spice <= 0.0 {
                return 1e-6;
            }
            let g = if self.gamma > 0.0 { self.gamma } else { 1e-6 };
            return (self.good_spice / self.good_sugar as f64) / g;
        }
        self.reservation_mrs()
    }
    /// Per-breed satiation STOP. Optimizer: none. Basic: refuse a unit crossing its gamma.
    fn would_cross_target(&self, after_sugar: f64, after_spice: f64) -> bool {
        if self.breed != Breed::Basic {
            return false;
        }
        if after_sugar <= 0.0 || after_spice <= 0.0 {
            return true; // undefined post-trade ratio
        }
        if self.good_sugar <= 0 {
            return false; // was zero (ratio ≫ gamma) → helps
        }
        let before = self.good_spice / self.good_sugar as f64;
        let after = after_spice / after_sugar;
        (before - self.gamma) * (after - self.gamma) < 0.0
    }
}

/// Population standard deviation of one tick's unit prices (arithmetic mean); NaN when none traded.
/// VERBATIM from sugarscape.py `_price_dispersion`.
fn price_dispersion(prices: &[f64]) -> f64 {
    if prices.is_empty() {
        return f64::NAN;
    }
    let n = prices.len() as f64;
    let mean = prices.iter().sum::<f64>() / n;
    let ss: f64 = prices.iter().map(|p| (p - mean) * (p - mean)).sum();
    (ss / n).sqrt()
}

/// Trade one pair; append each unit price to `prices`. Returns whether any unit traded. Shared by the
/// live market and the deterministic self-test. VERBATIM from Market._trade_pair.
fn trade_pair(a: &mut Side, b: &mut Side, max_units: i64, prices: &mut Vec<f64>) -> bool {
    let mut did = false;
    for _ in 0..max_units {
        let ra = a.sugar_reservation();
        let rb = b.sugar_reservation();
        if !(ra > rb || rb > ra) {
            break; // equal → no gains
        }
        // buyer = higher reservation; seller = the other. Work on indices via a swap flag.
        let a_is_buyer = ra > rb;
        let (buyer, seller) = if a_is_buyer { (&*a, &*b) } else { (&*b, &*a) };
        let vb = buyer.sugar_reservation();
        let vs = seller.sugar_reservation();
        let price = (vb * vs).sqrt(); // geometric mean (one scale)
        if !(vs < price && price < vb) {
            break; // mutual-benefit gate
        }
        if seller.good_sugar < 1 || buyer.good_spice < price {
            break; // legality
        }
        if buyer.would_cross_target(buyer.good_sugar as f64 + 1.0, buyer.good_spice - price)
            || seller.would_cross_target(seller.good_sugar as f64 - 1.0, seller.good_spice + price)
        {
            break;
        }
        // commit (re-borrow mutably by the buyer/seller role)
        if a_is_buyer {
            a.good_sugar += 1;
            a.good_spice -= price;
            b.good_sugar -= 1;
            b.good_spice += price;
        } else {
            b.good_sugar += 1;
            b.good_spice -= price;
            a.good_sugar -= 1;
            a.good_spice += price;
        }
        prices.push(price);
        did = true;
    }
    did
}

// =================================================================================================
// The agent. Sugar is an integer stock; spice is a float stock (trade prices are irrational).
// =================================================================================================
struct DgaAgent {
    aid: u64,
    alive: bool,
    breed: Breed,
    vision: i64,
    m_sugar: i64,
    m_spice: i64,
    good_sugar: i64,
    good_spice: f64,
    x: i64,
    y: i64,
    // distributed-GA genome
    theta: f64,
    mut_rate: f64,
    gamma: f64,
    delta: f64,
    init_sugar: f64,
    init_spice: f64,
    n_children: i64,
    // herding / crossover
    herder: bool,
    herd_metric: i32, // 0 = wealth, 1 = children
    has_best: bool,
    best_aid: u64,
    best_fitness: f64,
    bp_theta: f64,
    bp_gamma: f64,
    bp_delta: f64,
    bp_mut_rate: f64,
    bp_herder: bool,
    bp_herd_metric: i32,
    rng: Rng, // private movement/child-creation stream (POLA)
    traded: bool,
}

impl DgaAgent {
    fn side(&self) -> Side {
        Side {
            breed: self.breed,
            m_sugar: self.m_sugar,
            m_spice: self.m_spice,
            good_sugar: self.good_sugar,
            good_spice: self.good_spice,
            gamma: self.gamma,
        }
    }
    fn herd_fitness(&self) -> f64 {
        if self.herd_metric == 1 {
            self.n_children as f64
        } else {
            self.good_sugar as f64 + self.good_spice
        }
    }
}

/// Snapshot of a herd-partner's genome (copied out so we never hold two `&mut` into the Vec).
#[derive(Clone, Copy)]
struct BestSnap {
    aid: u64,
    fitness: f64,
    theta: f64,
    gamma: f64,
    delta: f64,
    mut_rate: f64,
    herder: bool,
    herd_metric: i32,
}
fn snap_of(a: &DgaAgent) -> BestSnap {
    BestSnap {
        aid: a.aid,
        fitness: a.herd_fitness(),
        theta: a.theta,
        gamma: a.gamma,
        delta: a.delta,
        mut_rate: a.mut_rate,
        herder: a.herder,
        herd_metric: a.herd_metric,
    }
}


// =================================================================================================
// Model / authority root.
// =================================================================================================
const DIRS: [(i64, i64); 4] = [(1, 0), (-1, 0), (0, 1), (0, -1)];

fn wrap(v: i64, m: i64) -> i64 {
    let r = v % m;
    if r < 0 {
        r + m
    } else {
        r
    }
}

struct Model {
    w: i64,
    h: i64,
    growback: i64,
    cap_s: Vec<i64>,
    val_s: Vec<i64>,
    cap_t: Vec<i64>,
    val_t: Vec<i64>,
    occ: Vec<i64>, // agent index into `agents`, or -1
    agents: Vec<DgaAgent>,
    model_rng: Rng,
    seed: u64,
    crossover_rate: f64,
    births: i64,
    next_aid: u64,
    ticks: i64,
    max_units: i64,
    period_price: f64,
    period_exchanges: usize, // units settled this tick (transactions time)
    period_dispersion: f64,  // population SD of this tick's unit prices; NaN when none traded
    breed_evolve: bool, // true = breeds="evolve" (GA-determined breed); false = breeds="basic" (all Basic)
    bounded: bool, // --split map is BOUNDED (non-toroidal): out-of-range neighbour/candidate cells are skipped, not wrapped
}

impl Model {
    #[inline]
    fn idx(&self, x: i64, y: i64) -> usize {
        (y * self.w + x) as usize
    }

    #[allow(clippy::too_many_arguments)]
    fn new(
        n: usize,
        w: i64,
        h: i64,
        growback: i64,
        vision_max: i64,
        metab_max: i64,
        spice_metab_max: i64,
        sugar_min: i64,
        sugar_max: i64,
        spice_min: i64,
        spice_max: i64,
        crossover_rate: f64,
        seed: u64,
        split: bool,
        basic: bool,
    ) -> Self {
        let ncells = (w * h) as usize;
        let mut m = Model {
            w,
            h,
            growback,
            cap_s: vec![0; ncells],
            val_s: vec![0; ncells],
            cap_t: vec![0; ncells],
            val_t: vec![0; ncells],
            occ: vec![-1; ncells],
            agents: Vec::with_capacity(n),
            model_rng: Rng::new(seed),
            seed,
            crossover_rate,
            births: 0,
            next_aid: n as u64,
            ticks: 0,
            max_units: 50,
            period_price: f64::NAN,
            period_exchanges: 0,
            period_dispersion: f64::NAN,
            breed_evolve: !basic,
            bounded: split, // --split cuts a DIAGONAL divide; wrapping it forms a spurious edge seam, so make it non-toroidal
        };
        // --split cuts the map along the SW->NE diagonal into two single-good regions (supply chain);
        // canonical keeps the interleaved opposed peak-pairs. Landscape choice is rng-free (no draw-order
        // effect), so it never perturbs parity.
        if split {
            m.build_split_landscape();
        } else {
            m.build_two_good_landscape();
        }

        // cells = [(x,y) for x in range(w) for y in range(h)]; model_rng.shuffle(cells). Stored flat
        // as x*h + y (x-major), matching dga.c so x = cell/h, y = cell%h.
        let mut cells: Vec<i64> = (0..(w * h)).collect();
        m.model_rng.shuffle(&mut cells);

        for i in 0..n {
            let vision = m.model_rng.randint(1, vision_max);
            let m_sugar = m.model_rng.randint(1, metab_max);
            let m_spice = m.model_rng.randint(1, spice_metab_max);
            let sugar = m.model_rng.randint(sugar_min, sugar_max);
            let spice = m.model_rng.randint(spice_min, spice_max);
            // breeds="evolve": BREED is GA-determined, seeded MIXED 50/50 per agent (_select_basic's
            // `rng.random() < 0.5`). This is a MODEL-RNG draw and, mirroring Python's draw order, comes
            // AFTER the vision/metab/holdings draws and BEFORE the genome substream (mutate_boolean at
            // reproduction + market-exit selection take over from this mixed start).
            // breeds="basic" (--basic) seeds every gen-0 agent Basic and MUST NOT draw — Rust's `if` is
            // lazy, so the evolve branch performs exactly the same model-rng draw as before (parity kept).
            let is_basic = if m.breed_evolve { m.model_rng.next_f64() < 0.5 } else { true };
            let breed = if is_basic { Breed::Basic } else { Breed::Optimizer };
            // genome from a DISTINCT ("genome", i) substream (never correlates with movement/model rng).
            // breed_mutation is forced ON under "evolve", so the FULL genome is drawn for EVERY agent
            // (both breeds): theta, mut_rate, THEN gamma, delta (Optimizers carry gamma/delta LATENTLY so
            // a child that flips to Basic inherits accumulated values), THEN the herding flags.
            let mut sub = Rng::substream(seed, GENOME_NS + i as u64);
            let theta = draw_theta(&mut sub);
            let mut_rate = draw_mut_rate(&mut sub);
            let gamma = draw_gamma(&mut sub); // both breeds draw gamma/delta (latent for Optimizers)
            let delta = draw_delta(&mut sub);
            let herder = sub.next_f64() < 0.5; // herding=True: initial herder mix
            let herd_metric = if sub.next_f64() < 0.5 { 1 } else { 0 };

            let cell = cells[i];
            let x = cell / h;
            let y = cell % h;
            let agent = DgaAgent {
                aid: i as u64,
                alive: true,
                breed, // breeds="evolve": GA-determined breed from the mixed 50/50 gen-0 draw above
                vision,
                m_sugar,
                m_spice,
                good_sugar: sugar,
                good_spice: spice as f64,
                x,
                y,
                theta,
                mut_rate,
                gamma,
                delta,
                init_sugar: sugar as f64,
                init_spice: spice as f64,
                n_children: 0,
                herder,
                herd_metric,
                has_best: false,
                best_aid: 0,
                best_fitness: 0.0,
                bp_theta: 0.0,
                bp_gamma: 0.0,
                bp_delta: 0.0,
                bp_mut_rate: 0.0,
                bp_herder: false,
                bp_herd_metric: 0,
                rng: Rng::substream(seed, i as u64),
                traded: false,
            };
            let ix = m.agents.len();
            m.occ[(y * w + x) as usize] = ix as i64;
            m.agents.push(agent);
        }
        m
    }

    fn build_two_good_landscape(&mut self) {
        let (w, h) = (self.w, self.h);
        let rings: [(f64, i64); 4] = [(6.0, 4), (12.0, 3), (18.0, 2), (24.0, 1)];
        let sugar_peaks = [
            ((0.70 * w as f64).round() as i64, (0.30 * h as f64).round() as i64),
            ((0.30 * w as f64).round() as i64, (0.70 * h as f64).round() as i64),
        ];
        let spice_peaks = [
            ((0.30 * w as f64).round() as i64, (0.30 * h as f64).round() as i64),
            ((0.70 * w as f64).round() as i64, (0.70 * h as f64).round() as i64),
        ];
        for x in 0..w {
            for y in 0..h {
                let mut cs = 0;
                for &(px, py) in &sugar_peaks {
                    let dx = (x - px) as f64;
                    let dy = (y - py) as f64;
                    let dd = (dx * dx + dy * dy).sqrt();
                    for &(radius, cap) in &rings {
                        if dd <= radius {
                            if cap > cs {
                                cs = cap;
                            }
                            break;
                        }
                    }
                }
                let mut ct = 0;
                for &(px, py) in &spice_peaks {
                    let dx = (x - px) as f64;
                    let dy = (y - py) as f64;
                    let dd = (dx * dx + dy * dy).sqrt();
                    for &(radius, cap) in &rings {
                        if dd <= radius {
                            if cap > ct {
                                ct = cap;
                            }
                            break;
                        }
                    }
                }
                let idx = (y * w + x) as usize;
                self.cap_s[idx] = cs;
                self.val_s[idx] = cs; // sites begin fully grown
                self.cap_t[idx] = ct;
                self.val_t[idx] = ct;
            }
        }
    }

    /// SUPPLY-CHAIN map (--split): cut the field along the SW->NE anti-diagonal (`sx+sy==1`, bottom-left
    /// to top-right in the viewer's y-DOWN frame), but the two mountains sit ON that line — SW quadrant
    /// (round(0.30w), round(0.70h)) and NE quadrant (round(0.70w), round(0.30h)) — so the line runs through
    /// the MIDDLE of each, bisecting it: its NW face (`sx+sy<1`) yields SUGAR, its SE face (`sx+sy>=1`,
    /// INCLUDING the line itself) yields SPICE. Both goods thus sit within a step or two of every hilltop,
    /// so an agent on a mountain reaches sugar AND spice locally — no forced long migration, no unnecessary
    /// die-offs — yet each patch still yields at most ONE good (supply chain kept). Each patch's cap is the
    /// STRONGER of the two mountains (max over both peaks); the line runs through the peaks, so it is the
    /// richest ground (no empty seam), and only the far valleys off the line are empty. Ring bands are the
    /// SAME as `build_two_good_landscape`. Split by the NORMALIZED diagonal (patch centres `(y+0.5)/h`,
    /// `(x+0.5)/w`). rng-free / per-patch independent. VERBATIM from SugarscapeModel._build_split_landscape.
    fn build_split_landscape(&mut self) {
        let (w, h) = (self.w, self.h);
        let rings: [(f64, i64); 4] = [(6.0, 4), (12.0, 3), (18.0, 2), (24.0, 1)];
        let hill_sw = ((0.30 * w as f64).round() as i64, (0.70 * h as f64).round() as i64);
        let hill_ne = ((0.70 * w as f64).round() as i64, (0.30 * h as f64).round() as i64);
        let ring_cap = |x: i64, y: i64, peak: (i64, i64)| -> i64 {
            let dx = (x - peak.0) as f64;
            let dy = (y - peak.1) as f64;
            let dd = (dx * dx + dy * dy).sqrt();
            for &(radius, cap) in &rings {
                if dd <= radius {
                    return cap;
                }
            }
            0
        };
        for x in 0..w {
            for y in 0..h {
                let sy = (y as f64 + 0.5) / h as f64;
                let sx = (x as f64 + 0.5) / w as f64;
                // elevation = stronger of the two mountains, so both hills feed both goods
                let r = ring_cap(x, y, hill_sw).max(ring_cap(x, y, hill_ne));
                let (cs, ct) = if sx + sy < 1.0 {
                    (r, 0) // NW face of the ridge -> sugar
                } else {
                    (0, r) // SE face incl. the line -> spice
                };
                let idx = (y * w + x) as usize;
                self.cap_s[idx] = cs;
                self.val_s[idx] = cs; // sites begin fully grown
                self.cap_t[idx] = ct;
                self.val_t[idx] = ct;
            }
        }
    }

    fn field_grow(&mut self) {
        let gb = self.growback;
        for i in 0..self.val_s.len() {
            if self.val_s[i] < self.cap_s[i] {
                self.val_s[i] = (self.val_s[i] + gb).min(self.cap_s[i]);
            }
            if self.val_t[i] < self.cap_t[i] {
                self.val_t[i] = (self.val_t[i] + gb).min(self.cap_t[i]);
            }
        }
    }

    /// The agent's bounded move (since 1.1, ABM audit KF-01; the DGA counterpart of `SugarView.move_to`):
    /// to its current cell (`Ok`, no move) or an UNOCCUPIED cell on its N/S/E/W rays within `vision` —
    /// exactly the candidate set `move_one` builds. On the bounded `--split` map an off-map cell is
    /// refused (`OffGrid`), never wrapped; on the torus raw coordinates wrap and distance is the short way
    /// round. Off the rays / beyond vision → `OutOfReach`; taken → `Occupied`. A refusal changes nothing
    /// and never panics.
    fn relocate(&mut self, i: usize, x: i64, y: i64) -> Result<(), MoveRefused> {
        let (cx, cy) = (self.agents[i].x, self.agents[i].y);
        let (nx, ny) = if self.bounded {
            if x < 0 || x >= self.w || y < 0 || y >= self.h {
                return Err(MoveRefused::OffGrid);
            }
            (x, y)
        } else {
            (wrap(x, self.w), wrap(y, self.h))
        };
        if nx == cx && ny == cy {
            return Ok(());
        }
        let (mut dx, mut dy) = ((nx - cx).abs(), (ny - cy).abs());
        if !self.bounded {
            dx = dx.min(self.w - dx);
            dy = dy.min(self.h - dy);
        }
        let vision = self.agents[i].vision;
        if !((dy == 0 && dx <= vision) || (dx == 0 && dy <= vision)) {
            return Err(MoveRefused::OutOfReach);
        }
        let new = self.idx(nx, ny);
        if self.occ[new] >= 0 {
            return Err(MoveRefused::Occupied);
        }
        let old = self.idx(cx, cy);
        self.occ[old] = -1;
        self.occ[new] = i as i64;
        self.agents[i].x = nx;
        self.agents[i].y = ny;
        Ok(())
    }

    /// Movement — the welfare/gamma-weighted generalization of Rule M, then harvest. No metabolism here.
    fn move_one(&mut self, i: usize) {
        let (cx, cy) = (self.agents[i].x, self.agents[i].y);
        let vision = self.agents[i].vision;
        let breed = self.agents[i].breed;
        let gamma = self.agents[i].gamma;
        let good_sugar = self.agents[i].good_sugar;
        let good_spice = self.agents[i].good_spice;
        let m_sugar = self.agents[i].m_sugar;
        let m_spice = self.agents[i].m_spice;
        let bounded = self.bounded;

        // view_look: own site (dist 0) + every UNOCCUPIED visible site along N/S/E/W out to vision.
        // (cell_x, cell_y, sugar, spice, dist)
        let mut cand: Vec<(i64, i64, i64, i64, i64)> = Vec::new();
        {
            let oidx = self.idx(cx, cy);
            cand.push((cx, cy, self.val_s[oidx], self.val_t[oidx], 0));
            for d in 1..=vision {
                for &(dx, dy) in &DIRS {
                    let rx = cx + dx * d;
                    let ry = cy + dy * d;
                    if bounded && (rx < 0 || rx >= self.w || ry < 0 || ry >= self.h) {
                        continue; // BOUNDED (--split): off-map cell skipped, not wrapped
                    }
                    let nx = wrap(rx, self.w);
                    let ny = wrap(ry, self.h);
                    if nx == cx && ny == cy {
                        continue;
                    }
                    let j = self.idx(nx, ny);
                    if self.occ[j] >= 0 {
                        continue; // occupied sites excluded
                    }
                    cand.push((nx, ny, self.val_s[j], self.val_t[j], d));
                }
            }
        }

        // score each candidate; Basic by a calibrated gamma-weighted CES (deficiency-seeking,
        // rho=0.6 => sigma=2.5), Optimizer by Cobb-Douglas welfare. The CES replaces the paper's
        // linear Eq. 8: linear scoring plowed Basic agents to the patch margin and collapsed the
        // split map; the concave CES seeks the deficient good while preserving mean_r
        // self-regulation (weights aw,bw track gamma exactly as the linear form did).
        let n = cand.len();
        let mut scored = vec![0.0_f64; n];
        if breed == Breed::Basic {
            let g = if gamma > 0.0 { gamma } else { 1e-6 };
            let (aw, bw, rho) = (1.0 / (1.0 + g), g / (1.0 + g), 0.6_f64); // CES, sigma=2.5
            for k in 0..n {
                let x = (good_sugar + cand[k].2) as f64;
                let y = good_spice + cand[k].3 as f64;
                scored[k] = (aw * x.powf(rho) + bw * y.powf(rho)).powf(1.0 / rho);
            }
        } else {
            for k in 0..n {
                scored[k] = cobb_douglas_welfare(
                    good_sugar as f64 + cand[k].2 as f64,
                    good_spice + cand[k].3 as f64,
                    m_sugar,
                    m_spice,
                );
            }
        }
        let mut best = scored[0];
        for k in 1..n {
            if scored[k] > best {
                best = scored[k];
            }
        }
        let mut min_dist = i64::MAX;
        for k in 0..n {
            if scored[k] == best && cand[k].4 < min_dist {
                min_dist = cand[k].4;
            }
        }
        let mut win: Vec<usize> = Vec::new();
        for k in 0..n {
            if scored[k] == best && cand[k].4 == min_dist {
                win.push(k);
            }
        }
        // Ties → the agent's own seeded rng. PARITY: keep the len==1 fast path (which drew NO rng), so
        // the non-augmented stream is unchanged; on a real tie draw the rule winner exactly as before.
        // `rule_idx` is an index into ALL n candidates; the augmented seam may route to any of them
        // (fail-closed to the rule; the seam consumes no rng).
        let rule_idx = if win.len() == 1 {
            win[0]
        } else {
            let r = self.agents[i].rng.int_below(win.len() as u32) as usize;
            win[r]
        };
        // NODE-UP: emit each option's sugar/spice/distance so the host builds python's described-index prompt.
        let mut feats: Vec<i64> = Vec::with_capacity(n * 3);
        for k in 0..n { feats.push(cand[k].2); feats.push(cand[k].3); feats.push(cand[k].4); }
        crate::augmented::set_agent(self.agents[i].aid as u32);
        let idx = crate::augmented::pick_desc(n, rule_idx, "dgadesc", &feats);
        let pick = cand[idx];

        if pick.0 != cx || pick.1 != cy {
            // `pick` is an entry of `cand` (the seam returns an index into it) and nothing moved since
            // `cand` was built, so the bounded `relocate` cannot refuse it.
            self.relocate(i, pick.0, pick.1).expect("move pick comes from the ray candidate set");
        }
        // harvest both goods from the (new) own site
        let hidx = self.idx(self.agents[i].x, self.agents[i].y);
        let hs = self.val_s[hidx];
        let ht = self.val_t[hidx];
        self.val_s[hidx] = 0;
        self.val_t[hidx] = 0;
        self.agents[i].good_sugar += hs;
        self.agents[i].good_spice += ht as f64;
    }

    /// Rule T — one trade phase. Shuffle a copy (model rng), each living agent may trade with one
    /// neighbour; period_price = geometric mean of this tick's unit prices (NaN if none).
    fn market_run(&mut self) {
        let mut prices: Vec<f64> = Vec::new();
        for a in self.agents.iter_mut() {
            a.traded = false;
        }
        let mut order: Vec<usize> =
            (0..self.agents.len()).filter(|&i| self.agents[i].alive).collect();
        self.model_rng.shuffle(&mut order);
        let bounded = self.bounded;

        for oi in 0..order.len() {
            let a = order[oi];
            if !self.agents[a].alive || self.agents[a].traded {
                continue;
            }
            // von-Neumann trade neighbours (living, untraded, not self).
            let mut partners: Vec<usize> = Vec::new();
            let (ax, ay) = (self.agents[a].x, self.agents[a].y);
            for &(dx, dy) in &DIRS {
                let rx = ax + dx;
                let ry = ay + dy;
                if bounded && (rx < 0 || rx >= self.w || ry < 0 || ry >= self.h) {
                    continue; // BOUNDED (--split): off-map neighbour skipped, not wrapped
                }
                let nx = wrap(rx, self.w);
                let ny = wrap(ry, self.h);
                let o = self.occ[self.idx(nx, ny)];
                if o >= 0 {
                    let j = o as usize;
                    if self.agents[j].alive && j != a && !self.agents[j].traded {
                        partners.push(j);
                    }
                }
            }
            if partners.is_empty() {
                continue;
            }
            let b = if partners.len() == 1 {
                partners[0]
            } else {
                partners[self.model_rng.int_below(partners.len() as u32) as usize]
            };
            // trade on copies, then write the two mutated fields back (borrow-checker note above).
            let mut sa = self.agents[a].side();
            let mut sb = self.agents[b].side();
            if trade_pair(&mut sa, &mut sb, self.max_units, &mut prices) {
                self.agents[a].good_sugar = sa.good_sugar;
                self.agents[a].good_spice = sa.good_spice;
                self.agents[b].good_sugar = sb.good_sugar;
                self.agents[b].good_spice = sb.good_spice;
                self.agents[a].traded = true;
                self.agents[b].traded = true;
            }
        }

        if !prices.is_empty() {
            let s: f64 = prices.iter().map(|p| p.ln()).sum();
            self.period_price = (s / prices.len() as f64).exp();
        } else {
            self.period_price = f64::NAN;
        }
        self.period_exchanges = prices.len();
        self.period_dispersion = price_dispersion(&prices);
    }

    fn find_live_index(&self, aid: u64) -> Option<usize> {
        self.agents.iter().position(|a| a.alive && a.aid == aid)
    }

    /// Crossover phase (= herding) — model-mediated. VERBATIM from SugarscapeModel._herd.
    fn model_herd(&mut self) {
        let bounded = self.bounded;
        for hi in 0..self.agents.len() {
            if !self.agents[hi].alive || !self.agents[hi].herder {
                continue;
            }
            // refresh tracked-best from the live agent if it survives; drop it if it died.
            if self.agents[hi].has_best {
                let baid = self.agents[hi].best_aid;
                match self.find_live_index(baid) {
                    Some(li) if li != hi => {
                        let snap = snap_of(&self.agents[li]);
                        self.apply_best(hi, snap);
                    }
                    _ => self.agents[hi].has_best = false,
                }
            }
            let (hx, hy) = (self.agents[hi].x, self.agents[hi].y);
            for &(dx, dy) in &DIRS {
                let rx = hx + dx;
                let ry = hy + dy;
                if bounded && (rx < 0 || rx >= self.w || ry < 0 || ry >= self.h) {
                    continue; // BOUNDED (--split): off-map neighbour skipped, not wrapped
                }
                let nx = wrap(rx, self.w);
                let ny = wrap(ry, self.h);
                let o = self.occ[self.idx(nx, ny)];
                if o < 0 {
                    continue;
                }
                let j = o as usize;
                if j == hi || !self.agents[j].alive {
                    continue;
                }
                let f = self.agents[j].herd_fitness();
                if !self.agents[hi].has_best || f > self.agents[hi].best_fitness {
                    let snap = snap_of(&self.agents[j]);
                    self.apply_best(hi, snap);
                }
            }
            if self.agents[hi].has_best {
                let key = HERD_NS ^ (self.agents[hi].aid << 20) ^ (self.ticks as u64);
                let mut rng = Rng::substream(self.seed, key);
                let k = self.crossover_rate;
                // apply_crossover: Basic keys copied independently with prob crossover_rate. Draw order
                // matches Python's key tuple (theta,gamma,delta,mut_rate,herder,herd_metric).
                if rng.next_f64() < k {
                    self.agents[hi].theta = self.agents[hi].bp_theta;
                }
                if rng.next_f64() < k {
                    self.agents[hi].gamma = self.agents[hi].bp_gamma;
                }
                if rng.next_f64() < k {
                    self.agents[hi].delta = self.agents[hi].bp_delta;
                }
                if rng.next_f64() < k {
                    self.agents[hi].mut_rate = self.agents[hi].bp_mut_rate;
                }
                if rng.next_f64() < k {
                    self.agents[hi].herder = self.agents[hi].bp_herder;
                }
                if rng.next_f64() < k {
                    self.agents[hi].herd_metric = self.agents[hi].bp_herd_metric;
                }
            }
        }
    }

    fn apply_best(&mut self, hi: usize, s: BestSnap) {
        let h = &mut self.agents[hi];
        h.has_best = true;
        h.best_aid = s.aid;
        h.best_fitness = s.fitness;
        h.bp_theta = s.theta;
        h.bp_gamma = s.gamma;
        h.bp_delta = s.delta;
        h.bp_mut_rate = s.mut_rate;
        h.bp_herder = s.herder;
        h.bp_herd_metric = s.herd_metric;
    }

    /// reservation_check is a NO-OP (gamma is GA-determined; audit §5i).
    fn reservation_check(&mut self, _i: usize) {
        // NO-OP: gamma is GA-determined; no within-life update, no clamp (audit §5i).
    }

    /// metabolism / death. A SINGLE fixed Leontief rule: die if EITHER good depletes. Strict survival
    /// complements — no subsistence tolerance. Mirrors TwoGoodSugarAgent.pay_metabolism.
    fn pay_metabolism(&mut self, i: usize) {
        let a = &mut self.agents[i];
        a.good_sugar -= a.m_sugar;
        a.good_spice -= a.m_spice as f64;
        let starved = a.good_sugar < 0 || a.good_spice < 0.0;
        if starved {
            a.alive = false;
        }
    }

    /// Remove the starved: clear occ only for the JUST-dead (occ still points to them). Tombstones
    /// stay in the Vec so occ indices remain stable (borrow-checker note above).
    fn model_reap(&mut self) {
        for k in 0..self.agents.len() {
            if !self.agents[k].alive {
                let cell = self.idx(self.agents[k].x, self.agents[k].y);
                if self.occ[cell] == k as i64 {
                    self.occ[cell] = -1;
                }
            }
        }
    }

    /// Distributed-GA reproduction — model-mediated. VERBATIM from SugarscapeModel._reproduce.
    fn model_reproduce(&mut self) {
        let snap = self.agents.len(); // snapshot — children appended but do not act
        let bounded = self.bounded;
        for i in 0..snap {
            if !self.agents[i].alive || self.agents[i].theta <= 0.0 {
                continue;
            }
            let theta = self.agents[i].theta;
            let init_sugar = self.agents[i].init_sugar;
            let init_spice = self.agents[i].init_spice;
            let crit_s = theta * init_sugar;
            let crit_t = theta * init_spice;
            if !(self.agents[i].good_sugar as f64 > crit_s && self.agents[i].good_spice > crit_t) {
                continue; // can_reproduce
            }
            let (px, py) = (self.agents[i].x, self.agents[i].y);
            let mut empties: Vec<i64> = Vec::new();
            for &(dx, dy) in &DIRS {
                let rx = px + dx;
                let ry = py + dy;
                if bounded && (rx < 0 || rx >= self.w || ry < 0 || ry >= self.h) {
                    continue; // BOUNDED (--split): off-map empty-cell candidate skipped, not wrapped
                }
                let nx = wrap(rx, self.w);
                let ny = wrap(ry, self.h);
                let cell = self.idx(nx, ny);
                if self.occ[cell] < 0 {
                    empties.push(cell as i64);
                }
            }
            if empties.is_empty() {
                continue; // no room this tick
            }

            // ALL child-creation draws from the parent's stream. Draw ORDER matches C exactly: cell
            // pick, then make_child's genome draws. The parent debit uses no rng, so it is applied
            // after the draw block (moving it does not perturb any stream).
            let vision = self.agents[i].vision;
            let m_sugar = self.agents[i].m_sugar;
            let m_spice = self.agents[i].m_spice;
            let p_breed = self.agents[i].breed;
            let p_mut_rate = self.agents[i].mut_rate;
            let p_gamma = self.agents[i].gamma;
            let p_delta = self.agents[i].delta;
            let p_herder = self.agents[i].herder;
            let p_metric = self.agents[i].herd_metric;
            let breed_evolve = self.breed_evolve; // captured before the &mut rng borrow below

            let bc;
            let child_is_basic;
            let child_r;
            let child_theta;
            let child_gamma;
            let child_delta;
            let child_herder;
            let child_metric;
            {
                let rng = &mut self.agents[i].rng;
                bc = if empties.len() == 1 {
                    empties[0]
                } else {
                    empties[rng.int_below(empties.len() as u32) as usize]
                };
                // make_child with breed flip ON (breed_mutation forced under "evolve"). Draw ORDER
                // mirrors Python make_child EXACTLY: gated breed-flip FIRST, then child_r, theta,
                // gamma/delta ONLY IF the child is Basic (else carry parent's latent values — no draw),
                // then herding flags. Perturbing this order would break internal determinism.
                // breeds="evolve": gated breed-flip draw (parity path — unchanged). breeds="basic":
                // every child stays Basic, no draw (Rust `if` is lazy — the evolve stream is untouched).
                child_is_basic = if breed_evolve {
                    mutate_boolean(p_breed == Breed::Basic, p_mut_rate, rng)
                } else {
                    true
                };
                child_r = if child_is_basic {
                    mutate_continuous(p_mut_rate, p_mut_rate, rng)
                } else {
                    draw_mut_rate(rng)
                };
                let eff_r = child_r;
                child_theta = inherit_theta(theta, eff_r, rng);
                if child_is_basic {
                    child_gamma = mutate_continuous(p_gamma, eff_r, rng);
                    child_delta = mutate_continuous(p_delta, eff_r, rng);
                } else {
                    // Optimizer child carries the parent's (possibly latent) gamma/delta — no draw.
                    child_gamma = p_gamma;
                    child_delta = p_delta;
                }
                child_herder = mutate_boolean(p_herder, child_r, rng);
                let metric_flip = mutate_boolean(p_metric == 1, child_r, rng);
                child_metric = if metric_flip { 1 } else { 0 };
            }
            let child_breed = if child_is_basic { Breed::Basic } else { Breed::Optimizer };

            // gift = crit/2; sugar int()-truncated (toward zero, crit_s >= 0); parent-debited.
            let gift_sugar = (crit_s / 2.0) as i64; // `as i64` truncates toward zero == C (long)
            let gift_spice = crit_t / 2.0;
            self.agents[i].good_sugar -= gift_sugar;
            self.agents[i].good_spice -= gift_spice;
            let child_aid = self.next_aid;
            self.next_aid += 1;

            let cx = bc % self.w;
            let cy = bc / self.w;
            let child = DgaAgent {
                aid: child_aid,
                alive: true,
                breed: child_breed, // breed flip ON: child's breed is the (possibly flipped) GA value
                vision,
                m_sugar,
                m_spice,
                good_sugar: gift_sugar,
                good_spice: gift_spice,
                x: cx,
                y: cy,
                theta: child_theta,
                mut_rate: child_r,
                gamma: child_gamma,
                delta: child_delta,
                init_sugar: gift_sugar as f64,
                init_spice: gift_spice,
                n_children: 0,
                herder: child_herder,
                herd_metric: child_metric,
                has_best: false,
                best_aid: 0,
                best_fitness: 0.0,
                bp_theta: 0.0,
                bp_gamma: 0.0,
                bp_delta: 0.0,
                bp_mut_rate: 0.0,
                bp_herder: false,
                bp_herd_metric: 0,
                rng: Rng::substream(self.seed, child_aid),
                traded: false,
            };
            let ix = self.agents.len();
            self.agents.push(child);
            self.occ[bc as usize] = ix as i64;
            self.agents[i].n_children += 1;
            self.births += 1;
        }
    }

    /// step() order (SugarscapeModel.step, two-good path): G → M → trade → herd → basic-adjust →
    /// metabolism/death → reap → reproduce.
    fn step(&mut self) {
        self.field_grow(); // Rule G
        // Rule M (move + harvest), random activation over the live population.
        let mut order: Vec<usize> =
            (0..self.agents.len()).filter(|&i| self.agents[i].alive).collect();
        self.model_rng.shuffle(&mut order);
        for &i in &order {
            self.move_one(i);
        }
        self.market_run(); // Rule T
        self.model_herd(); // crossover = herding
        for i in 0..self.agents.len() {
            if self.agents[i].alive {
                self.reservation_check(i); // no-op (gamma is GA-determined; kept for step-order parity)
            }
        }
        for i in 0..self.agents.len() {
            if self.agents[i].alive {
                self.pay_metabolism(i);
            }
        }
        self.model_reap(); // remove the starved FIRST
        self.model_reproduce(); // then births into freed cells
        self.ticks += 1;
    }

    fn live_count(&self) -> usize {
        self.agents.iter().filter(|a| a.alive).count()
    }
}

/// Gini coefficient (ordered-sample form) — identical formula to the Python collector / dga.c.
fn gini(values: &[f64]) -> f64 {
    if values.is_empty() {
        return 0.0;
    }
    let mut xs = values.to_vec();
    xs.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let n = xs.len();
    let total: f64 = xs.iter().sum();
    if total == 0.0 {
        return 0.0;
    }
    let mut cum = 0.0;
    for (i, x) in xs.iter().enumerate() {
        cum += (i as f64 + 1.0) * x;
    }
    (2.0 * cum) / (n as f64 * total) - (n as f64 + 1.0) / n as f64
}

// =================================================================================================
// Emit mode — the canonical run → baseagent-trace/v1. Cells pack sugar*1000 + spice (DA9); the agent
// overlay is [x,y]; all 13 metrics are per-frame scalars (DA1); NO legend (DA2). Non-finite → null.
// =================================================================================================
fn emit_frame(m: &Model, t: u64) -> Frame {
    let mut frame = Frame::new(t);
    let (w, h) = (m.w, m.h);
    for y in 0..h {
        for x in 0..w {
            let idx = (y * w + x) as usize;
            let s = m.val_s[idx];
            let p = m.val_t[idx];
            if s + p > 0 {
                frame.cells.push((x, y, (s * 1000 + p) as f64)); // spice < 1000
            }
        }
    }
    for a in m.agents.iter().filter(|a| a.alive) {
        frame.agents.push((a.x, a.y));
    }

    let pop = m.live_count();
    let mut wealth: Vec<f64> = Vec::with_capacity(pop);
    let mut sum_theta = 0.0;
    let mut sum_r = 0.0;
    let mut sum_gamma_basic = 0.0;
    let mut y_total = 0.0;
    let mut n_basic: i64 = 0;
    let mut n_herder: i64 = 0;
    for a in m.agents.iter().filter(|a| a.alive) {
        let wlth = a.good_sugar as f64 + a.good_spice;
        wealth.push(wlth);
        sum_theta += a.theta;
        sum_r += a.mut_rate;
        y_total += wlth;
        if a.breed == Breed::Basic {
            n_basic += 1;
            sum_gamma_basic += a.gamma;
        }
        if a.herder {
            n_herder += 1;
        }
    }
    let gini_wealth = gini(&wealth);
    let popf = pop as f64;
    let tfp = if pop > 0 { y_total / popf } else { 0.0 };
    let mean_r = if pop > 0 { sum_r / popf } else { 0.0 };
    let mean_theta = if pop > 0 { sum_theta / popf } else { 0.0 };
    let basic_share = if pop > 0 { n_basic as f64 / popf } else { 0.0 };
    let mean_gamma = if n_basic > 0 { sum_gamma_basic / n_basic as f64 } else { 0.0 };
    let herder_share = if pop > 0 { n_herder as f64 / popf } else { 0.0 };

    // order mirrors make_samples.make_dga's scalar dict
    frame.scalars.push(("population".into(), popf));
    frame.scalars.push(("average_price".into(), m.period_price)); // NaN → null
    frame.scalars.push(("gini_wealth".into(), gini_wealth));
    frame.scalars.push(("tfp".into(), tfp));
    frame.scalars.push(("capital".into(), popf)); // GA-framing alias of population
    frame.scalars.push(("mean_r".into(), mean_r));
    frame.scalars.push(("mean_theta".into(), mean_theta));
    frame.scalars.push(("births".into(), m.births as f64));
    frame.scalars.push(("basic_share".into(), basic_share));
    frame.scalars.push(("mean_gamma".into(), mean_gamma));
    frame.scalars.push(("herder_share".into(), herder_share));
    frame.scalars.push(("exchanges".into(), m.period_exchanges as f64)); // units settled this tick
    frame.scalars.push(("price_dispersion".into(), m.period_dispersion)); // NaN → null
    frame
}

fn run_emit(out_path: &str, split: bool, basic: bool) -> i32 {
    let n: usize = if split { 2000 } else { 250 }; // --split uses a large start (supply chain)
    const W: i64 = 50;
    const H: i64 = 50;
    const STEPS: u64 = 100;
    const SEED: u64 = 42;
    let mut m = Model::new(
        n, W, H, 1, /*vision*/ 6, /*metab*/ 4, /*spice_metab*/ 4, /*sugar*/ 5, 25,
        /*spice*/ 5, 25, /*crossover*/ 0.5, SEED, split, basic,
    );

    let mut trace = Trace::new("dga").seed(SEED).grid(W, H).cell_kind("scalar");
    trace.frames.push(emit_frame(&m, 0));
    for t in 1..=STEPS {
        m.step();
        trace.frames.push(emit_frame(&m, t));
    }

    let json = trace.to_json();
    let wrc = fs::write(out_path, json);
    println!(
        "== DGA (Rust){}{} ==",
        if split { " --split" } else { "" },
        if basic { " --basic" } else { "" }
    );
    println!(
        "grid={}x{} start={} final={} births={} steps={}",
        W,
        H,
        n,
        m.live_count(),
        m.births,
        STEPS
    );
    match wrc {
        Ok(()) => {
            println!("trace: {out_path} (written)");
            0
        }
        Err(e) => {
            println!("trace: {out_path} (WRITE FAILED: {e})");
            1
        }
    }
}

// =================================================================================================
// --selftest — deterministic primitives (RNG-free, FIXED inputs) as JSON. The driver
// viz/check_dga_native.mjs asserts these against the real Python modules.
// =================================================================================================
fn mkopt(ms: i64, mt: i64, sugar: i64, spice: f64) -> Side {
    Side { breed: Breed::Optimizer, m_sugar: ms, m_spice: mt, good_sugar: sugar, good_spice: spice, gamma: 1.0 }
}
fn mkbasic(sugar: i64, spice: f64, gamma: f64) -> Side {
    Side { breed: Breed::Basic, m_sugar: 1, m_spice: 1, good_sugar: sugar, good_spice: spice, gamma }
}
/// Shortest round-trippable JSON number; non-finite → null (matches ba_trace / the driver's NaN rule).
fn jnum(v: f64) -> String {
    if v.is_finite() {
        format!("{v}")
    } else {
        "null".to_string()
    }
}
fn jbool(b: bool) -> &'static str {
    if b {
        "true"
    } else {
        "false"
    }
}

fn run_selftest() -> i32 {
    let mut out = String::from("{\n");

    // 1 cobb_douglas_welfare(10,5,2,3)
    out.push_str(&format!("  \"welfare_10_5_2_3\": {},\n", jnum(cobb_douglas_welfare(10.0, 5.0, 2, 3))));

    // 2 mrs / reservation_mrs (ms=2, mt=3, sugar=10, spice=5)
    let mo = mkopt(2, 3, 10, 5.0);
    out.push_str(&format!("  \"mrs_10_5_2_3\": {},\n", jnum(mo.mrs())));
    out.push_str(&format!("  \"reservation_mrs_10_5_2_3\": {},\n", jnum(mo.reservation_mrs())));

    // 3 Optimizer SYMMETRIC settlement
    {
        let mut a = mkopt(1, 1, 2, 20.0);
        let mut b = mkopt(1, 1, 20, 2.0);
        let mut px: Vec<f64> = Vec::new();
        let did = trade_pair(&mut a, &mut b, 50, &mut px);
        let s: f64 = px.iter().map(|p| p.ln()).sum();
        let gmean = (s / px.len() as f64).exp();
        out.push_str(&format!(
            "  \"sym\": {{\"did\": {}, \"units\": {}, \"gmean\": {}, \"a_sugar\": {}, \"a_spice\": {}, \"b_sugar\": {}, \"b_spice\": {}}},\n",
            jbool(did), px.len(), jnum(gmean), a.good_sugar, jnum(a.good_spice), b.good_sugar, jnum(b.good_spice)
        ));
    }
    // 4 Optimizer ASYMMETRIC first unit (max_units = 1)
    {
        let mut a = mkopt(1, 2, 3, 30.0);
        let mut b = mkopt(2, 1, 25, 4.0);
        let mut px: Vec<f64> = Vec::new();
        let did = trade_pair(&mut a, &mut b, 1, &mut px);
        let price0 = if px.is_empty() { f64::NAN } else { px[0] };
        out.push_str(&format!(
            "  \"asy\": {{\"did\": {}, \"price0\": {}, \"a_sugar\": {}, \"a_spice\": {}, \"b_sugar\": {}, \"b_spice\": {}}},\n",
            jbool(did), jnum(price0), a.good_sugar, jnum(a.good_spice), b.good_sugar, jnum(b.good_spice)
        ));
    }
    // 5 BASIC settlement (holdings-sensitive (spice/sugar)/gamma reservation + would_cross_target; result unchanged)
    {
        let mut a = mkbasic(5, 20.0, 0.5);
        let mut b = mkbasic(20, 5.0, 2.0);
        let mut px: Vec<f64> = Vec::new();
        let did = trade_pair(&mut a, &mut b, 50, &mut px);
        out.push_str(&format!(
            "  \"basic\": {{\"did\": {}, \"units\": {}, \"a_sugar\": {}, \"a_spice\": {}, \"b_sugar\": {}, \"b_spice\": {}}},\n",
            jbool(did), px.len(), a.good_sugar, jnum(a.good_spice), b.good_sugar, jnum(b.good_spice)
        ));
    }
    // 6 reservation_check is a NO-OP: gamma is GA-determined; no within-life update, no clamp
    // (audit §5i). For the scratch agent with gamma=1.0, gamma_after must equal gamma_before.
    {
        // RNG-free; mirror reservation_check's no-op on a scratch agent.
        let before = 1.0_f64;
        let after = before; // no-op
        out.push_str(&format!(
            "  \"reservation_check\": {{\"gamma_before\": {}, \"gamma_after\": {}}},\n",
            jnum(before), jnum(after)
        ));
    }
    // 7 reproduction gift-split (theta=2, init={10,8}, good={25,20}) — RNG-free split + debit
    {
        let theta = 2.0_f64;
        let init_s = 10.0_f64;
        let init_t = 8.0_f64;
        let good_s: i64 = 25;
        let good_t = 20.0_f64;
        let crit_s = theta * init_s;
        let crit_t = theta * init_t;
        let gift_s = (crit_s / 2.0) as i64; // int() truncation
        let gift_t = crit_t / 2.0;
        let parent_s = good_s - gift_s;
        let parent_t = good_t - gift_t;
        out.push_str(&format!(
            "  \"reproduction\": {{\"crit_sugar\": {}, \"crit_spice\": {}, \"gift_sugar\": {}, \"gift_spice\": {}, \"parent_sugar\": {}, \"parent_spice\": {}, \"child_sugar\": {}, \"child_spice\": {}}},\n",
            jnum(crit_s), jnum(crit_t), gift_s, jnum(gift_t), parent_s, jnum(parent_t), gift_s, jnum(gift_t)
        ));
    }
    // 8 mutual-benefit refuse: Optimizer buyer out of sugar (mrs=inf) ⇒ price=inf ⇒ vs<price<vb fails
    {
        let mut a = mkopt(1, 1, 0, 20.0);
        let mut b = mkopt(1, 1, 20, 2.0);
        let mut px: Vec<f64> = Vec::new();
        let did = trade_pair(&mut a, &mut b, 50, &mut px);
        out.push_str(&format!(
            "  \"refuse\": {{\"did\": {}, \"units\": {}, \"a_sugar\": {}, \"a_spice\": {}, \"b_sugar\": {}, \"b_spice\": {}}}\n",
            jbool(did), px.len(), a.good_sugar, jnum(a.good_spice), b.good_sugar, jnum(b.good_spice)
        ));
    }
    out.push_str("}\n");
    print!("{out}");
    0
}

// =================================================================================================
// --stream — LIVE per-tick NDJSON to stdout (the "live native" viz tier). One compact JSON object per
// line, each flushed; NOTHING else on stdout. Additive: the default / --split / --basic / --selftest
// paths are byte-for-byte unchanged. The per-frame numbers come from `emit_frame` (the same
// computation the trace uses), so a live frame and a recorded frame agree exactly. Non-finite scalars
// (e.g. average_price before any trade) are OMITTED, never emitted bare — mirrors stream_model.run_dga.
// =================================================================================================
/// Value of a named flag: `--name value` or `--name=value`; None if absent.
fn opt_val<'a>(args: &'a [String], name: &str) -> Option<&'a str> {
    let eq = format!("{name}=");
    let mut i = 0;
    while i < args.len() {
        if args[i] == name {
            return args.get(i + 1).map(|s| s.as_str());
        }
        if let Some(rest) = args[i].strip_prefix(&eq) {
            return Some(rest);
        }
        i += 1;
    }
    None
}

fn write_dga_stream_frame(out: &mut impl Write, m: &Model, t: u64, dt_us: u64) {
    let frame = emit_frame(m, t); // same computation as the recorded trace
    let mut cells = String::from("[");
    for (i, (x, y, v)) in frame.cells.iter().enumerate() {
        if i > 0 {
            cells.push(',');
        }
        cells.push_str(&format!("[{},{},{}]", x, y, *v as i64)); // packed sugar*1000+spice (integer)
    }
    cells.push(']');
    let mut agents = String::from("[");
    for (i, (x, y)) in frame.agents.iter().enumerate() {
        if i > 0 {
            agents.push(',');
        }
        agents.push_str(&format!("[{},{}]", x, y));
    }
    agents.push(']');
    let mut sc = String::from("{");
    let mut first = true;
    for (name, v) in frame.scalars.iter() {
        if !v.is_finite() {
            continue; // OMIT NaN/non-finite (never emit bare NaN)
        }
        if !first {
            sc.push(',');
        }
        first = false;
        sc.push_str(&format!("\"{name}\":{v}"));
    }
    sc.push('}');
    writeln!(
        out,
        "{{\"kind\":\"frame\",\"t\":{t},\"dt_us\":{dt_us},\"cells\":{cells},\"agents\":{agents},\"scalars\":{sc}}}"
    )
    .unwrap();
    out.flush().unwrap();
}

fn run_stream(args: &[String]) {
    let seed: u64 = opt_val(args, "--seed").and_then(|s| s.parse().ok()).unwrap_or(42);
    let split = args.iter().any(|a| a == "--split");
    let basic_flag = args.iter().any(|a| a == "--basic");
    let evolve = args.iter().any(|a| a == "--evolve-breed");
    let basic_frac: Option<f64> = opt_val(args, "--basic-frac").and_then(|s| s.parse().ok());
    let crossover: f64 = opt_val(args, "--crossover").and_then(|s| s.parse().ok()).unwrap_or(0.5);
    let n: usize =
        opt_val(args, "--n").and_then(|s| s.parse().ok()).unwrap_or(if split { 2000 } else { 250 });
    let steps: u64 = opt_val(args, "--steps").and_then(|s| s.parse().ok()).unwrap_or(100);

    // Breed mode: the Rust model supports evolve (GA-determined) or all-Basic. Map the CLI:
    // --evolve-breed forces evolve; --basic-frac >= 1 (or --basic) forces all-Basic; else evolve.
    let basic_mode = if evolve {
        false
    } else if let Some(f) = basic_frac {
        f >= 1.0
    } else {
        basic_flag
    };

    const W: i64 = 50;
    const H: i64 = 50;
    let mut m = Model::new(
        n, W, H, 1, 6, 4, 4, 5, 25, 5, 25, crossover, seed, split, basic_mode,
    );

    let stdout = std::io::stdout();
    let mut out = stdout.lock();
    writeln!(
        out,
        "{{\"kind\":\"meta\",\"model\":\"dga\",\"grid\":{{\"width\":{W},\"height\":{H}}},\"cell_kind\":\"scalar\",\"legend\":{{\"max\":[\"sugar+spice\",\"4\"]}}}}"
    )
    .unwrap();
    out.flush().unwrap();

    write_dga_stream_frame(&mut out, &m, 0, 0);
    let mut total: u64 = 0;
    let mut last_t: u64 = 0;
    for t in 1..=steps {
        let t0 = Instant::now();
        m.step();
        let dt = t0.elapsed().as_micros() as u64;
        total += dt;
        write_dga_stream_frame(&mut out, &m, t, dt);
        last_t = t;
        if m.live_count() == 0 {
            break; // extinct — stop the live run
        }
    }
    writeln!(out, "{{\"kind\":\"done\",\"ticks\":{last_t},\"total_us\":{total}}}").unwrap();
    out.flush().unwrap();
}

/// AUGMENTED mode: run the model with the decision seam armed (disarmed by `--no-ask`; stdio transport by default); clean stdout (only "ASK <n>" lines
/// and a final "END population=.." metrics line — no human summary), so the host driver parses it
/// unambiguously. Takes `--split` (large supply-chain start) like the stream/emit paths. No trace.
pub fn run_augmented(args: &[String]) {
    let seed: u64 = opt_val(args, "--seed").and_then(|s| s.parse().ok()).unwrap_or(42);
    let split = args.iter().any(|a| a == "--split");
    let n: usize =
        opt_val(args, "--n").and_then(|s| s.parse().ok()).unwrap_or(if split { 2000 } else { 250 });
    let steps: u64 = opt_val(args, "--steps").and_then(|s| s.parse().ok()).unwrap_or(100);
    let _armed = crate::augmented::arm(!args.iter().any(|a| a == "--no-ask"));
    const W: i64 = 50;
    const H: i64 = 50;
    let mut m = Model::new(n, W, H, 1, 6, 4, 4, 5, 25, 5, 25, 0.5, seed, split, false);
    for _ in 1..=steps {
        m.step();
        if m.live_count() == 0 {
            break;
        }
    }
    crate::augmented::end(&format!("END population={}", m.live_count()));
}

/// The binary's full command line; returns the process exit code (the binary calls `exit`).
pub fn main_with_args(args: Vec<String>) -> i32 {
    if args.len() >= 2 && args[1] == "--selftest" {
        return run_selftest();
    }
    if args.iter().any(|a| a == "--augmented") {
        run_augmented(&args);
        return 0;
    }
    if args.iter().any(|a| a == "--stream") {
        run_stream(&args);
        return 0;
    }
    // OPT-IN flags, accepted in any order: --split (supply-chain split map) and --basic (breeds="basic",
    // all-Basic breed variant). The CANONICAL run (no flags = evolve, peaks) and the --split (evolve,
    // split) run stay BYTE-IDENTICAL to before; --basic is additive and gated on the evolve breed path.
    // The 2x2 matrix is {peaks,split} x {evolve,basic}. Usage: `dga [--split] [--basic] [output_path]`.
    let mut split = false;
    let mut basic = false;
    let mut out: Option<String> = None;
    for a in args.iter().skip(1) {
        match a.as_str() {
            "--split" => split = true,
            "--basic" => basic = true,
            other => {
                if out.is_none() {
                    out = Some(other.to_string());
                }
            }
        }
    }
    let out = out.unwrap_or_else(|| {
        let mut p = String::from("viz/samples/rust-dga");
        if split {
            p.push_str("-split");
        }
        if basic {
            p.push_str("-basic");
        }
        p.push_str(".trace.json");
        p
    });
    run_emit(&out, split, basic)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Two agents on a 50x50 map (torus, or bounded under `split`): agent 0 at `a` with vision 3,
    /// agent 1 at `b`.
    fn two(split: bool, a: (i64, i64), b: (i64, i64)) -> Model {
        let mut m = Model::new(2, 50, 50, 1, 6, 4, 4, 5, 25, 5, 25, 0.5, 7, split, false);
        for v in m.occ.iter_mut() {
            *v = -1;
        }
        for (k, &(x, y)) in [a, b].iter().enumerate() {
            m.agents[k].x = x;
            m.agents[k].y = y;
            let j = m.idx(x, y);
            m.occ[j] = k as i64;
        }
        m.agents[0].vision = 3;
        m
    }

    fn at(m: &Model, k: usize) -> (i64, i64) {
        (m.agents[k].x, m.agents[k].y)
    }

    #[test]
    fn relocate_stay_is_ok() {
        let mut m = two(false, (10, 10), (20, 20));
        assert_eq!(m.relocate(0, 10, 10), Ok(()));
        assert_eq!(m.relocate(0, 60, -40), Ok(())); // wraps to (10,10) on the torus
        assert_eq!(at(&m, 0), (10, 10));
    }

    #[test]
    fn relocate_on_ray_within_vision_moves() {
        let mut m = two(false, (10, 10), (20, 20));
        assert_eq!(m.relocate(0, 13, 10), Ok(()));
        assert_eq!(at(&m, 0), (13, 10));
        assert_eq!(m.occ[m.idx(10, 10)], -1);
        assert_eq!(m.occ[m.idx(13, 10)], 0);
    }

    #[test]
    fn relocate_wraps_on_torus() {
        let mut m = two(false, (0, 0), (20, 20));
        assert_eq!(m.relocate(0, -2, 0), Ok(()));
        assert_eq!(at(&m, 0), (48, 0));
        assert_eq!(m.relocate(0, 48, 51), Ok(())); // wrapped dy 1
        assert_eq!(at(&m, 0), (48, 1));
    }

    #[test]
    fn relocate_off_ray_or_beyond_vision_refused() {
        let mut m = two(false, (10, 10), (20, 20));
        assert_eq!(m.relocate(0, 11, 11), Err(MoveRefused::OutOfReach)); // diagonal
        assert_eq!(m.relocate(0, 14, 10), Err(MoveRefused::OutOfReach)); // beyond vision 3
        assert_eq!(m.relocate(0, 10, 30), Err(MoveRefused::OutOfReach));
        assert_eq!(at(&m, 0), (10, 10));
    }

    #[test]
    fn relocate_occupied_refused() {
        let mut m = two(false, (10, 10), (12, 10));
        assert_eq!(m.relocate(0, 12, 10), Err(MoveRefused::Occupied));
        assert_eq!(at(&m, 0), (10, 10));
        assert_eq!(m.occ[m.idx(12, 10)], 1);
    }

    #[test]
    fn relocate_bounded_split_refuses_off_map_no_wrap() {
        let mut m = two(true, (0, 0), (20, 20));
        assert_eq!(m.relocate(0, -1, 0), Err(MoveRefused::OffGrid));
        assert_eq!(m.relocate(0, 0, 50), Err(MoveRefused::OffGrid));
        // On the bounded map (49,0) is 49 away, not 1: no wrap.
        assert_eq!(m.relocate(0, 49, 0), Err(MoveRefused::OutOfReach));
        assert_eq!(at(&m, 0), (0, 0));
        assert_eq!(m.relocate(0, 0, 3), Ok(()));
        assert_eq!(at(&m, 0), (0, 3));
    }
}
