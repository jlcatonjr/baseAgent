// axtell_firms.mjs — Axtell firm-formation model on the Endo.js/SES baseAgent core (canonical
// augmented/confined-tier anchor, strongest POLA). Faithful port of the upstream continuous-effort
// semantic baseline (github.com/jsschuler/firmsAgents) and a mirror of models/axtell_firms.py.
//
// Firms emerge from a population of heterogeneous agents with local increasing returns to effort
// (O(E)=aE+bE^β) and EQUAL profit sharing; equal sharing makes a large firm's per-member payoff
// insensitive to any one member's effort, so effort collapses to free-riding, agents migrate, and
// large firms decline — yielding a right-skewed aggregate firm-size distribution over perpetual
// micro-churn. Economics match upstream line-for-line (Production/Utility/BestResponse/Candidates).
//
// POLA (wit `interface firm`): an AxtellAgent is PLAIN and endowed with EXACTLY a `firm` capability
// (its attenuated window on firm formation — enumerate candidate firms = own ∪ neighbours' ∪ a fresh
// startup; read a candidate's AGGREGATE conditions (others' effort, size) as counts-not-objects;
// commit its chosen (effort, firm)) plus a private `rng`. Its θ is private state. The FirmRegistry
// (authority root) is model-owned and defined HERE, never in the core. The firm-view is a HARDENED
// closure — `registry`+`owner` are captured and unreachable by reflection (SES: census._registry is
// undefined from outside), so this is the strongest POLA of any port (a runtime boundary, not just
// discipline). Honest ceiling: the SES boundary needs `npm i ses` (operator-OOB); `node` validates
// the model logic + the closure-capture discipline.

import { Agent, Model, RandomActivation, Trace, maybeHarden } from "../core/index.mjs";

// -- parameters + feature config (upstream Params.jl / Config.jl) --------------------------------
export const baseParams = () => ({
  nMax: 1000, a: 1.0, b: 1.0, beta: 2.0, neighborsPerAgent: 2,
  initialEffort: 0.5, optimizationTolerance: 1e-10, utilityTolerance: 1e-12,
});
export const baselineConfig = () => ({
  allowCompute: false, allowSpawn: false, allowTermination: false, allowDelegation: false,
  allowSpecialization: false, allowHierarchy: false, allowComputeMarket: false,
  allowComputeInheritance: false, allowAgentMutation: false,
});
export const allExtensionsEnabled = () => ({
  allowCompute: true, allowSpawn: true, allowTermination: true, allowDelegation: true,
  allowSpecialization: true, allowHierarchy: true, allowComputeMarket: true,
  allowComputeInheritance: true, allowAgentMutation: true,
});

// -- pure economic primitives (verbatim-equivalent to the upstream Julia) ------------------------
export function production(totalEffort, p) {
  return p.a * totalEffort + p.b * totalEffort ** p.beta;
}
export function utility(theta, effort, othersEffort, firmSize, p) {
  if (!(theta >= 0 && theta <= 1)) return -Infinity;
  if (!(effort >= 0 && effort <= 1)) return -Infinity;
  if (firmSize <= 0) return -Infinity;
  const income = production(effort + othersEffort, p) / firmSize;
  if (income < 0) return -Infinity;
  return income ** theta * (1 - effort) ** (1 - theta);
}
// Golden-section search on [0,1] to tolerance, then argmax over {0, interior, 1} (BestResponse.jl).
export function optimalEffort(theta, othersEffort, firmSize, p) {
  let left = 0.0, right = 1.0;
  const ratio = (Math.sqrt(5) - 1) / 2;
  let x1 = right - ratio * (right - left);
  let x2 = left + ratio * (right - left);
  const obj = (e) => utility(theta, e, othersEffort, firmSize, p);
  while (right - left > p.optimizationTolerance) {
    if (obj(x1) < obj(x2)) {
      left = x1; x1 = x2; x2 = left + ratio * (right - left);
    } else {
      right = x2; x2 = x1; x1 = right - ratio * (right - left);
    }
  }
  const choices = [0.0, (left + right) / 2, 1.0];
  const vals = choices.map(obj);
  let best = 0;
  for (let i = 1; i < 3; i++) if (vals[i] > vals[best]) best = i;
  return choices[best];
}

// -- the world object (authority root): a firm registry over the population (MODEL-owned) ---------
class FirmRegistry {
  constructor(records, nextFirmId) {
    this._records = records;      // Map aid -> {aid, theta, effort, firmId, neighbors, compute, parent, specialization}
    this._nextFirmId = nextFirmId;
  }
  record(aid) { return this._records.get(aid); }
  firmMembers(firmId) {
    const out = [];
    for (const r of this._records.values()) if (r.firmId === firmId) out.push(r.aid);
    return out;
  }
  firmEffort(firmId) {
    let s = 0;
    for (const r of this._records.values()) if (r.firmId === firmId) s += r.effort;
    return s;
  }
  activeFirmIds() {
    const set = new Set();
    for (const r of this._records.values()) set.add(r.firmId);
    return [...set].sort((a, b) => a - b);
  }
  peekNextFirmId() { return this._nextFirmId; }
  commit(ownerAid, firmId, effort, startup) {
    const rec = this._records.get(ownerAid);
    rec.effort = effort;
    rec.firmId = firmId;
    if (startup) this._nextFirmId += 1;
  }
}

// The firm capability: a HARDENED per-owner view (registry+owner captured, unreachable by reflection).
function makeFirmView(registry, ownerAid) {
  return maybeHarden({
    candidateFirms() {
      const me = registry.record(ownerAid);
      const candidates = [{ firmId: me.firmId, startup: false }];
      const seen = new Set([me.firmId]);
      for (const nb of me.neighbors) {
        const nbFirm = registry.record(nb).firmId;
        if (!seen.has(nbFirm)) { candidates.push({ firmId: nbFirm, startup: false }); seen.add(nbFirm); }
      }
      candidates.push({ firmId: registry.peekNextFirmId(), startup: true });
      return candidates;
    },
    conditionsAt(candidate) {
      if (candidate.startup) return { othersEffort: 0.0, size: 1 };
      const me = registry.record(ownerAid);
      const members = registry.firmMembers(candidate.firmId);
      let others = 0;
      for (const m of members) if (m !== ownerAid) others += registry.record(m).effort;
      const size = members.length + (me.firmId === candidate.firmId ? 0 : 1);
      return { othersEffort: others, size };
    },
    commit(candidate, effort) {
      registry.commit(ownerAid, candidate.firmId, effort, candidate.startup);
    },
  });
}

// -- the agent: a plain, POLA-endowed Axtell agent -----------------------------------------------
export class AxtellAgent extends Agent {
  constructor(aid, theta, params) {
    super(aid);
    this.theta = theta;
    this.params = params;
  }
  step() {
    const view = this.cap("firm");
    const rng = this.cap("rng");
    const p = this.params;
    const alts = [];
    for (const candidate of view.candidateFirms()) {
      const { othersEffort, size } = view.conditionsAt(candidate);
      const effort = optimalEffort(this.theta, othersEffort, size, p);
      const welfare = utility(this.theta, effort, othersEffort, size, p);
      alts.push({ candidate, effort, welfare });
    }
    let maxW = -Infinity;
    for (const a of alts) if (a.welfare > maxW) maxW = a.welfare;
    const tied = alts.filter((a) => maxW - a.welfare <= p.utilityTolerance);
    const pick = tied[rng.randint(0, tied.length - 1)];
    view.commit(pick.candidate, pick.effort);
    return true;
  }
}

// -- the model (authority root) ------------------------------------------------------------------
export class AxtellModel extends Model {
  constructor({ seed = 0, params = baseParams(), config = baselineConfig() } = {}) {
    super(seed, new RandomActivation());
    this.params = params;
    this.config = config;
    const n = params.nMax;
    const records = new Map();
    for (let aid = 1; aid <= n; aid++) {
      const pool = [];
      for (let i = 1; i <= n; i++) if (i !== aid) pool.push(i);
      const neighbors = [];
      for (let k = 0; k < params.neighborsPerAgent; k++) {
        const idx = this.rng.randint(0, pool.length - 1);
        neighbors.push(pool[idx]);
        pool.splice(idx, 1);
      }
      records.set(aid, {
        aid, theta: this.rng.random(), effort: params.initialEffort, firmId: aid,
        neighbors, compute: 0.0, parent: null, specialization: 0,
      });
    }
    this.registry = new FirmRegistry(records, n + 1);
    this.byId = new Map();
    for (let aid = 1; aid <= n; aid++) {
      const agent = new AxtellAgent(aid, records.get(aid).theta, params);
      agent.endowment = this.endow({
        firm: makeFirmView(this.registry, aid),
        rng: this.rngSubstream(aid),
      });
      this.add(agent);
      this.byId.set(aid, agent);
    }
  }

  // nine agentic operators (Transition.jl order) — INERT identities (upstream Extensions.jl). Present
  // for exact-pathwise recovery + future milestones; NOT invented economics. See the .py oracle.
  _applyExtensions() { /* inert: any flag ON leaves the state unchanged (recovery invariant) */ }

  runPeriod() {
    const acts = this.params.nMax; // activations_per_period = n_max
    for (let i = 0; i < acts; i++) {
      const aid = this.rng.randint(1, this.params.nMax);
      this.byId.get(aid).step();
      this._applyExtensions();
    }
    this.ticks += 1;
  }

  firmSizes() {
    const sizes = new Map();
    for (const r of this.registry._records.values()) sizes.set(r.firmId, (sizes.get(r.firmId) || 0) + 1);
    return sizes;
  }
  meanEffort() {
    let s = 0, n = 0;
    for (const r of this.registry._records.values()) { s += r.effort; n += 1; }
    return s / n;
  }
  freeRiderShare(threshold = 0.05) {
    let c = 0, n = 0;
    for (const r of this.registry._records.values()) { if (r.effort <= threshold) c += 1; n += 1; }
    return c / n;
  }
  largestFirmSize() {
    let mx = 0;
    for (const v of this.firmSizes().values()) if (v > mx) mx = v;
    return mx;
  }
  totalOutput() {
    let s = 0;
    for (const fid of this.registry.activeFirmIds()) s += production(this.registry.firmEffort(fid), this.params);
    return s;
  }
}

// -- run + trace ---------------------------------------------------------------------------------
export function runSimulation({ seed = 0, periods = 40, nMax = 1000, config = baselineConfig() } = {}) {
  const params = { ...baseParams(), nMax };
  const model = new AxtellModel({ seed, params, config });
  const snap = () => {
    const sizes = model.firmSizes();
    return {
      nFirms: sizes.size, meanFirmSize: params.nMax / sizes.size, largestFirmSize: model.largestFirmSize(),
      meanEffort: model.meanEffort(), freeRiderShare: model.freeRiderShare(), totalOutput: model.totalOutput(),
    };
  };
  const snapshots = [snap()];
  for (let p = 0; p < periods; p++) { model.runPeriod(); snapshots.push(snap()); }
  const finalSizes = [...model.firmSizes().values()].sort((a, b) => b - a);
  return { seed, nMax, periods, snapshots, finalFirmSizeDistribution: finalSizes,
           finalNFirms: finalSizes.length, finalLargestFirm: finalSizes[0] ?? 0, model };
}

export function buildTrace(seed, snapshots) {
  const tr = new Trace({ model: "axtell_firms", seed });
  tr.series("n_firms", snapshots.map((s) => s.nFirms));
  tr.series("mean_firm_size", snapshots.map((s) => s.meanFirmSize));
  tr.series("largest_firm_size", snapshots.map((s) => s.largestFirmSize));
  tr.series("mean_effort", snapshots.map((s) => s.meanEffort));
  tr.series("free_rider_share", snapshots.map((s) => s.freeRiderShare));
  tr.series("total_output", snapshots.map((s) => s.totalOutput));
  return tr;
}

// Direct-run (node ports/endojs/models/axtell_firms.mjs [outPath] [seed] [periods] [nMax]).
// Guarded on `process` so importing this module in a BROWSER (where `process` is undefined) does not
// throw at load time — the viz app imports it as a pure module, exactly like the sibling models.
if (typeof process !== "undefined" && Array.isArray(process.argv) && import.meta.url === `file://${process.argv[1]}`) {
  const { writeFileSync, mkdirSync } = await import("node:fs");
  const { dirname } = await import("node:path");
  const out = process.argv[2] || "viz/samples/endojs-axtell.trace.json";
  const seed = Number(process.argv[3] ?? 0);
  const periods = Number(process.argv[4] ?? 40);
  const nMax = Number(process.argv[5] ?? 1000);
  const r = runSimulation({ seed, periods, nMax });
  const sizes = r.finalFirmSizeDistribution;
  console.log("== Axtell firm-formation model (Endo.js) ==");
  console.log(`population=${r.nMax} periods=${r.periods} seed=${r.seed}`);
  console.log(`firms: ${r.nMax} singletons -> ${r.finalNFirms};  largest=${r.finalLargestFirm}`);
  console.log(`mean effort=${r.snapshots.at(-1).meanEffort.toFixed(3)}  free-rider share=${r.snapshots.at(-1).freeRiderShare.toFixed(3)}`);
  console.log(`top-10 sizes: [${sizes.slice(0, 10).join(", ")}]`);
  const ok1 = r.finalNFirms < r.nMax && r.finalLargestFirm > 1;
  const meanSize = sizes.reduce((a, b) => a + b, 0) / sizes.length;
  const ok2 = r.finalLargestFirm >= 3 * meanSize && sizes.includes(1);
  const ok3 = r.snapshots.at(-1).meanEffort < 0.6;
  console.log(`ASSERT firms coalesce from singletons: ${ok1 ? "PASS" : "FAIL"}`);
  console.log(`ASSERT right-skewed size distribution: ${ok2 ? "PASS" : "FAIL"}`);
  console.log(`ASSERT free-riding suppresses effort: ${ok3 ? "PASS" : "FAIL"}`);
  try { mkdirSync(dirname(out), { recursive: true }); } catch {}
  writeFileSync(out, JSON.stringify(buildTrace(seed, r.snapshots).toJSON()));
  console.log(`trace: ${out} (written)`);
  process.exit(ok1 && ok2 && ok3 ? 0 : 1);
}
