//! Axtell firm-formation model (Axtell 1999) — a PLAIN-agent, NON-spatial model on the Rust
//! baseAgent core. Faithful port of Schuler's continuous-effort semantic baseline
//! (github.com/jsschuler/firmsAgents) and a mirror of `models/axtell_firms.py`.
//!
//! Firms emerge among heterogeneous agents with local increasing returns to effort
//! (`O(E)=aE+bE^β`) and EQUAL profit sharing; equal sharing makes a large firm's per-member payoff
//! insensitive to any one member's effort, so effort collapses to free-riding, agents migrate, and
//! large firms decline — a right-skewed firm-size distribution over perpetual micro-churn. Economics
//! match Schuler line-for-line (Production/Utility/BestResponse/Candidates).
//!
//! POLA (wit `interface firm`), by OWNERSHIP. An `AxtellAgent` OWNS exactly a [`FirmView`] (enumerate
//! candidate firms = own ∪ neighbours' ∪ a fresh startup; read a candidate's AGGREGATE conditions
//! (others' effort, size) as counts-not-objects; commit its chosen (effort, firm)) plus an [`Rng`],
//! and its `theta` as ordinary private state. It cannot touch the registry object, another agent, or
//! a neighbour's private θ — its whole authority is those owned fields. The `FirmRegistry` (world
//! object) and `FirmView` (the attenuating capability) live HERE, on the frozen core. Rust makes the
//! POLA invariant COMPILE-TIME: `own` = move, `borrow` = `&mut`; a plain agent literally cannot name
//! the registry except through the shared handle. Honest ceiling: safe Rust (no `unsafe`); the
//! registry is shared via `Rc<RefCell<_>>` (memory-safe, interior mutation runtime-checked).
//!
//! Build/run (rustc is operator-OOB in-session — authored for correctness against the Python oracle):
//!     cargo run --bin axtell_firms -- [out.json] [seed] [periods] [n_max]

use std::cell::RefCell;
use std::env;
use std::fs;
use std::io::Write;
use std::rc::Rc;
use std::time::Instant;

use baseagent::{Agent, Rng, Trace};

// -- parameters (Schuler Params.jl) --------------------------------------------------------------
#[derive(Clone, Copy)]
struct Params {
    n_max: usize,
    a: f64,
    b: f64,
    beta: f64,
    neighbors_per_agent: usize,
    initial_effort: f64,
    optimization_tolerance: f64,
    utility_tolerance: f64,
}

fn base_params(n_max: usize) -> Params {
    Params {
        n_max,
        a: 1.0,
        b: 1.0,
        beta: 2.0,
        neighbors_per_agent: 2,
        initial_effort: 0.5,
        optimization_tolerance: 1e-10,
        utility_tolerance: 1e-12,
    }
}

// -- pure economic primitives (verbatim-equivalent to Schuler's Julia) ---------------------------
fn production(total_effort: f64, p: &Params) -> f64 {
    p.a * total_effort + p.b * total_effort.powf(p.beta)
}

fn utility(theta: f64, effort: f64, others: f64, firm_size: usize, p: &Params) -> f64 {
    if !(0.0..=1.0).contains(&theta) {
        return f64::NEG_INFINITY;
    }
    if !(0.0..=1.0).contains(&effort) {
        return f64::NEG_INFINITY;
    }
    if firm_size == 0 {
        return f64::NEG_INFINITY;
    }
    let income = production(effort + others, p) / firm_size as f64;
    if income < 0.0 {
        return f64::NEG_INFINITY;
    }
    income.powf(theta) * (1.0 - effort).powf(1.0 - theta)
}

/// Golden-section search on [0,1] to tolerance, then argmax over {0, interior, 1} (BestResponse.jl).
fn optimal_effort(theta: f64, others: f64, firm_size: usize, p: &Params) -> f64 {
    let mut left = 0.0_f64;
    let mut right = 1.0_f64;
    let ratio = (5.0_f64.sqrt() - 1.0) / 2.0;
    let mut x1 = right - ratio * (right - left);
    let mut x2 = left + ratio * (right - left);
    while right - left > p.optimization_tolerance {
        if utility(theta, x1, others, firm_size, p) < utility(theta, x2, others, firm_size, p) {
            left = x1;
            x1 = x2;
            x2 = left + ratio * (right - left);
        } else {
            right = x2;
            x2 = x1;
            x1 = right - ratio * (right - left);
        }
    }
    let choices = [0.0, (left + right) / 2.0, 1.0];
    let mut best = 0usize;
    let mut bv = utility(theta, choices[0], others, firm_size, p);
    for i in 1..3 {
        let v = utility(theta, choices[i], others, firm_size, p);
        if v > bv {
            bv = v;
            best = i;
        }
    }
    choices[best]
}

// -- the world object (authority root): a firm registry over the population (MODEL-owned) ---------
#[derive(Clone)]
struct AgentRecord {
    aid: usize, // 1..=n
    #[allow(dead_code)]
    theta: f64,
    effort: f64,
    firm_id: u64,
    neighbors: Vec<usize>,
    #[allow(dead_code)]
    compute: f64, // inert extension scaffolding
    #[allow(dead_code)]
    parent: Option<usize>,
    #[allow(dead_code)]
    specialization: i32,
}

struct FirmRegistry {
    records: Vec<AgentRecord>, // indexed by aid-1
    next_firm_id: u64,
}

impl FirmRegistry {
    fn record(&self, aid: usize) -> &AgentRecord {
        &self.records[aid - 1]
    }
    fn firm_members_count(&self, firm_id: u64) -> usize {
        self.records.iter().filter(|r| r.firm_id == firm_id).count()
    }
    fn others_effort(&self, firm_id: u64, exclude: usize) -> f64 {
        self.records
            .iter()
            .filter(|r| r.firm_id == firm_id && r.aid != exclude)
            .map(|r| r.effort)
            .sum()
    }
    fn firm_effort(&self, firm_id: u64) -> f64 {
        self.records.iter().filter(|r| r.firm_id == firm_id).map(|r| r.effort).sum()
    }
    fn active_firm_ids(&self) -> Vec<u64> {
        let mut ids: Vec<u64> = self.records.iter().map(|r| r.firm_id).collect();
        ids.sort_unstable();
        ids.dedup();
        ids
    }
    fn commit(&mut self, owner: usize, firm_id: u64, effort: f64, startup: bool) {
        let rec = &mut self.records[owner - 1];
        rec.effort = effort;
        rec.firm_id = firm_id;
        if startup {
            self.next_firm_id += 1;
        }
    }
}

#[derive(Clone, Copy)]
struct FirmCandidate {
    firm_id: u64,
    startup: bool,
}

/// The scoped capability, bound to ONE owner id; attenuates the registry to candidate enumeration,
/// aggregate conditions, and a single bound commit. No registry, no other agent, no neighbour θ.
struct FirmView {
    registry: Rc<RefCell<FirmRegistry>>,
    owner: usize,
}

impl FirmView {
    fn candidate_firms(&self) -> Vec<FirmCandidate> {
        let reg = self.registry.borrow();
        let me = reg.record(self.owner);
        let mut out = vec![FirmCandidate { firm_id: me.firm_id, startup: false }];
        for &nb in &me.neighbors {
            let nb_firm = reg.record(nb).firm_id;
            if !out.iter().any(|c| c.firm_id == nb_firm) {
                out.push(FirmCandidate { firm_id: nb_firm, startup: false });
            }
        }
        out.push(FirmCandidate { firm_id: reg.next_firm_id, startup: true });
        out
    }
    fn conditions(&self, c: FirmCandidate) -> (f64, usize) {
        if c.startup {
            return (0.0, 1);
        }
        let reg = self.registry.borrow();
        let me = reg.record(self.owner);
        let members = reg.firm_members_count(c.firm_id);
        let others = reg.others_effort(c.firm_id, self.owner);
        let size = members + if me.firm_id == c.firm_id { 0 } else { 1 };
        (others, size)
    }
    fn commit(&self, c: FirmCandidate, effort: f64) {
        self.registry.borrow_mut().commit(self.owner, c.firm_id, effort, c.startup);
    }
}

// -- the agent: a plain, POLA-endowed Axtell agent (whole authority = owned FirmView + Rng) --------
struct AxtellAgent {
    theta: f64,
    params: Params,
    firm: FirmView, // owned capability
    rng: Rng,       // owned capability
}

impl Agent for AxtellAgent {
    fn step(&mut self) -> bool {
        let candidates = self.firm.candidate_firms();
        let mut alts: Vec<(FirmCandidate, f64, f64)> = Vec::with_capacity(candidates.len());
        let mut max_w = f64::NEG_INFINITY;
        for c in candidates {
            let (others, size) = self.firm.conditions(c);
            let effort = optimal_effort(self.theta, others, size, &self.params);
            let welfare = utility(self.theta, effort, others, size, &self.params);
            if welfare > max_w {
                max_w = welfare;
            }
            alts.push((c, effort, welfare));
        }
        // ties within utility_tolerance broken by a private draw (choose_alternative).
        let tied: Vec<&(FirmCandidate, f64, f64)> =
            alts.iter().filter(|a| max_w - a.2 <= self.params.utility_tolerance).collect();
        let pick = tied[self.rng.randint(0, tied.len() as i64 - 1) as usize];
        self.firm.commit(pick.0, pick.1);
        true
    }
}

// -- the model (authority root) ------------------------------------------------------------------
struct AxtellModel {
    registry: Rc<RefCell<FirmRegistry>>,
    agents: Vec<AxtellAgent>,
    rng: Rng,
    params: Params,
}

impl AxtellModel {
    fn new(seed: u64, params: Params) -> Self {
        let n = params.n_max;
        let mut rng = Rng::new(seed);
        let mut records: Vec<AgentRecord> = Vec::with_capacity(n);
        for aid in 1..=n {
            let mut pool: Vec<usize> = (1..=n).filter(|&i| i != aid).collect();
            let mut neighbors = Vec::with_capacity(params.neighbors_per_agent);
            for _ in 0..params.neighbors_per_agent {
                let idx = rng.int_below(pool.len() as u32) as usize;
                neighbors.push(pool.swap_remove(idx));
            }
            records.push(AgentRecord {
                aid,
                theta: rng.next_f64(),
                effort: params.initial_effort,
                firm_id: aid as u64,
                neighbors,
                compute: 0.0,
                parent: None,
                specialization: 0,
            });
        }
        let registry = Rc::new(RefCell::new(FirmRegistry { records, next_firm_id: (n + 1) as u64 }));

        let mut agents = Vec::with_capacity(n);
        for aid in 1..=n {
            let theta = registry.borrow().record(aid).theta;
            agents.push(AxtellAgent {
                theta,
                params,
                firm: FirmView { registry: Rc::clone(&registry), owner: aid },
                rng: Rng::substream(seed, aid as u64),
            });
        }
        AxtellModel { registry, agents, rng: Rng::new(seed), params }
    }

    /// One reporting period = n_max asynchronous single-agent events (uniform activated agent).
    /// The nine inert extension operators (Schuler Extensions.jl) are identities — recovery invariant.
    fn run_period(&mut self) {
        for _ in 0..self.params.n_max {
            let aid = self.rng.randint(1, self.params.n_max as i64) as usize;
            self.agents[aid - 1].step();
        }
    }

    fn firm_count(&self) -> usize {
        self.registry.borrow().active_firm_ids().len()
    }
    fn mean_effort(&self) -> f64 {
        let reg = self.registry.borrow();
        reg.records.iter().map(|r| r.effort).sum::<f64>() / reg.records.len() as f64
    }
    fn free_rider_share(&self) -> f64 {
        let reg = self.registry.borrow();
        reg.records.iter().filter(|r| r.effort <= 0.05).count() as f64 / reg.records.len() as f64
    }
    fn largest_firm_size(&self) -> usize {
        let reg = self.registry.borrow();
        reg.active_firm_ids().iter().map(|&f| reg.firm_members_count(f)).max().unwrap_or(0)
    }
    fn total_output(&self) -> f64 {
        let reg = self.registry.borrow();
        reg.active_firm_ids().iter().map(|&f| production(reg.firm_effort(f), &self.params)).sum()
    }
    fn firm_size_distribution(&self) -> Vec<usize> {
        let reg = self.registry.borrow();
        let mut sizes: Vec<usize> =
            reg.active_firm_ids().iter().map(|&f| reg.firm_members_count(f)).collect();
        sizes.sort_unstable_by(|a, b| b.cmp(a));
        sizes
    }
}

struct Snapshot {
    n_firms: f64,
    largest: f64,
    mean_effort: f64,
    free_rider: f64,
    total_output: f64,
}

// =================================================================================================
// --stream — LIVE per-PERIOD NDJSON to stdout (the "live native" viz tier). One compact JSON object
// per line, each flushed; NOTHING else on stdout. Additive: the default path is unchanged. Mirrors
// viz/stream_model.py's run_axtell (non-spatial: scalars only, one frame per reporting period).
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

fn write_axtell_frame(out: &mut impl Write, m: &AxtellModel, t: u64, dt_us: u64) {
    let n_firms = m.firm_count();
    let mean_firm_size = m.params.n_max as f64 / n_firms.max(1) as f64;
    let largest = m.largest_firm_size();
    let mean_effort = m.mean_effort();
    let free_rider = m.free_rider_share();
    let total_output = m.total_output();
    writeln!(
        out,
        "{{\"kind\":\"frame\",\"t\":{t},\"dt_us\":{dt_us},\"scalars\":{{\"n_firms\":{n_firms},\"mean_firm_size\":{mean_firm_size},\"largest_firm_size\":{largest},\"mean_effort\":{mean_effort},\"free_rider_share\":{free_rider},\"total_output\":{total_output}}}}}"
    )
    .unwrap();
    out.flush().unwrap();
}

fn run_stream(args: &[String]) {
    let seed: u64 = opt_val(args, "--seed").and_then(|s| s.parse().ok()).unwrap_or(42);
    let n_max: usize = opt_val(args, "--n").and_then(|s| s.parse().ok()).unwrap_or(1000);
    let periods: usize = opt_val(args, "--steps").and_then(|s| s.parse().ok()).unwrap_or(40);

    let stdout = std::io::stdout();
    let mut out = stdout.lock();

    let mut model = AxtellModel::new(seed, base_params(n_max));
    writeln!(out, "{{\"kind\":\"meta\",\"model\":\"axtell\",\"cell_kind\":\"categorical\"}}").unwrap();
    out.flush().unwrap();

    write_axtell_frame(&mut out, &model, 0, 0);
    let mut total: u64 = 0;
    for t in 1..=periods {
        let t0 = Instant::now();
        model.run_period();
        let dt = t0.elapsed().as_micros() as u64;
        total += dt;
        write_axtell_frame(&mut out, &model, t as u64, dt);
    }
    writeln!(out, "{{\"kind\":\"done\",\"ticks\":{periods},\"total_us\":{total}}}").unwrap();
    out.flush().unwrap();
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.iter().any(|a| a == "--stream") {
        run_stream(&args);
        return;
    }
    let out = args.get(1).cloned().unwrap_or_else(|| "axtell_firms.trace.json".to_string());
    let seed: u64 = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(0);
    let periods: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(40);
    let n_max: usize = args.get(4).and_then(|s| s.parse().ok()).unwrap_or(1000);

    let mut model = AxtellModel::new(seed, base_params(n_max));
    let snap = |m: &AxtellModel| Snapshot {
        n_firms: m.firm_count() as f64,
        largest: m.largest_firm_size() as f64,
        mean_effort: m.mean_effort(),
        free_rider: m.free_rider_share(),
        total_output: m.total_output(),
    };

    let mut snaps = vec![snap(&model)];
    for _ in 0..periods {
        model.run_period();
        snaps.push(snap(&model));
    }

    let sizes = model.firm_size_distribution();
    let n_firms = sizes.len();
    let largest = *sizes.first().unwrap_or(&0);
    let mean_size = sizes.iter().sum::<usize>() as f64 / sizes.len() as f64;
    let me = snaps.last().unwrap().mean_effort;

    println!("== Axtell firm-formation model (Rust) ==");
    println!("population={n_max} periods={periods} seed={seed}");
    println!("firms: {n_max} singletons -> {n_firms};  largest={largest}");
    println!("mean effort={:.3}  free-rider share={:.3}", me, snaps.last().unwrap().free_rider);
    let top: Vec<usize> = sizes.iter().take(10).copied().collect();
    println!("top-10 sizes: {top:?}");

    let ok1 = n_firms < n_max && largest > 1;
    let ok2 = largest as f64 >= 3.0 * mean_size && sizes.contains(&1);
    let ok3 = me < 0.6;
    println!("ASSERT firms coalesce from singletons: {}", if ok1 { "PASS" } else { "FAIL" });
    println!("ASSERT right-skewed size distribution: {}", if ok2 { "PASS" } else { "FAIL" });
    println!("ASSERT free-riding suppresses effort: {}", if ok3 { "PASS" } else { "FAIL" });

    // Non-spatial trace: series over reporting periods (no grid/cells).
    let mut trace = Trace::new("axtell_firms").seed(seed);
    trace.series("n_firms", snaps.iter().map(|s| s.n_firms).collect());
    trace.series("mean_firm_size", snaps.iter().map(|s| n_max as f64 / s.n_firms).collect());
    trace.series("largest_firm_size", snaps.iter().map(|s| s.largest).collect());
    trace.series("mean_effort", snaps.iter().map(|s| s.mean_effort).collect());
    trace.series("free_rider_share", snaps.iter().map(|s| s.free_rider).collect());
    trace.series("total_output", snaps.iter().map(|s| s.total_output).collect());
    fs::write(&out, trace.to_json()).expect("failed to write trace");
    println!("wrote trace: {out}");
    std::process::exit(if ok1 && ok2 && ok3 { 0 } else { 1 });
}
