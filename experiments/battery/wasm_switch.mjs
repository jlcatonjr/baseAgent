// experiments/battery/wasm_switch.mjs — the battery's model-substrate WASM switch (`--wasm on|off`), in ONE place.
//
// Reader: whoever dispatches battery cells (paid_cell.mjs, paid_schelling.mjs, launch_wave.mjs import this; they never
// re-implement it) and @security re-checking the floor. Design input: the 2026-W44 grant-spec request §4.3 (Request B,
// items 1-8), with the operator's decisions of 2026-11-19 (Jim, in session): Q1 a wave that mixes native and WASM arms
// runs under a projected `on` only with manifest "wasm": "mixed"; Q2 wasm-inguest / wasm-actuator never count as `on`
// without an explicit `--wasm-unenforced` acknowledgement, stamped; Q3 an argv `--wasm off` may lower a projected `on`
// ONLY with an operator-signed decision row. @security (CONDITIONAL PASS on 134f7ee8, 2026-11-19): lowering stays
// DISABLED until its conditions C2-C4 and C7 are met (see LOWERING below). A library: no CLI, no backend, no network;
// its only child process is `git` (checkMixedManifest, C5).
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
//          `--wasm mixed --wasm-source manifest --wasm-manifest <repo-relative path>`, and each re-checks that manifest
//          (checkMixedManifest): it lies inside the repository, is git-tracked with no uncommitted change (C5), its "wasm"
//          is "mixed", it lists the substrate, and it acknowledges any unenforced arm. So a hand-typed `--wasm mixed`
//          cannot run a native arm under a projected on without a committed manifest that declares it.
//   unset  today's behaviour, unchanged: keys as given, wasm-cmd runner default node. Only the stamps are added.
//
// RESOLUTION ORDER: argv --wasm > wave manifest "wasm" > BA_WASM > the projected file > unset. A projected `on` is a
// floor: BA_WASM=off or a manifest "off" against it REFUSES (the environment and the manifest are not operator argv).
// `--wasm-source manifest` marks an argv value that a launcher forwarded from its manifest (launch_wave -> paid_schelling
// -> paid_cell), so the stamps say "manifest" and it cannot lower a projected `on` either.
//
// LOWERING (Q3) IS NOT YET AVAILABLE. Argv --wasm off against a projected on refuses with wasm-relaxation-unavailable:
// it needs a ONE-SHOT operator-signed decision, which is not implemented. verifyRelaxation() always refuses and spawns
// nothing. scripts/verify_wasm_relaxation.py (agentteams' gate) is kept, with its tests, for the implementation, which
// must meet @security's conditions on 134f7ee8:
//   C2 one-shot: the top-level process (launch_wave, or a hand-run paid_schelling / paid_cell) spends the decision with
//      authorize(..., consume=True); its children verify only the spent id key_id@sig16, never re-authorize;
//   C3 interpreter: require ROOT/.venv/bin/python (no PATH fallback), with its agentteams provenance checked against
//      toolchain.lock;
//   C4 HALTs: check for an unretracted HALT across the root references/, .github/agents and .claude/agents logs;
//   C7 an integration test against the real, pinned agentteams gate.
// Until then the notice below is printed only by that future path:
//   SANDBOX RELAXATION: model-substrate WASM switch lowered from the projected on (decision <id>)
//
// THE PROJECTED FILE (.agentteams/sandbox-state.json, written by agentteams when brief.json sets
// wasm_sandbox.model_substrate; schema agentteams-sandbox-state/v1, vendored and pinned as
// experiments/battery/sandbox-state.schema.json). Read with no-follow and a 4 KiB cap, then an exact-shape check that
// mirrors agentteams.sandbox_projection.validate_record. Absent = no projection, UNLESS the git-tracked floor marker
// experiments/battery/.wasm-floor.json says {"seen_on": true}: then absence refuses (a deleted file must not read as
// "no floor"). A symlink, an unreadable, oversized or non-JSON file, or any shape violation refuses every run (it is
// data, C-4: never guessed at). C6: the marker ({"seen_on": true}) is committed in the same reviewed PR that sets
// brief.json's wasm_sandbox.model_substrate to "on"; no run ever writes it, and clearing it is an operator commit too.
//
// REFUSALS (C1). A WasmSwitchError carries a fixed reason `code` and a fixed `message` ("<code>: <fixed text>"), which
// is all that goes into a row's `error` or a run manifest; the dynamic `detail` (paths, keys, fs errors) goes to stderr
// only. Paths that reach a row or manifest are repository-relative.
//
// STAMPS (appended after every existing row field; refusal rows carry the first two):
//   wasm_sandbox "on"|"off"|"mixed"|"unset"   wasm_sandbox_source "cli"|"manifest"|"env"|"agentteams"|"default"
//   wasm_enforced  true only for wasm-cmd on wasmtime     wasm_runner  the runner used (null for native)
//   os_sandbox "unverified" (nothing here applies or observes an OS sandbox; never copied from the projected file)
//   wasm_unenforced_ack true (only when the acknowledgement was used)
//   wasm_relaxation {action, decision} (reserved for the lowering path; never written while it is unavailable)
import { spawnSync } from "node:child_process";
import { closeSync, constants as FS, existsSync, fstatSync, lstatSync, openSync, readSync, realpathSync } from "node:fs";
import { dirname, isAbsolute, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { SUBSTRATES, SUBSTRATE_ALIASES } from "./substrate_keys.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
export const REPO_ROOT = resolve(HERE, "..", "..");

export const WASM_ENV = "BA_WASM";
export const WASM_CLI_VALUES = ["on", "off", "mixed"];
export const WASM_LAUNCHER_VALUES = ["on", "off"];   // launch_wave's own --wasm (a wave's "mixed" is declared in its manifest)
export const WASM_ENV_VALUES = ["on", "off"];
export const WASM_MANIFEST_VALUES = ["on", "off", "mixed"];
export const WASM_SOURCES = ["cli", "manifest"];   // the values --wasm-source accepts (argv provenance)
export const PROJECTION_REL = ".agentteams/sandbox-state.json";
export const FLOOR_MARKER_REL = "experiments/battery/.wasm-floor.json";
export const PROJECTION_MAX_BYTES = 4096;
export const RELAXATION_ACTION = "sandbox-wasm-off:model-substrate-run";
export const RELAXATION_NOTICE = (id) => `SANDBOX RELAXATION: model-substrate WASM switch lowered from the projected on (decision ${id})`;

// Fixed reason codes (C1): the only refusal text a row or run manifest carries.
export const REASONS = Object.freeze({
  "wasm-projection-unreadable": ".agentteams/sandbox-state.json is a symlink, unreadable, oversized or not JSON",
  "wasm-projection-invalid": ".agentteams/sandbox-state.json does not have the exact agentteams-sandbox-state/v1 shape",
  "wasm-floor-deleted": "the projected file is absent but the floor marker records a projected on",
  "wasm-floor-marker-invalid": "experiments/battery/.wasm-floor.json is unreadable or not the marker shape",
  "wasm-value-invalid": "--wasm, --wasm-source, BA_WASM or the manifest's wasm has an invalid value",
  "wasm-mixed-not-manifest": "mixed comes only from a wave manifest",
  "wasm-floor-not-lowerable": "BA_WASM or a manifest off cannot lower the projected on",
  "wasm-relaxation-unavailable": "lowering the projected on needs a one-shot operator-signed decision, which is not implemented yet",
  "wasm-lang-no-cmd-build": "under on, this language has no certified wasm-cmd build (never a fallback to native)",
  "wasm-lang-no-native": "under off, this language has no native substrate",
  "wasm-lang-ambiguous": "under mixed, a language-only key is ambiguous; name the substrate",
  "wasm-native-under-on": "under on, a native substrate would run model code unconfined",
  "wasm-runner-not-enforcing": "under on or mixed, wasm-cmd must run on wasmtime",
  "wasm-cert-missing": "the wasm-cmd substrate has no wasmtime certification report",
  "wasm-unenforced-needs-ack": "an in-guest or actuator arm has no engine-enforced bounds; it needs --wasm-unenforced",
  "wasm-unenforced-unused": "--wasm-unenforced was given but no arm needs it",
  "wasm-off-explicit-wasm-key": "under a chosen off, an explicit WASM substrate is a contradiction; pick one",
  "wasm-ack-without-on": "wasm_unenforced_ack needs wasm on or mixed",
  "wasm-manifest-missing": "--wasm mixed needs --wasm-manifest",
  "wasm-manifest-outside-repo": "--wasm-manifest must be a file inside the repository",
  "wasm-manifest-untracked": "--wasm-manifest is not tracked by git",
  "wasm-manifest-dirty": "--wasm-manifest has uncommitted changes",
  "wasm-manifest-invalid": "--wasm-manifest is not a readable baseagent-battery-wave/v1 manifest",
  "wasm-manifest-not-mixed": "--wasm-manifest does not declare wasm mixed",
  "wasm-manifest-unlisted": "--wasm-manifest does not list this substrate",
  "wasm-manifest-no-ack": "--wasm-manifest does not set wasm_unenforced_ack",
});

export class WasmSwitchError extends Error {
  constructor(code, detail = "") {
    super(`${code}: ${REASONS[code] ?? "refused"}`);
    this.code = code;
    this.detail = String(detail || "");   // stderr only (C1): may hold paths, keys and fs errors
  }
}
const fail = (code, detail) => { throw new WasmSwitchError(code, detail); };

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
  if (!obj || typeof obj !== "object" || Array.isArray(obj)) fail("wasm-projection-invalid", "not a JSON object");
  const missing = PROJECTION_FIELDS.filter((k) => !Object.hasOwn(obj, k)), extra = Object.keys(obj).filter((k) => !PROJECTION_FIELDS.includes(k));
  if (missing.length || extra.length) fail("wasm-projection-invalid", `missing [${missing.join(", ")}] extra [${extra.join(", ")}]`);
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
  if (bad.length) fail("wasm-projection-invalid", `invalid ${bad.join(", ")}`);
  return obj;
}

// Bounded, no-follow read of a regular file: null when absent; refuses (`code`) a symlink, a non-regular file or more
// than max bytes.
function readRegularNoFollow(path, max, code) {
  let st;
  try { st = lstatSync(path); } catch (e) { if (e && e.code === "ENOENT") return null; fail(code, e && e.message); }
  if (st.isSymbolicLink() || !st.isFile()) fail(code, `${path}: a symlink or not a regular file`);
  let fd;
  try { fd = openSync(path, FS.O_RDONLY | (FS.O_NOFOLLOW ?? 0)); } catch (e) { fail(code, e && e.message); }
  try {
    if (!fstatSync(fd).isFile()) fail(code, `${path}: not a regular file`);
    const buf = Buffer.alloc(max + 1);
    let n = 0, r;
    while (n <= max && (r = readSync(fd, buf, n, max + 1 - n, null)) > 0) n += r;
    if (n > max) fail(code, `${path}: larger than ${max} bytes`);
    return buf.subarray(0, n).toString("utf8");
  } finally { closeSync(fd); }
}

function readFloorMarker(root) {
  const text = readRegularNoFollow(join(root, FLOOR_MARKER_REL), PROJECTION_MAX_BYTES, "wasm-floor-marker-invalid");
  if (text === null) return false;
  let m; try { m = JSON.parse(text); } catch (e) { fail("wasm-floor-marker-invalid", e.message); }
  if (!m || typeof m !== "object" || Array.isArray(m) || typeof m.seen_on !== "boolean"
      || Object.keys(m).some((k) => !["seen_on", "note"].includes(k)) || (m.note !== undefined && typeof m.note !== "string"))
    fail("wasm-floor-marker-invalid", `must be {"seen_on": true|false, "note"?: string}`);
  return m.seen_on;
}

// -> null (no projection) | the validated record. Throws WasmSwitchError (refuse every run) on anything irregular.
export function readProjection(root = REPO_ROOT) {
  const dir = join(root, ".agentteams");
  try { const st = lstatSync(dir); if (st.isSymbolicLink() || !st.isDirectory()) fail("wasm-projection-unreadable", ".agentteams is a symlink or not a directory"); }
  catch (e) { if (e instanceof WasmSwitchError) throw e; if (!(e && e.code === "ENOENT")) fail("wasm-projection-unreadable", e && e.message); }
  const text = readRegularNoFollow(join(root, PROJECTION_REL), PROJECTION_MAX_BYTES, "wasm-projection-unreadable");
  if (text === null) {
    if (readFloorMarker(root)) fail("wasm-floor-deleted", `restore ${PROJECTION_REL} with agentteams; the marker is ${FLOOR_MARKER_REL}`);
    return null;
  }
  let obj; try { obj = JSON.parse(text); } catch (e) { fail("wasm-projection-unreadable", e.message); }
  return validateProjection(obj);
}

// ---- the mode ----------------------------------------------------------------------------------------------------------
// -> { mode, source, projected, lowered }. `lowered` = argv off against a projected on: the caller must then call
// verifyRelaxation(), which refuses today. Throws WasmSwitchError on a refusal.
//   cli: the argv --wasm value (or null); cliSource: "cli" | "manifest" (--wasm-source); manifest: a wave manifest's
//   "wasm" (or undefined); env: process.env-like; projection: the readProjection() result (pass it in; null = none).
export function resolveWasmMode({ cli = null, cliSource = "cli", manifest, env = process.env, projection = null } = {}) {
  if (cli !== null && !WASM_CLI_VALUES.includes(cli)) fail("wasm-value-invalid", `--wasm ${JSON.stringify(cli)}`);
  if (!WASM_SOURCES.includes(cliSource)) fail("wasm-value-invalid", `--wasm-source ${JSON.stringify(cliSource)}`);
  if (manifest !== undefined && !WASM_MANIFEST_VALUES.includes(manifest)) fail("wasm-value-invalid", `manifest wasm ${JSON.stringify(manifest)}`);
  const envRaw = env && Object.hasOwn(env, WASM_ENV) ? env[WASM_ENV] : undefined;
  if (envRaw !== undefined && !WASM_ENV_VALUES.includes(envRaw)) fail("wasm-value-invalid", `${WASM_ENV}=${JSON.stringify(envRaw)}`);
  const projected = projection ? projection.model_substrate_wasm : null;
  let mode, source;
  if (cli !== null) { mode = cli; source = cliSource; }
  else if (manifest !== undefined) { mode = manifest; source = "manifest"; }
  else if (envRaw !== undefined) { mode = envRaw; source = "env"; }
  else if (projected !== null) { mode = projected; source = "agentteams"; }
  else { mode = "unset"; source = "default"; }
  if (mode === "mixed" && source !== "manifest") fail("wasm-mixed-not-manifest", `from ${source}`);
  let lowered = false;
  if (projected === "on" && mode === "off") {
    if (source !== "cli") fail("wasm-floor-not-lowerable", `a ${source} off against the projected on`);
    lowered = true;
  }
  return { mode, source, projected, lowered };
}

// ---- the relaxation (Q3): NOT YET AVAILABLE ----------------------------------------------------------------------------
// Always refuses and spawns nothing (@security, CONDITIONAL PASS on 134f7ee8). TODO(C2, C3, C4, C7; header LOWERING):
// spend a one-shot decision in the top-level process (authorize consume=True) and have children verify the spent id
// key_id@sig16 (C2); run scripts/verify_wasm_relaxation.py only under ROOT/.venv/bin/python, no PATH fallback, with its
// agentteams provenance checked against toolchain.lock (C3); refuse on an unretracted HALT in the root references/,
// .github/agents and .claude/agents logs (C4); and test against the real pinned gate (C7).
export function verifyRelaxation(_root = REPO_ROOT) {
  return { ok: false, code: "wasm-relaxation-unavailable" };
}

// ---- substrates under a mode -------------------------------------------------------------------------------------------
export const SUBSTRATE_LANGS = Object.freeze([...new Set(Object.values(SUBSTRATES).map((s) => s.lang))]);
const isLangOnly = (key) => typeof key === "string" && SUBSTRATE_LANGS.includes(key) && !Object.hasOwn(SUBSTRATES, key);

// The `runner` field paid_cell.mjs stamps on a row, and the runner part of paid_schelling's resume key and launch_wave's
// cell key: wasm-cmd the --runner (default node), wasm-inguest its spec's runner, otherwise none (null). ONE definition.
export const rowRunner = (kind, spec, runner) => kind === "wasm-cmd" ? (runner ?? "node") : kind === "wasm-inguest" ? spec.runner : null;
// The runner a key actually runs on (the wasm_runner stamp): rowRunner, plus node-jco for the actuator worlds.
export const runnerFor = (kind, spec, runner) => kind === "wasm-actuator" ? "node-jco" : rowRunner(kind, spec, runner);
// --wasm-unenforced given but no resolved arm needs it: refuse (paid_cell and paid_schelling share this check).
export function assertAckUsed(given, resolved) {
  if (given && !resolved.some((r) => r && r.ack)) fail("wasm-unenforced-unused");
}

// -> { key, kind, runner, enforced, ack } for `key` under `mode`, or throws WasmSwitchError (refuse).
//   runner: the requested wasm-cmd runner (or null = the default); ack: --wasm-unenforced / wasm_unenforced_ack;
//   source: the mode's source (a projected "off" is a default, not a choice); root: where certification reports live.
// Unknown keys are returned with kind null (the caller's existing "unknown substrate" handling applies).
export function resolveWasmSubstrate(key, { mode, source = "cli", runner = null, ack = false, root = REPO_ROOT } = {}) {
  if (isLangOnly(key)) {
    if (mode === "on") {
      const k = `${key}-wasm-cmd`;
      if (!Object.hasOwn(SUBSTRATES, k)) fail("wasm-lang-no-cmd-build", key);
      key = k;
    } else if (mode === "off") {
      const k = `${key}-native`;
      if (!Object.hasOwn(SUBSTRATES, k)) fail("wasm-lang-no-native", key);
      key = k;
    } else if (mode === "mixed") fail("wasm-lang-ambiguous", key);
    else return { key, kind: null, runner: null, enforced: false, ack: false };   // unset: unknown, exactly as before
  }
  if (!Object.hasOwn(SUBSTRATES, key) && !Object.hasOwn(SUBSTRATE_ALIASES, key))
    return { key, kind: null, runner: null, enforced: false, ack: false };
  const canonical = Object.hasOwn(SUBSTRATES, key) ? key : SUBSTRATE_ALIASES[key];
  const spec = SUBSTRATES[canonical], kind = spec.kind;
  const wasmKind = kind !== "native";
  if (mode === "on" || mode === "mixed") {
    if (kind === "native" && mode === "on") fail("wasm-native-under-on", key);
    if (kind === "wasm-cmd") {
      if (runner !== null && runner !== "wasmtime") fail("wasm-runner-not-enforcing", `${key} --runner ${runner}`);
      runner = "wasmtime";
      const cert = spec.certification && spec.certification.wasmtime;
      if (!cert || !existsSync(join(root, cert))) fail("wasm-cert-missing", `${key}: ${cert || "none named"}`);
      return { key, kind, runner, enforced: true, ack: false };
    }
    if (wasmKind) {
      if (!ack) fail("wasm-unenforced-needs-ack", `${key} (${kind})`);
      return { key, kind, runner: runnerFor(kind, spec, runner), enforced: false, ack: true };
    }
    return { key, kind, runner: null, enforced: false, ack: false };   // native under mixed
  }
  if (mode === "off" && wasmKind && source !== "agentteams") fail("wasm-off-explicit-wasm-key", `${key} (${kind})`);
  const r = runnerFor(kind, spec, runner);
  return { key, kind, runner: r, enforced: kind === "wasm-cmd" && r === "wasmtime", ack: false };
}

// ---- mixed: bound to a committed manifest that declares it (Q1, C5) ----------------------------------------------------
// `path` (as given; resolved against `root`) must be a regular file inside the repository, git-tracked, with no unstaged
// or staged change; the manifest must declare "wasm": "mixed", list `key` in one of its substrate_sets, and set
// "wasm_unenforced_ack": true when `ack` is used. -> the repository-relative path. Throws WasmSwitchError otherwise.
export const WAVE_MANIFEST_MAX_BYTES = 1 << 20;
// GIT_LITERAL_PATHSPECS: the path is a literal file name, never a glob (a manifest named `waves/*.json` must not match
// a tracked `waves/lean.json`).
const git = (root, args) => spawnSync("git", args, { cwd: root, encoding: "utf8", timeout: 60000,
  env: { ...process.env, GIT_LITERAL_PATHSPECS: "1" } });
export function checkMixedManifest(path, key, { ack = false, root = REPO_ROOT } = {}) {
  if (typeof path !== "string" || !path) fail("wasm-manifest-missing");
  let realRoot, real;
  try { realRoot = realpathSync(root); real = realpathSync(resolve(root, path)); } catch (e) { fail("wasm-manifest-outside-repo", e && e.message); }
  const rel = relative(realRoot, real);
  if (!rel || rel.startsWith("..") || isAbsolute(rel) || rel.split(sep).includes("..")) fail("wasm-manifest-outside-repo", path);
  if (git(realRoot, ["ls-files", "--error-unmatch", "--", rel]).status !== 0) fail("wasm-manifest-untracked", rel);
  if (git(realRoot, ["diff", "--quiet", "--", rel]).status !== 0 || git(realRoot, ["diff", "--cached", "--quiet", "--", rel]).status !== 0)
    fail("wasm-manifest-dirty", rel);
  const text = readRegularNoFollow(real, WAVE_MANIFEST_MAX_BYTES, "wasm-manifest-invalid");
  if (text === null) fail("wasm-manifest-invalid", rel);
  let m; try { m = JSON.parse(text); } catch (e) { fail("wasm-manifest-invalid", e.message); }
  if (!m || m.schema !== "baseagent-battery-wave/v1") fail("wasm-manifest-invalid", rel);
  if (m.wasm !== "mixed") fail("wasm-manifest-not-mixed", rel);
  if (!Object.values(m.substrate_sets || {}).some((set) => Array.isArray(set) && set.includes(key))) fail("wasm-manifest-unlisted", `${rel}: ${key}`);
  if (ack && m.wasm_unenforced_ack !== true) fail("wasm-manifest-no-ack", rel);
  return rel.split(sep).join("/");
}

// The row stamps (appended after every existing field). `res` is resolveWasmSubstrate's result (or null for a refusal).
export function wasmStamps(modeRes, res, relaxation = null) {
  const base = { wasm_sandbox: modeRes ? modeRes.mode : "unset", wasm_sandbox_source: modeRes ? modeRes.source : "default" };
  if (!res) return base;
  return { ...base, wasm_enforced: !!res.enforced, wasm_runner: res.kind === "native" || res.kind === null ? null : (res.runner ?? null),
    os_sandbox: "unverified", ...(res.ack ? { wasm_unenforced_ack: true } : {}),
    ...(relaxation ? { wasm_relaxation: { action: RELAXATION_ACTION, decision: relaxation.id } } : {}) };
}

// C1: free text bound for a row or manifest, with no absolute path: the repository root becomes ".", the home directory
// "~", the temp directory "<tmp>", and any other absolute path "<abs-path>".
export function sanitizeText(text, { root = REPO_ROOT, home = process.env.HOME || "", tmp = "" } = {}) {
  let t = String(text);
  for (const [from, to] of [[root, "."], [tmp, "<tmp>"], [home, "~"]].filter(([f]) => f && f.length > 1).sort((a, b) => b[0].length - a[0].length))
    t = t.split(from).join(to);
  return t.replace(/(^|[\s(\[{"'=:,])\/(?!\/)(?:[^\s"'(),\]}]+)/g, "$1<abs-path>");   // not a URL's "//"
}

// stderr line for a refusal: the fixed message plus the dynamic detail (C1: details never go into a row or manifest).
export const refusalDetailLine = (e) => `wasm switch: ${e.message}${e.detail ? ` [${e.detail}]` : ""}`;

// The whole switch for one process: read the projection, resolve the mode, and (Q3) refuse a lowering while it is
// unavailable. -> modeRes with `relaxation` (always null today). Throws WasmSwitchError on any refusal. `verify` is the
// lowering check (default verifyRelaxation, which refuses); `notify` prints the SANDBOX RELAXATION notice when allowed.
export function resolveWasmSwitch({ cli = null, cliSource = "cli", manifest, env = process.env, root = REPO_ROOT,
                                     verify = verifyRelaxation, notify = (m) => console.error(m) } = {}) {
  const projection = readProjection(root);
  const m = resolveWasmMode({ cli, cliSource, manifest, env, projection });
  let relaxation = null;
  if (m.lowered) {
    const v = verify(root);
    if (!v || v.ok !== true) fail("wasm-relaxation-unavailable", "argv --wasm off against the projected on");
    relaxation = { id: v.id };
    notify(RELAXATION_NOTICE(v.id));
  }
  return { ...m, relaxation };
}
