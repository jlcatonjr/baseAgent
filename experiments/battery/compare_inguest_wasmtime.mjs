// experiments/battery/compare_inguest_wasmtime.mjs — report #17 §11.3 gap 2: the in-guest model components on a SECOND
// ENGINE (wasmtime 36 / Cranelift) with Layer-4 bounds, against the native binaries, under the command route's pinned
// grant. Zero spend; no network; no key. Plan: tmp/by-week/2026-W40/pre-paid-readiness.plan.md step 2 (option A of
// wasm/inguest-wasmtime-feasibility.md).
//
// Reader: the operator and the agents certifying the in-guest components and running probes under wasmtime.
//
// Artifacts: wasm/scripts/build-inguest-wasmtime.sh composes each model component with a stub decide PROVIDER
// (wasm/inguest-wasmtime/provider/decide_provider.c; it imports nothing) into
// wasm/wasm-artifacts/inguest-wasmtime/<lang>/<seam>.<policy>.wasm (python: model.<policy>.wasm, the seam is an arg).
//
// Legs (per language L, seam S, seed, policy P; identical args `<registry args> --steps N --seed s`):
//   native:   the native binary (NATIVE_AUGMENTED; python: python-askline; endojs and js: endojs-native) driven over its
//             stdio ASK protocol by a DIRECT driver that answers each line with policy P computed on the line itself
//             (no prompt, no backend, no mediation). Lines are validated with parseAskLine; an invalid line is answered
//             -1 and counted (must be 0).
//   wasmtime: `wasmtime run <pinned grant, component profile> --invoke 'run([...])' <L>/<S>.<P>.wasm`
//             (wasmtime_cmd_runner.mjs wasmtimeComponentInvocation; stdin /dev/null, empty environment).
// Policies (the provider's, and the direct driver's, identically):
//   empty   -> -1 (rule)        last -> n-1 (zi: n = hi-lo+1, so the price is hi)
//   reqhash -> FNV-1a-64(canonical ASK line bytes) mod n. The provider rebuilds the line from the typed request; the
//              native leg hashes the line the binary printed. These bytes are equal because the certified in-guest gate
//              (compare_inguest_native.mjs askSha) shows the host's rebuilt lines equal the native lines.
// Mediated cross-check (default on; --no-mediated-check skips it): the native END under the certified mediated host
// (compare_common.mjs nativeLeg with the host's empty / last stub) must equal the direct driver's END for the same
// policy, tying this gate to the mediated path. There is no mediated counterpart of reqhash (the host's `hash` stub keys
// on the PROMPT, which the provider does not render).
// Sensitivity (recorded, not gated): for reqhash rows the native leg is rerun with a PERTURBED hash (FNV of the line plus
// one byte); its END should differ from the wasmtime END, showing END equality discriminates hash functions. The count of
// rows where it does is summary.reqhashSensitivity; summary.distinctEndsPerRowSet counts distinct ENDs across policies.
// Gate per row: both legs exit 0, exactly one END line natively, every native reply was written (no stdinError: EPIPE
// hardening, nativeDirect), run() returned ok, and the END lines are byte-equal.
// The wasmtime END is read ONLY from the CLI's final invoke-result line (parseInvokeResult); a stdout carrying a second
// result-shaped line (a guest-forged ok(...)) or any other guest output is a guest-output anomaly, counted as an error
// (summary.guestOutputAnomalies) and never compared. Test: experiments/battery/test_wasmtime_invoke_parse.mjs.
// PARITY per seam x seed: the wasmtime END of <S>.last.wasm run with "--no-ask" equals the native empty END. The `last`
// provider is used on purpose: had any ask reached it, the END would carry its answers.
// What this does NOT certify (the provider has no host): prompt bytes, prompt hashes, accuracy, accepted/fallback counts,
// mint cap, budget, revocation and per-agent accounting. Those are host-side (inguest_cell.mjs) and remain node-only.
// This leg certifies the MODEL on a second ENGINE under Layer-4 bounds, not mediation.
//
// --layer4: record the Layer-4 evidence instead of (or with --also-gate, besides) the gate: per language, a model run with
// fuel=1e6 must trap (fuel), a model run under max-memory-size=128 KiB (below every model's need) must fail (memory), a JS model run with
// timeout 1s must be interrupted (timeout), and each composed hostile probe's `mem` group (grow 1 MiB at a time to
// 256 MiB) must trap at the 64 MiB cap. Engine messages are recorded verbatim (first matching line).
//
// Usage:
//   node experiments/battery/compare_inguest_wasmtime.mjs [--langs c,cpp,rust,julia,python,endojs,js] [--seams ...]
//        [--seeds 0,1,...,9] [--steps 40] [--policies empty,last,reqhash] [--jobs 6] [--no-mediated-check]
//        [--layer4 [--also-gate]] [--dir wasm/wasm-artifacts/inguest-wasmtime] --out <report.json>
// Limits per language (fuel/timeout/memory; memory defaults to the pinned 64 MiB) are LIMITS below, overridable with
// --fuel-<lang> N / --timeout-<lang> <n>s / --maxmem-<lang> <bytes>. All are checked by assertGrantFlags (component profile) before spawning.
// Exit: 0 all PASS; 1 any mismatch; 2 a missing artifact or a failed leg.
import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { existsSync, readFileSync } from "node:fs";
import { resolve, relative } from "node:path";
import { NATIVE_AUGMENTED, parseAskLine } from "./native_augmented_host.mjs";
import { PYTHON_ASKLINE_AUGMENTED } from "./python_askline_registry.mjs";
import { ROOT, fileSha, git, makeFlag, writeReport, nativeLeg } from "./compare_common.mjs";
import { wasmtimeComponentInvocation, parseInvokeResult, wasmtimeVersion, resolveWasmtime } from "./wasmtime_cmd_runner.mjs";

// fuel sized 2026-10-02 at 40 steps, seed 9 (worst seam): compiled models well under the pinned 1e10; python (CPython
// in the guest) under 1e11; js / endojs (StarlingMonkey) > 1e11 for schelling, so 1e12. Memory is the pinned 64 MiB
// except js / endojs: zi under the `last` policy (304,080 asks at seed 0) grows linear memory past 128 MiB and fits in
// 256 MiB (measured; the 64 MiB cap traps it: "forcing trap when growing memory to 68222976 bytes").
const LIMITS = {
  c: { fuel: "10000000000", timeout: "120s" }, cpp: { fuel: "10000000000", timeout: "120s" },
  rust: { fuel: "10000000000", timeout: "120s" }, julia: { fuel: "10000000000", timeout: "120s" },
  python: { fuel: "100000000000", timeout: "600s" },
  endojs: { fuel: "1000000000000", timeout: "900s", maxMemory: "268435456" },
  js: { fuel: "1000000000000", timeout: "900s", maxMemory: "268435456" },
};

const FNV_OFF = 0xcbf29ce484222325n, FNV_PRIME = 0x100000001b3n, M64 = (1n << 64n) - 1n;
export function fnv1a64(str) {
  let h = FNV_OFF;
  for (const b of Buffer.from(str, "utf8")) { h ^= BigInt(b); h = (h * FNV_PRIME) & M64; }
  return h;
}
// The stub policies on a canonical ASK line (n from parseAskLine). Returns the index written back.
export function policyAnswer(policy, line, n) {
  if (policy === "empty") return -1;
  if (policy === "last") return n - 1;
  if (policy === "reqhash") return Number(fnv1a64(line) % BigInt(n));
  if (policy === "reqhash-perturbed") return Number(fnv1a64(line + " ") % BigInt(n));   // sensitivity control only
  throw new Error(`unknown policy ${policy}`);
}

// Native leg, direct (no mediation): answer each ASK line with the policy on the line bytes.
// EPIPE hardening (as runNativeAugmented, native_augmented_host.mjs): a binary that exits before reading its reply makes
// the write fail asynchronously (EPIPE, or ERR_STREAM_DESTROYED after close). Unlistened, that 'error' is uncaught and
// kills the whole gate run. It is recorded as out.stdinError (set only when one occurs) and the row is not ranOk.
export function nativeDirect(cmd, argv, policy) {
  return new Promise((res, rej) => {
    const child = spawn(cmd, [...argv, "--augmented"], { cwd: ROOT, stdio: ["pipe", "pipe", "inherit"] });
    const rl = createInterface({ input: child.stdout });
    const out = { code: null, endLine: null, endLines: 0, asks: 0, invalid: 0 };
    child.stdin.on("error", (e) => { if (out.stdinError === undefined) out.stdinError = (e && e.code) || String(e); });
    rl.on("line", (line) => {
      if (line.startsWith("ASK ")) {
        out.asks++;
        const v = parseAskLine(line);
        let idx = -1;
        if (v.error) out.invalid++; else idx = policyAnswer(policy, line, v.n);
        if (child.stdin.writable) child.stdin.write(idx + "\n");   // a closed stdin is reported via 'error' above
        else if (out.stdinError === undefined) out.stdinError = "stdin-closed";
      } else if (line.startsWith("END ")) { out.endLine = line; out.endLines++; }
    });
    child.on("error", rej);
    child.on("close", (code) => { out.code = code; try { child.stdin.end(); } catch {} res(out); });
  });
}

// wasmtime leg: spawn the pinned invocation; parse run()'s printed result.
// Guest-output anomaly (stdio 1 is in the grant, so a guest shares stdout with the CLI's result line): parseInvokeResult
// takes only the final invoke-result-shaped line and rejects a stdout with more than one (a forged earlier ok(...)), or
// one that is not the last line. The in-guest models print nothing to stdout under --invoke, so this gate is stricter
// still: ANY other guest stdout line is also an anomaly. An anomalous leg has ok = null (never compared) and
// `anomaly` set; the gate counts it as an error (summary.guestOutputAnomalies).
export function wasmtimeLeg(comp, args, limits) {
  const { bin, argv } = wasmtimeComponentInvocation(comp, args, limits);
  return new Promise((res) => {
    const t0 = process.hrtime.bigint();
    const child = spawn(bin, argv, { stdio: ["ignore", "pipe", "pipe"], env: {} });
    let so = "", se = "";
    child.stdout.on("data", (d) => { so += d; });
    child.stderr.on("data", (d) => { se += d; });
    child.on("close", (code, signal) => {
      const r = parseInvokeResult(so);
      const anomaly = r.anomaly ?? (r.guestLines > 0 ? "extra-guest-stdout" : null);
      const engine = (se.split("\n").map((l) => l.trim()).filter((l) => /fuel|memory|interrupt|limit|trap|error/i.test(l)).pop()) || null;
      res({ code, signal, ok: anomaly ? null : r.ok ?? null, err: anomaly ? null : r.err ?? null,
        parseError: r.error ?? (anomaly ? `guest-output anomaly: ${r.guestLines} guest stdout line(s) before the result` : null),
        anomaly, engineMessage: code === 0 ? null : engine, ms: Math.round(Number(process.hrtime.bigint() - t0) / 1e6) });
    });
  });
}

// A small promise pool.
async function pool(tasks, jobs) {
  const results = new Array(tasks.length); let i = 0;
  await Promise.all(Array.from({ length: Math.min(jobs, tasks.length) }, async () => {
    while (i < tasks.length) { const k = i++; results[k] = await tasks[k](); }
  }));
  return results;
}

function nativeFor(lang, seam) {
  const reg = lang === "python" ? PYTHON_ASKLINE_AUGMENTED["python-askline"]
    : NATIVE_AUGMENTED[lang === "js" || lang === "endojs" ? "endojs-native" : `${lang}-native`];
  const r = reg && reg[seam];
  if (!r) return null;
  const onPath = !r.cmd.includes("/");
  const cmd = onPath ? (r.cmd === "node" ? process.execPath : r.cmd) : resolve(ROOT, r.cmd);
  const pre = r.pre.map((p) => resolve(ROOT, p));
  return { cmd, pre, args: r.args || [], artifact: onPath ? pre[0] : cmd, interpreter: onPath ? r.cmd : null };
}

async function main() {
  const flag = makeFlag();
  const has = (k) => process.argv.includes("--" + k);
  const langs = flag("langs", "c,cpp,rust,julia").split(",");
  const seams = flag("seams", "schelling,sugarscape,zi").split(",");
  const seeds = flag("seeds", "0,1,2,3,4,5,6,7,8,9").split(",").map(Number);
  const steps = +flag("steps", "40");
  const policies = flag("policies", "empty,last,reqhash").split(",");
  const jobs = +flag("jobs", "6");
  const dir = resolve(ROOT, flag("dir", "wasm/wasm-artifacts/inguest-wasmtime"));
  const outPath = flag("out");
  if (!outPath) { console.error("--out <report.json> is required"); process.exit(2); }
  const mediated = !has("no-mediated-check");
  const doLayer4 = has("layer4"), doGate = !doLayer4 || has("also-gate");
  const limitsFor = (l) => ({ ...LIMITS[l], ...(flag(`fuel-${l}`) ? { fuel: flag(`fuel-${l}`) } : {}),
    ...(flag(`timeout-${l}`) ? { timeout: flag(`timeout-${l}`) } : {}),
    ...(flag(`maxmem-${l}`) ? { maxMemory: flag(`maxmem-${l}`) } : {}) });
  const compPath = (l, s, p) => resolve(dir, l, l === "python" ? `model.${p}.wasm` : `${s}.${p}.wasm`);

  const wtBin = resolveWasmtime();
  const provenance = {
    commit: git(["rev-parse", "HEAD"]), dirtyFiles: (git(["status", "--porcelain", "--", "experiments/battery", "wasm/inguest-wasmtime",
      "wasm/scripts", "wit-model"]) || "").split("\n").filter(Boolean),
    node: process.version, platform: `${process.platform}-${process.arch}`,
    engine: { version: wasmtimeVersion(wtBin), sha256: fileSha(wtBin), profile: "component",
      flags: Object.fromEntries(langs.map((l) => [l, wasmtimeComponentInvocation("X", [], limitsFor(l)).flags])) },
    buildInfo: existsSync(resolve(dir, "BUILD-INFO.json")) ? JSON.parse(readFileSync(resolve(dir, "BUILD-INFO.json"), "utf8")) : null,
    host: Object.fromEntries(["compare_inguest_wasmtime.mjs", "wasmtime_cmd_runner.mjs", "native_augmented_host.mjs", "compare_common.mjs"]
      .map((f) => [`experiments/battery/${f}`, fileSha(resolve(ROOT, "experiments/battery", f))])),
    artifacts: {},
  };
  if (provenance.buildInfo) delete provenance.buildInfo.built;
  let mismatches = 0, errors = 0;
  const results = [], parity = [], layer4 = [];

  if (doGate) {
    const tasks = [];
    for (const lang of langs) for (const seam of seams) {
      const nat = nativeFor(lang, seam);
      const comps = Object.fromEntries(policies.concat(["last"]).map((p) => [p, compPath(lang, seam, p)]));
      provenance.artifacts[`${lang}/${seam}`] = {
        native: nat ? { path: relative(ROOT, nat.artifact), sha256: fileSha(nat.artifact), ...(nat.interpreter ? { interpreter: nat.interpreter } : {}) } : null,
        composed: Object.fromEntries(Object.entries(comps).map(([p, c]) => [p, { path: relative(ROOT, c), sha256: fileSha(c) }])),
      };
      if (!nat || !existsSync(nat.artifact) || Object.values(comps).some((c) => !existsSync(c))) {
        console.error(`missing artifact for ${lang}/${seam}`); errors++; continue;
      }
      for (const seed of seeds) {
        const tail = [...nat.args, "--steps", String(steps), "--seed", String(seed)];
        const L = limitsFor(lang);
        tasks.push(async () => {
          const rows = [];
          let nativeEmptyEnd = null;
          for (const policy of policies) {
            const [n, w] = await Promise.all([nativeDirect(nat.cmd, [...nat.pre, ...tail], policy), wasmtimeLeg(comps[policy], tail, L)]);
            let med = null;
            if (mediated && (policy === "empty" || policy === "last")) {
              const m = await nativeLeg(nat.cmd, [...nat.pre, ...tail], policy);
              med = { endLine: m.rec.endLine, code: m.rec.code, equal: m.rec.endLine === n.endLine, ...(m.stdinError ? { stdinError: m.stdinError } : {}) };
            }
            // Sensitivity control (reqhash): the native run under a PERTURBED hash (one extra byte) should END differently
            // from the wasmtime reqhash END; if it does, END equality above discriminates between hash functions.
            let control = null;
            if (policy === "reqhash") {
              const c = await nativeDirect(nat.cmd, [...nat.pre, ...tail], "reqhash-perturbed");
              control = { perturbedEnd: c.endLine, differs: c.endLine !== w.ok };
            }
            if (policy === "empty") nativeEmptyEnd = n.endLine;
            const ranOk = n.code === 0 && n.endLines === 1 && n.invalid === 0 && !n.stdinError && w.code === 0 && w.ok !== null;
            const equal = ranOk && w.ok === n.endLine;
            const pass = equal && (!med || (med.code === 0 && med.equal && !med.stdinError));
            rows.push({ lang, seam, seed, policy, pass, ranOk, native: { code: n.code, endLine: n.endLine, endLines: n.endLines, asks: n.asks, invalid: n.invalid, ...(n.stdinError ? { stdinError: n.stdinError } : {}) },
              wasmtime: { code: w.code, endLine: w.ok, err: w.err, parseError: w.parseError, anomaly: w.anomaly, engineMessage: w.engineMessage }, mediated: med, control, ms: w.ms });
            console.log(`${pass ? "PASS" : "FAIL"}  ${lang.padEnd(6)} ${seam.padEnd(10)} seed=${seed} ${policy.padEnd(7)} asks=${n.asks} ${w.ms}ms`
              + (pass ? "" : `  native=${JSON.stringify(n.endLine)} wasmtime=${JSON.stringify(w.ok ?? w.err ?? w.engineMessage ?? w.parseError)}${med && !med.equal ? " MEDIATED-DIFF" : ""}`));
          }
          if (nativeEmptyEnd === null) nativeEmptyEnd = (await nativeDirect(nat.cmd, [...nat.pre, ...tail], "empty")).endLine;
          const pr = await wasmtimeLeg(comps.last, [...tail, "--no-ask"], L);
          const pOk = pr.code === 0 && pr.ok === nativeEmptyEnd;
          console.log(`${pOk ? "PASS" : "FAIL"}  ${lang.padEnd(6)} ${seam.padEnd(10)} seed=${seed} PARITY --no-ask (last provider) == native empty`);
          return { rows, parity: { lang, seam, seed, pass: pOk, noAskEnd: pr.ok, nativeEmptyEnd, code: pr.code, anomaly: pr.anomaly, err: pr.err ?? pr.parseError ?? pr.engineMessage } };
        });
      }
    }
    for (const r of await pool(tasks, jobs)) {
      for (const row of r.rows) { results.push(row); if (!row.ranOk) errors++; else if (!row.pass) mismatches++; }
      parity.push(r.parity); if (r.parity.anomaly) errors++; else if (!r.parity.pass) mismatches++;
    }
    const key = (x) => `${langs.indexOf(x.lang)}|${seams.indexOf(x.seam)}|${String(x.seed).padStart(4, "0")}|${policies.indexOf(x.policy ?? "")}`;
    results.sort((a, b) => key(a).localeCompare(key(b))); parity.sort((a, b) => key(a).localeCompare(key(b)));
  }

  if (doLayer4) {
    const seam = seams.includes("sugarscape") ? "sugarscape" : seams[0];
    const tasks = [];
    for (const lang of langs) {
      const nat = nativeFor(lang, seam);
      const tail = [...(nat ? nat.args : []), "--steps", String(steps), "--seed", "0"];
      const c = compPath(lang, seam, "last");
      if (!existsSync(c)) { errors++; continue; }
      tasks.push(async () => ({ lang, check: "fuel", limits: { ...limitsFor(lang), fuel: "1000000" }, ...(await wasmtimeLeg(c, tail, { ...limitsFor(lang), fuel: "1000000" })) }));
      // Memory below every model's need: 128 KiB (measured: C and Julia sugarscape grow past 128 KiB but fit in 256 KiB; the
      // others need more), so the cap, not the model, ends the run.
      tasks.push(async () => ({ lang, check: "memory-128KiB", limits: { ...limitsFor(lang), maxMemory: "131072" }, ...(await wasmtimeLeg(c, tail, { ...limitsFor(lang), maxMemory: "131072" })) }));
      if (lang === "js" || lang === "endojs" || lang === "python")
        tasks.push(async () => ({ lang, check: "timeout-1s", limits: { ...limitsFor(lang), timeout: "1s" }, ...(await wasmtimeLeg(c, tail, { ...limitsFor(lang), timeout: "1s" })) }));
    }
    for (const lang of ["c", "cpp", "rust", "python"]) {
      const p = resolve(dir, "probes", lang, "probe.empty.wasm");
      if (!existsSync(p)) continue;
      tasks.push(async () => ({ lang: `${lang}-probe`, check: "probe-mem-grow-to-256MiB (cap 64 MiB)", limits: limitsFor(lang),
        ...(await wasmtimeLeg(p, ["--attempt", "mem", "--canary", "/nonexistent/probe-canary.txt"], limitsFor(lang))) }));
    }
    for (const r of await pool(tasks, jobs)) {
      const trapped = r.code !== 0 && r.ok === null;
      layer4.push({ lang: r.lang, check: r.check, limits: r.limits, trapped, exit: r.code, engineMessage: r.engineMessage, result: r.ok ?? r.err, anomaly: r.anomaly, ms: r.ms });
      console.log(`${trapped ? "TRAP" : "RAN "}  ${r.lang.padEnd(13)} ${r.check.padEnd(40)} exit=${r.code} ${r.engineMessage ?? (r.ok ?? r.err ?? "").slice(0, 80)}`);
    }
  }

  const summary = { total: results.length, pass: results.filter((r) => r.pass).length, parityTotal: parity.length,
    parityPass: parity.filter((p) => p.pass).length, mismatches, errors,
    guestOutputAnomalies: results.filter((r) => r.wasmtime.anomaly).length + parity.filter((p) => p.anomaly).length + layer4.filter((x) => x.anomaly).length,
    byLang: Object.fromEntries(langs.map((l) => [l, { rows: results.filter((r) => r.lang === l).length, pass: results.filter((r) => r.lang === l && r.pass).length,
      parity: parity.filter((p) => p.lang === l && p.pass).length + "/" + parity.filter((p) => p.lang === l).length }])),
    layer4Trapped: layer4.filter((x) => x.trapped).length + "/" + layer4.length,
    reqhashSensitivity: results.filter((r) => r.control && r.control.differs).length + "/" + results.filter((r) => r.control).length,
    distinctEndsPerRowSet: (() => { const g = {}; for (const r of results) (g[`${r.lang}/${r.seam}/${r.seed}`] ??= new Set()).add(r.native.endLine);
      const v = Object.values(g).map((x) => x.size); return { min: Math.min(...v), max: Math.max(...v), of: policies.length }; })() };
  const report = { schema: "inguest-wasmtime/v1",
    config: { langs, seams, seeds, steps, policies, mediatedCheck: mediated, dir: relative(ROOT, dir), limits: Object.fromEntries(langs.map((l) => [l, limitsFor(l)])) },
    provenance, summary, results, parity, layer4,
    caveat: "Second-engine (wasmtime/Cranelift, Layer 3) equivalence of the in-guest model components with the native binaries under deterministic stub answers, with Layer-4 bounds (fuel, timeout, per-memory max-memory-size, instance/memory/table counts) and the command route's pinned WASI grant (no --dir, no --env, no network). The decide import is satisfied INSIDE the composed component by a stub provider that imports nothing; it has no prompt, parser, scorer, mint cap, budget, revocation or per-agent accounting, so this certifies the model and the engine, not the host's mediation (node-only). reqhash keys on the canonical ASK line, not the host prompt. Wall times are incidental, not a benchmark." };
  writeReport(resolve(outPath), report);
  console.log(`\n${summary.pass}/${summary.total} PASS  parity ${summary.parityPass}/${summary.parityTotal}  layer4 trapped ${summary.layer4Trapped}  mismatches=${mismatches} errors=${errors}  guest-output anomalies=${summary.guestOutputAnomalies}`);
  console.log(JSON.stringify(summary.byLang));
  process.exit(errors ? 2 : mismatches ? 1 : 0);
}

if (import.meta.url === `file://${process.argv[1]}`) await main();
