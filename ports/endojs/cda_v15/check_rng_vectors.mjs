// check_rng_vectors.mjs — the T4-1 conformance check: replay every vector of docs/specs/rng/rng-vectors.json
// through mt19937.mjs and compare every result exactly (integers as decimal strings; floats by hex bits and repr).
//
//   node ports/endojs/cda_v15/check_rng_vectors.mjs [path/to/rng-vectors.json]
//
// Prints `PASS|FAIL: cases N/N, ops N/N, patterns N/N`. Exit 0 when every result matches; 1 otherwise. Reads the vectors path it is given (default: the repository's).

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { makeRandom, substreamSeed } from "./mt19937.mjs";
import { pyRepr } from "./pyjson.mjs";

const here = fileURLToPath(new URL(".", import.meta.url));
const path = process.argv[2] ?? `${here}../../../docs/specs/rng/rng-vectors.json`;
const V = JSON.parse(readFileSync(path, "utf8"));

/** float.hex of a double, as Python writes it (13 hex digits; normal and subnormal; finite only). */
function floatHex(x) {
  if (x === 0) return Object.is(x, -0) ? "-0x0.0p+0" : "0x0.0p+0";
  const dv = new DataView(new ArrayBuffer(8));
  dv.setFloat64(0, x);
  const hi = dv.getUint32(0);
  const lo = dv.getUint32(4);
  const sign = hi >>> 31 ? "-" : "";
  const expBits = (hi >>> 20) & 0x7ff;
  const mant = ((BigInt(hi & 0xfffff) << 32n) | BigInt(lo)).toString(16).padStart(13, "0");
  const lead = expBits === 0 ? "0" : "1";
  const e = expBits === 0 ? -1022 : expBits - 1023;
  return `${sign}0x${lead}.${mant}p${e >= 0 ? "+" : ""}${e}`;
}

let checked = 0;
const failures = [];
let opsTotal = 0;
let opsOk = 0;
let casesOk = 0;
let patternsOk = 0;
function expect(where, got, want) {
  checked++;
  if (got !== want) failures.push(`${where}: got ${got}, want ${want}`);
}
function expectFloat(where, x, want) {
  expect(`${where} hex`, floatHex(x), want.hex);
  expect(`${where} repr`, pyRepr(x), want.repr);
}

function seedOf(s) {
  return s.type === "int" ? BigInt(s.value) : s.value;
}

for (const [ci, c] of V.cases.entries()) {
  const r = makeRandom(seedOf(c.seed));
  const caseFail0 = failures.length;
  for (const [oi, op] of c.ops.entries()) {
    const opFail0 = failures.length;
    opsTotal++;
    const where = `case ${ci} (${c.seed.type} ${JSON.stringify(c.seed.value)}) op ${oi} ${op.op}(${op.args})`;
    switch (op.op) {
      case "getrandbits":
        expect(where, String(r.getrandbits(Number(op.args[0]))), op.result);
        break;
      case "random":
        expectFloat(where, r.random(), op.result);
        break;
      case "randint":
        expect(where, String(r.randint(BigInt(op.args[0]), BigInt(op.args[1]))), op.result);
        break;
      case "choice":
        expect(where, r.choice(op.args[0]), op.result);
        break;
      case "shuffle": {
        const x = Array.from({ length: Number(op.args[0]) }, (_, i) => String(i));
        expect(where, JSON.stringify(r.shuffle(x)), JSON.stringify(op.result));
        break;
      }
      default:
        failures.push(`${where}: unknown op`);
    }
    if (failures.length === opFail0) opsOk++;
  }
  if (failures.length === caseFail0) casesOk++;
}

for (const pat of V.experiment1_pattern) {
  const seed = pat.model_seed;
  const model = makeRandom(BigInt(seed));
  const n = Number(pat.n_traders);
  const patFail0 = failures.length;
  const subs = Array.from({ length: n }, (_, aid) => makeRandom(substreamSeed(seed, aid)));
  let order = null;
  for (const [si, st] of pat.steps.entries()) {
    const where = `pattern seed ${seed} step ${si} ${st.op}(${st.args})`;
    if (st.op === "substream") {
      const s = subs[Number(st.args[0])];
      st.result.forEach((want, i) => expectFloat(`${where} #${i}`, s.random(), want));
    } else if (st.op === "model.shuffle") {
      order = model.shuffle(Array.from({ length: n }, (_, i) => String(i)));
      expect(where, JSON.stringify(order), JSON.stringify(st.result));
    } else if (st.op === "substream.randint") {
      const s = subs[Number(st.args[0])];
      expect(where, String(s.randint(Number(st.args[1]), Number(st.args[2]))), st.result);
    } else {
      failures.push(`${where}: unknown op`);
    }
  }
  if (failures.length === patFail0) patternsOk++;
}

const summary = `cases ${casesOk}/${V.cases.length}, ops ${opsOk}/${opsTotal}, patterns ${patternsOk}/${V.experiment1_pattern.length}`;
if (failures.length) {
  console.log(`FAIL: ${summary} (${failures.length} of ${checked} checks failed)`);
  for (const f of failures.slice(0, 20)) console.log("  " + f);
  process.exitCode = 1;
} else {
  console.log(`PASS: ${summary} (${checked} checks)`);
}
