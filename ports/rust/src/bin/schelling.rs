//! Schelling segregation (Schelling 1971) — a PLAIN-agent model on the frozen baseAgent core.
//!
//! Each agent is content while the same-kind fraction of its *occupied* neighbours meets a threshold,
//! and relocates to a nearby empty cell otherwise. The famous emergent result: a *mild* individual
//! same-kind preference (a threshold well below a majority) drives the whole population into strongly
//! SEGREGATED clusters — the segregation index rises far above what any single agent "wants".
//!
//! POLA (doc 01 §2–§3), made structural by Rust ownership:
//!
//! * A `SchellingAgent` OWNS exactly two capabilities — a [`Locale`] (the WIT `locale`/census) and an
//!   [`Rng`] — and nothing else. It has no `model` field and no `Grid` field, so it *cannot name* the
//!   world; its entire authority is those two owned handles. This is the compile-time version of the
//!   Python model's "endow with a narrow census + a private RNG".
//! * The census returns **integer counts by tag** (`Locale::census`), never neighbour objects — the
//!   grid stores occupants as `(id, tag)`, so a neighbour's identity/state is unreachable by
//!   construction. `&mut` on `Locale::move_to` serializes relocation through the single owner.
//!
//! Honest ceiling: this is safe Rust (no `unsafe`), so — unlike the Python/C anchors — there is no
//! reflection/pointer escape from the endowment. The residuals are the crate-wide ones in
//! `capability.rs` (interior `Rc<RefCell>` sharing of the model-owned grid is runtime-checked;
//! Route-C FFI forgeability would apply only to a raw-pointer path this model does not use).

use std::cell::RefCell;
use std::env;
use std::fs;
use std::rc::Rc;

use baseagent::space::Locale;
use baseagent::{Agent, Grid, RandomActivation, Rng, Scheduler, Trace};
use baseagent::trace::Frame;

/// A plain (no-LLM) Schelling agent. Its two owned fields ARE its endowment.
struct SchellingAgent {
    kind: u32,        // public categorical tag (0 or 1); the ONLY thing a census reads
    threshold: f64,
    locale: Locale,   // owned capability (WIT `own` == move-in): spatial census + move
    rng: Rng,         // owned capability: private randomness for move choice
}

impl SchellingAgent {
    /// Content iff the same-kind fraction of occupied neighbours meets the threshold. An isolated
    /// agent (no occupied neighbours) is content by convention (classic Schelling), so isolation
    /// never triggers a move.
    fn happy(&self) -> bool {
        let (same, other) = self.locale.census();
        let total = same + other;
        if total == 0 {
            true
        } else {
            (same as f64) / (total as f64) >= self.threshold
        }
    }
}

impl Agent for SchellingAgent {
    fn step(&mut self) -> bool {
        if self.happy() {
            return true;
        }
        let empties = self.locale.empty_cells();
        if let Some(&target) = self.rng.choice(&empties) {
            self.locale.move_to(target);
        }
        true // Schelling agents never die
    }
}

/// Owns the grid + population; endows each agent with its scoped locale + private RNG (authority
/// root — capabilities flow strictly DOWN from here to the agents).
struct SchellingModel {
    grid: Rc<RefCell<Grid>>,
    agents: Vec<SchellingAgent>, // agent i has grid id i (Schelling never removes, so id == index)
    sched: RandomActivation,
    rng: Rng,
    seed: u64,
    width: i64,
    height: i64,
    seg: Vec<f64>,
    unhappy: Vec<f64>,
}

impl SchellingModel {
    #[allow(clippy::too_many_arguments)]
    fn new(
        width: i64,
        height: i64,
        density: f64,
        minority_share: f64,
        threshold: f64,
        radius: i64,
        move_radius: i64,
        seed: u64,
    ) -> Self {
        let grid = Rc::new(RefCell::new(Grid::new(width, height, true)));
        let mut rng = Rng::new(seed);

        // Shuffle all cells, then fill the first `n_agents` of them (leaves mobility headroom).
        let mut cells: Vec<(i64, i64)> =
            (0..width).flat_map(|x| (0..height).map(move |y| (x, y))).collect();
        rng.shuffle(&mut cells);
        let n_agents = ((width * height) as f64 * density).round() as usize;
        let n_minority = (n_agents as f64 * minority_share).round() as usize;

        let mut agents = Vec::with_capacity(n_agents);
        for i in 0..n_agents {
            let kind: u32 = if i < n_minority { 0 } else { 1 };
            grid.borrow_mut().place(i, kind, cells[i]); // place first — locale binds to position
            let locale = Locale::new(Rc::clone(&grid), i, kind, radius, move_radius, true);
            agents.push(SchellingAgent {
                kind,
                threshold,
                locale,
                rng: Rng::substream(seed, i as u64),
            });
        }

        SchellingModel {
            grid,
            agents,
            sched: RandomActivation,
            rng,
            seed,
            width,
            height,
            seg: Vec::new(),
            unhappy: Vec::new(),
        }
    }

    /// Mean over agents of (same-kind occupied neighbours / all occupied neighbours). Computed by the
    /// MODEL from the grid it owns — NOT through an agent capability (the authority root observes the
    /// world directly). Agents with no occupied neighbours are omitted (fraction undefined).
    fn mean_same_kind_fraction(&self) -> f64 {
        let g = self.grid.borrow();
        let mut fracs = Vec::new();
        for (id, agent) in self.agents.iter().enumerate() {
            let (same, other) = g.census_at(g.position_of(id), agent.kind, 1, true);
            let total = same + other;
            if total > 0 {
                fracs.push(same as f64 / total as f64);
            }
        }
        if fracs.is_empty() {
            0.0
        } else {
            fracs.iter().sum::<f64>() / fracs.len() as f64
        }
    }

    fn count_unhappy(&self) -> usize {
        self.agents.iter().filter(|a| !a.happy()).count()
    }

    fn record(&mut self) {
        self.seg.push(self.mean_same_kind_fraction());
        self.unhappy.push(self.count_unhappy() as f64);
    }

    fn step(&mut self) {
        let order = self.sched.order(self.agents.len(), &mut self.rng);
        for i in order {
            self.agents[i].step();
        }
        self.record();
    }

    /// Run `steps` ticks, recording a baseline at t=0. Snapshots a trace frame every `frame_every`.
    fn run(&mut self, steps: usize, frame_every: usize) -> Trace {
        let mut trace = Trace::new("schelling")
            .seed(self.seed)
            .grid(self.width, self.height)
            .cell_kind("categorical")
            .legend_entry("0", "empty", "#eeeeee")
            .legend_entry("1", "type A", "#1f77b4")
            .legend_entry("2", "type B", "#d62728");

        self.record(); // t=0 baseline
        trace.frames.push(self.frame(0));
        for t in 1..=steps {
            self.step();
            if t % frame_every == 0 || t == steps {
                trace.frames.push(self.frame(t as u64));
            }
        }
        trace.series("segregation", self.seg.clone());
        trace.series("unhappy", self.unhappy.clone());
        trace
    }

    fn frame(&self, t: u64) -> Frame {
        let mut frame = Frame::new(t);
        for ((x, y), tag) in self.grid.borrow().occupied() {
            // legend value = tag + 1 (1 = type A, 2 = type B); empty cells are omitted (background).
            frame.cells.push((x, y, (tag + 1) as f64));
        }
        frame
            .scalar("segregation", *self.seg.last().unwrap_or(&0.0))
            .scalar("unhappy", *self.unhappy.last().unwrap_or(&0.0))
    }
}

fn main() {
    // Optional args: <out_path> <seed> <steps>
    let args: Vec<String> = env::args().collect();
    let out = args.get(1).cloned().unwrap_or_else(|| "schelling.trace.json".to_string());
    let seed: u64 = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(42);
    let steps: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(60);

    let mut model = SchellingModel::new(30, 30, 0.80, 0.5, 0.55, 1, 6, seed);
    let trace = model.run(steps, 3);

    let seg0 = model.seg.first().copied().unwrap_or(0.0);
    let seg_final = model.seg.last().copied().unwrap_or(0.0);
    let unhappy_final = model.unhappy.last().copied().unwrap_or(0.0) as usize;

    println!("Schelling segregation (seed {seed}, {steps} ticks)");
    println!("  segregation index: start = {seg0:.3}  ->  final = {seg_final:.3}");
    println!("  unhappy agents:    final = {unhappy_final}");
    println!("  EXPECT: segregation rises well above the 0.55 threshold (~0.80-0.90); unhappy -> ~0");

    fs::write(&out, trace.to_json()).expect("failed to write trace");
    println!("  wrote trace: {out}");
}
