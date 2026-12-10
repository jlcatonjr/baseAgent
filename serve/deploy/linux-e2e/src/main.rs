// wasmtime component host for the REAL augmented-agent C component — item 1's enforcing runtime.
use wasmtime::component::{Component, HasSelf, Linker, Resource, ResourceTable};
use wasmtime::{Config, Engine, Store, StoreLimits, StoreLimitsBuilder, Result};

mod bindings {
    wasmtime::component::bindgen!({
        inline: r#"
package baseagent:abm@0.1.0;
interface locale {
  record cell { x: u32, y: u32 }
  resource view {
    here: func() -> cell;
    census: func(tag: u32) -> tuple<u32, u32>;
    empty-cells: func() -> list<cell>;
    resource-at: func(c: cell) -> f64;
    move-to: func(c: cell);
  }
  get-view: func() -> view;
}
interface rng {
  resource stream-handle {
    next: func() -> f64;
    int-below: func(n: u32) -> u32;
  }
  get-stream: func() -> stream-handle;
}
interface market {
  resource handle {
    post-bid: func(price: f64);
    post-ask: func(price: f64);
    best-bid: func() -> option<f64>;
    best-ask: func() -> option<f64>;
    my-fill: func() -> option<f64>;
  }
  get-handle: func() -> handle;
}
interface model-access {
  variant ask-error { rate-limited, refused(string), backend-unavailable }
  resource model {
    ask: func(prompt: string) -> result<string, ask-error>;
  }
  get-model: func() -> model;
}
world plain-agent {
  import locale; import rng; import market;
  export step: func() -> bool;
}
world augmented-agent {
  import locale; import rng; import market; import model-access;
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
