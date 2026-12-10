//! The Rust IN-GUEST model component: world `baseagent:model/model-guest` (wit-model/baseagent-model.wit).
//!
//! Reader: the operator and the agents certifying rust-{schelling,sugarscape,zi}
//! (tmp/by-week/2026-W40/wasm-inguest-rust.plan.md).
//!
//! The guest holds the whole model: the native port's own code (`baseagent::models::<seam>`, P0-RUST-LIB) runs
//! unchanged inside the component. Its decision seam (`baseagent::augmented`) renders the exact native ASK line;
//! [`WitTransport`] reads that line back into the typed request (src/typed.rs, the mirror of the host's
//! `askLineToTyped`), calls the imported `decider.ask`, and hands the port the reply line `"<idx>"` (or `"-1"`),
//! which the port parses exactly as it parses the stdio host's reply. The host rebuilds the canonical line from
//! the typed request (`rebuildAskLine`) and mediates it with the same code as the native stdio driver.
//!
//! Agent identity (ports/rust 2da77e5): `augmented::set_agent(id)` precedes every `pick*`, so `Transport::agent`
//! precedes the matching `exchange`. This guest mints ONE decider per distinct id, lazily on that id's first ask
//! (a `--no-ask` run mints none). Ids: schelling = creation index; sugarscape = SugarView.id (creation index);
//! zi = trader aid (buyers 0..19, sellers 20..39). The END line arrives through `Transport::end` and is returned
//! as run()'s ok value.
//!
//! No current agent (uniform rule, operator default; the same in the C, C++, Python and Rust in-guest components):
//! an ask arriving before any `set_agent` is answered by the rule (reply `"-1"`) WITHOUT a host call, counted
//! (noAgentAsks) and reported on stderr ("guest: N unattributed ask(s) (noAgentAsks: no current agent) answered by
//! the rule"; diagnostic only, the END line is unchanged). It is not a run error. None of the battery seams asks
//! without an id, so the count is 0 in every gate run.
//!
//! Stale agent id (open item): unlike the C/C++ scheduler (`ba_decider_clear_agent` after every step), ports/rust
//! has no clear hook, so `current` keeps the last id between steps. In practice a stale id cannot be billed: every
//! `pick*` call site in ports/rust is preceded by its own `augmented::set_agent` (2da77e5), so each exchange carries
//! the id set for that very decision. That is a property of the call sites, not of this guest; a ports/rust clear
//! hook (`Transport::clear_agent` after each step) would make it structural. Not added here (ports/rust is owned
//! elsewhere).
//!
//! SINGLE-USE: one run() per instance (as wasm/inguest/common/decider_transport.c). The port keeps state in
//! statics (the augmented flag, the transport slot, this guest's counters), so a second call returns err
//! "single-use instance" without running; the host instantiates a fresh component per run (inguest_cell.mjs).
//!
//! Enforcement (W1): the component's reach is its import surface: `baseagent:model/decide` plus the WASI
//! interfaces Rust std pulls in through the preview1 reactor adapter (Layer 1/2; read off the binary into
//! IMPORTS.wit by the build). One instance holds every agent: no per-agent confinement.

#[allow(warnings)]
mod bindings;
pub mod rt;
pub mod typed;

use bindings::baseagent::model::decide::{get_decider, Decider, Request, Role, ZiQuote};
use std::collections::HashMap;
use std::sync::atomic::{AtomicBool, AtomicU32, Ordering};
use std::sync::Mutex;
use typed::{ask_line_to_typed, Typed};

#[cfg(any(
    all(feature = "schelling", feature = "sugarscape"),
    all(feature = "schelling", feature = "zi"),
    all(feature = "sugarscape", feature = "zi"),
    not(any(feature = "schelling", feature = "sugarscape", feature = "zi"))
))]
compile_error!("enable exactly one seam feature: schelling | sugarscape | zi");

#[cfg(feature = "schelling")]
use baseagent::models::schelling as model;
#[cfg(feature = "sugarscape")]
use baseagent::models::sugarscape as model;
#[cfg(feature = "zi")]
use baseagent::models::zi_traders as model;


/// ASK lines with no typed form (the host's parser would reject them). Never expected from a port; any
/// occurrence makes run() return err, so a mismatch is loud rather than silently answered by the rule.
static UNTYPED: AtomicU32 = AtomicU32::new(0);
/// Asks with no current agent (before any `set_agent`): answered by the rule, no host call (header).
static NO_AGENT_ASKS: AtomicU32 = AtomicU32::new(0);
/// Single-use: set by the first run() (header).
static USED: AtomicBool = AtomicBool::new(false);
/// get-decider refusals (handle-cap / revoked): that agent's asks fail closed to the rule.
static MINT_REFUSED: AtomicU32 = AtomicU32::new(0);
/// END lines delivered by the port through `Transport::end` during the current run.
static END_LINES: Mutex<Vec<String>> = Mutex::new(Vec::new());

struct WitTransport {
    /// The agent named by the port's most recent `set_agent` (None before the first).
    current: Option<u32>,
    /// One entry per agent id that has asked: Some(handle), or None after a refused mint (not retried).
    deciders: HashMap<u32, Option<Decider>>,
}

// SAFETY: wasm32 guests here are single-threaded; the transport is only reached through the port's Mutex.
unsafe impl Send for WitTransport {}

fn to_request(t: Typed) -> Request {
    match t {
        Typed::Ctx(v) => Request::Ctx(v),
        Typed::Sugdesc(v) => Request::Sugdesc(v),
        Typed::Dgadesc(v) => Request::Dgadesc(v),
        Typed::Zi { buyer, lo, hi, bid, ask, ceiling } => Request::Zi(ZiQuote {
            role: if buyer { Role::Buyer } else { Role::Seller },
            lo,
            hi,
            bid,
            ask,
            ceiling,
        }),
    }
}

impl baseagent::augmented::Transport for WitTransport {
    fn exchange(&mut self, line: &str) -> Option<String> {
        let Some((n, req, rule)) = ask_line_to_typed(line) else {
            UNTYPED.fetch_add(1, Ordering::Relaxed);
            return None; // fail closed to the rule
        };
        // No current agent: the uniform rule (header) -- answered by the rule, no host call, counted.
        let Some(id) = self.current else {
            NO_AGENT_ASKS.fetch_add(1, Ordering::Relaxed);
            return Some("-1".to_string());
        };
        let slot = self.deciders.entry(id).or_insert_with(|| match get_decider(id) {
            Ok(d) => Some(d),
            Err(_) => {
                MINT_REFUSED.fetch_add(1, Ordering::Relaxed);
                None
            }
        });
        let d = slot.as_ref()?;
        Some(d.ask(n, &to_request(req), rule).to_string())
    }

    fn agent(&mut self, id: u32) {
        self.current = Some(id);
    }

    fn end(&mut self, line: &str) {
        END_LINES.lock().unwrap_or_else(|e| e.into_inner()).push(line.to_string());
    }
}

/// The END line captured through `Transport::end` (exactly one per run, else None).
fn captured_end_line() -> Option<String> {
    let mut v = END_LINES.lock().unwrap_or_else(|e| e.into_inner());
    let lines = std::mem::take(&mut *v);
    if lines.len() == 1 { lines.into_iter().next() } else { None }
}

struct Component;

impl bindings::Guest for Component {
    fn run(args: Vec<String>) -> Result<String, String> {
        if USED.swap(true, Ordering::Relaxed) {
            return Err("guest: single-use instance (run() already called; instantiate a fresh component)".to_string());
        }
        UNTYPED.store(0, Ordering::Relaxed);
        NO_AGENT_ASKS.store(0, Ordering::Relaxed);
        MINT_REFUSED.store(0, Ordering::Relaxed);
        END_LINES.lock().unwrap_or_else(|e| e.into_inner()).clear();
        baseagent::augmented::set_transport(Box::new(WitTransport { current: None, deciders: HashMap::new() }));
        model::run_augmented(&args);
        // END is delivered via Transport::end inside run_augmented, before this reset.
        baseagent::augmented::reset_transport(); // drops the transport and with it every decider handle
        let no_agent = NO_AGENT_ASKS.load(Ordering::Relaxed);
        if no_agent > 0 {
            eprintln!("guest: {no_agent} unattributed ask(s) (noAgentAsks: no current agent) answered by the rule");
        }
        let untyped = UNTYPED.load(Ordering::Relaxed);
        if untyped > 0 {
            return Err(format!("{untyped} ASK line(s) had no typed form"));
        }
        captured_end_line().ok_or_else(|| "expected exactly one END line via Transport::end".to_string())
    }
}

bindings::export!(Component with_types_in bindings);
