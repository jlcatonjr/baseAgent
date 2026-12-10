// test_failure_labels.mjs — P4: the JS port of the harness's failure labels (failure_labels.mjs), zero-spend.
//   1. every case of the shared fixture (experiments/harness/fixtures/failure_labels.json, a byte-identical copy of the
//      harness branch's file, which the Python labeller's tests run on) gives exactly its base and label;
//   2. base() agrees with the battery's strict parser (tests/parse_index_ref.mjs) on its own fixtures and edge cases:
//      a reply is labelled exactly when the battery rejects it;
//   3. rowDiagnostics(): reasoning_tokens absent unless reported (absent != 0), failure_label null for usable replies;
//   4. drift guard: the duplicated token rule strictToken() agrees with parseIndex() (no range limit) over the shared
//      fixture, the parser's fixtures and edge strings.
// Run: node experiments/battery/test_failure_labels.mjs
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { base, label, rowDiagnostics, atCap, strictToken, LABELS, MAX_INDEX } from "./failure_labels.mjs";
import { parseIndex } from "./tests/parse_index_ref.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
let pass = 0, fail = 0;
const ok = (c, m) => { if (c) pass++; else { fail++; console.log("  FAIL " + m); } };
const J = JSON.stringify;

// --- 1. the shared fixture -----------------------------------------------------------------------------------------
const FX_PATH = resolve(ROOT, "experiments", "harness", "fixtures", "failure_labels.json");
const raw = readFileSync(FX_PATH);
// The harness branch's copy (ac-harness-a12-v3 e8a0595); a change to either copy must be made to both.
ok(createHash("sha256").update(raw).digest("hex") === "d0a5814a65eb1e0d12e6c9820953985afff252cb96e15878b63b104fdb5c624e",
  "shared fixture is byte-identical to the harness branch's copy");
const FX = JSON.parse(raw.toString("utf8"));
const seen = new Set();
for (const [i, c] of FX.cases.entries()) {
  const got = label(c.reply, c.n, { meta: c.meta, maxTokens: c.max_tokens, grid: c.grid, maxIndex: c.max_index ?? MAX_INDEX });
  ok(got.base === c.base && got.label === c.label,
    `fixture[${i}] ${J(c.reply)} n=${c.n}: want ${c.base}/${c.label}, got ${got.base}/${got.label}`);
  ok(base(c.reply, c.n).reason === c.base, `fixture[${i}] base() ${J(c.reply)}`);
  if (c.label) seen.add(c.label);
}
ok(LABELS.every((l) => seen.has(l)), `fixture covers every label (missing: ${LABELS.filter((l) => !seen.has(l))})`);
ok(J(FX.precedence) === J(["reasoning_leak", "empty_at_cap|empty_other",
  "out_of_range_grid_price|out_of_range_ambiguous|out_of_range_other", "echoed_option_line", "index_with_punctuation",
  "marked_up_number", "visible_reasoning_cut|prose_complete", "other"]), "fixture precedence is the port's");

// --- 2. base() == the battery's strict parser ------------------------------------------------------------------------
const PI = JSON.parse(readFileSync(resolve(HERE, "tests", "parse_index.fixtures.json"), "utf8"));
const EDGE = ["", " ", "\n", "0", "-0", "00", "9".repeat(5000), "-" + "9".repeat(5000), "<think>x</think>3", "<think>x",
  "```\n3\n```", "3.0", "1e3", "+3", " 3 ", "3\n4", "٣", "x".repeat(20000), null, undefined, " 3 ", "**3**"];
const cases = [...PI.map((c) => [c.raw, c.n]), ...EDGE.flatMap((r) => [0, 1, 5, 12, 21].map((n) => [r, n]))];
for (const [r, n] of cases) {
  const p = parseIndex(r, n), b = base(r, n);
  ok((p === "") === (b.reason !== null) && (p === "" ? b.index === null : b.index === Number(p)),
    `base agrees with parseIndex on ${J(r)?.slice(0, 40)} n=${n}`);
  const l = label(r, n, { grid: { low: 10, high: 110, step: 5 } });
  ok((l.label === null) === (p !== "") && (l.label === null || LABELS.includes(l.label)), `label totality on ${J(r)?.slice(0, 40)}`);
}
ok(base("9".repeat(5000), 12).reason === "out_of_range" && label("9".repeat(5000), 12, { grid: [10, 15] }).label === "out_of_range_other",
  "a strict integer too long for int() is out_of_range / out_of_range_other");
ok(label("15", 12, { grid: [10, 15, 20] }).label === "out_of_range_ambiguous" && label("25", 12, { grid: [10, 25] }).label
  === "out_of_range_grid_price", "a list grid works");
ok(atCap({ finish_reason: "" , completion_tokens: 9 }, 8) === true && atCap(null, 8) === null
  && atCap({ completion_tokens: 3 }, null) === null, "atCap: empty finish_reason falls through; unknown is null");

// --- 3. rowDiagnostics -------------------------------------------------------------------------------------------------
{
  const d = rowDiagnostics({ finish_reason: "length", native_finish_reason: "max_tokens", reasoning_present: false }, "To maximize", 12);
  ok(J(Object.keys(d)) === J(["finish_reason", "native_finish_reason", "reasoning_present", "failure_label"]),
    `no reasoning_tokens key when unreported: ${J(Object.keys(d))}`);
  ok(d.failure_label === "visible_reasoning_cut" && d.finish_reason === "length" && d.native_finish_reason === "max_tokens",
    "rowDiagnostics labels an unusable reply");
  const z = rowDiagnostics({ finish_reason: "stop", reasoning_tokens: 0, reasoning_present: false }, "3", 12);
  ok(J(Object.keys(z)) === J(["finish_reason", "native_finish_reason", "reasoning_tokens", "reasoning_present", "failure_label"])
    && z.reasoning_tokens === 0 && z.failure_label === null && z.native_finish_reason === null,
    "a reported 0 is kept (absent != 0); usable reply -> failure_label null");
  const bad = rowDiagnostics({ reasoning_tokens: -1 }, "", 12);
  ok(!("reasoning_tokens" in bad) && bad.reasoning_present === null && bad.failure_label === "empty_other",
    "an invalid reasoning_tokens is omitted; no receipt boolean -> reasoning_present null");
  const none = rowDiagnostics(null, "", 12, { maxTokens: 8 });
  ok(none.finish_reason === null && none.failure_label === "empty_other", "no meta");
  const leak = rowDiagnostics({ reasoning_tokens: 300, finish_reason: "length" }, "", 12, { maxTokens: 2000 });
  ok(leak.reasoning_tokens === 300 && leak.failure_label === "reasoning_leak", "reasoning tokens -> reasoning_leak");
}

// --- 4. strictToken() cannot drift from parseIndex() ------------------------------------------------------------------
// parseIndex(r, 1e18) is the parser with the range check effectively lifted. Forward: whenever it accepts, strictToken
// finds the same token. Converse (where applicable): a strict token parseIndex can range-accept — non-negative (or
// "-0"), with a finite value below 1e18 — is accepted, as that value.
{
  const DRIFT = ["", " ", "\t", "3", " 3", "3 ", "03", "-0", "-3", "+3", "3.", "3.0", "1e3", "0x3", "3abc", "3 abc", "abc 3",
    "\u00a03", "3\u00a0", "\u20283", "٣", "３", "**3**", "`3`", "<think>a</think>3", "<thinking>a</thinking> 4", "<THINK>a</think>5",
    "<think>a", "<think>a</think><think>b</think>6", "```\n7\n```", "```json\n8\n```", "```9", "9```", "``` 10 ```",
    "999999999999999999", "1000000000000000000", "12345678901234567890", "9".repeat(400), "9".repeat(5000), "-" + "9".repeat(40),
    "3\n4", "3\r\n", "\n\n12\n", "x".repeat(1000), null, undefined, 3, 0];
  const pool = [...FX.cases.map((c) => c.reply), ...PI.map((c) => c.raw), ...EDGE, ...DRIFT];
  for (const r of pool) {
    const p = parseIndex(r, 1e18), t = strictToken(r);
    ok(p === "" || (t !== null && String(parseInt(t, 10)) === p), `strictToken finds parseIndex's token on ${J(r)?.slice(0, 40)}`);
    if (t !== null) {
      const v = parseInt(t, 10);
      const applicable = Number.isFinite(v) && v >= 0 && v < 1e18;
      ok(!applicable || p === String(v), `parseIndex accepts strictToken's in-range token on ${J(r)?.slice(0, 40)}`);
    }
  }
  ok(pool.length > 100, `drift pool size ${pool.length}`);
}

console.log(`\nFAILURE LABELS (P4 JS port): ${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
