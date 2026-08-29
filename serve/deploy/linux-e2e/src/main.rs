// wasmtime component host for the REAL augmented-agent C component — item 1's enforcing runtime.
use wasmtime::component::{Component, HasSelf, Linker, Resource, ResourceTable};
use wasmtime::{Config, Engine, Store, StoreLimits, StoreLimitsBuilder, Result};

mod bindings {
    wasmtime::component::bindgen!({
        inline: r#"
package baseagent:abm@0.1.0;

/// Scoped spatial capability: an agent sees its neighbourhood and can move within it — never the
/// whole grid (POLA; the model owns the grid, mints one `locale` per agent, doc 01 §3).
interface locale {
    record cell { x: u32, y: u32 }
    resource view {
        here: func() -> cell;
        /// Counts, not objects: how many neighbours match / differ on a categorical tag (the
        /// Schelling census pattern — neighbour OBJECTS never cross to the agent).
        census: func(tag: u32) -> tuple<u32, u32>;   // (same, other)
        empty-cells: func() -> list<cell>;
        /// A scalar resource reading within reach (the Sugarscape sugar-view pattern).
        resource-at: func(c: cell) -> f64;
        move-to: func(c: cell);
    }
    /// Accessor (Phase-0 / audit B4): the host mints THIS agent's scoped view. Without an accessor
    /// or constructor a guest importing the interface has no way to obtain a handle, so the world is
    /// not instantiable. The host owns the grid and hands back a view bound to this agent's cell.
    get-view: func() -> view;
}

/// A private, reproducible randomness capability (POLA for stochasticity, doc 01 §3).
interface rng {
    // NB: the resource is `stream-handle`, not `stream` — `stream` is a RESERVED keyword in current
    // WIT (WASI 0.3 async built-in type), and naming a resource `stream` is a parse error in
    // wit-parser / wasm-tools / wit-bindgen / jco. (Caught when the real toolchain first parsed this.)
    resource stream-handle {
        next: func() -> f64;                          // uniform [0,1)
        int-below: func(n: u32) -> u32;
    }
    get-stream: func() -> stream-handle;              // accessor (B4): host mints the private stream
}

/// A market capability: post orders + observe best quotes, but NOT the order book or other traders'
/// private values (the zero-intelligence-traders pattern; attenuated exchange authority).
interface market {
    resource handle {
        post-bid: func(price: f64);
        post-ask: func(price: f64);
        best-bid: func() -> option<f64>;
        best-ask: func() -> option<f64>;
        my-fill: func() -> option<f64>;               // this trader's executed price, if any
    }
    get-handle: func() -> handle;                     // accessor (B4): host mints the bound handle
}

/// The AUGMENTATION capability (doc 01 §4): "ask the model". Adversarial — an agent holding this is
/// pulled into the confined tier (Tracks C/D). Unforgeable handle, never the model object (S3).
interface model-access {
    variant ask-error { rate-limited, refused(string), backend-unavailable }
    resource model {
        ask: func(prompt: string) -> result<string, ask-error>;
    }
    /// Accessor (B4): the host (the Capability-Manager) mints the mediated model handle. The backend
    /// lives ONLY behind this host-owned resource — never in the guest's world — which is what makes
    /// the mediation unforgeable under the wasm boundary (the guest cannot reach the backend at all).
    get-model: func() -> model;
}

/// A PLAIN modeled agent: imports only non-adversarial capabilities; exports `step`. Trusted native,
/// no confinement machinery (doc 01 §2, the efficiency path).
world plain-agent {
    import locale;
    import rng;
    import market;
    export step: func() -> bool;                      // returns still-alive
}

/// An LLM-AUGMENTED modeled agent: the SAME base + the `model-access` import (the augmentation). Its
/// authority closure now includes the adversarial capability -> confined tier (Tracks C/D).
world augmented-agent {
    import locale;
    import rng;
    import market;
    import model-access;                              // the one added import = the augmentation
    export step: func() -> bool;
}
"#,
        world: "augmented-agent",
        with: {
            "baseagent:abm/locale.view": super::ViewRes,
            "baseagent:abm/rng.stream-handle": super::StreamRes,
            "baseagent:abm/market.handle": super::HandleRes,
            "baseagent:abm/model-access.model": super::ModelRes,
        },
        imports: { default: trappable },
    });
}
use bindings::baseagent::abm::{locale, market, model_access, rng};

pub struct ViewRes { x: u32, y: u32 }
pub struct StreamRes;
pub struct HandleRes;
pub struct ModelRes;

struct State { table: ResourceTable, limits: StoreLimits, revoked: bool, budget: i32, backend_calls: u32 }
impl State { fn backend(&self, _p: &str) -> String { "s".to_string() } }

impl locale::Host for State {
    fn get_view(&mut self) -> Result<Resource<ViewRes>> { Ok(self.table.push(ViewRes { x: 3, y: 4 })?) }
}
impl locale::HostView for State {
    fn here(&mut self, s: Resource<ViewRes>) -> Result<locale::Cell> { let v = self.table.get(&s)?; Ok(locale::Cell { x: v.x, y: v.y }) }
    fn census(&mut self, _s: Resource<ViewRes>, _t: u32) -> Result<(u32, u32)> { Ok((0, 0)) }
    fn empty_cells(&mut self, _s: Resource<ViewRes>) -> Result<Vec<locale::Cell>> { Ok(vec![]) }
    fn resource_at(&mut self, _s: Resource<ViewRes>, _c: locale::Cell) -> Result<f64> { Ok(0.0) }
    fn move_to(&mut self, _s: Resource<ViewRes>, _c: locale::Cell) -> Result<()> { Ok(()) }
    fn drop(&mut self, s: Resource<ViewRes>) -> Result<()> { self.table.delete(s)?; Ok(()) }
}
impl rng::Host for State { fn get_stream(&mut self) -> Result<Resource<StreamRes>> { Ok(self.table.push(StreamRes)?) } }
impl rng::HostStreamHandle for State {
    fn next(&mut self, _s: Resource<StreamRes>) -> Result<f64> { Ok(0.5) }
    fn int_below(&mut self, _s: Resource<StreamRes>, _n: u32) -> Result<u32> { Ok(0) }
    fn drop(&mut self, s: Resource<StreamRes>) -> Result<()> { self.table.delete(s)?; Ok(()) }
}
impl market::Host for State { fn get_handle(&mut self) -> Result<Resource<HandleRes>> { Ok(self.table.push(HandleRes)?) } }
impl market::HostHandle for State {
    fn post_bid(&mut self, _s: Resource<HandleRes>, _p: f64) -> Result<()> { Ok(()) }
    fn post_ask(&mut self, _s: Resource<HandleRes>, _p: f64) -> Result<()> { Ok(()) }
    fn best_bid(&mut self, _s: Resource<HandleRes>) -> Result<Option<f64>> { Ok(None) }
    fn best_ask(&mut self, _s: Resource<HandleRes>) -> Result<Option<f64>> { Ok(None) }
    fn my_fill(&mut self, _s: Resource<HandleRes>) -> Result<Option<f64>> { Ok(None) }
    fn drop(&mut self, s: Resource<HandleRes>) -> Result<()> { self.table.delete(s)?; Ok(()) }
}
impl model_access::Host for State { fn get_model(&mut self) -> Result<Resource<ModelRes>> { Ok(self.table.push(ModelRes)?) } }
impl model_access::HostModel for State {
    fn ask(&mut self, _s: Resource<ModelRes>, prompt: String) -> Result<std::result::Result<String, model_access::AskError>> {
        if self.revoked { return Ok(Err(model_access::AskError::Refused("revoked".into()))); }
        if self.budget <= 0 { return Ok(Err(model_access::AskError::RateLimited)); }
        self.budget -= 1; self.backend_calls += 1;
        Ok(Ok(self.backend(&prompt)))
    }
    fn drop(&mut self, s: Resource<ModelRes>) -> Result<()> { self.table.delete(s)?; Ok(()) }
}

fn make_store(engine: &Engine, revoked: bool, budget: i32) -> Store<State> {
    let mut store = Store::new(engine, State { table: ResourceTable::new(), limits: StoreLimitsBuilder::new().memory_size(16 << 20).build(), revoked, budget, backend_calls: 0 });
    store.limiter(|s| &mut s.limits);
    store.set_fuel(50_000_000).unwrap();
    store
}

fn main() -> Result<()> {
    let mut cfg = Config::new(); cfg.consume_fuel(true);
    let engine = Engine::new(&cfg)?;
    let component = Component::from_file(&engine, "component.wasm")?;
    let mut linker: Linker<State> = Linker::new(&engine);
    bindings::AugmentedAgent::add_to_linker::<_, HasSelf<_>>(&mut linker, |s: &mut State| s)?;

    let mut store = make_store(&engine, false, 5);
    let agent = bindings::AugmentedAgent::instantiate(&mut store, &component, &linker)?;
    let alive_a = agent.call_step(&mut store)?;
    let calls_a = store.data().backend_calls;
    println!("A normal:  step-alive={} backend-calls={} (mediated ask reached host backend)", alive_a, calls_a);

    let mut store_b = make_store(&engine, true, 5);
    let agent_b = bindings::AugmentedAgent::instantiate(&mut store_b, &component, &linker)?;
    let alive_b = agent_b.call_step(&mut store_b)?;
    let calls_b = store_b.data().backend_calls;
    println!("B revoked: step-alive={} backend-calls={} (mediation refused -> backend NOT reached)", alive_b, calls_b);

    let ok = calls_a == 1 && calls_b == 0 && alive_a && alive_b;
    println!("\nRESULT: real C component under wasmtime {} — world-binding valid, mediation enforced, backend a host closure, agent ran under fuel+memory limits.", if ok {"OK"} else {"FAILED"});
    std::process::exit(if ok {0} else {1});
}
