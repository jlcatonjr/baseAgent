//! pg.rs: public-goods game [ZT §3.2.9] translated to baseAgent Rust (SPEC.md, guide §7.4).
//!
//! Build (repo root; uses the port's compiled crate):
//!   rustc --edition 2021 -O --extern baseagent=ports/rust/target/release/libbaseagent.rlib
//!         Projects/ZTreeTranslation/examples/public_goods/pg.rs -o /tmp/pg_rs      (one command)
//! Run:  /tmp/pg_rs [replay|rule]
use std::cell::RefCell;
use std::rc::Rc;

use baseagent::{Agent, Capability, Rng};

const N_SUBJECTS: usize = 8;
const GROUP_SIZE: f64 = 4.0;
const PERIODS: usize = 10;
const ENDOWMENT: f64 = 20.0;
const EFFICIENCY: f64 = 1.6;

/// z-Tree round(x,y): f64::round is ties-away-from-zero [ZT §9.1.11].
fn zt_round(x: f64, y: f64) -> f64 { (x / y).round() * y }
fn zt_rounddown(x: f64, y: f64) -> f64 { (x / y).floor() * y }
fn zt_roundup(x: f64, y: f64) -> f64 { (x / y).ceil() * y }
/// [UNSPECIFIED] sign for negative operands (01 U3); documented default: truncated (Rust `%`).
fn zt_mod(x: f64, y: f64) -> f64 { x % y }

/// Model-owned subjects table: 1-based (index 0 unused), zero-initialized [ZT §3.2.2].
#[derive(Default)]
struct Table {
    period: i64,
    group: [f64; N_SUBJECTS + 1],
    contribution: [f64; N_SUBJECTS + 1],
    profit: [f64; N_SUBJECTS + 1],
    total_profit: [f64; N_SUBJECTS + 1],
}

/// Read-only view of ONE subject's screen.
struct Screen { t: Rc<RefCell<Table>> }
impl Capability for Screen {}
impl Screen {
    fn period(&self) -> i64 { self.t.borrow().period }
    fn endowment(&self) -> f64 { ENDOWMENT }
}

/// The OK button; `:Subject` is bound at mint time (no confused deputy).
struct Act { t: Rc<RefCell<Table>>, s: usize }
impl Capability for Act {}
impl Act {
    fn submit(&self, x: f64) -> bool {
        if !(0.0..=ENDOWMENT).contains(&x) || (x - zt_round(x, 1.0)).abs() > 1e-9 { return false; }
        self.t.borrow_mut().contribution[self.s] = x; // only the owner's own cell
        true
    }
}

/// Capabilities are owned fields: the compiler guarantees a Subject holds only what it was given.
struct Subject { sid: i64, screen: Screen, act: Act, rng: Option<Rng> }

impl Agent for Subject {
    fn step(&mut self) -> bool {
        let x = match self.rng.as_mut() {
            None => ((7 * self.sid + 3 * self.screen.period()) % 21) as f64, // replay: RNG-free
            Some(r) => r.randint(0, self.screen.endowment() as i64) as f64,
        };
        assert!(self.act.submit(x), "inadmissible input");
        true
    }
}

fn run_period(t: &Rc<RefCell<Table>>, subjects: &mut [Subject]) {
    {
        let mut tb = t.borrow_mut();
        tb.period += 1;
        for s in 1..=N_SUBJECTS { // period start: Group; Profit reset [ZT §3.1.6]
            tb.group[s] = zt_roundup(s as f64 / GROUP_SIZE, 1.0);
            tb.profit[s] = 0.0;
        }
    }
    for a in subjects.iter_mut() { a.step(); } // Stage 1: Wait-for-all barrier
    let mut tb = t.borrow_mut();
    for s in 1..=N_SUBJECTS { // Stage 2 program, record by record [ZT §3.2.2]
        let (mut sum_c, mut n) = (0.0, 0.0);
        for r in 1..=N_SUBJECTS {
            if tb.group[r] == tb.group[s] { sum_c += tb.contribution[r]; n += 1.0; }
        }
        tb.profit[s] = ENDOWMENT - tb.contribution[s] + EFFICIENCY * sum_c / n;
        tb.total_profit[s] += tb.profit[s];
    }
}

fn main() {
    let replay = std::env::args().nth(1).as_deref() != Some("rule");
    assert!(zt_round(345.67, 20.0) == 340.0 && zt_round(2.5, 1.0) == 3.0 && zt_round(-2.5, 1.0) == -3.0
        && zt_rounddown(-3.6, 1.0) == -4.0 && zt_roundup(-3.6, 1.0) == -3.0
        && zt_mod(7.0, 3.0) == 1.0 && zt_mod(-7.0, 3.0) == -1.0, "numerics=FAIL");
    println!("numerics=PASS");

    let t = Rc::new(RefCell::new(Table::default()));
    let mut subjects: Vec<Subject> = (1..=N_SUBJECTS).map(|s| Subject {
        sid: s as i64,
        screen: Screen { t: Rc::clone(&t) },
        act: Act { t: Rc::clone(&t), s },
        rng: if replay { None } else { Some(Rng::substream(0, 1000 + s as u64)) },
    }).collect();
    for _ in 0..PERIODS { run_period(&t, &mut subjects); }

    let tb = t.borrow();
    let checksum: f64 = (1..=N_SUBJECTS).map(|s| tb.total_profit[s]).sum();
    if replay {
        for s in 1..=N_SUBJECTS {
            println!("S{} group={} TotalProfit={:.6}", s, tb.group[s] as i64, tb.total_profit[s]);
        }
        println!("checksum={:.6}", checksum);
        println!("checksum_bits=0x{:016x}", checksum.to_bits()); // exact IEEE-754
    } else {
        println!("rule_mean_TotalProfit={:.6}", checksum / N_SUBJECTS as f64);
    }
}
