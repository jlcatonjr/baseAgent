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
use std::io::Write;
use std::rc::Rc;
use std::time::Instant;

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

    /// Rich-context variant: emit "ASK <n> <ctx0> <ctx1> ... <ctx_{n-1}>" so the HOST can build a prompt
    /// listing each option with its pre-computed value (schelling same-kind fraction), IDENTICAL to the
    /// WASM host's rich prompt. The host still replies a single index; fail-closed to the rule. `ctx` has
    /// `n` doubles (one per option). Mirrors ports/c/core/ba_augmented.h::ba_augmented_pick_ctx.
    pub fn pick_ctx(n: usize, rule: usize, ctx: &[f64]) -> usize {
        if !ON.load(Ordering::Relaxed) || n == 0 { return rule; }
        let mut line = format!("ASK {n}");
        for v in ctx { line.push_str(&format!(" {v:.4}")); }
        println!("{line} rule {rule}"); // rule pick: host accuracy score only, never prompted
        io::stdout().flush().ok();
        let mut resp = String::new();
        if io::stdin().lock().read_line(&mut resp).unwrap_or(0) == 0 { return rule; }
        match resp.trim().parse::<i64>() {
            Ok(v) if v >= 0 && (v as usize) < n => v as usize,
            _ => rule, // -1 / out-of-range / unparseable -> fail closed
        }
    }
}

impl Agent for SchellingAgent {
    fn step(&mut self) -> bool {
        if self.happy() {
            return true;
        }
        let mut empties = self.locale.empty_cells();
        empties.truncate(8); // cap 8 to match the WASM host
        let n = empties.len();
        if n > 0 {
            // UNIFORM DECISION (matches the WASM host): options = {0: STAY, 1..n: move to one of up to 8
            // nearby empty cells}, each labelled with its pre-computed same-kind fraction. The rich prompt
            // is built host-side from the emitted fractions.
            let mut ctx = Vec::with_capacity(n + 1);
            let (same, other) = self.locale.census(); // option 0 = STAY: the agent's current fraction
            let total = same + other;
            ctx.push(if total == 0 { 1.0 } else { same as f64 / total as f64 });
            for &c in &empties {
                ctx.push(self.locale.frac_at(c));
            }
            // PARITY: the rule moves to a RANDOM empty (never stays) — draw int_below(n) exactly as before
            // and map to option index 1..=n. The augmented seam may override to any of the n+1 options
            // (incl. STAY), fail-closed to this rule when the host is absent.
            let rule_idx = 1 + self.rng.int_below(n as u32) as usize;
            let pick = ba_augmented::pick_ctx(n + 1, rule_idx, &ctx);
            if pick > 0 {
                self.locale.move_to(empties[pick - 1]); // pick == 0 → STAY (no move)
            }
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
    num_types: u32,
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
        num_types: u32,
        threshold: f64,
        radius: i64,
        move_radius: i64,
        seed: u64,
    ) -> Self {
        // numTypes generalizes the classic 2-kind model to N kinds (viz "Round 2" spec). Clamped to
        // [2, 10]; the two-kind default preserves the exact original minorityShare partition so
        // existing samples/tests are unchanged. Mirrors schelling.mjs:85.
        let num_types = num_types.clamp(2, 10);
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
            // 2-kind: keep the original minorityShare split (bit-for-bit backward compatible).
            // N-kind (num_types > 2): assign evenly across kinds over the shuffled cells. Mirrors
            // schelling.mjs:96.
            let kind: u32 =
                if num_types == 2 { if i < n_minority { 0 } else { 1 } } else { i as u32 % num_types };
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
            num_types,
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

// =================================================================================================
// --stream — LIVE per-tick NDJSON to stdout (the "live native" viz tier). One compact JSON object per
// line, each flushed; NOTHING else on stdout. Additive: the default (no --stream) path is unchanged.
// Field names/shapes mirror viz/stream_model.py's run_schelling.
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

fn write_schelling_frame(out: &mut impl Write, m: &SchellingModel, t: u64, dt_us: u64) {
    let mut cells = String::from("[");
    for (i, ((x, y), tag)) in m.grid.borrow().occupied().into_iter().enumerate() {
        if i > 0 {
            cells.push(',');
        }
        cells.push_str(&format!("[{},{},{}]", x, y, tag + 1));
    }
    cells.push(']');
    let seg = m.mean_same_kind_fraction();
    let unhappy = m.count_unhappy();
    writeln!(
        out,
        "{{\"kind\":\"frame\",\"t\":{t},\"dt_us\":{dt_us},\"cells\":{cells},\"scalars\":{{\"segregation\":{seg},\"unhappy\":{unhappy}}}}}"
    )
    .unwrap();
    out.flush().unwrap();
}

fn run_stream(args: &[String]) {
    let seed: u64 = opt_val(args, "--seed").and_then(|s| s.parse().ok()).unwrap_or(42);
    let steps: usize = opt_val(args, "--steps").and_then(|s| s.parse().ok()).unwrap_or(60);
    let threshold: f64 = opt_val(args, "--threshold").and_then(|s| s.parse().ok()).unwrap_or(0.55);
    // N-type + %-vacant parity with the endo.js live engine (schelling.mjs). num_types clamped to
    // [2, 10]; pct_vacant clamped to [0.0, 0.9]; density = 1 - pct_vacant.
    let num_types: u32 =
        opt_val(args, "--num-types").and_then(|s| s.parse().ok()).unwrap_or(2).clamp(2, 10);
    let pct_vacant: f64 =
        opt_val(args, "--pct-vacant").and_then(|s| s.parse().ok()).unwrap_or(0.2_f64).clamp(0.0, 0.9);
    let density = 1.0 - pct_vacant;

    let stdout = std::io::stdout();
    let mut out = stdout.lock();

    let mut model = SchellingModel::new(30, 30, density, 0.5, num_types, threshold, 1, 6, seed);

    // HSL categorical legend mirroring schellingLegend() (schelling.mjs:187): key 0 = empty (dark),
    // keys 1..=num_types = 0-based types coloured hsl(round((k-1)/num_types*360),70%,50%).
    let mut legend = String::from("{\"0\":[\"empty\",\"#1a1d26\"]");
    for k in 1..=model.num_types {
        let hue = ((k - 1) as f64 / model.num_types as f64 * 360.0).round() as i64;
        legend.push_str(&format!(",\"{}\":[\"type {}\",\"hsl({},70%,50%)\"]", k, k - 1, hue));
    }
    legend.push('}');

    writeln!(
        out,
        "{{\"kind\":\"meta\",\"model\":\"schelling\",\"grid\":{{\"width\":{},\"height\":{}}},\"cell_kind\":\"categorical\",\"legend\":{}}}",
        model.width, model.height, legend
    )
    .unwrap();
    out.flush().unwrap();

    write_schelling_frame(&mut out, &model, 0, 0);
    let mut total: u64 = 0;
    let mut ticks: u64 = steps as u64;
    for t in 1..=steps {
        let t0 = Instant::now();
        model.step();
        let dt = t0.elapsed().as_micros() as u64;
        total += dt;
        write_schelling_frame(&mut out, &model, t as u64, dt);
        // Real convergence stop: once nobody is unhappy the configuration is quiescent. The final
        // frame above is already emitted; record the actual tick count and stop early.
        if t > 3 && model.count_unhappy() == 0 {
            ticks = t as u64;
            break;
        }
    }
    writeln!(out, "{{\"kind\":\"done\",\"ticks\":{ticks},\"total_us\":{total}}}").unwrap();
    out.flush().unwrap();
}

/// AUGMENTED mode: run the model with the stdio decision seam armed; clean stdout (only "ASK <n>" lines
/// and a final "END seg0=.. segF=.." metrics line — no human summary), so the host driver parses it
/// unambiguously. The trace is not emitted here.
fn run_augmented(args: &[String]) {
    let seed: u64 = opt_val(args, "--seed").and_then(|s| s.parse().ok()).unwrap_or(42);
    let steps: usize = opt_val(args, "--steps").and_then(|s| s.parse().ok()).unwrap_or(40);
    let threshold: f64 = opt_val(args, "--threshold").and_then(|s| s.parse().ok()).unwrap_or(0.55);
    ba_augmented::set(true);
    let mut model = SchellingModel::new(30, 30, 0.80, 0.5, 2, threshold, 1, 6, seed);
    let _ = model.run(steps, 3);
    let seg0 = model.seg.first().copied().unwrap_or(0.0);
    let segf = model.seg.last().copied().unwrap_or(0.0);
    println!("END seg0={seg0:.6} segF={segf:.6}");
}

fn main() {
    // Optional args: <out_path> <seed> <steps>
    let args: Vec<String> = env::args().collect();
    if args.iter().any(|a| a == "--augmented") {
        return run_augmented(&args);
    }
    if args.iter().any(|a| a == "--stream") {
        return run_stream(&args);
    }
    let out = args.get(1).cloned().unwrap_or_else(|| "schelling.trace.json".to_string());
    let seed: u64 = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(42);
    let steps: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(60);

    let mut model = SchellingModel::new(30, 30, 0.80, 0.5, 2, 0.55, 1, 6, seed);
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
