//! Zero-Intelligence Traders (Gode & Sunder 1993) — a PLAIN-agent, NON-spatial model.
//!
//! Reproduces the central result: **ZI-C** (Zero-Intelligence-Constrained) traders in a **continuous
//! double auction** — posting *random* prices subject only to a no-loss budget constraint (a buyer
//! never bids above its redemption value; a seller never asks below its cost) — nonetheless drive the
//! market to **high allocative efficiency** and transaction prices that **converge toward the
//! competitive-equilibrium (CE) price**. The intelligence is in the *institution*, not the traders.
//!
//!   Gode, D. K., & Sunder, S. (1993). "Allocative Efficiency of Markets with Zero-Intelligence
//!   Traders." Journal of Political Economy 101(1), 119–137.
//!
//! POLA (doc 01), by ownership. A `ZITrader` OWNS exactly a [`MarketHandle`] (post my bid/ask, read
//! best bid/ask + ceiling, check *my* fill) and an [`Rng`], plus its own PRIVATE `valuation` as
//! ordinary state. It therefore cannot touch the order book, cannot see another trader's private
//! value, and cannot reach the model — its whole authority is those owned fields. The `Market` (the
//! world object) and the `MarketHandle` (the attenuating capability) live HERE, on the frozen core,
//! exactly as the Python reference keeps them out of `baseagent/`.
//!
//! Honest ceiling: safe Rust (no `unsafe`); the `Market` is shared with per-trader handles via
//! `Rc<RefCell<_>>` (memory-safe, interior mutation runtime-checked). A trader still only ever holds
//! the `MarketHandle`, never the `Market`. See `capability.rs`.

use std::cell::RefCell;
use std::collections::HashMap;
use std::env;
use std::fs;
use std::io::Write;
use std::rc::Rc;
use std::time::Instant;

use baseagent::{Agent, Capability, RandomActivation, Rng, Scheduler, Trace};
use baseagent::trace::Event;

// ---------------------------------------------------------------------------------------------
// The market institution (order book) — owned by the MODEL, never handed to an agent directly.
// ---------------------------------------------------------------------------------------------
/// A continuous double auction: a single outstanding bid + a single outstanding ask.
///
/// Matching rule (Gode–Sunder CDA): a newly posted bid crossing the standing ask executes at the
/// STANDING ask price; a newly posted ask crossing the standing bid executes at the STANDING bid
/// price. On execution both sides fill and the book clears. A non-crossing order updates the book
/// only if it improves it. The market records prices + WHICH ids filled — never any private value.
struct Market {
    ceiling: i64,
    best_bid: Option<(i64, usize)>, // (price, buyer id)
    best_ask: Option<(i64, usize)>, // (price, seller id)
    fills: HashMap<usize, i64>,     // id -> execution price
    transactions: Vec<i64>,
}

impl Market {
    fn new(ceiling: i64) -> Self {
        Market {
            ceiling,
            best_bid: None,
            best_ask: None,
            fills: HashMap::new(),
            transactions: Vec::new(),
        }
    }

    fn reset_period(&mut self) {
        self.best_bid = None;
        self.best_ask = None;
        self.fills.clear();
        self.transactions.clear();
    }

    fn best_bid_price(&self) -> Option<i64> {
        self.best_bid.map(|(p, _)| p)
    }
    fn best_ask_price(&self) -> Option<i64> {
        self.best_ask.map(|(p, _)| p)
    }
    fn fill_for(&self, id: usize) -> Option<i64> {
        self.fills.get(&id).copied()
    }

    fn submit_bid(&mut self, id: usize, price: i64) -> Option<i64> {
        if let Some((ask_price, seller)) = self.best_ask {
            if price >= ask_price {
                self.execute(id, seller, ask_price); // execute at the STANDING ask
                return Some(ask_price);
            }
        }
        if self.best_bid.map_or(true, |(p, _)| price > p) {
            self.best_bid = Some((price, id)); // improve the book
        }
        None
    }

    fn submit_ask(&mut self, id: usize, price: i64) -> Option<i64> {
        if let Some((bid_price, buyer)) = self.best_bid {
            if price <= bid_price {
                self.execute(buyer, id, bid_price); // execute at the STANDING bid
                return Some(bid_price);
            }
        }
        if self.best_ask.map_or(true, |(p, _)| price < p) {
            self.best_ask = Some((price, id)); // improve the book
        }
        None
    }

    fn execute(&mut self, buyer: usize, seller: usize, price: i64) {
        self.fills.insert(buyer, price);
        self.fills.insert(seller, price);
        self.transactions.push(price);
        self.best_bid = None; // clear the book after a trade
        self.best_ask = None;
    }
}

// ---------------------------------------------------------------------------------------------
// The capability: a narrow, per-trader handle onto the market (POLA — the only market authority).
// ---------------------------------------------------------------------------------------------
/// Bound to ONE owner id; attenuates `Market` to exactly: post my bid/ask, observe best bid/ask
/// price, read the ceiling, check whether *I* filled. No book, no market object, no other trader.
struct MarketHandle {
    market: Rc<RefCell<Market>>,
    owner: usize,
}

impl Capability for MarketHandle {}

impl MarketHandle {
    fn post_bid(&self, price: i64) -> Option<i64> {
        self.market.borrow_mut().submit_bid(self.owner, price)
    }
    fn post_ask(&self, price: i64) -> Option<i64> {
        self.market.borrow_mut().submit_ask(self.owner, price)
    }
    fn ceiling(&self) -> i64 {
        self.market.borrow().ceiling
    }
    fn my_fill(&self) -> Option<i64> {
        self.market.borrow().fill_for(self.owner)
    }
    // (best_bid / best_ask observers exist for parity with the WIT `market` interface; the ZI-C rule
    // does not consult them — it posts a random price inside its budget and lets the CDA match.)
    #[allow(dead_code)]
    fn best_bid(&self) -> Option<i64> {
        self.market.borrow().best_bid_price()
    }
    #[allow(dead_code)]
    fn best_ask(&self) -> Option<i64> {
        self.market.borrow().best_ask_price()
    }
}

// ---------------------------------------------------------------------------------------------
// The agent: a plain, POLA-endowed Zero-Intelligence-Constrained trader.
// ---------------------------------------------------------------------------------------------
#[derive(Clone, Copy, PartialEq)]
enum Role {
    Buyer,
    Seller,
}

struct ZITrader {
    role: Role,
    valuation: i64, // PRIVATE: buyer redemption value or seller cost — never passed to the market
    active: bool,   // holds an untraded unit this period
    surplus: i64,   // realized this period
    market: MarketHandle, // owned capability
    rng: Rng,             // owned capability
}

impl ZITrader {
    fn reset_period(&mut self) {
        self.active = true;
        self.surplus = 0;
    }

    fn settle(&mut self, price: i64) {
        self.surplus = match self.role {
            Role::Buyer => self.valuation - price,
            Role::Seller => price - self.valuation,
        };
        self.active = false;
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
    /// Map a rule PRICE in the inclusive range [lo,hi] to the index protocol: the choice space is the
    /// hi-lo+1 admissible prices, the rule's index is `value-lo`. Returns the host's chosen price (or
    /// the rule price, fail-closed). Parity: when inert, returns exactly `value`.
    pub fn pick_range(lo: i64, hi: i64, value: i64) -> i64 {
        if hi < lo { return value; }
        let n = (hi - lo + 1) as usize;
        let mut idx = value - lo;
        if idx < 0 { idx = 0; }
        if idx as usize >= n { idx = n as i64 - 1; }
        lo + pick(n, idx as usize) as i64
    }
    /// NODE-UP zi conformity: emit "ASK <n> zi <role> <lo> <hi> <bid> <ask> <ceiling>" so the HOST builds
    /// the SAME role-framed price prompt python does (models/zi_traders.py::_choose_price); the host
    /// replies index = price-lo, so this returns the chosen PRICE. `bid`/`ask` are -1 when no standing
    /// order (host renders "None"). Fail-closed to `value`. Mirrors pickZi across the C/C++/Julia/endojs ports.
    pub fn pick_zi(role: &str, lo: i64, hi: i64, bid: i64, ask: i64, ceiling: i64, value: i64) -> i64 {
        if !ON.load(Ordering::Relaxed) || hi < lo { return value; }
        let n = (hi - lo + 1) as usize;
        println!("ASK {n} zi {role} {lo} {hi} {bid} {ask} {ceiling}");
        io::stdout().flush().ok();
        let mut line = String::new();
        if io::stdin().lock().read_line(&mut line).unwrap_or(0) == 0 { return value; }
        match line.trim().parse::<i64>() {
            Ok(v) if v >= 0 && (v as usize) < n => lo + v,
            _ => value,
        }
    }
}

impl Agent for ZITrader {
    fn step(&mut self) -> bool {
        if !self.active {
            return true;
        }
        // Was I filled while standing in the book (by someone else's crossing order)?
        if let Some(fill) = self.market.my_fill() {
            self.settle(fill);
            return true;
        }
        // ZI-C: post a RANDOM price inside the no-loss budget constraint.
        let result = match self.role {
            // bid ~ Uniform[1, value]; a ZI-C buyer never bids above its redemption value. PARITY: draw
            // the rule price exactly as before, then route it through the augmented seam (fail-closed to
            // the rule price; the seam consumes no rng).
            Role::Buyer => {
                let rule_price = self.rng.randint(1, self.valuation);
                // NODE-UP zi conformity: pass market state so the host builds python's role-framed prompt.
                let (bidq, askq) = (self.market.best_bid().unwrap_or(-1), self.market.best_ask().unwrap_or(-1));
                let price = ba_augmented::pick_zi("buyer", 1, self.valuation, bidq, askq, self.market.ceiling(), rule_price);
                self.market.post_bid(price)
            }
            // ask ~ Uniform[cost, ceiling]; a ZI-C seller never asks below its cost.
            Role::Seller => {
                let ceiling = self.market.ceiling();
                let rule_price = self.rng.randint(self.valuation, ceiling);
                let (bidq, askq) = (self.market.best_bid().unwrap_or(-1), self.market.best_ask().unwrap_or(-1));
                let price = ba_augmented::pick_zi("seller", self.valuation, ceiling, bidq, askq, ceiling, rule_price);
                self.market.post_ask(price)
            }
        };
        if let Some(exec) = result {
            self.settle(exec); // my own order crossed and executed immediately
        }
        true
    }
}

// ---------------------------------------------------------------------------------------------
// Schedule + competitive equilibrium (a clean, known CE for the efficiency/convergence check).
// ---------------------------------------------------------------------------------------------
/// Buyer k value = 200 - 10k (200,190,…,10); Seller k cost = 10 + 10k (10,20,…,200), k = 0..19.
/// Demand meets supply at q* = 10, CE price band [100,110], CE price = 105, max surplus/period = 1000.
fn make_schedule() -> (Vec<i64>, Vec<i64>) {
    let n = 20;
    let values: Vec<i64> = (0..n).map(|k| 200 - 10 * k).collect();
    let costs: Vec<i64> = (0..n).map(|k| 10 + 10 * k).collect();
    (values, costs)
}

/// (CE price, CE quantity, max surplus): pair highest values with lowest costs; marginal unit is the
/// last where value >= cost.
fn competitive_equilibrium(values: &[i64], costs: &[i64]) -> (f64, usize, i64) {
    let mut dem = values.to_vec();
    dem.sort_by(|a, b| b.cmp(a)); // descending
    let mut sup = costs.to_vec();
    sup.sort(); // ascending

    let mut q = 0;
    while q < dem.len() && q < sup.len() && dem[q] >= sup[q] {
        q += 1;
    }
    let max_surplus: i64 = (0..q).map(|k| dem[k] - sup[k]).sum();

    let mut lo = sup[q - 1];
    let mut hi = dem[q - 1];
    if q < dem.len() {
        lo = lo.max(dem[q]);
    }
    if q < sup.len() {
        hi = hi.min(sup[q]);
    }
    ((lo + hi) as f64 / 2.0, q, max_surplus)
}

// ---------------------------------------------------------------------------------------------
// The model: owns the Market + a population of traders; grants each a handle + RNG substream.
// ---------------------------------------------------------------------------------------------
struct ZIMarketModel {
    market: Rc<RefCell<Market>>,
    traders: Vec<ZITrader>,
    sched: RandomActivation,
    rng: Rng,
    ce_price: f64,
    ce_quantity: usize,
    max_surplus: i64,
}

impl ZIMarketModel {
    fn new(seed: u64, ceiling: i64) -> Self {
        let (values, costs) = make_schedule();
        let (ce_price, ce_quantity, max_surplus) = competitive_equilibrium(&values, &costs);
        let market = Rc::new(RefCell::new(Market::new(ceiling)));

        let mut traders = Vec::new();
        let mut aid = 0usize;
        for &value in &values {
            traders.push(make_trader(&market, aid, seed, Role::Buyer, value));
            aid += 1;
        }
        for &cost in &costs {
            traders.push(make_trader(&market, aid, seed, Role::Seller, cost));
            aid += 1;
        }

        ZIMarketModel {
            market,
            traders,
            sched: RandomActivation,
            rng: Rng::new(seed),
            ce_price,
            ce_quantity,
            max_surplus,
        }
    }

    /// Run one trading period until the market goes quiet (no trade for `quiescence` ticks).
    fn run_period(&mut self, max_ticks: usize, quiescence: usize) -> Vec<i64> {
        self.market.borrow_mut().reset_period();
        for t in self.traders.iter_mut() {
            t.reset_period();
        }
        let mut stale = 0;
        for _ in 0..max_ticks {
            let before = self.market.borrow().transactions.len();
            let order = self.sched.order(self.traders.len(), &mut self.rng);
            for i in order {
                self.traders[i].step();
            }
            let m = self.market.borrow();
            if m.transactions.len() == before {
                stale += 1;
                if stale >= quiescence && m.best_bid.is_none() && m.best_ask.is_none() {
                    break;
                }
            } else {
                stale = 0;
            }
        }
        self.market.borrow().transactions.clone()
    }
}

fn make_trader(
    market: &Rc<RefCell<Market>>,
    aid: usize,
    seed: u64,
    role: Role,
    valuation: i64,
) -> ZITrader {
    ZITrader {
        role,
        valuation,
        active: true,
        surplus: 0,
        market: MarketHandle { market: Rc::clone(market), owner: aid },
        rng: Rng::substream(seed, aid as u64),
    }
}

struct SimResult {
    ce_price: f64,
    ce_quantity: usize,
    max_surplus_per_period: i64,
    periods: usize,
    efficiency: f64,
    realized_surplus: i64,
    max_possible_surplus: i64,
    mean_price_all: f64,
    mean_price_last: f64,
    trades_per_period_mean: f64,
    period_prices: Vec<Vec<i64>>,
}

fn run_simulation(seed: u64, periods: usize) -> (SimResult, f64) {
    let mut model = ZIMarketModel::new(seed, 200);
    let mut period_prices: Vec<Vec<i64>> = Vec::new();
    let mut period_surplus: Vec<i64> = Vec::new();
    for _ in 0..periods {
        let prices = model.run_period(200, 8);
        period_prices.push(prices);
        period_surplus.push(model.traders.iter().map(|t| t.surplus).sum());
    }

    let all_prices: Vec<i64> = period_prices.iter().flatten().copied().collect();
    let realized: i64 = period_surplus.iter().sum();
    let max_possible = model.max_surplus * periods as i64;
    let last = period_prices.iter().rev().find(|p| !p.is_empty()).cloned().unwrap_or_default();

    let mean = |xs: &[i64]| -> f64 {
        if xs.is_empty() {
            f64::NAN
        } else {
            xs.iter().sum::<i64>() as f64 / xs.len() as f64
        }
    };

    let result = SimResult {
        ce_price: model.ce_price,
        ce_quantity: model.ce_quantity,
        max_surplus_per_period: model.max_surplus,
        periods,
        efficiency: realized as f64 / max_possible as f64,
        realized_surplus: realized,
        max_possible_surplus: max_possible,
        mean_price_all: mean(&all_prices),
        mean_price_last: mean(&last),
        trades_per_period_mean: period_prices.iter().map(|p| p.len()).sum::<usize>() as f64
            / periods as f64,
        period_prices,
    };
    (result, model.ce_price)
}

fn build_trace(seed: u64, r: &SimResult) -> Trace {
    // Non-spatial: no grid / no cells. Time-series over PERIODS + a scatter of trade events.
    let mut trace = Trace::new("zi_traders").seed(seed);

    let mean_price: Vec<f64> = r
        .period_prices
        .iter()
        .map(|p| {
            if p.is_empty() {
                f64::NAN
            } else {
                p.iter().sum::<i64>() as f64 / p.len() as f64
            }
        })
        .collect();
    let ce_line: Vec<f64> = vec![r.ce_price; r.periods];
    trace.series("ce_price", ce_line);
    trace.series("mean_price", mean_price);

    // One event per trade, `t` = period index (a price scatter over time for the D3 overlay).
    for (period, prices) in r.period_prices.iter().enumerate() {
        for &price in prices {
            trace.events.push(Event { t: period as u64, kind: "trade".to_string(), price: price as f64 });
        }
    }
    trace
}

// =================================================================================================
// --stream — LIVE per-PERIOD NDJSON to stdout (the "live native" viz tier). One compact JSON object
// per line, each flushed; NOTHING else on stdout. Additive: the default path is unchanged. Mirrors
// viz/stream_model.py's run_zi: one frame per PERIOD, one trade event per fill (global tick `t`).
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

fn run_stream(args: &[String]) {
    let seed: u64 = opt_val(args, "--seed").and_then(|s| s.parse().ok()).unwrap_or(42);
    let periods: usize = opt_val(args, "--steps").and_then(|s| s.parse().ok()).unwrap_or(25);

    let stdout = std::io::stdout();
    let mut out = stdout.lock();

    let mut model = ZIMarketModel::new(seed, 200);
    writeln!(out, "{{\"kind\":\"meta\",\"model\":\"zi\",\"cell_kind\":\"categorical\"}}").unwrap();
    out.flush().unwrap();

    let mut total: u64 = 0;
    let mut gt: u64 = 0;
    for k in 0..periods {
        let t0 = Instant::now();
        model.market.borrow_mut().reset_period();
        for tr in model.traders.iter_mut() {
            tr.reset_period();
        }
        let mut prices: Vec<i64> = Vec::new();
        let mut evts = String::from("[");
        let mut efirst = true;
        let mut stale = 0;
        for _tick in 0..200 {
            let before = model.market.borrow().transactions.len();
            let order = model.sched.order(model.traders.len(), &mut model.rng);
            for i in order {
                model.traders[i].step();
            }
            gt += 1;
            {
                let mkt = model.market.borrow();
                for &price in &mkt.transactions[before..] {
                    if !efirst {
                        evts.push(',');
                    }
                    efirst = false;
                    evts.push_str(&format!("{{\"t\":{gt},\"kind\":\"trade\",\"price\":{price}}}"));
                    prices.push(price);
                }
                if mkt.transactions.len() == before {
                    stale += 1;
                    if stale >= 8 && mkt.best_bid.is_none() && mkt.best_ask.is_none() {
                        break;
                    }
                } else {
                    stale = 0;
                }
            }
        }
        evts.push(']');
        let dt = t0.elapsed().as_micros() as u64;
        total += dt;
        let mean_p = if prices.is_empty() {
            "null".to_string()
        } else {
            format!("{}", prices.iter().sum::<i64>() as f64 / prices.len() as f64)
        };
        writeln!(
            out,
            "{{\"kind\":\"frame\",\"t\":{k},\"dt_us\":{dt},\"events\":{evts},\"scalars\":{{\"ce_price\":{},\"mean_price_per_period\":{mean_p}}}}}",
            model.ce_price
        )
        .unwrap();
        out.flush().unwrap();
    }
    writeln!(out, "{{\"kind\":\"done\",\"ticks\":{periods},\"total_us\":{total}}}").unwrap();
    out.flush().unwrap();
}

/// AUGMENTED mode: run the simulation with the stdio decision seam armed; clean stdout (only "ASK <n>"
/// lines and a final "END ce_price=.. mean_price=.. efficiency=.. trades=.." metrics line — no human
/// summary), so the host driver parses it unambiguously. The trace is not emitted here.
fn run_augmented(args: &[String]) {
    let seed: u64 = opt_val(args, "--seed").and_then(|s| s.parse().ok()).unwrap_or(42);
    let periods: usize = opt_val(args, "--steps").and_then(|s| s.parse().ok()).unwrap_or(25);
    ba_augmented::set(true);
    let (r, _) = run_simulation(seed, periods);
    // Normalize non-finite means (zero trades under a degenerate stub) to 0 so the END line always parses.
    let mean_price = if r.mean_price_all.is_finite() { r.mean_price_all } else { 0.0 };
    println!(
        "END ce_price={:.6} mean_price={:.6} efficiency={:.6} trades={:.6}",
        r.ce_price, mean_price, r.efficiency, r.trades_per_period_mean
    );
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.iter().any(|a| a == "--augmented") {
        return run_augmented(&args);
    }
    if args.iter().any(|a| a == "--stream") {
        return run_stream(&args);
    }
    let out = args.get(1).cloned().unwrap_or_else(|| "zi_traders.trace.json".to_string());
    let seed: u64 = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(0);
    let periods: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(25);

    let (r, _) = run_simulation(seed, periods);

    println!("{}", "=".repeat(72));
    println!("Zero-Intelligence Traders (Gode & Sunder 1993) — ZI-C in a continuous double auction");
    println!("{}", "=".repeat(72));
    println!(
        "Competitive equilibrium:  price = {:.1}   quantity = {}   max surplus/period = {}",
        r.ce_price, r.ce_quantity, r.max_surplus_per_period
    );
    println!(
        "Periods run: {}   mean trades/period: {:.2}",
        r.periods, r.trades_per_period_mean
    );
    println!("{}", "-".repeat(72));
    println!(
        "ALLOCATIVE EFFICIENCY  = {:.4}   (realized {} / max {})",
        r.efficiency, r.realized_surplus, r.max_possible_surplus
    );
    println!(
        "PRICE CONVERGENCE      : CE = {:.1}   mean(all trades) = {:.2}   mean(last period) = {:.2}",
        r.ce_price, r.mean_price_all, r.mean_price_last
    );
    println!("{}", "=".repeat(72));
    println!("EXPECT: efficiency ~0.97-1.00; mean trade price converges toward CE = {:.0}", r.ce_price);

    let trace = build_trace(seed, &r);
    fs::write(&out, trace.to_json()).expect("failed to write trace");
    println!("wrote trace: {out}");
}
