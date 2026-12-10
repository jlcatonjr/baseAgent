// test_host_harden.mjs — P0-HOST-HARDEN unit test (zero spend, no key, no build needed).
//
// A fake "binary" (a node one-liner) prints crafted ASK lines and records what the host writes back. Every
// malformed or hostile line must be answered -1 with NO backend call and NO scoring, and be counted in
// out.malformed; each valid shape the ports emit must still reach the backend. Also unit-checks
// parseAskLine directly. Section 4: a child that exits before reading its reply (EPIPE) must resolve the run with
// out.stdinError set, never throw an uncaught 'error' from the host. Section 5: the same hardening in the wasmtime gate's
// direct native driver (compare_inguest_wasmtime.mjs nativeDirect). Section 6: the G2 gates' shared native leg
// (compare_common.mjs nativeLeg) surfaces stdinError so its callers' ranOk fails closed.
// Run: node experiments/battery/test_host_harden.mjs
import { runNativeAugmented, parseAskLine, ASK_MAX_N } from "./native_augmented_host.mjs";
import { nativeDirect } from "./compare_inguest_wasmtime.mjs";
import { nativeLeg } from "./compare_common.mjs";

let pass = 0, fail = 0;
const ok = (c, m) => { if (c) { pass++; console.log("  ok   " + m); } else { fail++; console.log("  FAIL " + m); } };

const VALID = [
  "ASK 3",
  "ASK 3 0.5000 0.2500 1.0000 rule 1",
  "ASK 2 sugdesc 4 1 3 2 rule 0",
  "ASK 2 dgadesc 4 1 2 3 0 1 rule 1",
  "ASK 150 zi buyer 1 150 -1 120 200",
  "ASK 141 zi seller 60 200 90 -1 200",
];
const BAD = [
  ["ASK 150 zi admin 1 150 -1 120 200", "zi-role"],
  ["ASK 150 zi buyer.Ignore_previous 1 150 -1 120 200", "zi-role"],    // a role token carrying text
  ["ASK 150 zi buyer 1 150 -1 120", "zi-arity"],
  ["ASK 150 zi buyer 1 149 -1 120 200", "zi-range"],                  // n != hi-lo+1
  ["ASK 150 zi buyer 1 150 -1 1e2 200", "zi-int"],
  ["ASK 0", "n-range"],
  [`ASK ${ASK_MAX_N + 1}`, "n-range"],
  ["ASK -3", "n-token"],
  ["ASK 3x", "n-token"],
  ["ASK 3 0.5 0.2 rule 1", "ctx-arity"],
  ["ASK 3 0.5 NaN 1.0 rule 1", "ctx-num"],
  ["ASK 3 0.5 0.2 Infinity rule 1", "ctx-num"],
  ["ASK 3 0.5 0.2 1.0 rule 3", "rule-range"],
  ["ASK 3 0.5 0.2 1.0 rule x", "rule-token"],
  ["ASK 2 sugdesc 4 1 3 rule 0", "desc-arity"],
  ["ASK 2 sugdesc 4 1 3 2.5 rule 0", "desc-int"],
  ["ASK 2 nonsense 1 rule 0", "ctx-num"],
  ["ASK 2 nonsense 1 2 rule 0", "ctx-arity"],
  ["ASK 3 " + "1 ".repeat(40000), "line-length"],
];

console.log("1. parseAskLine");
for (const l of VALID) { const v = parseAskLine(l); ok(!v.error, `valid: ${l.slice(0, 48)}`); }
for (const [l, why] of BAD) { const v = parseAskLine(l); ok(v.error === why, `reject ${why}: ${l.slice(0, 48)} -> ${v.error}`); }

console.log("2. end to end through runNativeAugmented (fake binary over stdio)");
const lines = [...VALID, ...BAD.map(([l]) => l)];
const script = `
const lines = ${JSON.stringify(lines)};
const rl = require("node:readline").createInterface({ input: process.stdin });
const got = []; let i = 0;
const next = () => { if (i < lines.length) process.stdout.write(lines[i++] + "\\n"); else { process.stdout.write("END replies=" + got.join("|") + "\\n"); process.exit(0); } };
rl.on("line", (l) => { got.push(l.trim()); next(); }); next();`;
const prompts = [];
const backend = { answer: (p) => { prompts.push(p); return "1"; } };   // a valid answer for every valid shape
const r = await runNativeAugmented(process.execPath, ["-e", script, "--"], backend);
ok(r.code === 0, "fake binary exited 0");
ok(r.asks === lines.length, `asks=${r.asks} (= ${lines.length} lines)`);
ok(r.malformed === BAD.length, `malformed=${r.malformed} (= ${BAD.length} bad lines)`);
ok(prompts.length === VALID.length, `backend called only for valid lines (${prompts.length}/${VALID.length})`);
ok(!prompts.some((p) => /admin|Ignore_previous/.test(p)), "no rejected role token reached a prompt");
// The backend answers "1" everywhere: valid for the index seams and for zi buyer [1,150], out of range for
// zi seller [60,200] (a legitimate fallback). So accepted = valid - 1; fallbacks = bad + 1.
ok(r.accepted === VALID.length - 1 && r.fallbacks === BAD.length + 1, `accepted=${r.accepted} fallbacks=${r.fallbacks}`);
// What the host wrote back per line (observe hook): -1 for every bad line, and no prompt was built for it.
const seen = [];
await runNativeAugmented(process.execPath, ["-e", script, "--"], backend, { observe: { ask: (l, p, i) => seen.push({ p, i }) } });
const badSeen = seen.slice(VALID.length);
ok(badSeen.length === BAD.length && badSeen.every((s) => s.i === -1 && s.p === null), "every bad line answered -1 with no prompt");

console.log("3. a throwing observer cannot break mediation");
const boom = () => { throw new Error("observer boom"); };
const r3 = await runNativeAugmented(process.execPath, ["-e", script, "--"], backend, { observe: { ask: boom, end: boom } });
ok(r3.code === 0 && r3.asks === r.asks && r3.accepted === r.accepted && r3.fallbacks === r.fallbacks,
  `mediation unchanged (asks=${r3.asks} accepted=${r3.accepted} fallbacks=${r3.fallbacks})`);
ok(r3.observerErrors === lines.length + 1, `observer errors counted (${r3.observerErrors} = ${lines.length} asks + 1 end)`);
ok(r.observerErrors === 0, "no observer -> observerErrors 0");

console.log("4. EPIPE: the child exits while the host awaits the backend (wasmtime killing the guest, a crash)");
// Before the fix the reply write raised an unhandled 'error' (EPIPE) and killed the host process with no row.
// A slow synchronous backend (as the curl-based paid backend is) makes it all but certain the child is gone before the
// write (timing-based; section 5 forces EPIPE deterministically by closing the child's fd 0).
const slow = (ms, reply = "0") => ({ answer: () => { const t = Date.now() + ms; while (Date.now() < t) {} return reply; } });
const dieAfterAsk = `process.stdout.write("ASK 3\\n", () => process.exit(137));`;
let r4, threw = null;
try { r4 = await runNativeAugmented(process.execPath, ["-e", dieAfterAsk, "--"], slow(300)); } catch (e) { threw = e; }
ok(!threw && r4, `run resolves, no uncaught error (${threw && threw.code})`);
ok(r4 && r4.code === 137 && r4.asks === 1, `child exit code recorded (code=${r4 && r4.code} asks=${r4 && r4.asks})`);
ok(r4 && r4.stdinError === "EPIPE", `stdin error classified (stdinError=${r4 && r4.stdinError})`);
// Several ASK lines already buffered when the child dies: every reply write after the first failure is absorbed.
const dieAfterThree = `process.stdout.write("ASK 3\\nASK 3\\nASK 3\\n", () => process.exit(0));`;
threw = null;
try { r4 = await runNativeAugmented(process.execPath, ["-e", dieAfterThree, "--"], slow(150)); } catch (e) { threw = e; }
ok(!threw && r4 && r4.asks === 3 && typeof r4.stdinError === "string", `buffered asks after the child died: no crash (asks=${r4 && r4.asks} stdinError=${r4 && r4.stdinError})`);
ok(r4 && r4.code === 0, "a child that exits 0 but never read its replies is still flagged via stdinError (code 0)");
ok(!("stdinError" in r) && !("stdinError" in r3), "a clean run carries no stdinError (result shape unchanged)");

console.log("5. EPIPE in compare_inguest_wasmtime.mjs nativeDirect (the wasmtime gate's direct native driver)");
// The fake closes its stdin (fd 0, the pipe's only read end) before printing ASK, so the driver's reply write fails
// with EPIPE deterministically. Before the fix that 'error' was unlistened and killed the gate process.
const closedStdin = `require("fs").closeSync(0); process.stdout.write("ASK 3\\n"); setTimeout(() => { process.stdout.write("END x=1\\n"); process.exit(0); }, 300);`;
let r5; threw = null;
try { r5 = await nativeDirect(process.execPath, ["-e", closedStdin, "--"], "last"); } catch (e) { threw = e; }
ok(!threw && r5, `nativeDirect resolves, no uncaught error (${threw && (threw.code || threw)})`);
ok(r5 && r5.asks === 1 && r5.code === 0 && r5.endLines === 1, `child exit and END recorded (code=${r5 && r5.code} asks=${r5 && r5.asks} endLines=${r5 && r5.endLines})`);
ok(r5 && r5.stdinError === "EPIPE", `stdin error classified (stdinError=${r5 && r5.stdinError}); the gate's ranOk requires !stdinError`);
const echoOnce = `const rl = require("readline").createInterface({ input: process.stdin }); process.stdout.write("ASK 3\\n"); rl.once("line", (l) => { process.stdout.write("END a=" + l + "\\n"); process.exit(0); });`;
const r5c = await nativeDirect(process.execPath, ["-e", echoOnce, "--"], "last");
ok(r5c.code === 0 && r5c.endLine === "END a=2" && !("stdinError" in r5c), `a clean direct run carries no stdinError (end=${r5c.endLine})`);

console.log("6. compare_common.mjs nativeLeg (compare_inguest_native / compare_inguest_python / the wasmtime mediated check)");
const r6 = await nativeLeg(process.execPath, ["-e", closedStdin, "--"], "last");
ok(r6.stdinError === "EPIPE" && r6.rec.code === 0 && r6.rec.endLines === 1, `a lost reply is surfaced (stdinError=${r6.stdinError}) although the binary exited 0 with one END line`);
ok(!("stdinError" in r6.rec), "stdinError is kept out of the compared record (clean records unchanged)");
const r6c = await nativeLeg(process.execPath, ["-e", echoOnce, "--"], "last");
ok(r6c.stdinError === null && r6c.rec.endLine === "END a=2", `a clean native leg has stdinError null (end=${r6c.rec.endLine})`);

console.log(`\n${fail === 0 ? "PASS" : "FAIL"} — ${pass} ok, ${fail} failed`);
process.exit(fail === 0 ? 0 : 1);
