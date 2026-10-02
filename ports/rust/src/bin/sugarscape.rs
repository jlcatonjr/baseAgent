//! Sugarscape (Epstein & Axtell 1996, *Growing Artificial Societies*) — a PLAIN-agent model.
//!
//! The two classic carrying-capacity rules:
//!   - **Rule G (growback):** every site regrows sugar toward its fixed capacity by `growback`/tick.
//!   - **Rule M (movement):** each agent looks out to `vision` sites along the four cardinal rays,
//!     moves to the nearest *unoccupied* visible site with the most sugar (staying put competes),
//!     harvests ALL the sugar there, then pays its `metabolism`. Sugar < 0 ⇒ death, removed.
//!
//! Emergent result (no replacement): a population seeded ABOVE carrying capacity dies off to a stable
//! PLATEAU, and surviving wealth is strongly SKEWED (Gini ≫ 0) — inequality from agents that differ
//! only in vision/metabolism draws.
//!
//! POLA (doc 01 §2–§3), by ownership. A `SugarAgent` OWNS a [`SugarView`] capability plus a private
//! [`Rng`] substream (used only for the rule-M random tie-break) — and nothing else: it never holds
//! the `SugarField` (per-cell value grid) nor the `Grid` nor the model. Through the view it may *see*
//! sugar+occupancy within its own vision and *move+harvest* from its own position, and nothing more.
//! The `SugarView` lives HERE (in the model binary), built on the frozen core `Grid`, exactly as the
//! Python `SugarView` builds on `baseagent` without editing it.
//!
//! Honest ceiling: safe Rust throughout (no `unsafe`). The model shares `Grid`/`SugarField` with the
//! per-agent views via `Rc<RefCell<_>>` (std-only, offline) — memory-safe, interior mutation
//! runtime-checked; the agent still only ever holds the attenuated `SugarView`. See `capability.rs`.

use std::cell::RefCell;
use std::collections::HashMap;
use std::env;
use std::fs;
use std::io::Write;
use std::rc::Rc;
use std::time::Instant;

use baseagent::space::Cell;
use baseagent::{Agent, Capability, Grid, RandomActivation, Rng, Scheduler, Trace};
use baseagent::trace::Frame;

// ---------------------------------------------------------------------------------------------
// The environment the MODEL owns (never handed to an agent): a per-cell sugar value grid.
// ---------------------------------------------------------------------------------------------
struct SugarField {
    growback: i64,
    capacity: HashMap<Cell, i64>,
    sugar: HashMap<Cell, i64>,
}

impl SugarField {
    fn new(growback: i64) -> Self {
        SugarField { growback, capacity: HashMap::new(), sugar: HashMap::new() }
    }
    fn set_capacity(&mut self, cell: Cell, cap: i64) {
        self.capacity.insert(cell, cap);
        self.sugar.insert(cell, cap); // sites begin fully grown (classic initial condition)
    }
    fn sugar_at(&self, cell: Cell) -> i64 {
        *self.sugar.get(&cell).unwrap_or(&0)
    }
    fn harvest(&mut self, cell: Cell) -> i64 {
        let amount = *self.sugar.get(&cell).unwrap_or(&0);
        self.sugar.insert(cell, 0);
        amount
    }
    fn grow(&mut self) {
        let gb = self.growback;
        for (cell, &cap) in self.capacity.iter() {
            let s = self.sugar.get(cell).copied().unwrap_or(0);
            if s < cap {
                self.sugar.insert(*cell, (s + gb).min(cap));
            }
        }
    }
}

// ---------------------------------------------------------------------------------------------
// The scoped capability an agent IS endowed with (its entire authority over the world).
// ---------------------------------------------------------------------------------------------
/// See sugar+occupancy within THIS agent's vision (4 cardinal rays out to `vision`), and move+harvest
/// from THIS agent's position — and nothing else. Owns `Rc` clones of the model's grid + field, but
/// exposes only attenuated, self-scoped authority over them.
struct SugarView {
    grid: Rc<RefCell<Grid>>,
    field: Rc<RefCell<SugarField>>,
    id: usize,
    vision: i64,
}

impl Capability for SugarView {}

impl SugarView {
    fn here(&self) -> Cell {
        self.grid.borrow().position_of(self.id)
    }

    /// Rule-M candidate set: the own site (distance 0, always a candidate so "stay put" competes)
    /// plus every UNOCCUPIED visible site along N/S/E/W out to `vision`. Returns `(cell, sugar, dist)`.
    fn look(&self) -> Vec<(Cell, i64, i64)> {
        let g = self.grid.borrow();
        let f = self.field.borrow();
        let (cx, cy) = g.position_of(self.id);
        let here = (cx, cy);
        let mut candidates = vec![(here, f.sugar_at(here), 0)];
        for d in 1..=self.vision {
            for (dx, dy) in [(d, 0), (-d, 0), (0, d), (0, -d)] {
                if let Some(cell) = g.wrap(cx + dx, cy + dy) {
                    if cell != here && g.is_empty(cell) {
                        candidates.push((cell, f.sugar_at(cell), d));
                    }
                }
            }
        }
        candidates
    }

    fn move_to(&mut self, cell: Cell) {
        self.grid.borrow_mut().move_agent(self.id, cell);
    }

    fn harvest(&mut self) -> i64 {
        let here = self.here();
        self.field.borrow_mut().harvest(here)
    }
}

/// Route-C AUGMENTED decision seam (native-LLM mediation over stdio). Mirrors ports/c/core/ba_augmented.h
/// and the WASM model-access seam: when `--augmented` is set, each discrete choice is mediated by a host
/// (stdout "ASK <n>" / stdin "<idx>"), fail-closed to the rule on any error. Inert (zero cost) otherwise.
mod ba_augmented {
    use std::io::{self, BufRead, Write};
    use std::sync::atomic::{AtomicBool, Ordering};
    static ON: AtomicBool = AtomicBool::new(false);
    pub fn set(on: bool) { ON.store(on, Ordering::Relaxed); }
    /// Chosen index in [0,n): the host's pick when augmented + valid, else `rule` (fail-closed).
    pub fn pick(n: usize, rule: usize) -> usize {
        if !ON.load(Ordering::Relaxed) || n == 0 { return rule; }
        println!("ASK {n}");
        io::stdout().flush().ok();
        let mut line = String::new();
        if io::stdin().lock().read_line(&mut line).unwrap_or(0) == 0 { return rule; }
        match line.trim().parse::<i64>() {
            Ok(v) if v >= 0 && (v as usize) < n => v as usize,
            _ => rule, // -1 / out-of-range / unparseable -> fail closed
        }
    }
    /// NODE-UP described-index seam: emit "ASK <n> <tag> <f...>" so the HOST builds python's
    /// encode_choices prompt; replies an index. Fail-closed to `rule`.
    pub fn pick_desc(n: usize, rule: usize, tag: &str, feats: &[i64]) -> usize {
        if !ON.load(Ordering::Relaxed) || n == 0 { return rule; }
        let mut line = format!("ASK {n} {tag}");
        for v in feats { line.push_str(&format!(" {v}")); }
        println!("{line} rule {rule}"); // rule pick: host accuracy score only, never prompted
        io::stdout().flush().ok();
        let mut resp = String::new();
        if io::stdin().lock().read_line(&mut resp).unwrap_or(0) == 0 { return rule; }
        match resp.trim().parse::<i64>() {
            Ok(v) if v >= 0 && (v as usize) < n => v as usize,
            _ => rule,
        }
    }
}

// ---------------------------------------------------------------------------------------------
// The plain agent (no LLM): state + rule-M step, acting ONLY through its owned SugarView.
// ---------------------------------------------------------------------------------------------
struct SugarAgent {
    metabolism: i64,
    sugar: i64,
    alive: bool,
    view: SugarView, // scoped world capability ...
    rng: Rng,        // ... + private RNG substream for the rule-M random tie-break (POLA)
}

impl Agent for SugarAgent {
    /// Returns still-alive (WIT `step -> bool`): `false` signals the model to reap this agent.
    fn step(&mut self) -> bool {
        if !self.alive {
            return false;
        }
        // Rule M (Epstein & Axtell): the MOST sugar, the NEAREST among those, then — critically — a
        // RANDOM pick among the remaining ties. A deterministic (sugar, -dist, cell) tie-break instead
        // biases every ambiguous move one fixed way: on the concentric equal-sugar rings around each
        // peak many candidates tie on BOTH sugar and distance, so agents systematically drift toward
        // one corner (the up-left bias this replaces). A random tie-break keeps the population
        // symmetric around the peaks (still reproducible: the RNG is the agent's own seeded substream).
        // Own site is distance 0, so an agent still stays put unless a strictly-higher-sugar cell shows.
        let candidates = self.view.look();
        let max_sugar = candidates.iter().map(|&(_, s, _)| s).max().unwrap();
        let min_dist = candidates
            .iter()
            .filter(|&&(_, s, _)| s == max_sugar)
            .map(|&(_, _, d)| d)
            .min()
            .unwrap();
        let winners: Vec<Cell> = candidates
            .iter()
            .filter(|&&(_, s, d)| s == max_sugar && d == min_dist)
            .map(|&(cell, _, _)| cell)
            .collect();
        // PARITY: keep the len==1 fast path (which drew NO rng, as `choice` was never called), so the
        // non-augmented RNG stream is unchanged. When there is a real tie, draw the rule index exactly as
        // `choice` did (int_below over the winners Vec), then let the augmented seam override it
        // (fail-closed to the rule when the host is absent). The seam consumes no rng, so parity holds.
        // PARITY: draw the rule cell (no rng on the len==1 fast path). NODE-UP: the LLM then chooses among
        // ALL candidates (described sugar/distance), byte-identical to python; fail-closed to the rule.
        let rule_cell = if winners.len() == 1 { winners[0] } else { winners[self.rng.int_below(winners.len() as u32) as usize] };
        let rule_idx = candidates.iter().position(|&(c, _, _)| c == rule_cell).unwrap_or(0);
        let mut feats: Vec<i64> = Vec::with_capacity(candidates.len() * 2);
        for &(_, s, d) in &candidates { feats.push(s); feats.push(d); }
        let idx = ba_augmented::pick_desc(candidates.len(), rule_idx, "sugdesc", &feats);
        let best_cell = candidates[idx].0;

        if best_cell != self.view.here() {
            self.view.move_to(best_cell);
        }
        self.sugar += self.view.harvest();
        self.sugar -= self.metabolism;
        if self.sugar < 0 {
            self.alive = false; // starved — model removes at end of tick
        }
        self.alive
    }
}

// ---------------------------------------------------------------------------------------------
// The model: builds the sugar landscape, endows each agent with its scoped view, runs G then M.
// ---------------------------------------------------------------------------------------------
struct SugarscapeModel {
    grid: Rc<RefCell<Grid>>,
    field: Rc<RefCell<SugarField>>,
    agents: Vec<SugarAgent>,
    sched: RandomActivation,
    rng: Rng,
    seed: u64,
    width: i64,
    height: i64,
    population: Vec<f64>,
    gini_series: Vec<f64>,
    total_sugar: Vec<f64>,
}

impl SugarscapeModel {
    const RINGS: [(f64, i64); 4] = [(6.0, 4), (12.0, 3), (18.0, 2), (24.0, 1)];

    #[allow(clippy::too_many_arguments)]
    fn new(
        n: usize,
        width: i64,
        height: i64,
        growback: i64,
        vision_max: i64,
        metabolism_max: i64,
        sugar_min: i64,
        sugar_max: i64,
        seed: u64,
    ) -> Self {
        let grid = Rc::new(RefCell::new(Grid::new(width, height, true)));
        let field = Rc::new(RefCell::new(SugarField::new(growback)));
        Self::build_landscape(&field, width, height);

        let mut rng = Rng::new(seed);
        let mut cells: Vec<Cell> =
            (0..width).flat_map(|x| (0..height).map(move |y| (x, y))).collect();
        rng.shuffle(&mut cells);
        assert!(n <= cells.len(), "more agents than cells");

        let mut agents = Vec::with_capacity(n);
        for i in 0..n {
            let vision = rng.randint(1, vision_max);
            let metabolism = rng.randint(1, metabolism_max);
            let sugar = rng.randint(sugar_min, sugar_max);
            grid.borrow_mut().place(i, 1, cells[i]); // tag 1 = "an agent" (census unused here)
            let view = SugarView {
                grid: Rc::clone(&grid),
                field: Rc::clone(&field),
                id: i,
                vision,
            };
            agents.push(SugarAgent {
                metabolism,
                sugar,
                alive: true,
                view,
                rng: Rng::substream(seed, i as u64), // private stream for the rule-M random tie-break
            });
        }

        SugarscapeModel {
            grid,
            field,
            agents,
            sched: RandomActivation,
            rng,
            seed,
            width,
            height,
            population: Vec::new(),
            gini_series: Vec::new(),
            total_sugar: Vec::new(),
        }
    }

    fn build_landscape(field: &Rc<RefCell<SugarField>>, width: i64, height: i64) {
        let peaks = [
            ((0.70 * width as f64).round() as i64, (0.30 * height as f64).round() as i64),
            ((0.30 * width as f64).round() as i64, (0.70 * height as f64).round() as i64),
        ];
        let mut f = field.borrow_mut();
        for x in 0..width {
            for y in 0..height {
                let mut cap = 0;
                for (px, py) in peaks {
                    let d = (((x - px).pow(2) + (y - py).pow(2)) as f64).sqrt();
                    for (radius, ring_cap) in Self::RINGS {
                        if d <= radius {
                            cap = cap.max(ring_cap);
                            break;
                        }
                    }
                }
                f.set_capacity((x, y), cap);
            }
        }
    }

    fn reap(&mut self) {
        let mut g = self.grid.borrow_mut();
        for a in self.agents.iter() {
            if !a.alive {
                g.remove(a.view.id);
            }
        }
        drop(g);
        self.agents.retain(|a| a.alive);
    }

    fn record(&mut self) {
        self.population.push(self.agents.len() as f64);
        let wealth: Vec<f64> = self.agents.iter().map(|a| a.sugar.max(0) as f64).collect();
        self.gini_series.push(gini(&wealth));
        self.total_sugar.push(wealth.iter().sum());
    }

    fn step(&mut self) {
        self.field.borrow_mut().grow(); // Rule G
        let order = self.sched.order(self.agents.len(), &mut self.rng);
        for i in order {
            self.agents[i].step(); // Rule M
        }
        self.reap();
        self.record();
    }

    fn run(&mut self, steps: usize, frame_every: usize) -> Trace {
        let mut trace = Trace::new("sugarscape")
            .seed(self.seed)
            .grid(self.width, self.height)
            .cell_kind("scalar"); // sugar level -> D3 ramps a heatmap

        self.record(); // t=0 baseline
        trace.frames.push(self.frame(0));
        for t in 1..=steps {
            self.step();
            if t % frame_every == 0 || t == steps {
                trace.frames.push(self.frame(t as u64));
            }
        }
        trace.series("population", self.population.clone());
        trace.series("gini", self.gini_series.clone());
        trace.series("total_sugar", self.total_sugar.clone());
        trace
    }

    /// A trace frame = the sugar landscape (scalar cells with sugar > 0). The canonical Sugarscape
    /// viz: watch the mountains deplete and regrow as the population migrates and dies off.
    fn frame(&self, t: u64) -> Frame {
        let mut frame = Frame::new(t);
        let f = self.field.borrow();
        let mut cells: Vec<(Cell, i64)> = f.sugar.iter().map(|(&c, &s)| (c, s)).collect();
        cells.sort_by_key(|&((x, y), _)| (x, y));
        for ((x, y), s) in cells {
            if s > 0 {
                frame.cells.push((x, y, s as f64));
            }
        }
        // Agent positions overlay (markers on top of the sugar heatmap) so the agents are visible —
        // otherwise the trace shows only the landscape (the "agents not drawn" defect).
        let g = self.grid.borrow();
        for a in self.agents.iter() {
            let (x, y) = g.position_of(a.view.id);
            frame.agents.push((x, y));
        }
        drop(g);
        frame
            .scalar("population", *self.population.last().unwrap_or(&0.0))
            .scalar("gini", *self.gini_series.last().unwrap_or(&0.0))
    }
}

/// Gini coefficient of non-negative wealth (0 = equal, → 1 = concentrated). Ordered-sample form.
fn gini(values: &[f64]) -> f64 {
    let mut xs: Vec<f64> = values.to_vec();
    xs.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let n = xs.len();
    let total: f64 = xs.iter().sum();
    if n == 0 || total == 0.0 {
        return 0.0;
    }
    let mut cum = 0.0;
    for (i, x) in xs.iter().enumerate() {
        cum += (i as f64 + 1.0) * x;
    }
    (2.0 * cum) / (n as f64 * total) - (n as f64 + 1.0) / n as f64
}

// =================================================================================================
// --stream — LIVE per-tick NDJSON to stdout (the "live native" viz tier). One compact JSON object per
// line, each flushed; NOTHING else on stdout. Additive: the default (no --stream) path is unchanged.
// Field names/shapes mirror viz/stream_model.py's run_sugarscape (scalars = the record() computation).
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

fn write_sugarscape_frame(out: &mut impl Write, m: &SugarscapeModel, t: u64, dt_us: u64) {
    // cells: sugar level > 0, iterated deterministically over the grid.
    let mut cells = String::from("[");
    {
        let f = m.field.borrow();
        let mut first = true;
        for y in 0..m.height {
            for x in 0..m.width {
                let s = f.sugar_at((x, y));
                if s > 0 {
                    if !first {
                        cells.push(',');
                    }
                    first = false;
                    cells.push_str(&format!("[{},{},{}]", x, y, s));
                }
            }
        }
    }
    cells.push(']');
    // agents overlay
    let mut agents = String::from("[");
    {
        let g = m.grid.borrow();
        for (i, a) in m.agents.iter().enumerate() {
            let (x, y) = g.position_of(a.view.id);
            if i > 0 {
                agents.push(',');
            }
            agents.push_str(&format!("[{},{}]", x, y));
        }
    }
    agents.push(']');
    // scalars: the record() computation (wealth = sugar clamped at 0).
    let wealth: Vec<f64> = m.agents.iter().map(|a| a.sugar.max(0) as f64).collect();
    let population = m.agents.len();
    let total_sugar_held: f64 = wealth.iter().sum();
    let gv = gini(&wealth);
    writeln!(
        out,
        "{{\"kind\":\"frame\",\"t\":{t},\"dt_us\":{dt_us},\"cells\":{cells},\"agents\":{agents},\"scalars\":{{\"population\":{population},\"total_sugar_held\":{total_sugar_held},\"gini\":{gv}}}}}"
    )
    .unwrap();
    out.flush().unwrap();
}

fn run_stream(args: &[String]) {
    let seed: u64 = opt_val(args, "--seed").and_then(|s| s.parse().ok()).unwrap_or(42);
    let n: usize = opt_val(args, "--n").and_then(|s| s.parse().ok()).unwrap_or(400);
    let steps: usize = opt_val(args, "--steps").and_then(|s| s.parse().ok()).unwrap_or(60);

    let stdout = std::io::stdout();
    let mut out = stdout.lock();

    let mut model = SugarscapeModel::new(n, 50, 50, 1, 6, 4, 5, 25, seed);
    let maxcap = model.field.borrow().capacity.values().copied().max().unwrap_or(1).max(1);
    writeln!(
        out,
        "{{\"kind\":\"meta\",\"model\":\"sugarscape\",\"grid\":{{\"width\":{},\"height\":{}}},\"cell_kind\":\"scalar\",\"legend\":{{\"max\":[\"sugar\",\"{}\"]}}}}",
        model.width, model.height, maxcap
    )
    .unwrap();
    out.flush().unwrap();

    write_sugarscape_frame(&mut out, &model, 0, 0);
    let mut total: u64 = 0;
    for t in 1..=steps {
        let t0 = Instant::now();
        model.step();
        let dt = t0.elapsed().as_micros() as u64;
        total += dt;
        write_sugarscape_frame(&mut out, &model, t as u64, dt);
    }
    writeln!(out, "{{\"kind\":\"done\",\"ticks\":{steps},\"total_us\":{total}}}").unwrap();
    out.flush().unwrap();
}

/// AUGMENTED mode: run the model with the stdio decision seam armed; clean stdout (only "ASK <n>" lines
/// and a final "END population=.. gini=.." metrics line — no human summary), so the host driver parses
/// it unambiguously. The trace is not emitted here.
fn run_augmented(args: &[String]) {
    let seed: u64 = opt_val(args, "--seed").and_then(|s| s.parse().ok()).unwrap_or(42);
    let steps: usize = opt_val(args, "--steps").and_then(|s| s.parse().ok()).unwrap_or(40);
    let n: usize = opt_val(args, "--n").and_then(|s| s.parse().ok()).unwrap_or(400);
    ba_augmented::set(true);
    let mut model = SugarscapeModel::new(n, 50, 50, 1, 6, 4, 5, 25, seed);
    let _ = model.run(steps, 5);
    let population = model.population.last().copied().unwrap_or(0.0) as usize;
    let gini_final = model.gini_series.last().copied().unwrap_or(0.0);
    println!("END population={population} gini={gini_final:.6}");
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.iter().any(|a| a == "--augmented") {
        return run_augmented(&args);
    }
    if args.iter().any(|a| a == "--stream") {
        return run_stream(&args);
    }
    let out = args.get(1).cloned().unwrap_or_else(|| "sugarscape.trace.json".to_string());
    let seed: u64 = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(42);
    let steps: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(150);

    let mut model = SugarscapeModel::new(400, 50, 50, 1, 6, 4, 5, 25, seed);
    let trace = model.run(steps, 5);

    let pop = &model.population;
    let start = pop.first().copied().unwrap_or(0.0) as usize;
    let peak = pop.iter().cloned().fold(0.0_f64, f64::max) as usize;
    let final_pop = pop.last().copied().unwrap_or(0.0) as usize;
    let min_pop = pop.iter().cloned().fold(f64::INFINITY, f64::min) as usize;
    let final_gini = model.gini_series.last().copied().unwrap_or(0.0);

    println!("Sugarscape carrying capacity (seed {seed}, {steps} ticks)");
    println!("  population: start = {start}  peak = {peak}  min = {min_pop}  final = {final_pop}");
    println!("  carrying capacity (final plateau) ~= {final_pop}");
    println!("  final Gini (surviving wealth) = {final_gini:.3}");
    println!("  EXPECT: seeded above capacity -> die-off to a stable plateau; Gini well above 0");

    fs::write(&out, trace.to_json()).expect("failed to write trace");
    println!("  wrote trace: {out}");
}
