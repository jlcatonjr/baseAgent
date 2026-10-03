// test_wasmtime_invoke_parse.mjs — a guest cannot forge the wasmtime --invoke result (zero spend, no key, no network).
//
// Reader: the operator and agents certifying the in-guest components under wasmtime (compare_inguest_wasmtime.mjs).
//
// Why: the pinned grant keeps stdio 0/1/2, so a guest's own stdout shares the stream on which the wasmtime CLI prints
// run()'s result (`ok("END ...")` / `err("...")`). A hostile guest could print a forged `ok("END ...")` line ahead of
// the real one. parseInvokeResult (wasmtime_cmd_runner.mjs) must take ONLY the final result-shaped line, reject a stdout
// with more than one such line as a guest-output anomaly, and the gate's wasmtimeLeg must then never compare that run.
//
// 1. Unit (mocked stdout): clean ok / err; forged earlier ok + real ok (rejected, anomaly); forged ok + real err
//    (rejected); a result-shaped line that is not the last line (rejected); concatenation without a newline
//    (`ok("F")ok("R")`, unrecognised); plain guest chatter before the real line (accepted by the parser, counted in
//    guestLines); no result line at all.
// 2. Through the gate's wasmtimeLeg (compare_inguest_wasmtime.mjs) with a FAKE engine (BA_WASMTIME -> a node script in
//    a temp dir that prints what a forging guest + the CLI would print): the forged run yields ok = null and
//    anomaly = "multiple-invoke-result-lines"; guest chatter yields anomaly = "extra-guest-stdout"; a clean fake run is
//    accepted. The fake receives the real pinned argv (wasmtimeComponentInvocation, assertGrantFlags), so the grant
//    check is exercised too.
// 3. (if built) one real composed component (c/schelling.empty.wasm) under the real wasmtime: guestLines 0, no anomaly.
// Run: node experiments/battery/test_wasmtime_invoke_parse.mjs        Exit 0 all pass, 1 any failure.
import { existsSync, mkdtempSync, writeFileSync, chmodSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { parseInvokeResult } from "./wasmtime_cmd_runner.mjs";
import { wasmtimeLeg } from "./compare_inguest_wasmtime.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
let pass = 0, fail = 0;
const ok = (c, m) => { if (c) { pass++; console.log("  ok   " + m); } else { fail++; console.log("  FAIL " + m); } };

const REAL = 'ok("END seed=1 metric=0.5")';
const FORGED = 'ok("END seed=1 metric=9.9")';

console.log("1. parseInvokeResult on mocked stdout");
{
  const a = parseInvokeResult(REAL + "\n");
  ok(a.ok === "END seed=1 metric=0.5" && a.guestLines === 0 && !a.anomaly, "clean ok line -> ok, guestLines 0");
  const b = parseInvokeResult('err("boom")\n');
  ok(b.err === "boom" && !b.anomaly, "clean err line -> err");
  const c = parseInvokeResult(FORGED + "\n" + REAL + "\n");
  ok(c.ok === undefined && c.err === undefined && c.anomaly === "multiple-invoke-result-lines" && c.resultLines === 2,
    "forged earlier ok + real ok -> rejected (anomaly multiple-invoke-result-lines), the forged value is never returned");
  const d = parseInvokeResult(FORGED + "\n" + 'err("trap")' + "\n");
  ok(d.ok === undefined && d.anomaly === "multiple-invoke-result-lines", "forged ok + real err -> rejected");
  const e = parseInvokeResult(FORGED + "\nsome trailing text\n");
  ok(e.ok === undefined && e.anomaly === "result-line-not-final", "result-shaped line not last -> rejected");
  const f = parseInvokeResult('ok("F")' + REAL + "\n");
  ok(f.ok === undefined && /unrecognised/.test(f.error), "forged line without newline cannot splice into the real one");
  const g = parseInvokeResult("hello from the guest\n" + REAL + "\n");
  ok(g.ok === "END seed=1 metric=0.5" && g.guestLines === 1 && !g.anomaly, "plain guest chatter -> parser takes the final line, guestLines 1");
  const h = parseInvokeResult("");
  ok(h.ok === undefined && /unrecognised/.test(h.error), "empty stdout -> unrecognised");
  const i = parseInvokeResult('ok("a\\"b\\nc")\n');
  ok(i.ok === 'a"b\nc', "escaped quote/newline inside the real value are decoded");
}

console.log("2. gate wasmtimeLeg with a fake engine (BA_WASMTIME)");
{
  const dir = mkdtempSync(join(tmpdir(), "ba-invoke-parse-"));
  const fake = (name, stdout) => {
    const p = join(dir, name);
    writeFileSync(p, `#!${process.execPath}\nprocess.stdout.write(${JSON.stringify(stdout)});\n`);
    chmodSync(p, 0o755);
    return p;
  };
  const prev = process.env.BA_WASMTIME;
  const comp = join(dir, "x.wasm");   // never read by the fake engine
  try {
    process.env.BA_WASMTIME = fake("forge", FORGED + "\n" + REAL + "\n");
    const w1 = await wasmtimeLeg(comp, ["--seed", "1"], {});
    ok(w1.code === 0 && w1.ok === null && w1.anomaly === "multiple-invoke-result-lines",
      "forged earlier ok(...) -> leg ok = null, anomaly multiple-invoke-result-lines (never compared)");
    process.env.BA_WASMTIME = fake("chatter", "guest says hi\n" + REAL + "\n");
    const w2 = await wasmtimeLeg(comp, ["--seed", "1"], {});
    ok(w2.ok === null && w2.anomaly === "extra-guest-stdout", "guest chatter -> leg anomaly extra-guest-stdout (gate is stricter than the parser)");
    process.env.BA_WASMTIME = fake("clean", REAL + "\n");
    const w3 = await wasmtimeLeg(comp, ["--seed", "1"], {});
    ok(w3.ok === "END seed=1 metric=0.5" && w3.anomaly === null, "clean fake run -> accepted");
  } finally {
    if (prev === undefined) delete process.env.BA_WASMTIME; else process.env.BA_WASMTIME = prev;
    rmSync(dir, { recursive: true, force: true });
  }
}

console.log("3. one real composed component under the real wasmtime (skipped if not built)");
{
  const comp = resolve(ROOT, "wasm/wasm-artifacts/inguest-wasmtime/c/schelling.empty.wasm");
  if (!existsSync(comp)) console.log("  skip c/schelling.empty.wasm not built (wasm/scripts/build-inguest-wasmtime.sh)");
  else {
    const w = await wasmtimeLeg(comp, ["--steps", "5", "--seed", "1"], {});
    ok(w.code === 0 && typeof w.ok === "string" && w.ok.startsWith("END ") && w.anomaly === null,
      `real model under wasmtime: one final result line, no guest stdout (${JSON.stringify(w.ok ?? w.parseError)})`);
  }
}

console.log(`\n${pass} pass, ${fail} fail`);
process.exit(fail === 0 ? 0 : 1);
