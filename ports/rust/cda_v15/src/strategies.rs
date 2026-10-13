//! The five non-LLM strategies of the v15 market (docs/specs/cda-v15.spec.md §6; Python reference
//! `baseagent/markets/cda/strategies.py`): ZI-C and ZI-U (§6.1), TAKE (§6.2), ZIP (§6.3) and GD (§6.4). Each function
//! sees only what the Python trader's capabilities expose: its own state and substream, the best bid/ask prices and,
//! for GD, the public message window (as (is_bid, price, status) triples).

use crate::mt::Mt;

/// ZIP's parameter sets (spec §2).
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

/// One trader's private state (spec §3): role, valuation, legal range, menu, substream, ZIP learning state.
pub(crate) struct Trader {
    pub(crate) buyer: bool,
    pub(crate) val: i64,
    pub(crate) active: bool,
    pub(crate) surplus: i64,
    pub(crate) lo: i64,
    pub(crate) hi: i64,
    pub(crate) menu: Vec<i64>,
    pub(crate) rng: Mt,
    // ZIP learning state (unused by the other policies)
    pub(crate) margin: f64,
    pub(crate) beta: f64,
    pub(crate) gamma: f64,
    pub(crate) prev: f64,
}

/// A GD message's status (spec §6.4).
#[derive(Clone, Copy, PartialEq)]
pub(crate) enum Status {
    Pending,
    Accepted,
    Rejected,
}

/// ZI-C / ZI-U (spec §6.1): `menu[randint(0, len(menu) - 1)]` from the trader's substream.
pub(crate) fn zi(t: &mut Trader) -> i64 {
    let n = t.menu.len() as i128;
    t.menu[t.rng.randint(0, n - 1) as usize]
}

/// ZIP latent price (spec §6.3): `valuation * (1 + margin)`.
pub(crate) fn zip_latent(t: &Trader) -> f64 {
    (t.val as f64) * (1.0 + t.margin)
}

/// ZIP posted price (spec §6.3): clamp into the legal range, then the nearest menu point, ties to the lower.
pub(crate) fn zip_posted(t: &Trader) -> i64 {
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

/// ZIP learning price (spec §6.3): latent (ZIP, ZIP-tuned) or posted as a float (ZIP-posted).
pub(crate) fn zip_price(t: &Trader, posted: bool) -> f64 {
    if posted {
        zip_posted(t) as f64
    } else {
        zip_latent(t)
    }
}

/// ZIP update toward a target (spec §6.3).
pub(crate) fn zip_alter(t: &mut Trader, posted: bool, target: f64) {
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

/// One trader's share of the ZIP feed (spec §6.3 table); `up`/`down` draw r1 then r2 only when a rule applies.
pub(crate) fn zip_react(t: &mut Trader, zp: &ZipParams, posted: bool, avail: bool, accepted: bool, side_bid: bool, q: f64) {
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

/// GD belief at price x (spec §6.4).
pub(crate) fn gd_belief(buyer: bool, x: i64, w: &[(bool, i64, Status)]) -> f64 {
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

/// GD choice over the menu (spec §6.4): scan descending (buyer) or ascending (seller), 1e-12 margin.
pub(crate) fn gd_quote(t: &mut Trader, bb: Option<i64>, ba: Option<i64>, w: &[(bool, i64, Status)]) -> i64 {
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

/// TAKE (spec §6.2): take a strictly profitable standing quote (no draw), else ZI.
pub(crate) fn take(t: &mut Trader, bb: Option<i64>, ba: Option<i64>) -> i64 {
    if t.buyer {
        if let Some(ap) = ba {
            if ap < t.val {
                return ap;
            }
        }
    } else if let Some(bp) = bb {
        if bp > t.val {
            return bp;
        }
    }
    zi(t)
}
