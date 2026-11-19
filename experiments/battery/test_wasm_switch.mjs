// experiments/battery/test_wasm_switch.mjs — the model-substrate WASM switch (wasm_switch.mjs) and its use in paid_cell,
// paid_schelling and launch_wave.
//
// Reader: @security / @code-hygiene re-checking the switch. ZERO SPEND: every cell runs with BATTERY_STUB_BACKEND=last
// (no backend, no key, no network) and a tripwire `curl` first on PATH (the test fails if it ran); launch_wave runs only
// --plan; paid_schelling only --plan-only. The projected file and the floor marker are exercised in temporary project
// roots (never .agentteams/sandbox-state.json in this tree), and the relaxation check is never satisfied: no decision is
// signed here.
// Usage: node experiments/battery/test_wasm_switch.mjs        Exit 0 all pass, 1 any failure.
import { spawnSync } from "node:child_process";
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { PROJECTION_FIELDS, PROJECTION_REL, FLOOR_MARKER_REL, RELAXATION_NOTICE, REASONS, WasmSwitchError,
         readProjection, validateProjection, resolveWasmMode, resolveWasmSwitch, resolveWasmSubstrate, verifyRelaxation,
         checkMixedManifest, wasmStamps } from "./wasm_switch.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const PC = resolve(HERE, "paid_cell.mjs"), PS = resolve(HERE, "paid_schelling.mjs"), LW = resolve(HERE, "launch_wave.mjs");
let fails = 0, passes = 0;
const ok = (c, msg) => { if (c) passes++; else { fails++; console.log("FAIL " + msg); } return !!c; };
// a refusal with a fixed reason (C1): `code` when given, and the message is exactly "<code>: <fixed text>"
const throwsSwitch = (fn, code) => { try { fn(); return false; } catch (e) {
  return e instanceof WasmSwitchError && (!code || e.code === code) && e.message === `${e.code}: ${REASONS[e.code]}`; } };
const FIXED = new Set(Object.entries(REASONS).map(([c, t]) => `${c}: ${t}`));
const isFixed = (err, code) => FIXED.has(err) && (!code || err.startsWith(code + ": "));

const T = mkdtempSync(join(tmpdir(), "ba-wasm-switch-test-"));
const MARK = join(T, "CURL_CALLED");
mkdirSync(join(T, "bin"));
writeFileSync(join(T, "bin", "curl"), `#!/bin/sh\necho "$@" >> "${MARK}"\nexit 7\n`); chmodSync(join(T, "bin", "curl"), 0o755);
const baseEnv = Object.fromEntries(Object.entries(process.env).filter(([k]) => !/openrouter|api[_-]?key/i.test(k)
  && !["BATTERY_STUB_BACKEND", "BATTERY_ALLOW_ENV_KEY", "BA_WASM"].includes(k)));
const env = (extra = {}) => ({ ...baseEnv, PATH: `${join(T, "bin")}:${process.env.PATH}`, ...extra });
const run = (script, args, extra = {}) => spawnSync(process.execPath, [script, ...args],
  { cwd: ROOT, env: env(extra), encoding: "utf8", maxBuffer: 64 * 1024 * 1024, timeout: 600000 });
const lastJson = (s) => { try { return JSON.parse((s || "").trim().split("\n").pop()); } catch { return null; } };

// a valid projected record (agentteams ad06059e sandbox_projection.projection_record shape)
const REC = (patch = {}) => ({ schema: "agentteams-sandbox-state/v1", producer: "agentteams", agentteams_version: "1.1.4",
  team: ".claude/agents", os_sandbox: "on", os_sandbox_reason: "profile:confined", wasm_sandbox: "off",
  wasm_sandbox_reason: "default-off", model_substrate_wasm: "on", model_substrate_wasm_source: "brief", require_enforced: true, ...patch });
let n = 0;
const root = ({ projection, raw, marker, symlinkFile, symlinkDir } = {}) => {
  const r = join(T, `root-${++n}`); mkdirSync(r, { recursive: true });
  if (symlinkDir) { mkdirSync(join(r, "elsewhere")); symlinkSync(join(r, "elsewhere"), join(r, ".agentteams")); }
  else mkdirSync(join(r, ".agentteams"));
  const p = join(r, PROJECTION_REL);
  if (symlinkFile) { writeFileSync(join(r, "real.json"), JSON.stringify(REC())); symlinkSync(join(r, "real.json"), p); }
  else if (raw !== undefined) writeFileSync(p, raw);
  else if (projection !== undefined) writeFileSync(p, JSON.stringify(projection));
  if (marker !== undefined) { mkdirSync(dirname(join(r, FLOOR_MARKER_REL)), { recursive: true });
    writeFileSync(join(r, FLOOR_MARKER_REL), typeof marker === "string" ? marker : JSON.stringify(marker)); }
  return r;
};

try {
  // ---- 1. the projected file: exact shape, no-follow, 4 KiB, fail closed --------------------------------------------
  const schema = JSON.parse(readFileSync(resolve(HERE, "sandbox-state.schema.json"), "utf8"));
  ok(JSON.stringify([...schema.required].sort()) === JSON.stringify([...PROJECTION_FIELDS].sort()) && schema.additionalProperties === false,
    "the reader's key set equals the vendored schema's required keys (no additional properties)");
  ok(readProjection(root()) === null, "absent projection (no marker) = no projection");
  ok(readProjection(root({ projection: REC() })).model_substrate_wasm === "on", "a valid projected on reads as on");
  ok(readProjection(root({ projection: REC({ model_substrate_wasm: "off" }) })).model_substrate_wasm === "off", "a valid projected off reads as off");
  const bad = {
    "a symlinked file": { symlinkFile: true }, "a symlinked .agentteams": { symlinkDir: true, projection: REC() },
    "larger than 4 KiB": { raw: JSON.stringify(REC()) + " ".repeat(4200) }, "not JSON": { raw: "{on" },
    "an array": { raw: "[]" }, "a missing key": { projection: (({ require_enforced, ...x }) => x)(REC()) },
    "an extra key": { projection: REC({ extra: 1 }) }, "a wrong schema": { projection: REC({ schema: "agentteams-sandbox-state/v2" }) },
    "a foreign producer": { projection: REC({ producer: "someone" }) }, "require_enforced false": { projection: REC({ require_enforced: false }) },
    "require_enforced \"true\"": { projection: REC({ require_enforced: "true" }) },
    "model_substrate_wasm maybe": { projection: REC({ model_substrate_wasm: "maybe" }) },
    "an absolute team": { projection: REC({ team: "/etc" }) }, "a .. team": { projection: REC({ team: "../x" }) },
    "an upper-case reason": { projection: REC({ os_sandbox_reason: "Brief" }) }, "an env source": { projection: REC({ model_substrate_wasm_source: "env" }) },
    "an empty version": { projection: REC({ agentteams_version: "" }) },
  };
  for (const [what, spec] of Object.entries(bad)) ok(throwsSwitch(() => readProjection(root(spec))), `projection: ${what} refuses`);
  ok(throwsSwitch(() => validateProjection(null)), "validateProjection(null) refuses");
  // absence after on (the git-tracked floor marker; only an operator commit writes it)
  ok(throwsSwitch(() => readProjection(root({ marker: { seen_on: true } })), "wasm-floor-deleted"), "absent projection with marker seen_on true refuses (wasm-floor-deleted)");
  ok(readProjection(root({ marker: { seen_on: false, note: "operator cleared" } })) === null, "absent projection with marker seen_on false = no projection");
  ok(throwsSwitch(() => readProjection(root({ marker: "{bad" }))), "a malformed marker refuses");
  ok(throwsSwitch(() => readProjection(root({ marker: { seen_on: true, extra: 1 } }))), "a marker with an extra key refuses");
  ok(readProjection(root({ projection: REC(), marker: { seen_on: true } })).model_substrate_wasm === "on", "present projection + marker reads normally");
  ok(!existsSync(join(ROOT, FLOOR_MARKER_REL)) && !existsSync(join(ROOT, PROJECTION_REL)), "this tree has no floor marker and no projection (nothing was written here)");

  // ---- 2. the mode: argv > manifest > BA_WASM > projection > unset ------------------------------------------------------
  const P = (v) => REC({ model_substrate_wasm: v });
  const mode = (o) => { try { const m = resolveWasmMode(o); return `${m.mode}/${m.source}${m.lowered ? "/lowered" : ""}`; } catch (e) { return e instanceof WasmSwitchError ? "REFUSE" : "THROW " + e; } };
  const table = [
    [{}, "unset/default"], [{ env: { BA_WASM: "on" } }, "on/env"], [{ projection: P("on") }, "on/agentteams"],
    [{ projection: P("off") }, "off/agentteams"], [{ manifest: "mixed" }, "mixed/manifest"],
    [{ cli: "on", manifest: "off", env: { BA_WASM: "off" } }, "on/cli"], [{ manifest: "on", env: { BA_WASM: "off" } }, "on/manifest"],
    [{ env: { BA_WASM: "on" }, projection: P("off") }, "on/env"],
    [{ projection: P("on"), env: { BA_WASM: "off" } }, "REFUSE"], [{ projection: P("on"), manifest: "off" }, "REFUSE"],
    [{ projection: P("on"), cli: "off" }, "off/cli/lowered"], [{ projection: P("on"), cli: "off", cliSource: "manifest" }, "REFUSE"],
    [{ projection: P("on"), manifest: "mixed" }, "mixed/manifest"], [{ projection: P("on"), cli: "on" }, "on/cli"],
    [{ cli: "mixed" }, "REFUSE"], [{ cli: "mixed", cliSource: "manifest" }, "mixed/manifest"],
    [{ cli: "maybe" }, "REFUSE"], [{ cli: "on", cliSource: "env" }, "REFUSE"], [{ manifest: "auto" }, "REFUSE"],
    [{ env: { BA_WASM: "mixed" } }, "REFUSE"], [{ env: { BA_WASM: "" } }, "REFUSE"],
  ];
  for (const [o, want] of table) { const got = mode({ env: {}, ...o }); ok(got === want, `mode ${JSON.stringify(o)} -> ${want} (got ${got})`); }

  // ---- 3. lowering a projected on (Q3): NOT YET AVAILABLE (@security C2-C4, C7) -----------------------------------------
  const onRoot = root({ projection: REC() });
  ok(throwsSwitch(() => resolveWasmSwitch({ cli: "off", env: {}, root: onRoot }), "wasm-relaxation-unavailable"),
    "argv --wasm off under a projected on refuses: wasm-relaxation-unavailable (the default check)");
  ok(JSON.stringify(verifyRelaxation(ROOT)) === JSON.stringify({ ok: false, code: "wasm-relaxation-unavailable" }) && !/spawn|python/.test(verifyRelaxation.toString()),
    "verifyRelaxation always refuses and spawns nothing (no python3 from PATH)");
  ok(throwsSwitch(() => resolveWasmSwitch({ cli: "off", env: {}, root: onRoot, verify: () => ({ ok: false }) }), "wasm-relaxation-unavailable"),
    "a failing check refuses with the fixed code");
  // the future path's notice (an injected check; unreachable from any CLI while verifyRelaxation refuses)
  let notice = null;
  const lowered = resolveWasmSwitch({ cli: "off", env: {}, root: onRoot, verify: () => ({ ok: true, id: "op-2026@abcdef0123456789" }), notify: (m) => { notice = m; } });
  ok(lowered.mode === "off" && lowered.relaxation && lowered.relaxation.id === "op-2026@abcdef0123456789"
    && notice === RELAXATION_NOTICE("op-2026@abcdef0123456789") && /^SANDBOX RELAXATION: model-substrate WASM switch lowered from the projected on \(decision /.test(notice),
    "future path: a verified decision lowers it and prints the SANDBOX RELAXATION notice");
  ok(throwsSwitch(() => resolveWasmSwitch({ env: { BA_WASM: "off" }, root: onRoot, verify: () => ({ ok: true, id: "x" }) }), "wasm-floor-not-lowerable"),
    "BA_WASM=off never lowers a projected on, even when a decision would verify");
  ok(throwsSwitch(() => resolveWasmSwitch({ manifest: "off", env: {}, root: onRoot, verify: () => ({ ok: true, id: "x" }) }), "wasm-floor-not-lowerable"),
    "a manifest off never lowers a projected on, even when a decision would verify");
  ok(throwsSwitch(() => resolveWasmSwitch({ env: {}, root: root({ raw: "{" }) }), "wasm-projection-unreadable"), "a malformed projection refuses the whole switch");
  ok(throwsSwitch(() => resolveWasmSwitch({ env: {}, root: root({ projection: REC({ extra: 1 }) }) }), "wasm-projection-invalid"), "a misshapen projection refuses (wasm-projection-invalid)");

  // ---- 4. substrates under a mode ---------------------------------------------------------------------------------------
  const sub = (key, o) => { try { const r = resolveWasmSubstrate(key, o); return `${r.key}|${r.kind}|${r.runner}|${r.enforced}|${r.ack}`; } catch (e) { return e instanceof WasmSwitchError ? "REFUSE" : "THROW " + e; } };
  const rows = [
    ["c", { mode: "on" }, "c-wasm-cmd|wasm-cmd|wasmtime|true|false"], ["rust", { mode: "on" }, "rust-wasm-cmd|wasm-cmd|wasmtime|true|false"],
    ["julia", { mode: "on" }, "REFUSE"], ["python", { mode: "on" }, "REFUSE"], ["c-native", { mode: "on" }, "REFUSE"],
    ["python-askline", { mode: "on" }, "REFUSE"], ["c-wasm-cmd", { mode: "on", runner: "node" }, "REFUSE"],
    ["c-wasm-cmd", { mode: "on" }, "c-wasm-cmd|wasm-cmd|wasmtime|true|false"],
    ["c-wasm-inguest", { mode: "on" }, "REFUSE"], ["c-wasm-inguest", { mode: "on", ack: true }, "c-wasm-inguest|wasm-inguest|node-jco|false|true"],
    ["js-guest", { mode: "on", ack: true }, "js-guest|wasm-inguest|node-jco|false|true"],
    ["c-wasm-actuator", { mode: "on" }, "REFUSE"], ["c-wasm", { mode: "on", ack: true }, "c-wasm|wasm-actuator|node-jco|false|true"],
    ["c", { mode: "off" }, "c-native|native|null|false|false"], ["js", { mode: "off" }, "REFUSE"],
    ["c-wasm-cmd", { mode: "off", source: "cli" }, "REFUSE"], ["c-wasm-cmd", { mode: "off", source: "env" }, "REFUSE"],
    ["c-wasm-cmd", { mode: "off", source: "agentteams" }, "c-wasm-cmd|wasm-cmd|node|false|false"],
    ["c-native", { mode: "mixed" }, "c-native|native|null|false|false"], ["c", { mode: "mixed" }, "REFUSE"],
    ["c-wasm-cmd", { mode: "mixed" }, "c-wasm-cmd|wasm-cmd|wasmtime|true|false"], ["c-wasm-inguest", { mode: "mixed" }, "REFUSE"],
    ["c", { mode: "unset" }, "c|null|null|false|false"], ["c-wasm-cmd", { mode: "unset" }, "c-wasm-cmd|wasm-cmd|node|false|false"],
    ["c-wasm-cmd", { mode: "unset", runner: "wasmtime" }, "c-wasm-cmd|wasm-cmd|wasmtime|true|false"],
    ["no-such-key", { mode: "on" }, "no-such-key|null|null|false|false"],
    ["c-wasm-cmd", { mode: "on", root: T }, "REFUSE"],   // no wasmtime certification report under that root
  ];
  for (const [k, o, want] of rows) { const got = sub(k, o); ok(got === want, `substrate ${k} ${JSON.stringify(o)} -> ${want} (got ${got})`); }

  // ---- 5. "mixed" is bound to a COMMITTED manifest that declares it (Q1, C5) --------------------------------------------
  const G = join(T, "gitrepo"); mkdirSync(G);
  const gitIn = (...a) => spawnSync("git", ["-c", "user.email=test@example.invalid", "-c", "user.name=test", "-c", "commit.gpgsign=false", ...a], { cwd: G, encoding: "utf8" });
  gitIn("init", "-q");
  const MAN = (patch) => JSON.stringify({ schema: "baseagent-battery-wave/v1", substrate_sets: { s: ["c-native", "c-wasm-cmd", "c-wasm-inguest"] }, wasm: "mixed", ...patch });
  mkdirSync(join(G, "waves"));
  writeFileSync(join(G, "waves", "mixed.json"), MAN({}));
  writeFileSync(join(G, "waves", "acked.json"), MAN({ wasm_unenforced_ack: true }));
  writeFileSync(join(G, "waves", "on.json"), MAN({ wasm: "on" }));
  writeFileSync(join(G, "waves", "dirty.json"), MAN({}));
  writeFileSync(join(G, "waves", "staged.json"), MAN({}));
  gitIn("add", "waves"); gitIn("commit", "-q", "-m", "manifests");
  writeFileSync(join(G, "waves", "untracked.json"), MAN({}));
  writeFileSync(join(G, "waves", "dirty.json"), MAN({ note: "edited" }));
  writeFileSync(join(G, "waves", "staged.json"), MAN({ note: "staged" })); gitIn("add", "waves/staged.json");
  writeFileSync(join(T, "outside.json"), MAN({}));
  writeFileSync(join(G, "waves", "*.json"), MAN({}));   // an UNTRACKED file literally named with a glob character
  const mixedCase = (path, key, o = {}) => { try { return checkMixedManifest(path, key, { root: G, ...o }); } catch (e) { return e instanceof WasmSwitchError ? e.code : "THROW " + e; } };
  for (const [path, key, o, want] of [
    ["waves/mixed.json", "c-native", {}, "waves/mixed.json"], ["waves/acked.json", "c-wasm-inguest", { ack: true }, "waves/acked.json"],
    [join(G, "waves", "mixed.json"), "c-native", {}, "waves/mixed.json"],
    [null, "c-native", {}, "wasm-manifest-missing"], ["waves/none.json", "c-native", {}, "wasm-manifest-outside-repo"],
    [join(T, "outside.json"), "c-native", {}, "wasm-manifest-outside-repo"], ["../outside.json", "c-native", {}, "wasm-manifest-outside-repo"],
    ["waves/untracked.json", "c-native", {}, "wasm-manifest-untracked"], ["waves/dirty.json", "c-native", {}, "wasm-manifest-dirty"],
    ["waves/staged.json", "c-native", {}, "wasm-manifest-dirty"], ["waves/on.json", "c-native", {}, "wasm-manifest-not-mixed"],
    ["waves/*.json", "c-native", {}, "wasm-manifest-untracked"],   // a literal pathspec: the glob must not match mixed.json
    ["waves/mixed.json", "rust-native", {}, "wasm-manifest-unlisted"], ["waves/mixed.json", "c-wasm-inguest", { ack: true }, "wasm-manifest-no-ack"],
  ]) { const got = mixedCase(path, key, o); ok(got === want, `C5 manifest ${path} ${key} ${JSON.stringify(o)} -> ${want} (got ${got})`); }

  // ---- 6. stamps ---------------------------------------------------------------------------------------------------------
  const st = wasmStamps({ mode: "on", source: "cli" }, { kind: "wasm-cmd", runner: "wasmtime", enforced: true, ack: false });
  ok(JSON.stringify(st) === JSON.stringify({ wasm_sandbox: "on", wasm_sandbox_source: "cli", wasm_enforced: true, wasm_runner: "wasmtime", os_sandbox: "unverified" }),
    `stamps for an enforced arm (${JSON.stringify(st)})`);
  ok(JSON.stringify(wasmStamps(null, null)) === JSON.stringify({ wasm_sandbox: "unset", wasm_sandbox_source: "default" }), "refusal stamps carry the mode and source only");

  // ---- 7. paid_cell end to end (stub; zero spend) -----------------------------------------------------------------------
  const STUB = { BATTERY_STUB_BACKEND: "last" };
  const cell = (args, extra = {}) => { const r = run(PC, ["--model", "mistral-nemo", "--seed", "0", "--ticks", "2", "--seam", "schelling", ...args], { ...STUB, ...extra });
    return { status: r.status, row: lastJson(r.stdout), stderr: r.stderr }; };
  const NEW = ["wasm_sandbox", "wasm_sandbox_source", "wasm_enforced", "wasm_runner", "os_sandbox"];
  let c = cell(["--substrate", "c-native"]);
  const keys = c.row ? Object.keys(c.row) : [];
  ok(c.row && c.row.wasm_sandbox === "unset" && c.row.wasm_sandbox_source === "default" && c.row.wasm_enforced === false
    && c.row.wasm_runner === null && c.row.os_sandbox === "unverified" && !("wasm_unenforced_ack" in c.row)
    && JSON.stringify(keys.slice(-NEW.length)) === JSON.stringify(NEW) && keys.indexOf("wasm_sandbox") > keys.indexOf("accuracy_basis"),
    `unset: c-native row stamped unset/default, appended after every existing field (${JSON.stringify(keys.slice(-6))})`);
  c = cell(["--substrate", "c", "--wasm", "on"]);
  ok(c.row && c.row.substrate === "c-wasm-cmd" && c.row.runner === "wasmtime" && c.row.wasm_sandbox === "on" && c.row.wasm_sandbox_source === "cli"
    && c.row.wasm_enforced === true && c.row.wasm_runner === "wasmtime", `--wasm on: c runs as c-wasm-cmd on wasmtime (${c.row && JSON.stringify([c.row.substrate, c.row.runner, c.row.error])})`);
  c = cell(["--substrate", "c", "--wasm", "on"], { BA_WASM: "off" });
  ok(c.row && c.row.wasm_sandbox_source === "cli" && c.row.substrate === "c-wasm-cmd", "argv --wasm beats BA_WASM");
  c = cell(["--substrate", "c"], { BA_WASM: "on" });
  ok(c.row && c.row.substrate === "c-wasm-cmd" && c.row.wasm_sandbox === "on" && c.row.wasm_sandbox_source === "env", "BA_WASM=on applies with source env");
  for (const [args, extra, what] of [
    [["--substrate", "c-native", "--wasm", "on"], {}, "a native key under on"],
    [["--substrate", "c-wasm-cmd", "--wasm", "on", "--runner", "node"], {}, "--runner node under on"],
    [["--substrate", "julia", "--wasm", "on"], {}, "a language without a wasm-cmd build under on"],
    [["--substrate", "c-wasm-inguest", "--wasm", "on"], {}, "an in-guest key under on without --wasm-unenforced"],
    [["--substrate", "c-wasm-cmd", "--wasm", "off"], {}, "a WASM key under a chosen off"],
    [["--substrate", "c-native", "--wasm", "mixed"], {}, "argv mixed (only a manifest declares mixed)"],
    [["--substrate", "c-native", "--wasm", "mixed", "--wasm-source", "manifest"], {}, "mixed without --wasm-manifest"],
    [["--substrate", "c-native", "--wasm-unenforced"], {}, "--wasm-unenforced with nothing to acknowledge"],
    [["--substrate", "c-native"], { BA_WASM: "maybe" }, "an invalid BA_WASM"],
    [["--substrate", "c-native", "--wasm", "maybe"], {}, "an invalid --wasm"],
  ]) {
    c = cell(args, extra);
    ok(c.status === 2 && c.row && isFixed(c.row.error) && c.row.calls === 0 && c.row.cost === 0 && "wasm_sandbox" in c.row && "wasm_sandbox_source" in c.row
      && !c.row.error.includes(T) && !c.row.error.includes(ROOT) && /^wasm switch: /m.test(c.stderr),
      `paid_cell refuses ${what} (exit 2, zero-spend row: a fixed reason only, wasm_sandbox/wasm_sandbox_source; detail on stderr; ${c.row && String(c.row.error).slice(0, 90)})`);
  }
  c = cell(["--substrate", "c-wasm-inguest", "--wasm", "on", "--wasm-unenforced"]);
  ok(c.status !== 2 && c.row && c.row.wasm_sandbox === "on" && c.row.wasm_enforced === false && c.row.wasm_unenforced_ack === true && c.row.wasm_runner === "node-jco",
    `--wasm-unenforced: the in-guest arm runs, stamped wasm_enforced false, wasm_unenforced_ack true (${c.row && c.row.error})`);
  c = cell(["--substrate", "c", "--wasm", "off"]);
  ok(c.row && c.row.substrate === "c-native" && c.row.wasm_sandbox === "off" && c.row.wasm_runner === null, "--wasm off: c runs as c-native");
  c = cell(["--substrate", "c-native", "--wasm", "mixed", "--wasm-source", "manifest", "--wasm-manifest", join(T, "outside.json")]);
  ok(c.status === 2 && c.row && isFixed(c.row.error, "wasm-manifest-outside-repo") && !c.row.error.includes(T),
    `mixed with a manifest outside the repository refuses with a fixed reason, no path in the row (${c.row && c.row.error})`);
  c = cell(["--substrate", "c-native", "--wasm", "mixed", "--wasm-source", "manifest", "--wasm-manifest", "experiments/battery/waves/lean-2026-10.json"]);
  ok(c.status === 2 && c.row && isFixed(c.row.error, "wasm-manifest-not-mixed"),
    `mixed with a committed manifest that does not declare mixed refuses (wasm-manifest-not-mixed; ${c.row && c.row.error})`);

  // ---- 8. paid_schelling --plan-only and launch_wave --plan -------------------------------------------------------------
  const plan = (args, extra = {}) => { const r = run(PS, ["--out", join(T, `pool-${++n}`), "--stub", "last", "--models", "mistral-nemo", "--seeds", "1", "--plan-only", ...args], extra);
    return { status: r.status, plan: lastJson(r.stdout), stderr: r.stderr }; };
  let p = plan(["--wasm", "on", "--substrates", "c,cpp"]);
  ok(p.status === 0 && p.plan && JSON.stringify(p.plan.substrates) === JSON.stringify(["c-wasm-cmd", "cpp-wasm-cmd"])
    && p.plan.wasm.mode === "on" && p.plan.wasm.runner === "wasmtime", `paid_schelling --wasm on resolves c,cpp to wasm-cmd on wasmtime (${p.plan && JSON.stringify(p.plan.wasm)})`);
  p = plan(["--substrates", "c-native,c-wasm-cmd"]);
  ok(p.status === 0 && p.plan && p.plan.wasm.mode === "unset" && p.plan.wasm.runner === null && JSON.stringify(p.plan.substrates) === JSON.stringify(["c-native", "c-wasm-cmd"]),
    "paid_schelling unset: substrates and runner exactly as given");
  p = plan(["--wasm", "on", "--substrates", "c-native"]);
  ok(p.status === 2 && /wasm-native-under-on/.test(p.stderr), "paid_schelling refuses a native key under --wasm on before any cell");
  p = plan(["--wasm", "on", "--substrates", "c-wasm-inguest", "--wasm-unenforced"]);
  ok(p.status === 0 && p.plan && JSON.stringify(p.plan.wasm.unenforced_ack) === JSON.stringify(["c-wasm-inguest"]), "paid_schelling records the acknowledged arm");
  p = plan(["--wasm", "mixed", "--wasm-source", "manifest", "--wasm-manifest", join(T, "outside.json"), "--substrates", "c-native"]);
  ok(p.status === 2 && /wasm-manifest-outside-repo/.test(p.stderr), "paid_schelling refuses a mixed manifest outside the repository (C5)");

  const LEAN = JSON.parse(readFileSync(resolve(HERE, "waves/lean-2026-10.json"), "utf8"));
  const wave = (patch, args = []) => { const f = join(T, `lean-${++n}.json`); writeFileSync(f, JSON.stringify({ ...structuredClone(LEAN), ...patch }));
    const r = run(LW, ["--plan", "--manifest", f, ...args]); return { status: r.status, out: r.stdout + r.stderr }; };
  let w = wave({});
  ok(w.status === 0, "launch_wave --plan: the lean wave without a wasm field plans as before");
  w = wave({ wasm: "on" });
  ok(w.status === 2 && /wasm-native-under-on/.test(w.out), "launch_wave: a wave with native arms under wasm on refuses");
  w = wave({ wasm: "mixed" });
  ok(w.status === 2 && /wasm-unenforced-needs-ack/.test(w.out), "launch_wave: mixed with unacknowledged in-guest arms refuses");
  w = wave({ wasm: "mixed", wasm_unenforced_ack: true });
  ok(w.status === 0, `launch_wave: mixed with the acknowledgement plans (${w.out.slice(-160)})`);
  w = wave({ wasm: "off" });
  ok(w.status === 2 && /wasm-off-explicit-wasm-key/.test(w.out), "launch_wave: a wave with WASM arms under a chosen off refuses");
  w = wave({ wasm: "auto" });
  ok(w.status === 2, "launch_wave: an invalid manifest wasm refuses");
  w = wave({ wasm_unenforced_ack: true });
  ok(w.status === 2, "launch_wave: an acknowledgement without wasm on|mixed refuses");
  w = wave({ wasm: "mixed", wasm_unenforced_ack: true }, ["--wasm", "mixed"]);
  ok(w.status === 2 && /declared in its manifest/.test(w.out), "launch_wave: --wasm mixed on the command line refuses");
  w = wave({ wasm: "mixed", wasm_unenforced_ack: true }, ["--wasm", "on"]);
  ok(w.status === 2 && /wasm-native-under-on/.test(w.out), "launch_wave: --wasm on beats the manifest's mixed");

  // ---- 9. C1: a stub dry run's run manifest records no absolute path and no home directory ------------------------------
  {
    const DRYROOT = join(T, "dry-out"), M2 = join(T, "lean-copy.json");
    writeFileSync(M2, JSON.stringify(LEAN));
    const r = run(LW, ["--dry-run", "--sample", "1", "--blocks", "zi-informed", "--substrates", "c-native", "--out-root", DRYROOT, "--manifest", M2]);
    const files = existsSync(DRYROOT) ? readdirSync(DRYROOT).filter((f) => /^run-manifest-.*\.json$/.test(f)) : [];
    const text = files.length ? readFileSync(join(DRYROOT, files[0]), "utf8") : "";
    let rm = null; try { rm = JSON.parse(text); } catch {}
    const strings = []; const walk = (v) => { if (typeof v === "string") strings.push(v); else if (v && typeof v === "object") Object.values(v).forEach(walk); };
    walk(rm);
    const leaks = strings.filter((x) => x.startsWith("/") || x.includes(ROOT) || x.includes(homedir()) || x.includes(T) || /\/(Users|home)\//.test(x));
    ok(rm && rm.mode === "dry-run" && rm.argv.includes("<outside-repo>") && rm.out_root === "<out-root>" && rm.manifest === "<outside-repo>"
      && rm.pools.length > 0 && rm.pools.every((p) => p.out.startsWith("<out-root>/") && p.live_argv.every((a) => !String(a).startsWith("/"))),
      `dry run: the run manifest records <outside-repo> / <out-root> for paths outside the repository (exit ${r.status}; ${files.length} manifest(s))`);
    ok(rm && leaks.length === 0, `dry run: no absolute path, repository root, home or temp directory in the run manifest (${leaks.slice(0, 3).join(" | ")})`);
  }

  ok(!existsSync(MARK), "no curl ran (zero spend)");
} finally {
  rmSync(T, { recursive: true, force: true });
}
console.log(`\ntest_wasm_switch: ${passes} pass, ${fails} fail`);
process.exit(fails ? 1 : 0);
