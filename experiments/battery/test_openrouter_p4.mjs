// test_openrouter_p4.mjs — P4 (battery backend parity), zero-spend: no network, no real key.
//   1. chatBody, strictChatBody, callSeed and servedProvider are BYTE-IDENTICAL to their text at 2bb3a63;
//   2. reasoningPresent() matches augment/backends/openrouter.py `_reasoning_present` (expected values recorded from
//      the Python function at ac-harness-a12-v3 e8a0595) and chatReplyMeta() keeps "absent != 0";
//   3. old (2bb3a63) vs new module, each in a temp tree with a DUMMY .env and a fake `curl` on PATH: the same curl argv
//      and stdin (request bodies), the same answer() returns and the same ledger, for default and opt-in callers; the
//      metadata / strictProfile receipts keep every historical key, in order, and only APPEND the P4 fields. The
//      strict runs include a SEEDED profile (seed_policy call-identity-v1, a bound runSeed, a per-call callIdentity),
//      so the seeded answer() path (seed in the body; "no-call-identity" denial) is compared too.
// Needs a FULL (non-shallow) checkout containing 2bb3a63: section 1 and the old tree read the module via
// `git show 2bb3a63:...` (a shallow CI clone without that commit fails closed at the first step).
// Run: node experiments/battery/test_openrouter_p4.mjs
import { spawnSync } from "node:child_process";
import { mkdtempSync, mkdirSync, writeFileSync, readFileSync, copyFileSync, chmodSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { reasoningPresent, chatReplyMeta, callSeed } from "./openrouter_backend.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const REL = "experiments/battery/openrouter_backend.mjs";
const BASE_COMMIT = "2bb3a63";
let pass = 0, fail = 0;
const ok = (c, m) => { if (c) pass++; else { fail++; console.log("  FAIL " + m); } };
const J = JSON.stringify;

// --- 1. the four frozen functions ------------------------------------------------------------------------------------
const g = spawnSync("git", ["-C", ROOT, "show", `${BASE_COMMIT}:${REL}`], { encoding: "utf8" });
if (g.status !== 0) { console.log(`  FAIL git show ${BASE_COMMIT}:${REL}: ${g.stderr}`); process.exit(1); }
const OLD_SRC = g.stdout, NEW_SRC = readFileSync(resolve(ROOT, REL), "utf8");
// A function's text: from its `export function NAME(` line to the first following line that is exactly "}".
function fnText(src, name) {
  const lines = src.split("\n");
  const i = lines.findIndex((l) => l.startsWith(`export function ${name}(`));
  if (i < 0) return null;
  const j = lines.findIndex((l, k) => k > i && l === "}");
  return j < 0 ? null : lines.slice(i, j + 1).join("\n");
}
for (const name of ["chatBody", "strictChatBody", "callSeed", "servedProvider"]) {
  const a = fnText(OLD_SRC, name), b = fnText(NEW_SRC, name);
  ok(a !== null && a.length > 40 && a === b, `${name} is byte-identical to ${BASE_COMMIT}`);
}

// --- 2. reasoningPresent / chatReplyMeta -----------------------------------------------------------------------------
const RP = [
  [null, false], ["x", false], [[], false], [{}, false], [{ content: "3" }, false], [{ content: "<THINK>3" }, true],
  [{ content: "a<think" }, true], [{ reasoning: null }, false], [{ reasoning: "" }, false], [{ reasoning: [] }, false],
  [{ reasoning: {} }, false], [{ reasoning: "x" }, true], [{ reasoning: 0 }, true], [{ reasoning: false }, true],
  [{ reasoning: [null] }, true], [{ reasoning: { a: 1 } }, true], [{ reasoning_content: " " }, true],
  [{ reasoning_details: [] }, false], [{ reasoning_details: [{ type: "reasoning.encrypted" }] }, true],
  [{ reasoning_details: "enc" }, true], [{ content: [{ type: "text", text: "3" }] }, false],
  [{ content: [{ type: "Reasoning", text: "" }] }, true], [{ content: [{ type: "THINKING" }] }, true],
  [{ content: [{ type: "text", text: "<Think>x" }] }, true], [{ content: ["<think>", 3, null] }, false],
  [{ content: [{ type: 5, text: 7 }] }, false], [{ content: null, reasoning: true }, true],
];
for (const [m, want] of RP) ok(reasoningPresent(m) === want, `reasoningPresent(${J(m)}) === ${want} (Python parity)`);
{
  const full = chatReplyMeta({ choices: [{ finish_reason: "length", native_finish_reason: "MAX_TOKENS", message: { content: "" } }],
    usage: { completion_tokens_details: { reasoning_tokens: 0 } } });
  ok(J(full) === J({ finish_reason: "length", native_finish_reason: "MAX_TOKENS", reasoning_tokens: 0, reasoning_present: false }),
    `chatReplyMeta full: ${J(full)}`);
  for (const j of [{}, null, { choices: [] }, { choices: [null] }, { choices: [{ finish_reason: 3 }] },
                   { choices: [{ message: { content: "1" } }], usage: { completion_tokens_details: { reasoning_tokens: -1 } } },
                   { choices: [{}], usage: { completion_tokens_details: { reasoning_tokens: "5" } } },
                   { choices: [{}], usage: { completion_tokens_details: [5] } }, { usage: "x" }])
    ok(J(chatReplyMeta(j)) === J({ reasoning_present: false }), `chatReplyMeta omits unreported/invalid fields: ${J(j)}`);
}

// --- 3. old vs new module under a fake curl --------------------------------------------------------------------------
const DUMMY_KEY = "sk-or-v1-DUMMY-P4-TEST-KEY";
// Canned replies, chosen by the request's last message content (chat) or state prefix (jev).
const RESP = {
  plain: { id: "g1", model: "m", choices: [{ message: { content: "1" } }], usage: { prompt_tokens: 100, completion_tokens: 1, cost: 2e-6 },
           openrouter_metadata: { attempts: [{ provider: "DeepInfra", status: 200 }] } },
  cut: { id: "g2", model: "openai/gpt-5-nano", choices: [{ finish_reason: "length", native_finish_reason: "max_output_tokens",
           message: { content: "", reasoning: "weighing", reasoning_details: [{ type: "reasoning.summary" }] } }],
         usage: { prompt_tokens: 50, completion_tokens: 2000, cost: 8e-4, completion_tokens_details: { reasoning_tokens: 2000 } } },
  think: { id: "g3", model: "q", choices: [{ finish_reason: "stop", message: { content: "<think>a</think>7" } }],
           usage: { prompt_tokens: 10, completion_tokens: 5, completion_tokens_details: { reasoning_tokens: 0 } } },
  list: { id: "g4", model: "q", choices: [{ finish_reason: "stop", message: { content: [{ type: "thinking", text: "x" }] } }],
          usage: { prompt_tokens: 10, completion_tokens: 5 } },
  nousage: { id: "g5", model: "q", choices: [{ message: { content: "2" } }] },
  nochoice: { id: "g6", model: "q", usage: { prompt_tokens: 10, completion_tokens: 0 } },
  apierr: { error: { message: "boom" } },
};
const FAKE_CURL = `#!${process.execPath}
const fs = require("fs");
const argv = process.argv.slice(2);
const stdin = fs.readFileSync(0, "utf8");
fs.appendFileSync(process.env.FAKE_CURL_LOG, JSON.stringify({ argv, stdin }) + "\\n");
const body = JSON.parse(argv[argv.indexOf("-d") + 1]);
const RESP = ${J(RESP)};
const key = body.messages ? body.messages[body.messages.length - 1].content : String(body.state).split("\\n")[0];
const out = key in RESP ? RESP[key] : { id: "dec", model: "jev", provider: "TS", answers: { choice: { choice: "1", probabilities: { "0": 0.4, "1": 0.6 } } },
                                       usage: { input_tokens: 300, cost: 1e-5 } };
process.stdout.write(JSON.stringify(out));
`;
const DRIVER = `
import * as B from "./experiments/battery/openrouter_backend.mjs";
const out = [];
const llama = B.BATTERY_MODELS.find((m) => m.key === "llama-3.1-8b");
const nano = B.BATTERY_MODELS.find((m) => m.key === "gpt-5-nano");
const jev = B.BATTERY_MODELS.find((m) => m.jev);
const strict = { slug: nano.slug, provider: "openai", max_tokens: 2000, temperature: null, reasoning: { effort: "low" } };
const seeded = { ...strict, seed_policy: { rule: "call-identity-v1" } };
const KEYS = ${J(Object.keys(RESP))};
// Seeded call identities: integer and string agent ids, distinct (period, callNumber); the last key has NO identity
// (denied "no-call-identity", never reaches curl).
const SEEDED_ID = (k, i) => (i === KEYS.length - 1 ? null : { agentId: i % 2 ? "agent-" + i : i, period: i >> 1, callNumber: i });
const CONFIGS = [["default", llama, {}], ["default-nano", nano, {}], ["metadata", llama, { metadata: true }],
  ["pinned", llama, { provider: "deepinfra/fp8", temperature: null, metadata: true }], ["strict", nano, { strictProfile: strict }],
  ["strict-seeded", nano, { strictProfile: seeded, runSeed: 20261002 }, null, SEEDED_ID],
  ["strict-seeded-str", nano, { strictProfile: seeded, runSeed: "run-p4" }, null, SEEDED_ID],
  ["bounded", llama, { metadata: true }, { maxReserveUSD: 1e-3 }]];
for (const [name, m, opts, lopts, idf] of CONFIGS) {
  const L = B.makeLedger(lopts || {});
  const be = B.makeBackend(m, L, opts);
  const answers = KEYS.map((k, i) => (idf ? be.answer(k, idf(k, i)) : be.answer(k)));
  out.push({ name, answers, ledger: { spent: L.spent, calls: L.calls, denied: L.denied, deniedKind: L.deniedKind, unsettled: L.unsettled,
             unpriced: L.unpriced, ptoks: L.ptoks, ctoks: L.ctoks }, receipts: L.receipts });
}
for (const md of [false, true]) {
  const L = B.makeLedger();
  const a = B.makeBackend(jev, L, { metadata: md }).answer("jev-state\\n0: a\\n1: b");
  out.push({ name: "jev-" + md, answers: [a], ledger: { spent: L.spent, calls: L.calls, unsettled: L.unsettled }, receipts: L.receipts });
}
console.log(JSON.stringify(out));
`;
function runTree(src) {
  const tmp = mkdtempSync(join(tmpdir(), "p4-or-"));
  try {
    const tree = join(tmp, "tree"), bin = join(tmp, "bin"), log = join(tmp, "curl.log");
    mkdirSync(join(tree, "experiments", "battery"), { recursive: true }); mkdirSync(bin);
    writeFileSync(join(tree, REL), src);
    writeFileSync(join(tree, ".env"), `OPENROUTER_API_KEY=${DUMMY_KEY}\n`);
    writeFileSync(join(tree, "driver.mjs"), DRIVER);
    writeFileSync(join(bin, "curl"), FAKE_CURL); chmodSync(join(bin, "curl"), 0o755);
    writeFileSync(log, "");
    const r = spawnSync(process.execPath, ["driver.mjs"], { cwd: tree, encoding: "utf8", timeout: 120000,
      env: { PATH: `${bin}:/usr/bin:/bin`, FAKE_CURL_LOG: log, HOME: tmp } });
    if (r.status !== 0) throw new Error(`driver failed: ${r.stderr}`);
    return { out: JSON.parse(r.stdout), calls: readFileSync(log, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l)) };
  } finally { rmSync(tmp, { recursive: true, force: true }); }
}
const OLD = runTree(OLD_SRC), NEW = runTree(NEW_SRC);
ok(OLD.calls.length > 30 && J(OLD.calls) === J(NEW.calls), `identical curl argv + stdin (${NEW.calls.length} calls)`);
ok(NEW.calls.every((c) => !c.argv.some((a) => a.includes(DUMMY_KEY))), "key never on argv");
const P4_KEYS = ["finish_reason", "native_finish_reason", "reasoning_tokens", "reasoning_present"];
for (let i = 0; i < OLD.out.length; i++) {
  const o = OLD.out[i], n = NEW.out[i];
  ok(o.name === n.name && J(o.answers) === J(n.answers), `${o.name}: answer() returns unchanged ${J(n.answers)}`);
  ok(J(o.ledger) === J(n.ledger), `${o.name}: ledger unchanged`);
  ok(o.receipts.length === n.receipts.length, `${o.name}: receipt count unchanged`);
  o.receipts.forEach((ro, k) => {
    const rn = n.receipts[k], ko = Object.keys(ro), kn = Object.keys(rn);
    ok(J(kn.slice(0, ko.length)) === J(ko) && ko.every((x) => J(ro[x]) === J(rn[x])), `${o.name}[${k}]: historical receipt keys/values, in order`);
    const added = kn.slice(ko.length);
    ok(o.name.startsWith("jev") ? added.length === 0 : (added.every((x) => P4_KEYS.includes(x)) && added.includes("reasoning_present")),
      `${o.name}[${k}]: only P4 fields appended (${J(added)})`);
  });
}
// The P4 values on the metadata path.
{
  const strict = NEW.out.find((x) => x.name === "strict").receipts;
  const cut = strict.find((r) => r.generation_id === "g2"), think = strict.find((r) => r.generation_id === "g3"),
    list = strict.find((r) => r.generation_id === "g4"), plain = strict.find((r) => r.generation_id === "g1");
  ok(cut.finish_reason === "length" && cut.native_finish_reason === "max_output_tokens" && cut.reasoning_tokens === 2000
     && cut.reasoning_present === true, `strict: cut-at-cap reasoning reply ${J(cut)}`);
  ok(think.reasoning_tokens === 0 && think.reasoning_present === true && !("native_finish_reason" in think), "strict: <think> reply, reported 0 kept");
  ok(!("reasoning_tokens" in list) && list.reasoning_present === true, "strict: list content with a thinking part; reasoning_tokens absent");
  ok(!("finish_reason" in plain) && !("reasoning_tokens" in plain) && plain.reasoning_present === false, "strict: unreported fields absent");
  ok(NEW.out.find((x) => x.name === "default").receipts.length === 0, "default caller: no receipts");
}
// The seeded path was really exercised: every seeded body carries the call's seed (callSeed of the bound identity, as
// recomputed here from the module under test), and the identity-less call was denied before curl.
{
  const ids = Object.keys(RESP).map((k, i, a) => (i === a.length - 1 ? null
    : { agentId: i % 2 ? "agent-" + i : i, period: i >> 1, callNumber: i }));
  const seededBodies = NEW.calls.map((c) => JSON.parse(c.argv[c.argv.indexOf("-d") + 1])).filter((b) => "seed" in b);
  ok(seededBodies.length === 2 * (ids.length - 1), `seeded bodies sent: ${seededBodies.length}`);
  const want = [20261002, "run-p4"].flatMap((rs) => ids.filter(Boolean).map((c) => callSeed(rs, c.agentId, c.period, c.callNumber)));
  ok(J(seededBodies.map((b) => b.seed)) === J(want), "seeded bodies carry callSeed(runSeed, agentId, period, callNumber)");
  for (const nm of ["strict-seeded", "strict-seeded-str"]) {
    const o = NEW.out.find((x) => x.name === nm);
    ok(o.answers[o.answers.length - 1] === "" && o.ledger.denied >= 1 && o.ledger.deniedKind && "no-call-identity" in o.ledger.deniedKind,
      `${nm}: the identity-less call is denied no-call-identity (${J(o.ledger.deniedKind)})`);
    ok(o.receipts.length > 0 && o.receipts.every((r) => typeof r.reasoning_present === "boolean"),
      `${nm}: P4 receipts recorded on the seeded path (${o.receipts.length})`);
  }
}

console.log(`\nOPENROUTER P4 PARITY: ${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
