// experiments/battery/substrate_keys.mjs — the battery's substrate key table (P0-NAMES, D8).
//
// Reader: whoever dispatches or aggregates battery cells (paid_cell.mjs, paid_schelling.mjs, the analysis scripts'
// Python mirrors in battery_significance.py). Plan: tmp/by-week/2026-W40/wasm-in-guest-models.plan.md, P0-NAMES row
// of wasm-in-guest-models.pairs.csv. A library: no CLI, no side effects, no backend.
//
// substrate_kind (stamped on every paid_cell.mjs result row):
//   native         a host-side process over the stdio ASK protocol (compiled ports, Julia, Endo.js, python-askline)
//   wasm-actuator  the report-#16 "WASM" cells: a jco-transpiled guest ACTUATES decisions made by ONE host-side JS
//                  world (wasm/demo/model-hosts.mjs) or the Julia scalar actuator (julia_wasm_host.mjs). These are a
//                  single-implementation control, not six languages (report 17 §8.2).
//   wasm-cmd       the port compiled to a wasm32-wasip1 COMMAND module on the unchanged stdio ASK protocol, run by
//                  wasi_cmd_runner.mjs (node:wasi; NOT a sandbox) or, with --runner wasmtime, the wasmtime CLI under
//                  the pinned grant/limits of wasmtime_cmd_runner.mjs.
//   wasm-inguest   the port compiled INTO a model-guest component (wit-model/baseagent-model.wit) driven by
//                  inguest_cell.mjs (typed decider.ask -> rebuildAskLine -> the shared mediateAskLine). Accuracy is
//                  guest-reported.
//
// Aliases: the six pre-P0-NAMES WASM keys are ONE-WAY aliases of their <lang>-wasm-actuator key. A row produced with
// an alias keeps the alias as `substrate` (historical rows keep their names; analysis scripts read both, see
// LEGACY_ANALYSIS_ID), so report #16 reproduces unchanged.
//
// Certification: every wasm-cmd / wasm-inguest entry names the G-STD comparison report that certified it (zero-spend
// stub backends; exact equality with the native leg). That report is the only basis for calling the substrate
// "the same model"; a rebuilt artifact needs a fresh report before paid use (P0-PAID-PLAN).

const DATA = "Projects/LLMWorkflowReliabilityABM/data";

export const SUBSTRATE_KINDS = ["native", "wasm-actuator", "wasm-cmd", "wasm-inguest"];

// old key -> canonical key (one-way)
export const SUBSTRATE_ALIASES = Object.freeze({
  "python-wasm": "python-wasm-actuator",
  "c-wasm": "c-wasm-actuator",
  "cpp-wasm": "cpp-wasm-actuator",
  "rust-wasm": "rust-wasm-actuator",
  "endojs-wasm": "endojs-wasm-actuator",
  "julia-wasm": "julia-wasm-actuator",
});
// canonical actuator key -> the legacy key paid_cell.mjs dispatches on (and the analysis id historical rows carry)
export const LEGACY_ANALYSIS_ID = Object.freeze(Object.fromEntries(Object.entries(SUBSTRATE_ALIASES).map(([o, n]) => [n, o])));

// Own-property lookups only: a prototype name (toString, constructor, __proto__, ...) is an unknown substrate.
export const canonicalSubstrate = (key) => (Object.hasOwn(SUBSTRATE_ALIASES, key) ? SUBSTRATE_ALIASES[key] : key);

const CMD_SEAMS = ["schelling", "sugarscape", "zi"];       // dga deferred (operator), cda is actuator-only

// wasm-cmd: dir holds <seam>.wasm; argsFrom = the NATIVE_AUGMENTED key whose per-seam args the module takes.
const cmd = (lang) => ({
  kind: "wasm-cmd", lang, dir: `wasm/wasm-artifacts/cmd/${lang}`, argsFrom: `${lang}-native`, seams: CMD_SEAMS,
  runners: ["node", "wasmtime"],
  certification: { node: `${DATA}/cmd-vs-native/${lang}.json`, wasmtime: `${DATA}/cmd-vs-native/${lang}-wasmtime.json` },
});
// wasm-inguest: dir/transpiled/<seam>/ (or dir/transpiled/model/ when singleComponent); buildLang = BUILD-INFO.json
// `lang` the artifact must carry (fail closed: a js build can never run as endojs-guest).
const inguest = (lang, dir, argsFrom, buildLang, report, extra = {}) => ({
  kind: "wasm-inguest", lang, dir, argsFrom, buildLang, seams: CMD_SEAMS, runner: "node-jco",
  certification: `${DATA}/inguest-vs-native/${report}.json`, ...extra,
});

export const SUBSTRATES = Object.freeze({
  // native (stdio ASK host or in-process python)
  "python-native": { kind: "native", lang: "python" },
  "python-askline": { kind: "native", lang: "python", certification: `${DATA}/python-askline/certification.json` },
  "c-native": { kind: "native", lang: "c" },
  "cpp-native": { kind: "native", lang: "cpp" },
  "rust-native": { kind: "native", lang: "rust" },
  "julia-native": { kind: "native", lang: "julia" },
  "endojs-native": { kind: "native", lang: "endojs" },
  // wasm-actuator (renamed; old keys are aliases)
  "python-wasm-actuator": { kind: "wasm-actuator", lang: "python" },
  "c-wasm-actuator": { kind: "wasm-actuator", lang: "c" },
  "cpp-wasm-actuator": { kind: "wasm-actuator", lang: "cpp" },
  "rust-wasm-actuator": { kind: "wasm-actuator", lang: "rust" },
  "endojs-wasm-actuator": { kind: "wasm-actuator", lang: "endojs" },
  "julia-wasm-actuator": { kind: "wasm-actuator", lang: "julia" },
  // wasm-cmd
  "c-wasm-cmd": cmd("c"),
  "cpp-wasm-cmd": cmd("cpp"),
  "rust-wasm-cmd": cmd("rust"),
  // wasm-inguest
  "c-wasm-inguest": inguest("c", "wasm/wasm-artifacts/inguest/c", "c-native", "c-inguest", "c"),
  "cpp-wasm-inguest": inguest("cpp", "wasm/wasm-artifacts/inguest/cpp", "cpp-native", "cpp-inguest", "cpp"),
  "rust-wasm-inguest": inguest("rust", "wasm/wasm-artifacts/inguest/rust", "rust-native", "rust-inguest", "rust"),
  "julia-wasm-inguest": inguest("julia", "wasm/wasm-artifacts/inguest/julia", "julia-native", "julia-inguest", "julia"),
  "python-wasm-inguest": inguest("python", "wasm/wasm-artifacts/inguest/python", "python-askline", "python-inguest", "python",
    { singleComponent: true, socketsDeny: true }),
  "js-guest": inguest("js", "wasm/wasm-artifacts/inguest/js", "endojs-native", "endojs-inguest-js", "js-guest"),
  "endojs-guest": inguest("endojs", "wasm/wasm-artifacts/inguest/endojs", "endojs-native", "endojs-inguest-endojs", "endojs-guest"),
});

// P0-RETIRE-JSWORLD (2026-10-02): the six wasm-actuator substrates (and their aliases) run ONE shared host-side JS
// world (report #17), so they leave the DEFAULT substrate set of future launches (paid_schelling.mjs with no
// --substrates). An explicit request still runs, with RETIRED_NOTE on stderr; the keys, aliases, LEGACY_ANALYSIS_ID
// and historical analysis are unchanged. Kept for historical comparison.
export const RETIRED_FROM_DEFAULT = Object.freeze(Object.keys(SUBSTRATES).filter((k) => SUBSTRATES[k].kind === "wasm-actuator"));
export const isRetiredFromDefault = (key) => RETIRED_FROM_DEFAULT.includes(canonicalSubstrate(key));
export const RETIRED_NOTE = (key) => `note: ${key} (${canonicalSubstrate(key)}) is retired from default runs (2026-10-02, `
  + `P0-RETIRE-JSWORLD): it runs the shared host-side JS world (report #17), a single-implementation control, not its `
  + `language. Kept for historical comparison; running it because it was requested explicitly.`;

// Accuracy labels (battery-wave-launch step 1(b), 2026-10-02; P0-SEC condition 7). Stamped on every paid_cell.mjs row
// (appended after the existing fields) and recorded in launch_wave.mjs's run manifest (gate G7), from ONE definition:
//   accuracy_source  WHO supplied the rule pick the accuracy is scored against:
//     host-computed   wasm-actuator: the host-side JS world computes the decision and its optimal set;
//     port-reported   native, wasm-cmd, python-askline: the port prints the rule pick on the ASK line (" rule <k>");
//     guest-reported  wasm-inguest (incl. js-guest, endojs-guest): the guest component supplies it over decider.ask.
//   The scoring itself is host-side in every case (wasm/demo/decision-accuracy.mjs); a port or guest that misreports
//   its rule pick moves the score. Under T0 the ports and guests are trusted code.
//   accuracy_basis   schelling: rule agreement, labelled provisional (the scoring rule is pending Kevin and John);
//                    other seams: the accuracy_kind ("rule" | "take", wasm/demo/decision-accuracy.mjs ACCURACY_KIND).
export const ACCURACY_SOURCE_BY_KIND = Object.freeze({
  "native": "port-reported", "wasm-cmd": "port-reported", "wasm-inguest": "guest-reported", "wasm-actuator": "host-computed",
});
export const SCHELLING_ACCURACY_BASIS = "rule-agreement (provisional; scoring rule pending Kevin/John)";
export const accuracySource = (kind) => (Object.hasOwn(ACCURACY_SOURCE_BY_KIND, kind ?? "") ? ACCURACY_SOURCE_BY_KIND[kind] : null);
export const accuracyBasis = (seam, accuracyKind) => (seam === "schelling" ? SCHELLING_ACCURACY_BASIS : (accuracyKind ?? null));

// -> { key, canonical, alias, kind, spec } for a CLI substrate key, or null when the key is unknown.
export function resolveSubstrate(key) {
  const canonical = canonicalSubstrate(key);
  if (!Object.hasOwn(SUBSTRATES, canonical)) return null;
  const spec = SUBSTRATES[canonical];
  return { key, canonical, alias: canonical !== key, kind: spec.kind, spec };
}

// The headline metric of a cell, from a driver's generic metrics/scalars dict (best-effort). cda: the mean per-period
// efficiency so far (null until a period completes). One definition for paid_cell.mjs (row `metric`) and
// test_substrate_dispatch.mjs (the certification report's metric), so the two cannot drift apart.
export const primaryMetric = (o) => !o ? null : ("mean_efficiency" in o) ? o.mean_efficiency
  : (o.segF ?? o.segregation ?? o.population ?? o.mean_price ?? o.ce_price ?? o.gini ?? Object.values(o)[0]);
