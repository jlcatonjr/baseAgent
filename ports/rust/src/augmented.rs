//! The Route-C AUGMENTED decision seam for the Rust models (native-LLM mediation).
//!
//! Mirrors `ports/c/core/ba_augmented.h` and the WASM model-access seam: when armed (`--augmented`), each
//! discrete choice is mediated by a host, fail-closed to the rule on any error. Inert (zero cost) otherwise.
//! PARITY: the caller draws its rule pick first, then passes it here; this module draws no randomness, so an
//! all-fallback augmented run is byte-identical to the deterministic run.
//!
//! One copy for every model (it replaces the four per-binary `mod ba_augmented` copies). The exchange with
//! the host goes through a pluggable [`Transport`]: [`Stdio`] (the default) writes one `ASK ...` line on
//! stdout and reads one reply line on stdin, which is the wire protocol the native host
//! (`experiments/battery/native_augmented_host.mjs`) speaks. An in-guest WebAssembly build installs its own
//! transport with [`set_transport`]; the line format and the reply parsing below stay the same.
//!
//! The rich-context and described lines end with ` rule <k>`, the rule's own pick. The host strips it before
//! building the prompt and uses it only to score accuracy (`wasm/demo/decision-accuracy.mjs`).

use std::io::{self, BufRead, Write};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;

static ON: AtomicBool = AtomicBool::new(false);
static TRANSPORT: Mutex<Option<Box<dyn Transport>>> = Mutex::new(None);

/// The host side of the seam. `exchange` is one decision: send `line` (without a trailing newline) and return
/// the host's reply line, or `None` on end of input or error (the caller then fails closed to the rule).
pub trait Transport: Send {
    fn exchange(&mut self, line: &str) -> Option<String>;
    /// The stable id of the agent whose decision the next `exchange` carries (see [`set_agent`]). The stdio
    /// protocol does not carry it, so the default ignores it.
    fn agent(&mut self, _id: u32) {}
    /// The run's final metrics line ("END ..."). The default prints it, as the stdio protocol does.
    fn end(&mut self, line: &str) {
        println!("{line}");
    }
}

/// The default transport: the stdio `ASK` protocol.
pub struct Stdio;

impl Transport for Stdio {
    fn exchange(&mut self, line: &str) -> Option<String> {
        println!("{line}");
        io::stdout().flush().ok();
        let mut reply = String::new();
        if io::stdin().lock().read_line(&mut reply).unwrap_or(0) == 0 {
            return None;
        }
        Some(reply)
    }
}

/// Arm (or disarm) the seam. Disarmed, every `pick*` returns the rule's value without any exchange.
pub fn set(on: bool) {
    ON.store(on, Ordering::Relaxed);
}

/// Whether the seam is armed.
pub fn on() -> bool {
    ON.load(Ordering::Relaxed)
}

/// Arms the seam (when `on`) for the guard's lifetime; dropping the guard disarms it, so a later plain run
/// in the same process (a test harness, an in-guest build) never asks the host.
pub struct Armed(());

impl Drop for Armed {
    fn drop(&mut self) {
        set(false);
    }
}

#[must_use = "the seam is disarmed when the guard is dropped"]
pub fn arm(on: bool) -> Armed {
    set(on);
    Armed(())
}

/// Replace the transport (default: [`Stdio`]). The transport's lock is held for the whole exchange, so a
/// transport must not call back into `pick*`.
pub fn set_transport(t: Box<dyn Transport>) {
    *TRANSPORT.lock().unwrap_or_else(|e| e.into_inner()) = Some(t);
}

/// Restore the default [`Stdio`] transport.
pub fn reset_transport() {
    *TRANSPORT.lock().unwrap_or_else(|e| e.into_inner()) = None;
}

/// Tell the transport which agent decides next. Called at each decision site just before its `pick*`, with
/// the agent's stable id (schelling: creation index; sugarscape: `SugarView::id`; zi: trader aid; dga: aid).
/// A no-op while the seam is disarmed.
pub fn set_agent(id: u32) {
    if !on() {
        return;
    }
    if let Some(t) = TRANSPORT.lock().unwrap_or_else(|e| e.into_inner()).as_mut() {
        t.agent(id);
    }
}

/// Emit the run's final metrics line through the transport (stdout when none is installed).
pub fn end(line: &str) {
    match TRANSPORT.lock().unwrap_or_else(|e| e.into_inner()).as_mut() {
        Some(t) => t.end(line),
        None => println!("{line}"),
    }
}

fn exchange(line: &str) -> Option<String> {
    let mut guard = TRANSPORT.lock().unwrap_or_else(|e| e.into_inner());
    match guard.as_mut() {
        Some(t) => t.exchange(line),
        None => Stdio.exchange(line),
    }
}

/// Parse a reply as an index in [0,n); `None` for -1 / out-of-range / unparseable.
fn reply_index(reply: Option<String>, n: usize) -> Option<usize> {
    match reply?.trim().parse::<i64>() {
        Ok(v) if v >= 0 && (v as usize) < n => Some(v as usize),
        _ => None,
    }
}

/// Chosen index in [0,n): the host's pick when armed and valid, else `rule` (fail-closed).
pub fn pick(n: usize, rule: usize) -> usize {
    if !on() || n == 0 {
        return rule;
    }
    reply_index(exchange(&format!("ASK {n}")), n).unwrap_or(rule)
}

/// Rich-context variant: emit "ASK <n> <ctx0> ... <ctx_{n-1}> rule <k>" so the host can build a prompt listing
/// each option with its pre-computed value (schelling same-kind fraction), identical to the WASM host's rich
/// prompt. `ctx` has `n` values. Mirrors `ba_augmented_pick_ctx` in the C port.
pub fn pick_ctx(n: usize, rule: usize, ctx: &[f64]) -> usize {
    if !on() || n == 0 {
        return rule;
    }
    let mut line = format!("ASK {n}");
    for v in ctx {
        line.push_str(&format!(" {v:.4}"));
    }
    line.push_str(&format!(" rule {rule}"));
    reply_index(exchange(&line), n).unwrap_or(rule)
}

/// Map a rule PRICE in the inclusive range [lo,hi] to the index protocol: the choice space is the hi-lo+1
/// admissible prices, the rule's index is `value-lo`. Returns the host's chosen price (or the rule price,
/// fail-closed). Parity: when inert, returns exactly `value`.
pub fn pick_range(lo: i64, hi: i64, value: i64) -> i64 {
    if hi < lo {
        return value;
    }
    let n = (hi - lo + 1) as usize;
    let mut idx = value - lo;
    if idx < 0 {
        idx = 0;
    }
    if idx as usize >= n {
        idx = n as i64 - 1;
    }
    lo + pick(n, idx as usize) as i64
}

/// NODE-UP zi conformity: emit "ASK <n> zi <role> <lo> <hi> <bid> <ask> <ceiling>" so the host builds the same
/// role-framed price prompt python does (models/zi_traders.py::_choose_price); the host replies index =
/// price-lo, so this returns the chosen PRICE. `bid`/`ask` are -1 when there is no standing order (the host
/// renders "None"). Fail-closed to `value`. Mirrors pickZi across the C/C++/Julia/endojs ports.
pub fn pick_zi(role: &str, lo: i64, hi: i64, bid: i64, ask: i64, ceiling: i64, value: i64) -> i64 {
    if !on() || hi < lo {
        return value;
    }
    let n = (hi - lo + 1) as usize;
    match reply_index(exchange(&format!("ASK {n} zi {role} {lo} {hi} {bid} {ask} {ceiling}")), n) {
        Some(v) => lo + v as i64,
        None => value,
    }
}

/// NODE-UP described-index seam (dga/sugarscape): emit "ASK <n> <tag> <f...> rule <k>" with the flat feature
/// list so the host builds python's encode_choices prompt; replies an index. Fail-closed to `rule`.
pub fn pick_desc(n: usize, rule: usize, tag: &str, feats: &[i64]) -> usize {
    if !on() || n == 0 {
        return rule;
    }
    let mut line = format!("ASK {n} {tag}");
    for v in feats {
        line.push_str(&format!(" {v}"));
    }
    line.push_str(&format!(" rule {rule}"));
    reply_index(exchange(&line), n).unwrap_or(rule)
}
