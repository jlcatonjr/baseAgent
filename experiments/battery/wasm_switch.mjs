// experiments/battery/wasm_switch.mjs — the battery's model-substrate WASM switch (`--wasm on|off`), in ONE place.
//
// Reader: whoever dispatches battery cells (paid_cell.mjs, paid_schelling.mjs, launch_wave.mjs import this; they never
// re-implement it) and @security re-checking the floor. Design input: the 2026-W44 grant-spec request §4.3 (Request B,
// items 1-8), with the operator's decisions of 2026-11-19 (Jim, in session): Q1 a wave that mixes native and WASM arms
// runs under a projected `on` only with manifest "wasm": "mixed"; Q2 wasm-inguest / wasm-actuator never count as `on`
// without an explicit `--wasm-unenforced` acknowledgement, stamped; Q3 an argv `--wasm off` lowers a projected `on` ONLY
// when an operator-signed decision row authorizes it (verified by agentteams' own gate, scripts/verify_wasm_relaxation.py).
// A library: no CLI, no backend, no network. Its only side effect is the relaxation check's child process.
//
// MODES
//   on     model code runs WASM-confined under an ENFORCING runner: wasm-cmd on wasmtime (the pinned grant and the fuel,
//          memory and timeout bounds of wasmtime_cmd_runner.mjs). A language-only key (`c`) resolves to `<lang>-wasm-cmd`
//          with runner wasmtime; a native key, `--runner node`, a language with no wasm-cmd build, or a missing wasmtime
//          certification report refuses (never a fallback to native). wasm-inguest (node/jco) and wasm-actuator refuse
//          unless --wasm-unenforced is given (stamped wasm_enforced false, wasm_unenforced_ack true).
//   off    a language-only key resolves to `<lang>-native`. When `off` was CHOSEN (argv, manifest or BA_WASM), an
//          explicit WASM key refuses (pick one). A PROJECTED `off` is only a default: explicit keys run as given (the
//          projection is a floor, never a ceiling).
//   mixed  (a wave manifest's "wasm": "mixed" ONLY; Q1) native keys run natively; every WASM key must be enforced
//          (wasm-cmd + wasmtime) or acknowledged (manifest "wasm_unenforced_ack": true, forwarded as --wasm-unenforced).
//          A language-only key refuses (ambiguous). launch_wave forwards it to pools and cells as
//          `--wasm mixed --wasm-source manifest --wasm-manifest <path>`, and each re-checks that manifest
//          (checkMixedManifest): its "wasm" is "mixed", it lists the substrate, and it acknowledges any unenforced arm. So a
//          hand-typed `--wasm mixed` cannot run a native arm under a projected on without a manifest that declares it.
//   unset  today's behaviour, unchanged: keys as given, wasm-cmd runner default node. Only the stamps are added.
//
// RESOLUTION ORDER: argv --wasm > wave manifest "wasm" > BA_WASM > the projected file > unset. A projected `on` is a
// floor: BA_WASM=off or a manifest "off" against it REFUSES (the environment and the manifest are not operator argv);
// argv --wasm off against it needs the signed decision (Q3) and prints
//   SANDBOX RELAXATION: model-substrate WASM switch lowered from the projected on (decision <id>)
// on stderr. `--wasm-source manifest` marks an argv value that a launcher forwarded from its manifest (launch_wave ->
// paid_schelling -> paid_cell), so the stamps say "manifest" and it cannot lower a projected `on` either.
//
// THE PROJECTED FILE (.agentteams/sandbox-state.json, written by agentteams when brief.json sets
// wasm_sandbox.model_substrate; schema agentteams-sandbox-state/v1, vendored and pinned as
// experiments/battery/sandbox-state.schema.json). Read with no-follow and a 4 KiB cap, then an exact-shape check that
// mirrors agentteams.sandbox_projection.validate_record. Absent = no projection, UNLESS the git-tracked floor marker
// experiments/battery/.wasm-floor.json says {"seen_on": true}: then absence refuses (a deleted file must not read as
// "no floor"). A symlink, an unreadable, oversized or non-JSON file, or any shape violation refuses every run (it is
// data, C-4: never guessed at). Only an operator commit writes the marker (when the brief turns the floor on); no run
// ever writes it, and clearing it is an operator commit too.
//
// STAMPS (appended after every existing row field; refusal rows carry the first two):
//   wasm_sandbox "on"|"off"|"mixed"|"unset"   wasm_sandbox_source "cli"|"manifest"|"env"|"agentteams"|"default"
//   wasm_enforced  true only for wasm-cmd on wasmtime     wasm_runner  the runner used (null for native)
//   os_sandbox "unverified" (nothing here applies or observes an OS sandbox; never copied from the projected file)
//   wasm_unenforced_ack true (only when the acknowledgement was used)
//   wasm_relaxation {action, decision} (only when a signed decision lowered a projected on)
import { spawnSync } from "node:child_process";
import { closeSync, constants as FS, existsSync, fstatSync, lstatSync, openSync, readSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { SUBSTRATES, SUBSTRATE_ALIASES } from "./substrate_keys.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
export const REPO_ROOT = resolve(HERE, "..", "..");

export const WASM_ENV = "BA_WASM";
export const WASM_CLI_VALUES = ["on", "off", "mixed"];
export const WASM_ENV_VALUES = ["on", "off"];
export const WASM_MANIFEST_VALUES = ["on", "off", "mixed"];
export const WASM_SOURCES = ["cli", "manifest"];   // the values --wasm-source accepts (argv provenance)
export const PROJECTION_REL = ".agentteams/sandbox-state.json";
export const FLOOR_MARKER_REL = "experiments/battery/.wasm-floor.json";
export const PROJECTION_MAX_BYTES = 4096;
export const RELAXATION_ACTION = "sandbox-wasm-off:model-substrate-run";
export const RELAXATION_HELPER_REL = "scripts/verify_wasm_relaxation.py";
export const RELAXATION_NOTICE = (id) => `SANDBOX RELAXATION: model-substrate WASM switch lowered from the projected on (decision ${id})`;

export class WasmSwitchError extends Error {}
const fail = (msg) => { throw new WasmSwitchError(msg); };

// ---- the projected file ------------------------------------------------------------------------------------------------
// Mirrors agentteams/sandbox_projection.py (FIELDS, validate_record, _is_team, _is_reason) at agentteams ad06059e.
export const PROJECTION_FIELDS = Object.freeze(["schema", "producer", "agentteams_version", "team", "os_sandbox",
  "os_sandbox_reason", "wasm_sandbox", "wasm_sandbox_reason", "model_substrate_wasm", "model_substrate_wasm_source",
  "require_enforced"]);
const ON_OFF = ["on", "off"];
const isReason = (v) => typeof v === "string" && v.length > 0 && v.length <= 64 && /^[a-z0-9][a-z0-9:-]*$/.test(v);
const isTeam = (v) => typeof v === "string" && v.length > 0 && v.length <= 256 && !v.startsWith("/") && !v.includes("\\")
  && (v === "." || v.split("/").every((seg) => seg !== "" && seg !== "." && seg !== ".." && /^[A-Za-z0-9._-]+$/.test(seg)));

export function validateProjection(obj) {
  if (!obj || typeof obj !== "object" || Array.isArray(obj)) fail(`${PROJECTION_REL} is not a JSON object`);
  const keys = Object.keys(obj);
  const missing = PROJECTION_FIELDS.filter((k) => !Object.hasOwn(obj, k)), extra = keys.filter((k) => !PROJECTION_FIELDS.includes(k));
  if (missing.length || extra.length)
    fail(`${PROJECTION_REL} must have exactly the keys ${PROJECTION_FIELDS.join(", ")}`
      + `${missing.length ? `; missing ${missing.join(", ")}` : ""}${extra.length ? `; extra ${extra.join(", ")}` : ""}`);
  const checks = {
    schema: obj.schema === "agentteams-sandbox-state/v1", producer: obj.producer === "agentteams",
    agentteams_version: typeof obj.agentteams_version === "string" && obj.agentteams_version.length > 0 && obj.agentteams_version.length <= 64,
    team: isTeam(obj.team),
    os_sandbox: ON_OFF.includes(obj.os_sandbox), os_sandbox_reason: isReason(obj.os_sandbox_reason),
    wasm_sandbox: ON_OFF.includes(obj.wasm_sandbox), wasm_sandbox_reason: isReason(obj.wasm_sandbox_reason),
    model_substrate_wasm: ON_OFF.includes(obj.model_substrate_wasm),
    model_substrate_wasm_source: ["brief", "cli"].includes(obj.model_substrate_wasm_source),
    require_enforced: obj.require_enforced === true,
  };
  const bad = PROJECTION_FIELDS.filter((k) => !checks[k]);
  if (bad.length) fail(`${PROJECTION_REL}: invalid ${bad.join(", ")}`);
  return obj;
}

// Bounded, no-follow read of a regular file: null when absent; refuses a symlink, a non-regular file or more than max bytes.
function readRegularNoFollow(path, max, what) {
  let st;
  try { st = lstatSync(path); } catch (e) { if (e && e.code === "ENOENT") return null; fail(`${what} is unreadable: ${e && e.message}`); }
  if (st.isSymbolicLink() || !st.isFile()) fail(`${what} is a symlink or not a regular file`);
  let fd;
  try { fd = openSync(path, FS.O_RDONLY | (FS.O_NOFOLLOW ?? 0)); }
  catch (e) { fail(`${what} is unreadable: ${e && e.message}`); }
  try {
    if (!fstatSync(fd).isFile()) fail(`${what} is not a regular file`);
    const buf = Buffer.alloc(max + 1);
    let n = 0, r;
    while (n <= max && (r = readSync(fd, buf, n, max + 1 - n, null)) > 0) n += r;
    if (n > max) fail(`${what} is larger than ${max} bytes`);
    return buf.subarray(0, n).toString("utf8");
  } finally { closeSync(fd); }
}

function readFloorMarker(root) {
  const text = readRegularNoFollow(join(root, FLOOR_MARKER_REL), PROJECTION_MAX_BYTES, FLOOR_MARKER_REL);
  if (text === null) return false;
  let m; try { m = JSON.parse(text); } catch { fail(`${FLOOR_MARKER_REL} is not valid JSON`); }
  if (!m || typeof m !== "object" || Array.isArray(m) || typeof m.seen_on !== "boolean"
      || Object.keys(m).some((k) => !["seen_on", "note"].includes(k)) || (m.note !== undefined && typeof m.note !== "string"))
    fail(`${FLOOR_MARKER_REL} must be {"seen_on": true|false, "note"?: string}`);
  return m.seen_on;
}

// -> null (no projection) | the validated record. Throws WasmSwitchError (refuse every run) on anything irregular.
export function readProjection(root = REPO_ROOT) {
  const dir = join(root, ".agentteams");
  try { const st = lstatSync(dir); if (st.isSymbolicLink() || !st.isDirectory()) fail(".agentteams is a symlink or not a directory"); }
  catch (e) { if (e instanceof WasmSwitchError) throw e; if (!(e && e.code === "ENOENT")) fail(`.agentteams is unreadable: ${e && e.message}`); }
  const text = readRegularNoFollow(join(root, PROJECTION_REL), PROJECTION_MAX_BYTES, PROJECTION_REL);
  if (text === null) {
    if (readFloorMarker(root))
      fail(`${PROJECTION_REL} is absent but ${FLOOR_MARKER_REL} records that a projected "on" was seen: a deleted floor `
        + `does not read as "no floor" (restore the file with agentteams, or lower it only with argv --wasm off and a signed decision)`);
    return null;
  }
  let obj; try { obj = JSON.parse(text); } catch (e) { fail(`${PROJECTION_REL} is not valid JSON: ${e.message}`); }
  return validateProjection(obj);
}

// ---- the mode ----------------------------------------------------------------------------------------------------------
// -> { mode, source, projected, lowered }. `lowered` = argv off against a projected on: the caller MUST then call
// verifyRelaxation() and refuse unless it returns ok. Throws WasmSwitchError on a refusal.
//   cli: the argv --wasm value (or null); cliSource: "cli" | "manifest" (--wasm-source); manifest: a wave manifest's
//   "wasm" (or undefined); env: process.env-like; projection: the readProjection() result (pass it in; null = none).
export function resolveWasmMode({ cli = null, cliSource = "cli", manifest, env = process.env, projection = null } = {}) {
  if (cli !== null && !WASM_CLI_VALUES.includes(cli)) fail(`--wasm must be ${WASM_CLI_VALUES.join("|")}, not ${JSON.stringify(cli)}`);
  if (!WASM_SOURCES.includes(cliSource)) fail(`--wasm-source must be ${WASM_SOURCES.join("|")}, not ${JSON.stringify(cliSource)}`);
  if (manifest !== undefined && !WASM_MANIFEST_VALUES.includes(manifest))
    fail(`manifest "wasm" must be ${WASM_MANIFEST_VALUES.join("|")}, not ${JSON.stringify(manifest)}`);
  const envRaw = env && Object.hasOwn(env, WASM_ENV) ? env[WASM_ENV] : undefined;
  if (envRaw !== undefined && !WASM_ENV_VALUES.includes(envRaw)) fail(`${WASM_ENV} must be ${WASM_ENV_VALUES.join("|")}, not ${JSON.stringify(envRaw)}`);
  const projected = projection ? projection.model_substrate_wasm : null;
  let mode, source;
  if (cli !== null) { mode = cli; source = cliSource; }
  else if (manifest !== undefined) { mode = manifest; source = "manifest"; }
  else if (envRaw !== undefined) { mode = envRaw; source = "env"; }
  else if (projected !== null) { mode = projected; source = "agentteams"; }
  else { mode = "unset"; source = "default"; }
  if (mode === "mixed" && source !== "manifest") fail(`"mixed" comes only from a wave manifest ("wasm": "mixed"), not from ${source}`);
  let lowered = false;
  if (projected === "on" && mode === "off") {
    if (source !== "cli")
      fail(`the projected model-substrate floor is "on" (${PROJECTION_REL}); ${source === "env" ? `${WASM_ENV}=off` : `a ${source} "off"`} `
        + `cannot lower it (only argv --wasm off with an operator-signed decision row)`);
    lowered = true;
  }
  return { mode, source, projected, lowered };
}

// ---- the relaxation (Q3) -----------------------------------------------------------------------------------------------
// Runs scripts/verify_wasm_relaxation.py, which asks agentteams' own sandbox relaxation gate whether an operator-signed
// (Ed25519) decision row authorizes RELAXATION_ACTION. -> { ok: true, id, record } | { ok: false, why }. Fail closed: a
// missing helper or interpreter, a non-zero exit, unparseable output or anything but ok=true is a refusal.
// TODO(@security ruling pending, 2026-11-19): the check is NON-CONSUMING (consume=False), so one signed row authorizes
// every run until it is retracted or HALTed. Whether a per-run relaxation should spend its row (one row per run or per
// wave) is for baseAgent's @security to rule; change `consume` in the helper only under that ruling.
export function verifyRelaxation(root = REPO_ROOT) {
  const helper = join(root, RELAXATION_HELPER_REL);
  if (!existsSync(helper)) return { ok: false, why: `${RELAXATION_HELPER_REL} is missing` };
  const venv = join(root, ".venv", "bin", "python");
  const python = existsSync(venv) ? venv : "python3";
  const r = spawnSync(python, ["-I", helper, "--team-dir", ".claude/agents"], { cwd: root, encoding: "utf8", timeout: 120000 });
  if (r.error) return { ok: false, why: `the relaxation check could not run: ${r.error.message}` };
  let out = null;
  try { out = JSON.parse((r.stdout || "").trim().split("\n").pop()); } catch {}
  if (r.status !== 0 || !out || out.ok !== true || typeof out.decision !== "string" || !out.decision)
    return { ok: false, why: (out && typeof out.why === "string" ? out.why : `the relaxation check exited ${r.status}: ${(r.stderr || "").trim().slice(-300)}`) };
  return { ok: true, id: out.decision, record: out };
}

// ---- substrates under a mode -------------------------------------------------------------------------------------------
export const SUBSTRATE_LANGS = Object.freeze([...new Set(Object.values(SUBSTRATES).map((s) => s.lang))]);
const isLangOnly = (key) => typeof key === "string" && SUBSTRATE_LANGS.includes(key) && !Object.hasOwn(SUBSTRATES, key);

// The runner a key runs on, as paid_cell.mjs dispatches it (wasm-cmd: the --runner, default node).
export const runnerFor = (kind, spec, runner) => kind === "wasm-cmd" ? (runner ?? "node")
  : kind === "wasm-inguest" ? spec.runner : kind === "wasm-actuator" ? "node-jco" : null;

// -> { key, kind, runner, enforced, ack } for `key` under `mode`, or throws WasmSwitchError (refuse).
//   runner: the requested wasm-cmd runner (or null = the default); ack: --wasm-unenforced / wasm_unenforced_ack;
//   source: the mode's source (a projected "off" is a default, not a choice); root: where certification reports live.
// Unknown keys are returned with kind null (the caller's existing "unknown substrate" handling applies).
export function resolveWasmSubstrate(key, { mode, source = "cli", runner = null, ack = false, root = REPO_ROOT } = {}) {
  if (isLangOnly(key)) {
    if (mode === "on") {
      const k = `${key}-wasm-cmd`;
      if (!Object.hasOwn(SUBSTRATES, k)) fail(`--wasm on: ${key} has no certified wasm-cmd build (wasm-cmd exists for `
        + `${Object.keys(SUBSTRATES).filter((s) => SUBSTRATES[s].kind === "wasm-cmd").map((s) => SUBSTRATES[s].lang).join(", ")}); never a fallback to native`);
      key = k;
    } else if (mode === "off") {
      const k = `${key}-native`;
      if (!Object.hasOwn(SUBSTRATES, k)) fail(`--wasm off: ${key} has no native substrate`);
      key = k;
    } else if (mode === "mixed") fail(`--wasm mixed: ${JSON.stringify(key)} is a language, not a substrate key (ambiguous under mixed; name the substrate)`);
    else return { key, kind: null, runner: null, enforced: false, ack: false };   // unset: unknown, exactly as before
  }
  if (!Object.hasOwn(SUBSTRATES, key) && !Object.hasOwn(SUBSTRATE_ALIASES, key))
    return { key, kind: null, runner: null, enforced: false, ack: false };
  const canonical = Object.hasOwn(SUBSTRATES, key) ? key : SUBSTRATE_ALIASES[key];
  const spec = SUBSTRATES[canonical], kind = spec.kind;
  const wasmKind = kind !== "native";
  if (mode === "on" || mode === "mixed") {
    if (kind === "native" && mode === "on") fail(`--wasm on: ${key} is a native substrate (model code would run unconfined); use ${spec.lang} or a wasm-cmd key, or --wasm off`);
    if (kind === "wasm-cmd") {
      if (runner !== null && runner !== "wasmtime") fail(`--wasm ${mode}: ${key} must run on wasmtime (the enforcing runner), not --runner ${runner} (node:wasi is not a sandbox)`);
      runner = "wasmtime";
      const cert = spec.certification && spec.certification.wasmtime;
      if (!cert || !existsSync(join(root, cert))) fail(`--wasm ${mode}: ${key} has no wasmtime certification report (${cert || "none named"})`);
      return { key, kind, runner, enforced: true, ack: false };
    }
    if (wasmKind) {
      if (!ack) fail(`--wasm ${mode}: ${key} (${kind}, runner ${runnerFor(kind, spec, runner)}) has no engine-enforced bounds; `
        + `it counts only with an explicit --wasm-unenforced acknowledgement (stamped)`);
      return { key, kind, runner: runnerFor(kind, spec, runner), enforced: false, ack: true };
    }
    return { key, kind, runner: null, enforced: false, ack: false };   // native under mixed
  }
  if (mode === "off" && wasmKind && source !== "agentteams")
    fail(`--wasm off: ${key} is a ${kind} substrate; pick one (drop --wasm off, or use a native key)`);
  const r = runnerFor(kind, spec, runner);
  return { key, kind, runner: r, enforced: kind === "wasm-cmd" && r === "wasmtime", ack: false };
}

// `--wasm mixed` (forwarded by launch_wave): the wave manifest at `path` must declare "wasm": "mixed", list `key` in one
// of its substrate_sets, and set "wasm_unenforced_ack": true when `ack` is used. Throws WasmSwitchError otherwise.
export const WAVE_MANIFEST_MAX_BYTES = 1 << 20;
export function checkMixedManifest(path, key, { ack = false } = {}) {
  if (typeof path !== "string" || !path) fail(`--wasm mixed needs --wasm-manifest <the wave manifest that declares "wasm": "mixed">`);
  const text = readRegularNoFollow(resolve(path), WAVE_MANIFEST_MAX_BYTES, `--wasm-manifest ${path}`);
  if (text === null) fail(`--wasm-manifest ${path} does not exist`);
  let m; try { m = JSON.parse(text); } catch { fail(`--wasm-manifest ${path} is not valid JSON`); }
  if (!m || m.schema !== "baseagent-battery-wave/v1") fail(`--wasm-manifest ${path} is not a baseagent-battery-wave/v1 manifest`);
  if (m.wasm !== "mixed") fail(`--wasm-manifest ${path} does not declare "wasm": "mixed"`);
  const listed = Object.values(m.substrate_sets || {}).some((set) => Array.isArray(set) && set.includes(key));
  if (!listed) fail(`--wasm-manifest ${path} does not list ${key}`);
  if (ack && m.wasm_unenforced_ack !== true) fail(`--wasm-manifest ${path} does not set "wasm_unenforced_ack": true`);
  return m;
}

// The row stamps (appended after every existing field). `res` is resolveWasmSubstrate's result (or null for a refusal).
export function wasmStamps(modeRes, res, relaxation = null) {
  const base = { wasm_sandbox: modeRes ? modeRes.mode : "unset", wasm_sandbox_source: modeRes ? modeRes.source : "default" };
  if (!res) return base;
  return { ...base, wasm_enforced: !!res.enforced, wasm_runner: res.kind === "native" || res.kind === null ? null : (res.runner ?? null),
    os_sandbox: "unverified", ...(res.ack ? { wasm_unenforced_ack: true } : {}),
    ...(relaxation ? { wasm_relaxation: { action: RELAXATION_ACTION, decision: relaxation.id } } : {}) };
}

// The whole switch for one process: read the projection, resolve the mode, and verify a lowering (Q3). -> modeRes with
// `relaxation` ({ id } or null). Throws WasmSwitchError on any refusal; prints the SANDBOX RELAXATION notice when allowed.
export function resolveWasmSwitch({ cli = null, cliSource = "cli", manifest, env = process.env, root = REPO_ROOT,
                                     verify = verifyRelaxation, notify = (m) => console.error(m) } = {}) {
  const projection = readProjection(root);
  const m = resolveWasmMode({ cli, cliSource, manifest, env, projection });
  let relaxation = null;
  if (m.lowered) {
    const v = verify(root);
    if (!v || v.ok !== true) fail(`argv --wasm off cannot lower the projected "on" without an operator-signed decision row for `
      + `${RELAXATION_ACTION} (${(v && v.why) || "not verified"})`);
    relaxation = { id: v.id };
    notify(RELAXATION_NOTICE(v.id));
  }
  return { ...m, relaxation };
}
