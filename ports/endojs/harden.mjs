// harden.mjs — the SES-HARDENED entry (Endo.js managed-ocap layer).  *** OPERATOR-OOB ***
//
// ─────────────────────────────────────────────────────────────────────────────────────────────
//  STATUS: AUTHORED, NOT RUN IN-SESSION.  Running this needs a pinned `ses` (BASEAGENT_SES), which is blocked in
//  the live sandbox ($HOME/node_modules writes are denied). SES-on-StarlingMonkey is additionally
//  UNVERIFIED per doc 05 §F3 (the componentize-js / wasm-component packaging route). This file is the
//  DOCUMENTED SES layer; the validated path is ./run.mjs (plain node, no SES).
// ─────────────────────────────────────────────────────────────────────────────────────────────
//
// WHAT SES ADDS OVER THE PLAIN-NODE PATH (doc 05 §F2, doc 01 §2 honest-ceiling):
//   * `lockdown()` freezes ALL shared intrinsics/prototypes of the realm → no prototype pollution,
//     no monkey-patching Array/Object/Function out from under a capability. This is the runtime
//     boundary the plain-node path LACKS: there, POLA is closure capture + language discipline only.
//   * `harden(x)` (installed by lockdown) transitively freezes a capability object → a genuinely
//     tamper-proof ocap handle. On the plain-node path `maybeHarden` is the identity function, so a
//     capability's METHOD TABLE is still mutable even though its captured private state is not.
//   * Together they realize the doc-01 §2 claim "no ambient authority" as a RUNTIME guarantee for
//     the confined tier, not merely design intent — the augmentation (LLM) tier's requirement.
//
// WHY IT MUST RUN BEFORE THE CORE LOADS:
//   ES module imports are evaluated before any statement in this module body, so lockdown() cannot
//   sit "between" static imports. The correct SES pattern is: import 'ses' (installs lockdown/harden
//   as globals), call lockdown(), THEN dynamic-import the app so every core/model module evaluates
//   inside the already-locked realm and `maybeHarden` (core/harden.mjs) resolves to the REAL harden.
//
// PACKAGING NOTE (doc 05 §F3): to ship this as a wasm Component via componentize-js/StarlingMonkey,
// the SES no-eval path (`__syncModuleFunctor__`, precompiled modules) is the mandatory route if the
// engine forbids runtime eval — a prototype target, not a blocker (doc 05 §F3, F4). UNVERIFIED here.

// SES is loaded ONLY from an explicit, operator-vetted location: BASEAGENT_SES must be the absolute path to a pinned
// `ses` package directory (its package.json "main"/"exports" entry is imported). A bare `import "ses"` would resolve
// through every parent node_modules directory and could load an unvetted copy (CWE-427), so it is not used.
import { isAbsolute, join, resolve, sep } from "node:path";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

const SES_DIR = process.env.BASEAGENT_SES;
if (!SES_DIR || !isAbsolute(SES_DIR)) {
  console.error("[harden.mjs] refused: set BASEAGENT_SES to the absolute path of a pinned, vetted `ses` package.");
  process.exit(2);
}
const sesPkg = JSON.parse(readFileSync(join(SES_DIR, "package.json"), "utf8"));
const sesEntry = (sesPkg.exports && (sesPkg.exports["."]?.import || sesPkg.exports["."]?.default || sesPkg.exports["."]))
  || sesPkg.module || sesPkg.main || "index.js";
const sesFile = resolve(SES_DIR, typeof sesEntry === "string" ? sesEntry : "index.js");
if (!sesFile.startsWith(resolve(SES_DIR) + sep)) {                 // the entry must stay inside BASEAGENT_SES (CWE-22)
  console.error("[harden.mjs] refused: the ses package entry points outside BASEAGENT_SES.");
  process.exit(2);
}
await import(pathToFileURL(sesFile).href);
console.error(`[harden.mjs] SES ${sesPkg.version} from BASEAGENT_SES`);  // installs lockdown and harden

// Freeze the realm. Options mirror Endo's recommended defaults for a deterministic, tamed realm.
lockdown({
  // Keep errors legible in a dev/repro context; a production confinement build tightens these.
  errorTaming: "unsafe",
  stackFiltering: "verbose",
  overrideTaming: "severe",
});

// Now that the realm is locked and `harden` is live, load the app INSIDE the hardened realm.
// core/harden.mjs's `maybeHarden` will resolve to the real `harden`, so every capability minted by
// the core (endowment, RNG stream, locale view, census, sugar view, market handle) is hardened.
const { default: _run } = await import("./run.mjs").catch((err) => {
  console.error("[harden.mjs] failed to load app under SES — this entry is OPERATOR-OOB.", err);
  console.error("Run the validated plain-node path instead:  node ports/endojs/run.mjs");
  throw err;
});

// (run.mjs executes on import: it runs all three models, asserts emergent results, writes traces —
//  now with every capability hardened and every shared intrinsic frozen. Expected in-realm:
//  `sesActive()` → true, and any attempt to monkey-patch a prototype or reach an ambient global
//  from within a capability throws rather than silently succeeding.)
