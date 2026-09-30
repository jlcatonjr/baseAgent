// zt_array.mjs: z-Tree array index round-to-nearest + clamp [ZT §3.12.5], the JS port of `ZtArray`
// and `test_array_clamp` from examples/zt_semantics.py. Standalone semantics self-test; JS and the
// SES target share this source (guide §7.6-7.7). Built and run by the "semantics kernel" section of
// run_all.sh.
//
// Run (repo root):  node Projects/ZTreeTranslation/examples/semantics/zt_array.mjs

// z-Tree round(x,y), ties away from zero [ZT §9.1.11]. Math.round(-2.5) === -2, so not Math.round.
const ztRound = (x, y) => { const q = x / y; return Math.sign(q) * Math.round(Math.abs(q)) * y; };

// z-Tree `array v[lo, hi, step]`: indices round to the nearest slot and clamp [ZT §3.12.5].
class ZtArray {
  constructor(lo, hi, step) {
    this.lo = lo; this.step = step;
    this.n = ztRound((hi - lo) / step, 1) + 1;
    this.v = new Array(this.n).fill(0); // zero-initialized
  }
  // index tie rule is [UNSPECIFIED] (01 U5); current default: ztRound ties-away-from-zero (pending P4b).
  _slot(idx) {
    const k = ztRound((idx - this.lo) / this.step, 1);
    return Math.min(Math.max(k, 0), this.n - 1);
  }
  get(idx) { return this.v[this._slot(idx)]; }
  set(idx, val) { this.v[this._slot(idx)] = val; }
}

// [ZT §3.12.5, 01 §5.2-5.3, 02 §4.4]: array p[10,20,5]; p[30]=3 lands in p[20]; p[10]+p[20] == 4.
const p = new ZtArray(10, 20, 5);
p.set(10, 1); p.set(15, 5); p.set(20, 2);
p.set(30, 3); // write above hi clamps to the top slot p[20]
const ok = p.get(20) === 3 && p.get(10) + p.get(20) === 4;
if (!ok) { console.log("zt_array js      FAIL test_array_clamp"); process.exit(1); }
console.log("zt_array js      PASS test_array_clamp");
