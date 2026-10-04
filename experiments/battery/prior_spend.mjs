// experiments/battery/prior_spend.mjs — the spend already recorded in a paid_schelling.mjs --out (battery-wave-launch
// step 1(a), 2026-10-02). One reader for paid_schelling.mjs (prior charges count toward --cap on resume) and
// launch_wave.mjs (the wave's shared cap across its pools). A library: no CLI, no side effects, no backend, no key.
//
// Counted, per LIVE row (a row with `stub_backend` is zero-spend and skipped):
//   actual   = cost                                   (reported spend of a finished cell)
//   charged  = charged_upper_bound + unsettled        (a killed/crashed cell's bound; attempted-but-failed calls)
// from <out>/runs.jsonl AND <out>.charges-fallback.jsonl (paid_schelling writes a row there only when its runs.jsonl
// append failed, so the two files do not overlap; if an operator copies fallback rows into runs.jsonl by hand, they
// are counted twice, which over-counts: the safe direction).
// A line that does not parse is counted in `unparsed` (its spend is unknown); callers decide how to treat it.
import { existsSync, readFileSync } from "node:fs";
import { resolve, join, dirname, relative, sep } from "node:path";
import { createHash } from "node:crypto";

const num = (v) => { const x = +v; return Number.isFinite(x) && x > 0 ? x : 0; };

export function readSpendFile(path) {
  return existsSync(path) ? tallySpendText(readFileSync(path, "utf8")) : tallySpendText("");
}

// The same per-row rule as readSpendFile, over text already in hand (a covered prefix, see the reconciliation below).
export function tallySpendText(text) {
  const t = { actual: 0, charged: 0, liveRows: 0, stubRows: 0, unparsed: 0 };
  for (const l of text.split(/\n/)) {
    if (!l.trim()) continue;
    let r;
    try { r = JSON.parse(l); } catch { t.unparsed++; continue; }
    if (!r || typeof r !== "object") { t.unparsed++; continue; }
    if (r.stub_backend) { t.stubRows++; continue; }
    t.liveRows++;
    t.actual += num(r.cost);
    t.charged += num(r.charged_upper_bound) + num(r.unsettled);
  }
  return t;
}

export const fallbackPathOf = (outDir) => `${resolve(outDir)}.charges-fallback.jsonl`;

// -> { runs, fallback, actual, charged, total, unparsed } for one --out directory.
export function priorSpend(outDir) {
  const runs = readSpendFile(resolve(outDir, "runs.jsonl"));
  const fallback = readSpendFile(fallbackPathOf(outDir));
  const actual = runs.actual + fallback.actual, charged = runs.charged + fallback.charged;
  return { runs, fallback, actual, charged, total: actual + charged, unparsed: runs.unparsed + fallback.unparsed };
}

export const fmtSpend = (p) => `actual $${p.actual.toFixed(4)} + charged upper bounds + unsettled $${p.charged.toFixed(4)} `
  + `= $${p.total.toFixed(4)} (runs.jsonl ${p.runs.liveRows} live row(s); charges-fallback ${p.fallback.liveRows} row(s)`
  + `${p.unparsed ? `; ${p.unparsed} UNPARSEABLE line(s): spend unknown` : ""})`;

// ---- wave-level spend reconciliation (2026-10-04; tmp/by-week/2026-W40/wave-spend-reconciliation.plan.md) -----------
// reconcile_spend.mjs may append records to <out_root>/spend-reconciliation.jsonl. A record replaces the recorded charges
// of a COVERED PREFIX of each pool's files (the first `*_bytes` bytes, which end on a newline) by ONE provider-observed
// upper bound `observed_usd` (OpenRouter usage_daily: ALL usage of the key that UTC day). Read rule (fail-safe):
//   - only the LATEST line of the file is considered; if it does not parse, has the wrong schema, carries `test_hook`
//     (written under reconcile_spend.mjs's offline test hooks), a non-finite/negative observed_usd, an observed_usd below
//     the covered rows' recorded actual, a covered pool outside the wave, or ANY covered prefix whose length/sha256/line count no longer
//     matches the bytes on disk, NO reconciliation applies and every recorded charge counts (the unreconciled total);
//   - otherwise: wave spend = observed_usd + the spend of every row AFTER the covered prefixes (the normal rule) + the
//     full spend of pools the record does not cover.
// The reconciliation is WAVE-level only. A pool's own prior (priorSpend) is never reduced by it: paid_schelling run on
// its own counts the full recorded figure (conservative), and launch_wave passes --cap = (pool's full prior) + (wave cap -
// reconciled wave total), so the pool's allowance is exactly the reconciled wave remainder.
// Ceiling: the record is operator-local and unsigned; the prefix hashes bind it to the rows it replaced, nothing binds
// observed_usd to the provider beyond the operator's run of reconcile_spend.mjs. The reader does NOT re-check that the
// covered rows were written on the record's UTC day (rows carry no timestamp): reconcile_spend.mjs enforced that at write
// time from file metadata only (live run manifests started/finished, each covered file's birthtime and mtime within that
// day); it cannot see rows copied into a file created that day from an earlier one.
export const RECON_FILE = "spend-reconciliation.jsonl";
export const RECON_SCHEMA = "baseagent-spend-reconciliation/v1";
export const sha256 = (buf) => createHash("sha256").update(buf).digest("hex");

// The newline-terminated prefix of one file: { bytes, lines, sha256, trailing (bytes after the last newline), text }.
export function filePrefix(path) {
  const buf = existsSync(path) ? readFileSync(path) : Buffer.alloc(0);
  const end = buf.lastIndexOf(0x0a) + 1;
  const pre = buf.subarray(0, end);
  const text = pre.toString("utf8");
  return { bytes: end, lines: text ? text.split("\n").length - 1 : 0, sha256: sha256(pre), trailing: buf.length - end, text };
}

// Re-read exactly the covered bytes of a file and check them against the record (len, line count, sha256).
function coveredText(path, bytes, lines, hash) {
  if (!(Number.isInteger(bytes) && bytes >= 0 && Number.isInteger(lines) && lines >= 0 && typeof hash === "string")) return { ok: false, why: "malformed cover" };
  const buf = existsSync(path) ? readFileSync(path) : Buffer.alloc(0);
  if (buf.length < bytes) return { ok: false, why: `${path} is shorter (${buf.length} B) than its covered prefix (${bytes} B)` };
  const pre = buf.subarray(0, bytes);
  if (sha256(pre) !== hash) return { ok: false, why: `${path}: covered prefix sha256 mismatch (rows edited?)` };
  const text = pre.toString("utf8");
  if (bytes && (pre[bytes - 1] !== 0x0a || text.split("\n").length - 1 !== lines)) return { ok: false, why: `${path}: covered prefix line count mismatch` };
  if (!bytes && lines) return { ok: false, why: `${path}: covered prefix line count mismatch` };
  return { ok: true, text, rest: buf.subarray(bytes).toString("utf8") };
}

// -> { status: "none"|"valid"|"invalid", why, record, path, pools: { <poolOut>: { covered, after } } }
// poolOuts: the wave's pool --out paths relative to outRoot (e.g. "main/schelling-contentless").
// The latest non-empty line of <root>/spend-reconciliation.jsonl -> { exists, record | null, why }.
export function readLatestRecord(root) {
  const path = join(resolve(root), RECON_FILE);
  if (!existsSync(path)) return { exists: false, path, record: null, why: "no reconciliation file" };
  const lines = readFileSync(path, "utf8").split("\n").filter((l) => l.trim());
  if (!lines.length) return { exists: true, path, record: null, why: "reconciliation file is empty" };
  try { return { exists: true, path, record: JSON.parse(lines[lines.length - 1]), why: null }; }
  catch { return { exists: true, path, record: null, why: "latest record does not parse" }; }
}

// acceptTestHook: in-process only, for reconcile_spend.mjs's own post-append check under its test hooks (never an env
// switch: launch_wave / paid_schelling always reject test_hook records).
export function loadReconciliation(outRoot, poolOuts, { acceptTestHook = false } = {}) {
  const L = readLatestRecord(outRoot), path = L.path;
  if (!L.exists) return { status: "none", why: L.why, path };
  const bad = (why, record = null) => ({ status: "invalid", why, path, record });
  if (!L.record) return bad(L.why);
  const rec = L.record;
  if (typeof rec !== "object" || rec.schema !== RECON_SCHEMA) return bad(`latest record schema ${JSON.stringify(rec && rec.schema)} (want ${RECON_SCHEMA})`, rec);
  if (rec.test_hook && !acceptTestHook) return bad("latest record was written under test hooks (test_hook)", rec);
  const X = rec.observed_usd;
  if (!(typeof X === "number" && Number.isFinite(X) && X >= 0)) return bad("observed_usd is not a finite number >= 0", rec);
  if (!rec.covers || typeof rec.covers !== "object" || !Object.keys(rec.covers).length) return bad("record covers no pool", rec);
  const wave = new Set(poolOuts);
  const pools = {};
  let coveredTotal = 0, coveredActual = 0;
  for (const [out, c] of Object.entries(rec.covers)) {
    if (!wave.has(out)) return bad(`record covers ${out}, which is not a pool of this wave`, rec);
    const dir = join(resolve(outRoot), out);
    const r = coveredText(join(dir, "runs.jsonl"), c && c.runs_bytes, c && c.runs_lines, c && c.runs_sha256);
    if (!r.ok) return bad(r.why, rec);
    const f = coveredText(fallbackPathOf(dir), c.fallback_bytes, c.fallback_lines, c.fallback_sha256);
    if (!f.ok) return bad(f.why, rec);
    const covered = { runs: tallySpendText(r.text), fallback: tallySpendText(f.text) };
    if (covered.runs.unparsed || covered.fallback.unparsed) return bad(`${out}: covered prefix holds unparseable line(s)`, rec);
    const after = { runs: tallySpendText(r.rest), fallback: tallySpendText(f.rest) };
    const sum = (o) => ({ actual: o.runs.actual + o.fallback.actual, charged: o.runs.charged + o.fallback.charged,
                          unparsed: o.runs.unparsed + o.fallback.unparsed });
    const cv = sum(covered), af = sum(after);
    pools[out] = { covered: { ...cv, total: cv.actual + cv.charged, runs_lines: c.runs_lines, fallback_lines: c.fallback_lines },
                   after: { ...af, total: af.actual + af.charged } };
    coveredTotal += cv.actual + cv.charged; coveredActual += cv.actual;
  }
  // Consistency with what reconcile_spend.mjs recorded (it refused X below the covered actual; re-checked here).
  if (Math.abs(coveredTotal - (+rec.replaced_usd || 0)) > 1e-6) return bad(`replaced_usd ${rec.replaced_usd} != the covered rows' $${coveredTotal.toFixed(6)}`, rec);
  if (X + 1e-12 < coveredActual) return bad(`observed_usd $${X} is below the covered rows' recorded actual $${coveredActual.toFixed(6)}`, rec);
  return { status: "valid", why: "every covered prefix matches", path, record: rec, pools, covered_total: coveredTotal, covered_actual: coveredActual };
}

// Wave spend over poolOuts (relative to outRoot) -> { total, unreconciled, unparsed, recon }.
export function waveSpend(outRoot, poolOuts) {
  let unreconciled = 0, unparsed = 0;
  const full = {};
  for (const out of poolOuts) { const s = priorSpend(join(resolve(outRoot), out)); full[out] = s; unreconciled += s.total; unparsed += s.unparsed; }
  const recon = loadReconciliation(outRoot, poolOuts);
  if (recon.status !== "valid") return { total: unreconciled, unreconciled, unparsed, recon };
  let total = recon.record.observed_usd, after = 0;
  for (const out of poolOuts) {
    const p = recon.pools[out];
    if (p) { total += p.after.total; after += p.after.total; } else total += full[out].total;
  }
  return { total, unreconciled, unparsed, recon, after_covered_usd: after };
}

// scope: a label for the counted total (paid_schelling passes "covered pools only": it sums the record's pools, not the wave's).
export function fmtRecon(w, { scope = "" } = {}) {
  const r = w.recon, sc = scope ? ` (${scope})` : "";
  if (r.status === "none") return "spend reconciliation: none (every recorded charge counts)";
  if (r.status === "invalid") return `spend reconciliation: IGNORED (${r.why}); fail-safe: every recorded charge counts ($${w.unreconciled.toFixed(4)}${sc})`;
  const rec = r.record, cov = Object.entries(r.pools).map(([o, p]) => `${o} runs ${p.covered.runs_lines} + fallback ${p.covered.fallback_lines} line(s)`).join("; ");
  return `spend reconciliation APPLIED (${rec.ts}, ${rec.utc_day}): observed $${rec.observed_usd.toFixed(4)} (${rec.source}; ${rec.scope_note}) `
    + `replaces $${r.covered_total.toFixed(4)} recorded for the covered rows [${cov}]; + $${(w.after_covered_usd ?? 0).toFixed(4)} after them`
    + ` -> counted $${w.total.toFixed(4)} (unreconciled $${w.unreconciled.toFixed(4)})${sc}`;
}

// For a single pool (paid_schelling): find a wave reconciliation in one of the two parent dirs of outDir whose latest
// record covers this pool. Informational only (the pool's own prior is never reduced; see above). Its waveSpend is over
// the record's COVERED pools only (a pool does not know its wave's pool list): print it with scope "covered pools only".
export function findWaveReconciliation(outDir) {
  const abs = resolve(outDir);
  let root = dirname(abs);
  for (let k = 0; k < 2; k++, root = dirname(root)) {
    if (!existsSync(join(root, RECON_FILE))) continue;
    const out = relative(root, abs).split(sep).join("/");
    const latest = readLatestRecord(root).record;
    const poolOuts = latest && latest.covers && typeof latest.covers === "object" ? Object.keys(latest.covers) : [out];
    if (!poolOuts.includes(out)) return { root, out, w: null, note: "a wave reconciliation exists but does not cover this pool" };
    return { root, out, w: waveSpend(root, poolOuts) };
  }
  return null;
}
