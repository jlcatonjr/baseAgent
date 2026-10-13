//! The v15 continuous double auction (docs/specs/cda-v15.spec.md), event for event with the Python reference
//! `baseagent.markets.cda` (`CDAMarketModel(institution="kevin_cda")`, `_period_kevin`, `_observed_step`,
//! `ObservedMarket`, `strategies.py`, `v15.py`).
//!
//! POLA note. The model is the authority root: it owns the book, the quote mirror and the traders. A trader's
//! decision reads only what the Python trader's capabilities expose: its own valuation, legal range, menu and
//! substream; the best bid/ask *prices* (MarketHandle); its own fill; and, for ZIP and GD, the public shout feed
//! (ShoutFeed: side, price, outcome, no identities). Rust enforces that by construction here: the decision
//! functions take those values as arguments, never the `Run`.

use crate::json::J;
use crate::mt::Mt;
use crate::sha::{hex, sha1, sha256};

pub const PERIODS: i64 = 5;
pub const TURNS: i64 = 20;
pub const QUIESCENCE: i64 = 8;
pub const GRID_LOW: i64 = 10;
pub const C_MIN: i64 = 10;
pub const V_MAX: i64 = 110;
pub const INITIAL_WEALTH: i64 = 100;
const GD_MEMORY: i64 = 5;

pub fn world(name: &str) -> Option<([i64; 15], [i64; 15])> {
    match name {
        "symmetric" => Some((
            [110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12],
            [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108],
        )),
        "steep" => Some((
            [110, 95, 80, 65, 50, 47, 44, 41, 38, 35, 32, 29, 26, 23, 20],
            [10, 25, 40, 55, 70, 73, 76, 79, 82, 85, 88, 91, 94, 97, 100],
        )),
        "lopsided" => Some((
            [110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12],
            [10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32, 34, 36, 38],
        )),
        _ => None,
    }
}

#[derive(Clone, Copy, Debug)]
pub struct ZipParams {
    pub beta_lo: f64,
    pub beta_hi: f64,
    pub gamma_lo: f64,
    pub gamma_hi: f64,
    pub m_lo: f64,
    pub m_hi: f64,
    pub cr: f64,
    pub ca: f64,
}

pub const ZIP_PUBLISHED: ZipParams =
    ZipParams { beta_lo: 0.1, beta_hi: 0.5, gamma_lo: 0.0, gamma_hi: 0.1, m_lo: 0.05, m_hi: 0.35, cr: 0.05, ca: 0.05 };
pub const ZIP_TUNED: ZipParams = ZipParams {
    beta_lo: 0.09931934366455454,
    beta_hi: 0.15430917194595967,
    gamma_lo: 0.09410636327257658,
    gamma_hi: 0.1420406940239633,
    m_lo: 0.025620849224528078,
    m_hi: 0.11793171767758118,
    cr: 0.03461330719729248,
    ca: 4.2764120994758725,
};

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Policy {
    Zi,
    Take,
    Zip,
    Gd,
}

#[derive(Clone, Copy, Debug)]
pub struct Arm {
    pub label: &'static str,
    pub policy: Policy,
    pub unconstrained: bool,
    /// ZIP only: (parameters, learns from the posted price).
    pub zip: Option<(ZipParams, bool)>,
}

pub fn arm(label: &str) -> Option<Arm> {
    let a = |label, policy, unconstrained, zip| Arm { label, policy, unconstrained, zip };
    Some(match label {
        "ZI-C" => a("ZI-C", Policy::Zi, false, None),
        "ZI-U" => a("ZI-U", Policy::Zi, true, None),
        "TAKE" => a("TAKE", Policy::Take, false, None),
        "ZIP" => a("ZIP", Policy::Zip, false, Some((ZIP_PUBLISHED, false))),
        "ZIP-posted" => a("ZIP-posted", Policy::Zip, false, Some((ZIP_PUBLISHED, true))),
        "ZIP-tuned" => a("ZIP-tuned", Policy::Zip, false, Some((ZIP_TUNED, false))),
        "GD" => a("GD", Policy::Gd, false, None),
        _ => return None,
    })
}

fn arm_json(a: &Arm) -> J {
    let policy = match a.policy {
        Policy::Zi => "zi",
        Policy::Take => "take",
        Policy::Zip => "zip",
        Policy::Gd => "gd",
    };
    let mut f = vec![("label", J::s(a.label)), ("policy", J::s(policy)), ("unconstrained", J::Bool(a.unconstrained))];
    if let Some((p, posted)) = a.zip {
        f.push(("zip_learning", J::s(if posted { "posted" } else { "latent" })));
        f.push((
            "zip_params",
            J::obj(vec![
                ("beta_lo", J::Float(p.beta_lo)),
                ("beta_hi", J::Float(p.beta_hi)),
                ("gamma_lo", J::Float(p.gamma_lo)),
                ("gamma_hi", J::Float(p.gamma_hi)),
                ("m_lo", J::Float(p.m_lo)),
                ("m_hi", J::Float(p.m_hi)),
                ("cr", J::Float(p.cr)),
                ("ca", J::Float(p.ca)),
            ]),
        ));
    }
    J::obj(f)
}

/// Grid points `low + k*step` inside `[lo, hi]` (spec §3; Python's `grid_menu`). `lo, hi >= low` here.
pub fn grid_menu(lo: i64, hi: i64, low: i64, step: i64) -> Vec<i64> {
    let k0 = (lo - low + step - 1).div_euclid(step);
    let k1 = (hi - low).div_euclid(step);
    (k0..=k1).map(|k| low + k * step).collect()
}

struct Trader {
    buyer: bool,
    val: i64,
    active: bool,
    surplus: i64,
    lo: i64,
    hi: i64,
    menu: Vec<i64>,
    rng: Mt,
    // ZIP learning state (unused by the other policies)
    margin: f64,
    beta: f64,
    gamma: f64,
    prev: f64,
}

#[derive(Clone, Copy, PartialEq)]
enum Status {
    Pending,
    Accepted,
    Rejected,
}

/// One GD message (spec §6.4). Every GD trader keeps an identical copy built from the same public events, so the
/// port keeps one copy.
struct Msg {
    bid: bool,
    price: i64,
    status: Status,
    episode: i64,
}

#[derive(Clone, Copy)]
enum Outcome {
    Trade { tid: i64, sq: Option<i64>, cl: Option<i64>, buyer: usize, seller: usize, price: i64 },
    Stand { x: Option<i64> },
    Ignore,
}

pub struct Run {
    arm: Arm,
    traders: Vec<Trader>,
    model_rng: Mt,
    q_cap: Option<i64>,
    // the book: at most one standing bid and ask, (price, owner)
    best_bid: Option<(i64, usize)>,
    best_ask: Option<(i64, usize)>,
    fills: Vec<Option<i64>>,
    ntx: i64, // trades this period (the period's transactions)
    // model-side mirrors
    nquotes: i64,
    ntrades: i64,
    book_qid: [Option<i64>; 2], // [bid, ask]
    oid: i64,
    // GD's public message history
    msgs: Vec<Msg>,
    msg_by_qid: Vec<Option<usize>>,
    gd_trades: i64,
    pub events: Vec<J>,
    period: i64,
    wealth: Vec<i64>,
}

fn take_fill(fills: &[Option<i64>], i: usize) -> Option<i64> {
    fills[i]
}

impl Run {
    pub fn new(world_name: &str, arm_label: &str, q_cap: Option<i64>, seed: i64, grid_step: i64) -> Result<Run, String> {
        let (values, costs) = world(world_name).ok_or_else(|| format!("unknown world {:?}", world_name))?;
        let arm = arm(arm_label).ok_or_else(|| format!("unknown arm {:?}", arm_label))?;
        if grid_step < 1 {
            return Err(format!("grid_step must be >= 1, got {}", grid_step));
        }
        let mut traders = Vec::with_capacity(30);
        let roles = values.iter().map(|&v| (true, v)).chain(costs.iter().map(|&c| (false, c)));
        for (aid, (buyer, val)) in roles.enumerate() {
            let (lo, hi) = if arm.unconstrained {
                (C_MIN, V_MAX)
            } else if buyer {
                (C_MIN, val)
            } else {
                (val, V_MAX)
            };
            let menu = grid_menu(lo, hi, GRID_LOW, grid_step);
            if menu.is_empty() {
                return Err(format!("trader {}: empty price menu", aid));
            }
            let mut t = Trader {
                buyer,
                val,
                active: true,
                surplus: 0,
                lo,
                hi,
                menu,
                rng: Mt::substream(seed, aid as i64),
                margin: 0.0,
                beta: 0.0,
                gamma: 0.0,
                prev: 0.0,
            };
            if let Some((p, _)) = arm.zip {
                // ZIP's initial draws, from its own substream, in this order (spec §3)
                let mg = p.m_lo + (p.m_hi - p.m_lo) * t.rng.random();
                t.beta = p.beta_lo + (p.beta_hi - p.beta_lo) * t.rng.random();
                t.gamma = p.gamma_lo + (p.gamma_hi - p.gamma_lo) * t.rng.random();
                t.prev = 0.0;
                t.margin = if buyer { -mg } else { mg };
            }
            traders.push(t);
        }
        let n = traders.len();
        let mut r = Run {
            arm,
            traders,
            model_rng: Mt::from_int(seed as i128),
            q_cap,
            best_bid: None,
            best_ask: None,
            fills: vec![None; n],
            ntx: 0,
            nquotes: 0,
            ntrades: 0,
            book_qid: [None, None],
            oid: 0,
            msgs: Vec::new(),
            msg_by_qid: Vec::new(),
            gd_trades: 0,
            events: Vec::new(),
            period: -1,
            wealth: vec![INITIAL_WEALTH; n],
        };
        r.emit(
            "start",
            vec![
                ("world", J::s(world_name)),
                ("arm", arm_json(&arm)),
                ("Q", J::opt_int(q_cap)),
                ("seed", J::Int(seed)),
                ("periods", J::Int(PERIODS)),
                ("grid_step", J::Int(grid_step)),
                ("descending", J::Bool(false)),
                ("code", J::Null),
            ],
        );
        Ok(r)
    }

    fn emit(&mut self, kind: &str, mut fields: Vec<(&str, J)>) {
        fields.push(("e", J::Int(self.events.len() as i64)));
        fields.push(("k", J::s(kind)));
        self.events.push(J::obj(fields));
    }

    fn native_book(&self) -> J {
        J::Arr(vec![
            J::opt_int(self.best_bid.map(|b| b.0)),
            J::opt_int(self.best_bid.map(|b| b.1 as i64)),
            J::opt_int(self.best_ask.map(|a| a.0)),
            J::opt_int(self.best_ask.map(|a| a.1 as i64)),
        ])
    }

    fn settle(&mut self, i: usize, price: i64) {
        let t = &mut self.traders[i];
        t.surplus = if t.buyer { t.val - price } else { price - t.val };
        t.active = false;
    }

    pub fn run(&mut self) {
        for _ in 0..PERIODS {
            self.run_period();
        }
        let w = self.wealth.iter().map(|&x| J::Int(x)).collect();
        self.emit("end", vec![("wealth", J::Arr(w))]);
    }

    fn run_period(&mut self) {
        self.period += 1;
        let p = self.period;
        self.emit("pstart", vec![("p", J::Int(p))]);
        // reset the market (its mirror is already empty after the previous period's expiry) and every trader
        self.best_bid = None;
        self.best_ask = None;
        self.fills.iter_mut().for_each(|f| *f = None);
        self.ntx = 0;
        for t in self.traders.iter_mut() {
            t.active = true;
            t.surplus = 0;
        }
        let (mut stale, mut ticks, mut stop) = (0i64, 0i64, "turn_limit");
        for t in 0..TURNS {
            let before = self.ntx;
            let mut order: Vec<usize> = (0..self.traders.len()).collect();
            self.model_rng.shuffle(&mut order);
            let ord_json = J::Arr(order.iter().map(|&a| J::Int(a as i64)).collect());
            self.emit("turn", vec![("p", J::Int(p)), ("t", J::Int(t)), ("order", ord_json)]);
            let mut hit_cap = false;
            for (slot, &a) in order.iter().enumerate() {
                self.observed_step(a, t, slot as i64);
                if let Some(q) = self.q_cap {
                    if self.ntx >= q {
                        hit_cap = true;
                        break;
                    }
                }
            }
            ticks += 1;
            if hit_cap {
                stop = "capacity";
                break;
            }
            if self.ntx == before {
                stale += 1;
                if stale >= QUIESCENCE && self.best_bid.is_none() && self.best_ask.is_none() {
                    stop = "quiet";
                    break;
                }
            } else {
                stale = 0;
            }
        }
        // end of period: expire standing quotes (bid then ask), empty the book, book outstanding fills
        let pre = self.native_book();
        let mut expired = Vec::new();
        for side in 0..2 {
            if let Some(q) = self.book_qid[side] {
                expired.push(q);
            }
        }
        self.book_qid = [None, None];
        self.best_bid = None;
        self.best_ask = None;
        for &q in &expired {
            self.gd_resolve(q, Status::Rejected);
        }
        for a in 0..self.traders.len() {
            if let Some(f) = take_fill(&self.fills, a) {
                if self.traders[a].active {
                    self.settle(a, f);
                    self.emit(
                        "book",
                        vec![
                            ("p", J::Int(p)),
                            ("t", J::Null),
                            ("s", J::Null),
                            ("a", J::Int(a as i64)),
                            ("price", J::Int(f)),
                            ("when", J::s("end")),
                        ],
                    );
                }
            }
        }
        let exp_json = J::Arr(expired.iter().map(|&q| J::Int(q)).collect());
        let ntx = self.ntx;
        self.emit(
            "pend",
            vec![
                ("p", J::Int(p)),
                ("stop", J::s(stop)),
                ("ticks", J::Int(ticks)),
                ("bk", pre),
                ("expired", exp_json),
                ("trades", J::Int(ntx)),
            ],
        );
        for (w, t) in self.wealth.iter_mut().zip(self.traders.iter()) {
            *w += t.surplus;
        }
    }

    fn observed_step(&mut self, a: usize, t: i64, slot: i64) {
        if !self.traders[a].active {
            return;
        }
        if let Some(fill) = self.fills[a] {
            self.settle(a, fill);
            self.emit(
                "book",
                vec![
                    ("p", J::Int(self.period)),
                    ("t", J::Int(t)),
                    ("s", J::Int(slot)),
                    ("a", J::Int(a as i64)),
                    ("price", J::Int(fill)),
                    ("when", J::s("turn")),
                ],
            );
            return;
        }
        self.oid += 1;
        let mut ctx = vec![
            ("oid", J::Int(self.oid)),
            ("p", J::Int(self.period)),
            ("t", J::Int(t)),
            ("s", J::Int(slot)),
            ("a", J::Int(a as i64)),
            ("bk", self.native_book()),
            ("n", J::Int(self.ntx)),
        ];
        match self.arm.policy {
            Policy::Zip => {
                let tr = &self.traders[a];
                ctx.push(("st", J::obj(vec![("margin", J::Float(tr.margin)), ("prev", J::Float(tr.prev))])));
            }
            Policy::Gd => {
                let w = self.gd_window();
                let fp: Vec<String> = w
                    .iter()
                    .map(|m| {
                        format!(
                            "{}{}{}{}",
                            if m.bid { 'b' } else { 'a' },
                            m.price,
                            if m.status == Status::Accepted { 'a' } else { 'r' },
                            m.episode
                        )
                    })
                    .collect();
                let digest = hex(&sha1(fp.join(",").as_bytes()));
                ctx.push(("st", J::obj(vec![("window", J::Int(w.len() as i64)), ("fp", J::s(&digest[..16]))])));
            }
            _ => {}
        }
        let price = self.decide(a);
        let mut fields = ctx;
        fields.push(("who", J::s("rule")));
        fields.push(("r", J::Null));
        let price = match price {
            None => {
                fields.extend([("d", J::Null), ("q", J::Null), ("o", J::Null)]);
                self.emit("opp", fields);
                return;
            }
            Some(x) => x,
        };
        let qid = self.nquotes;
        let out = self.submit(a, price);
        fields.push(("d", J::Int(price)));
        fields.push(("q", J::Int(qid)));
        match out {
            Outcome::Trade { tid, sq, cl, buyer, seller, price: px } => {
                fields.push(("o", J::s("trade")));
                fields.push((
                    "tr",
                    J::obj(vec![
                        ("tid", J::Int(tid)),
                        ("sq", J::opt_int(sq)),
                        ("cl", J::opt_int(cl)),
                        ("buyer", J::Int(buyer as i64)),
                        ("seller", J::Int(seller as i64)),
                        ("price", J::Int(px)),
                        ("booked_now", J::Int(a as i64)),
                    ]),
                ));
            }
            Outcome::Stand { x } => {
                fields.push(("o", J::s("stand")));
                fields.push(("x", J::opt_int(x)));
            }
            Outcome::Ignore => fields.push(("o", J::s("ignore"))),
        }
        self.emit("opp", fields);
    }

    /// Submit trader `a`'s quote at `x` (spec §4, §5.1): match, update the mirror, publish the public shout events
    /// (GD's messages, ZIP's feed), and book the crossing trader.
    fn submit(&mut self, a: usize, x: i64) -> Outcome {
        let bid = self.traders[a].buyer;
        let qid = self.nquotes;
        self.nquotes += 1;
        self.msg_by_qid.push(None);
        let (sidx, oidx) = if bid { (0, 1) } else { (1, 0) };
        let cross = if bid {
            self.best_ask.filter(|&(ap, _)| x >= ap)
        } else {
            self.best_bid.filter(|&(bp, _)| x <= bp)
        };
        if let Some((exec, cp)) = cross {
            let (buyer, seller) = if bid { (a, cp) } else { (cp, a) };
            self.fills[buyer] = Some(exec);
            self.fills[seller] = Some(exec);
            self.ntx += 1;
            self.best_bid = None;
            self.best_ask = None;
            let opp_qid = self.book_qid[oidx];
            let same_qid = self.book_qid[sidx];
            let tid = self.ntrades;
            self.ntrades += 1;
            self.book_qid = [None, None];
            // public events, in ObservedMarket's order: resolve(standing, accepted), resolve(cleared, rejected),
            // shout(accepted at the trade price)
            if let Some(q) = opp_qid {
                self.gd_resolve(q, Status::Accepted);
            }
            if let Some(q) = same_qid {
                self.gd_resolve(q, Status::Rejected);
            }
            if self.arm.policy == Policy::Gd {
                self.gd_trades += 1;
            }
            if self.arm.policy == Policy::Zip {
                // the feed: the standing side is the opposite of the crossing quote's side
                self.zip_feed(true, !bid, exec as f64);
            }
            self.settle(a, exec);
            return Outcome::Trade { tid, sq: opp_qid, cl: same_qid, buyer, seller, price: exec };
        }
        let improves = if bid {
            self.best_bid.map_or(true, |(bp, _)| x > bp)
        } else {
            self.best_ask.map_or(true, |(ap, _)| x < ap)
        };
        if improves {
            if bid {
                self.best_bid = Some((x, a));
            } else {
                self.best_ask = Some((x, a));
            }
            let same_qid = self.book_qid[sidx];
            self.book_qid[sidx] = Some(qid);
            if let Some(q) = same_qid {
                self.gd_resolve(q, Status::Rejected); // displaced
            }
            if self.arm.policy == Policy::Gd {
                self.msgs.push(Msg { bid, price: x, status: Status::Pending, episode: self.gd_trades });
                self.msg_by_qid[qid as usize] = Some(self.msgs.len() - 1);
            }
            if self.arm.policy == Policy::Zip {
                self.zip_feed(false, bid, x as f64);
            }
            return Outcome::Stand { x: same_qid };
        }
        Outcome::Ignore
    }

    // ------------------------------------------------------------------------------------------- GD
    fn gd_resolve(&mut self, qid: i64, st: Status) {
        if self.arm.policy != Policy::Gd {
            return;
        }
        if let Some(i) = self.msg_by_qid[qid as usize] {
            self.msgs[i].status = st;
        }
    }

    fn gd_window(&self) -> Vec<&Msg> {
        let lo_ep = self.gd_trades - GD_MEMORY;
        self.msgs.iter().filter(|m| m.episode >= lo_ep && m.status != Status::Pending).collect()
    }

    // ------------------------------------------------------------------------------------------- ZIP
    fn zip_feed(&mut self, accepted: bool, side_bid: bool, q: f64) {
        let (zp, posted) = self.arm.zip.expect("ZIP arm");
        for i in 0..self.traders.len() {
            let avail = self.traders[i].active && self.fills[i].is_none();
            zip_react(&mut self.traders[i], &zp, posted, avail, accepted, side_bid, q);
        }
    }

    // ------------------------------------------------------------------------------------------- decisions
    fn decide(&mut self, a: usize) -> Option<i64> {
        let bb = self.best_bid.map(|b| b.0);
        let ba = self.best_ask.map(|b| b.0);
        match self.arm.policy {
            Policy::Zi => Some(zi(&mut self.traders[a])),
            Policy::Take => {
                let t = &mut self.traders[a];
                if t.buyer {
                    if let Some(ap) = ba {
                        if ap < t.val {
                            return Some(ap);
                        }
                    }
                } else if let Some(bp) = bb {
                    if bp > t.val {
                        return Some(bp);
                    }
                }
                Some(zi(t))
            }
            Policy::Zip => Some(zip_posted(&self.traders[a])),
            Policy::Gd => {
                let w: Vec<(bool, i64, Status)> =
                    self.gd_window().iter().map(|m| (m.bid, m.price, m.status)).collect();
                Some(gd_quote(&mut self.traders[a], bb, ba, &w))
            }
        }
    }
}

fn zi(t: &mut Trader) -> i64 {
    let n = t.menu.len() as i128;
    t.menu[t.rng.randint(0, n - 1) as usize]
}

fn zip_latent(t: &Trader) -> f64 {
    (t.val as f64) * (1.0 + t.margin)
}

fn zip_posted(t: &Trader) -> i64 {
    let p = zip_latent(t).max(t.lo as f64).min(t.hi as f64);
    let mut best = t.menu[0];
    let mut bd = ((best as f64) - p).abs();
    for &x in &t.menu[1..] {
        let d = ((x as f64) - p).abs();
        if d < bd {
            best = x;
            bd = d;
        }
    }
    best
}

fn zip_price(t: &Trader, posted: bool) -> f64 {
    if posted {
        zip_posted(t) as f64
    } else {
        zip_latent(t)
    }
}

fn zip_alter(t: &mut Trader, posted: bool, target: f64) {
    let p = zip_price(t, posted);
    let change = (1.0 - t.gamma) * t.beta * (target - p) + t.gamma * t.prev;
    t.prev = change;
    let new = (p + change) / (t.val as f64) - 1.0;
    if t.buyer {
        if (-1.0..0.0).contains(&new) {
            t.margin = new;
        }
    } else if new > 0.0 {
        t.margin = new;
    }
}

fn zip_react(t: &mut Trader, zp: &ZipParams, posted: bool, avail: bool, accepted: bool, side_bid: bool, q: f64) {
    let (cr, ca) = (zp.cr, zp.ca);
    let up = |t: &mut Trader| {
        let r1 = t.rng.random();
        let a = q * (1.0 + cr * r1);
        let r2 = t.rng.random();
        a + ca * r2
    };
    let down = |t: &mut Trader| {
        let r1 = t.rng.random();
        let a = q * (1.0 - cr * r1);
        let r2 = t.rng.random();
        a - ca * r2
    };
    let p = zip_price(t, posted);
    if !t.buyer {
        if accepted {
            if p <= q {
                let tg = up(t);
                zip_alter(t, posted, tg);
            } else if side_bid && avail && p >= q {
                let tg = down(t);
                zip_alter(t, posted, tg);
            }
        } else if !side_bid && avail && p >= q {
            let tg = down(t);
            zip_alter(t, posted, tg);
        }
    } else if accepted {
        if p >= q {
            let tg = down(t);
            zip_alter(t, posted, tg);
        } else if !side_bid && avail && p <= q {
            let tg = up(t);
            zip_alter(t, posted, tg);
        }
    } else if side_bid && avail && p <= q {
        let tg = up(t);
        zip_alter(t, posted, tg);
    }
}

fn gd_belief(buyer: bool, x: i64, w: &[(bool, i64, Status)]) -> f64 {
    let (mut num, mut rej) = (0i64, 0i64);
    for &(bid, price, st) in w {
        if !buyer {
            if (!bid && st == Status::Accepted && price >= x) || (bid && price >= x) {
                num += 1;
            }
            if !bid && st == Status::Rejected && price <= x {
                rej += 1;
            }
        } else {
            if (bid && st == Status::Accepted && price <= x) || (!bid && price <= x) {
                num += 1;
            }
            if bid && st == Status::Rejected && price >= x {
                rej += 1;
            }
        }
    }
    let den = num + rej;
    if den != 0 {
        num as f64 / den as f64
    } else {
        0.0
    }
}

fn gd_quote(t: &mut Trader, bb: Option<i64>, ba: Option<i64>, w: &[(bool, i64, Status)]) -> i64 {
    // (price, expected value or None, is a crossing)
    let v = t.val;
    let mut evs: Vec<(i64, Option<f64>, bool)> = Vec::with_capacity(t.menu.len());
    for &x in &t.menu {
        if t.buyer {
            if let Some(a) = ba.filter(|&a| x >= a) {
                evs.push((x, Some((v - a) as f64), true));
            } else if bb.map_or(false, |b| x <= b) {
                evs.push((x, Some(0.0), false));
            } else {
                let e = if w.is_empty() { None } else { Some(((v - x) as f64) * gd_belief(true, x, w)) };
                evs.push((x, e, false));
            }
        } else if let Some(b) = bb.filter(|&b| x <= b) {
            evs.push((x, Some((b - v) as f64), true));
        } else if ba.map_or(false, |a| x >= a) {
            evs.push((x, Some(0.0), false));
        } else {
            let e = if w.is_empty() { None } else { Some(((x - v) as f64) * gd_belief(false, x, w)) };
            evs.push((x, e, false));
        }
    }
    if w.is_empty() {
        let crosses: Vec<_> = evs.iter().copied().filter(|e| e.2 && e.1.unwrap() > 0.0).collect();
        if crosses.is_empty() {
            return zi(t);
        }
        evs = crosses;
    }
    if t.buyer {
        evs.reverse(); // ties to the price more likely to trade
    }
    let mut best: Option<(i64, f64)> = None;
    for (x, ev, _) in evs {
        let Some(ev) = ev else { continue };
        if best.map_or(true, |(_, b)| ev > b + 1e-12) {
            best = Some((x, ev));
        }
    }
    best.expect("GD: a value exists").0
}

/// One v15 run: the event stream with `start.code` set to null (Python's `v15.run`).
pub fn run(world_name: &str, arm_label: &str, q: Option<i64>, seed: i64, grid_step: i64) -> Result<Vec<J>, String> {
    let mut r = Run::new(world_name, arm_label, q, seed, grid_step)?;
    r.run();
    Ok(r.events)
}

fn with_code(events: &[J], code: J) -> String {
    let mut s = String::with_capacity(64 * 1024);
    s.push('[');
    for (i, ev) in events.iter().enumerate() {
        if i > 0 {
            s.push(',');
        }
        if i == 0 {
            if let J::Obj(f) = ev {
                let f2: Vec<(String, J)> =
                    f.iter().map(|(k, v)| (k.clone(), if k == "code" { code.clone() } else { v.clone() })).collect();
                crate::json::write(&mut s, &J::Obj(f2));
                continue;
            }
        }
        crate::json::write(&mut s, ev);
    }
    s.push(']');
    s
}

/// The canonical encoding of the stream (spec §8) with `start.code` = `code_text` (verbatim) or null.
pub fn encode(events: &[J], code_text: Option<&str>) -> String {
    with_code(events, code_text.map_or(J::Null, |c| J::Raw(c.to_string())))
}

pub fn canonical_sha(events: &[J]) -> String {
    hex(&sha256(encode(events, None).as_bytes()))
}

pub fn recorded_sha(events: &[J], code_text: &str) -> String {
    hex(&sha256(encode(events, Some(code_text)).as_bytes()))
}
