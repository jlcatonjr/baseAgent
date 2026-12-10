// pg.mjs: public-goods game [ZT §3.2.9] translated to baseAgent JS / Endo.js (SPEC.md, guide §7.6–7.7).
//
// Run (repo root):  node Projects/ZTreeTranslation/examples/public_goods/pg.mjs [replay|rule]
//
// JS and Endo.js share this source. Every handle and view goes through `maybeHarden`, which is a
// real `harden` only after SES `lockdown()` (as in ports/endojs/harden.mjs). SES is operator-out-of-
// band in this environment, so under plain Node the handles are closures but NOT frozen. The script
// prints `ses=<true|false>`, so a run never overstates its confinement.
import { Agent } from "../../../../ports/endojs/core/agent.mjs";
import { Model } from "../../../../ports/endojs/core/model.mjs";
import { maybeHarden, sesActive } from "../../../../ports/endojs/core/harden.mjs";

const N_SUBJECTS = 8, GROUP_SIZE = 4, PERIODS = 10;
const ENDOWMENT = 20, EFFICIENCY = 1.6;

// z-Tree round(x,y), ties away from zero [ZT §9.1.11]. Math.round(-2.5) === -2, so not Math.round.
const ztRound = (x, y) => { const q = x / y; return Math.sign(q) * Math.round(Math.abs(q)) * y; };
const ztRounddown = (x, y) => Math.floor(x / y) * y;
const ztRoundup = (x, y) => Math.ceil(x / y) * y;
// [UNSPECIFIED] sign for negative operands (01 U3); documented default: truncated (JS `%`).
const ztMod = (x, y) => x % y;

class Subject extends Agent {
  constructor(sid, endowment, replay) { super(sid, endowment); this.sid = sid; this.replay = replay; }
  step() {
    const screen = this.cap("screen"), act = this.cap("act");
    const x = this.replay
      ? (7 * this.sid + 3 * screen.period()) % 21 // scripted input, RNG-free
      : this.cap("rng").randint(0, screen.endowment());
    if (!act.submit(x)) throw new Error("inadmissible input");
    return true;
  }
}

class PublicGoods extends Model {
  constructor(replay) {
    super(0);
    // Model-private subjects table (1-based, zero-initialized [ZT §3.2.2]). Agents never see it.
    const t = { period: 0, rows: [] };
    for (let s = 0; s <= N_SUBJECTS; s++) t.rows.push({ Group: 0, Contribution: 0, Profit: 0, TotalProfit: 0 });
    this.t = t;
    for (let s = 1; s <= N_SUBJECTS; s++) {
      // Closures over the private table: an agent reaches only these methods, bound to ITS record.
      const screen = maybeHarden({ period: () => t.period, endowment: () => ENDOWMENT });
      const act = maybeHarden({
        submit(x) {
          if (!(x >= 0 && x <= ENDOWMENT) || Math.abs(x - ztRound(x, 1)) > 1e-9) return false;
          t.rows[s].Contribution = x; // only the owner's own cell (`:Subject` bound at mint time)
          return true;
        },
      });
      const caps = replay ? { screen, act } : { screen, act, rng: this.rngSubstream(1000 + s) };
      this.add(new Subject(s, this.endow(caps), replay));
    }
  }
  runPeriod() {
    const t = this.t;
    t.period += 1;
    for (let s = 1; s <= N_SUBJECTS; s++) { // period start: Group; Profit reset [ZT §3.1.6]
      t.rows[s].Group = ztRoundup(s / GROUP_SIZE, 1);
      t.rows[s].Profit = 0;
    }
    for (const a of this.agents) a.step(); // Stage 1: Wait-for-all barrier
    for (let s = 1; s <= N_SUBJECTS; s++) { // Stage 2 program, record by record [ZT §3.2.2]
      const me = t.rows[s];
      let sumC = 0, n = 0;
      for (let r = 1; r <= N_SUBJECTS; r++) if (t.rows[r].Group === me.Group) { sumC += t.rows[r].Contribution; n += 1; }
      me.Profit = ENDOWMENT - me.Contribution + EFFICIENCY * sumC / n;
      me.TotalProfit += me.Profit;
    }
  }
}

const replay = process.argv[2] !== "rule";
if (!(ztRound(345.67, 20) === 340 && ztRound(2.5, 1) === 3 && ztRound(-2.5, 1) === -3 &&
      ztRounddown(-3.6, 1) === -4 && ztRoundup(-3.6, 1) === -3 &&
      ztMod(7, 3) === 1 && ztMod(-7, 3) === -1)) { console.log("numerics=FAIL"); process.exit(1); }
console.log("numerics=PASS");
const m = new PublicGoods(replay);
for (let p = 0; p < PERIODS; p++) m.runPeriod();
let checksum = 0;
for (let s = 1; s <= N_SUBJECTS; s++) {
  if (replay) console.log(`S${s} group=${m.t.rows[s].Group} TotalProfit=${m.t.rows[s].TotalProfit.toFixed(6)}`);
  checksum += m.t.rows[s].TotalProfit;
}
if (replay) {
  const dv = new DataView(new ArrayBuffer(8));
  dv.setFloat64(0, checksum); // exact IEEE-754 bit pattern
  console.log(`checksum=${checksum.toFixed(6)}`);
  console.log(`checksum_bits=0x${dv.getBigUint64(0).toString(16).padStart(16, "0")}`);
}
else console.log(`rule_mean_TotalProfit=${(checksum / N_SUBJECTS).toFixed(6)}`);
console.error(`ses=${sesActive()}`); // stderr, so the replay stdout stays byte-comparable
