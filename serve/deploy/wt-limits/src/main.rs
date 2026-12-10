// wasmtime resource-limit enforcement test — the DoS closure the report calls operator-OOB.
// Proves, on a REAL wasmtime runtime, that (1) fuel bounds CPU (a runaway guest traps) and
// (2) StoreLimits bounds memory (a memory-bomb guest traps) — the exact "confines resources, not
// just authority" gap the boundary-evidence note flagged as absent in-session.
use wasmtime::*;

const WAT: &str = r#"
(module
  (memory (export "mem") 1)
  (func (export "spin") (loop br 0))                       ;; runaway: never returns
  (func (export "bomb")                                    ;; memory-bomb: grow until denied, then trap
    (loop
      (if (i32.eq (memory.grow (i32.const 1)) (i32.const -1))
        (then unreachable))
      (br 0)))
  (func (export "ok") (result i32) (i32.const 42))         ;; benign control
)
"#;

struct S { limits: StoreLimits }

fn main() -> Result<()> {
    // Test 1 — FUEL bounds CPU: a runaway guest is trapped, host survives.
    let mut cfg = Config::new();
    cfg.consume_fuel(true);
    let engine = Engine::new(&cfg)?;
    let module = Module::new(&engine, WAT)?;

    let mut store = Store::new(&engine, S { limits: StoreLimitsBuilder::new().build() });
    store.set_fuel(1_000_000)?;
    let inst = Instance::new(&mut store, &module, &[])?;
    let spin = inst.get_typed_func::<(), ()>(&mut store, "spin")?;
    let runaway = spin.call(&mut store, ());
    println!("fuel:runaway-guest-trapped = {}", runaway.is_err());
    if let Err(e) = &runaway { println!("  -> {}", e.root_cause()); }

    // positive control: a bounded call still completes with fuel to spare.
    let mut s2 = Store::new(&engine, S { limits: StoreLimitsBuilder::new().build() });
    s2.set_fuel(1_000_000)?;
    let i2 = Instance::new(&mut s2, &module, &[])?;
    let okf = i2.get_typed_func::<(), i32>(&mut s2, "ok")?;
    println!("fuel:bounded-call-ok = {}", okf.call(&mut s2, ())? == 42);

    // Test 2 — MEMORY cap contains a memory-bomb guest (StoreLimits denies grow -> guest traps).
    let engine2 = Engine::default();
    let module2 = Module::new(&engine2, WAT)?;
    let cap: usize = 4 << 20; // 4 MiB
    let mut m = Store::new(&engine2, S { limits: StoreLimitsBuilder::new().memory_size(cap).build() });
    m.limiter(|s| &mut s.limits);
    let mi = Instance::new(&mut m, &module2, &[])?;
    let bomb = mi.get_typed_func::<(), ()>(&mut m, "bomb")?;
    let bombed = bomb.call(&mut m, ());
    println!("memory:bomb-contained = {}", bombed.is_err());
    if let Err(e) = &bombed { println!("  -> {}", e.root_cause()); }

    let ok = runaway.is_err() && bombed.is_err();
    println!("\nRESULT: wasmtime resource limits {} — runaway (fuel) + memory-bomb (StoreLimits) both stopped, host survived.",
             if ok { "ENFORCED" } else { "FAILED" });
    std::process::exit(if ok { 0 } else { 1 });
}
