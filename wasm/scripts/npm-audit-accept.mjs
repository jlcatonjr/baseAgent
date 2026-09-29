#!/usr/bin/env node
// npm-audit-accept.mjs — the @security C1 acceptance filter for 00-install-toolchain.sh.
//
// Reads `npm audit --json` output on STDIN. Exits 0 ONLY when every CRITICAL finding is one of the
// three accepted `decompress` advisories reached solely through decompress <- @bytecodealliance/weval
// (and the jco/componentize-js packages that inherit it through that chain). Anything else — another
// critical advisory, a critical package off the chain, decompress required by something other than
// weval, or the expected decompress finding being absent (the accepted set needs re-review) — exits 1.
// Non-critical findings are not considered here (the installer's audit gate is --audit-level=critical).
//
//   node wasm/scripts/npm-audit-accept.mjs < audit.json
//
// Accepted (2026-09-29, @security CONDITIONAL PASS C1): archive path traversal / arbitrary write in
// decompress, reachable only via weval's binary download, which runs only for AOT componentize
// (--aot / enableAot) — forbidden and guarded in build-endojs.sh (C2).
export const ACCEPTED = new Set([
  "GHSA-mp2f-45pm-3cg9",
  "GHSA-h39j-r5qq-r9mm",
  "GHSA-jwp9-9v96-94mx",
]);
export const CHAIN = new Set([
  "decompress",
  "@bytecodealliance/weval",
  "@bytecodealliance/componentize-js",
  "@bytecodealliance/jco",
]);

// Returns the list of reasons to refuse (empty list = accept).
export function refusals(audit) {
  const v = (audit && audit.vulnerabilities) || {};
  const bad = [];
  for (const [name, e] of Object.entries(v)) {
    if (e.severity !== "critical") continue;
    if (!CHAIN.has(name)) { bad.push(name + ": not on the accepted decompress<-weval chain"); continue; }
    for (const x of e.via || []) {
      if (typeof x === "string") { if (!CHAIN.has(x)) bad.push(name + " via " + x); continue; }
      const id = ((x.url || "").match(/GHSA-[a-z0-9-]+/) || [""])[0];
      if (name !== "decompress" || !ACCEPTED.has(id)) bad.push(name + ": advisory " + (id || x.title || "?") + " not accepted");
    }
    if (name === "decompress") {
      for (const eff of e.effects || []) if (eff !== "@bytecodealliance/weval") bad.push("decompress also required by " + eff);
    }
  }
  if (!v.decompress) bad.push("expected decompress finding absent - re-review the accepted set");
  return bad;
}

let s = "";
process.stdin.on("data", (d) => (s += d)).on("end", () => {
  let audit;
  try { audit = JSON.parse(s); } catch (err) {
    console.error("  audit-accept REFUSED:\n   - audit JSON unreadable: " + err.message);
    process.exit(1);
  }
  const bad = refusals(audit);
  if (bad.length) { console.error("  audit-accept REFUSED:\n   - " + bad.join("\n   - ")); process.exit(1); }
  console.error("  audit-accept: only the 3 accepted decompress advisories via @bytecodealliance/weval");
});
