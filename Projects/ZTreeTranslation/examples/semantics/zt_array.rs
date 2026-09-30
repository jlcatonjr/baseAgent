//! zt_array.rs: z-Tree array index round-to-nearest + clamp [ZT §3.12.5], the Rust port of `ZtArray`
//! and `test_array_clamp` from examples/zt_semantics.py. Standalone semantics self-test; no baseAgent
//! crate needed. Built and run by the "semantics kernel" section of run_all.sh.
//!
//! Build (repo root):
//!   rustc --edition 2021 -O Projects/ZTreeTranslation/examples/semantics/zt_array.rs -o /tmp/zt_array_rs
//! Run:  /tmp/zt_array_rs

/// z-Tree round(x,y): f64::round is ties-away-from-zero [ZT §9.1.11].
fn zt_round(x: f64, y: f64) -> f64 { (x / y).round() * y }

/// z-Tree `array v[lo, hi, step]`: indices round to the nearest slot and clamp [ZT §3.12.5].
struct ZtArray { lo: f64, step: f64, n: usize, v: Vec<f64> }

impl ZtArray {
    fn new(lo: f64, hi: f64, step: f64) -> Self {
        let n = zt_round((hi - lo) / step, 1.0) as usize + 1;
        ZtArray { lo, step, n, v: vec![0.0; n] }   // zero-initialized
    }
    // index tie rule is [UNSPECIFIED] (01 U5); current default: zt_round ties-away-from-zero (pending P4b).
    fn slot(&self, idx: f64) -> usize {
        let k = zt_round((idx - self.lo) / self.step, 1.0) as isize;
        k.clamp(0, self.n as isize - 1) as usize
    }
    fn get(&self, idx: f64) -> f64 { self.v[self.slot(idx)] }
    fn set(&mut self, idx: f64, val: f64) { let s = self.slot(idx); self.v[s] = val; }
}

fn main() {
    // [ZT §3.12.5, 01 §5.2-5.3, 02 §4.4]: array p[10,20,5]; p[30]=3 lands in p[20]; p[10]+p[20] == 4.
    let mut p = ZtArray::new(10.0, 20.0, 5.0);
    p.set(10.0, 1.0); p.set(15.0, 5.0); p.set(20.0, 2.0);
    p.set(30.0, 3.0); // write above hi clamps to the top slot p[20]
    let ok = p.get(20.0) == 3.0 && p.get(10.0) + p.get(20.0) == 4.0;
    if !ok {
        println!("zt_array rust    FAIL test_array_clamp");
        std::process::exit(1);
    }
    println!("zt_array rust    PASS test_array_clamp");
}
