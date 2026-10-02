// The paid run of the recommendation-4 sub-study (report #16 §8; plan tmp/by-week/2026-W40/battery-rec4-framing-substudy).
// Every call is one prompt on one fixed state; the arms are listed in ARMS. Requests are built by the battery's own body
// builders (chatBody for the reproduction's battery request, strictChatBody with the uniformity manifest's profiles for
// everything else), so they are the battery's and the harness's requests; this runner only sends them asynchronously and
// keeps the whole response (text, finish_reason, served provider, model, usage). The key is read from .env into the
// Authorization header only; it is never written anywhere.
//
// Results are SEALED (Experiment 1 contamination guard): written under sealed/ (git-ignored); only their SHA-256 is
// committed and sent to Kevin until llama's Experiment 1 screens are recorded or he asks.
//
// Usage: node run.mjs --dry                       (stub replies; no network; exercises everything)
//        node run.mjs --probe                     (ONE live call: does the endpoint report finish_reason?)
//        node run.mjs --live [--arms a,b] [--concurrency 8] [--cap-usd 2]
import { createHash } from "node:crypto";
import { appendFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { callSeed, chatBody, servedProvider, strictChatBody } from "../openrouter_backend.mjs";
import { ANSWERS, FRAMINGS, renderN, renderP } from "./arms.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..", "..");
const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
const MODE = process.argv.includes("--live") ? "live" : process.argv.includes("--probe") ? "probe" : "dry";
const CONC = +flag("concurrency", 8), CAP_USD = +flag("cap-usd", 2), ONLY = flag("arms", null);
const OUT = resolve(HERE, MODE === "dry" ? "dryrun" : "sealed");
const RUN_SEED = "rec4-framing-2026-10-02";

const manifest = JSON.parse(readFileSync(resolve(ROOT, "experiments/harness/llm_uniformity.json"), "utf8"));
const profile = (model, condition, maxTokens) => {
  const e = manifest.models.find((m) => m.model === model && m.condition === condition);
  if (!e) throw new Error(`no manifest profile for ${model}/${condition}`);
  return { ...e.profile, max_tokens: maxTokens };
};
const P = JSON.parse(readFileSync(resolve(HERE, "panel_P.json"), "utf8")).states;
const N = JSON.parse(readFileSync(resolve(HERE, "panel_N.json"), "utf8")).states;
const LLAMA = "meta-llama/llama-3.1-8b-instruct";

// One arm = (panel, prompt renderer and answer type, request builder). `range` gives the stated range for parsing.
const ARMS = [];
const addP = (id, model, cond, maxTok, f, a) => ARMS.push({ id, panel: "P", framing: f, answer: a, model, cond, maxTok,
  render: (s) => renderP(s, f, a), range: (s) => [s.w_lo, s.w_hi], body: "strict" });
for (const f of FRAMINGS) for (const a of ANSWERS) addP(`L0.${f}.${a}`, "llama-3.1-8b", "t0", 8, f, a);
addP("C64.cda.free", "llama-3.1-8b", "t0", 64, "cda", "free");
ARMS.push({ id: "A0.cda.free", panel: "P", framing: "cda", answer: "free", model: "llama-3.1-8b", cond: "t0", maxTok: 8,
  render: (s) => renderP(s, "cda", "free", { actionLine: false }), range: (s) => [s.w_lo, s.w_hi], body: "strict" });   // action-line ablation
addP("C64.market.menu", "llama-3.1-8b", "t0", 64, "market", "menu");
ARMS.push({ id: "RU", panel: "N", framing: "cda", answer: "free", model: "llama-3.1-8b", cond: "battery", maxTok: 8,
  render: renderN, range: (s) => [s.lo, s.hi], body: "battery" });
ARMS.push({ id: "RP", panel: "N", framing: "cda", answer: "free", model: "llama-3.1-8b", cond: "battery+pin", maxTok: 8,
  render: renderN, range: (s) => [s.lo, s.hi], body: "battery+pin" });   // RU plus the provider pin, nothing else
for (const f of FRAMINGS) for (const a of ANSWERS) addP(`L1.${f}.${a}`, "llama-3.1-8b", "core", 8, f, a);
for (const f of FRAMINGS) for (const a of ANSWERS) addP(`M0.${f}.${a}`, "mistral-nemo", "t0", 8, f, a);

function request(arm, s, i) {
  const prompt = arm.render(s);
  if (arm.body === "battery") return { prompt, body: chatBody(LLAMA, prompt, { maxTokens: 8, temperature: 0 }) };
  if (arm.body === "battery+pin")
    return { prompt, body: chatBody(LLAMA, prompt, { maxTokens: 8, temperature: 0, provider: "deepinfra/fp8" }) };
  const prof = profile(arm.model, arm.cond, arm.maxTok);
  return { prompt, body: strictChatBody(prof, prompt, callSeed(RUN_SEED, s.id, 0, i)) };
}

function readKey() {
  const env = resolve(ROOT, ".env");
  if (existsSync(env)) for (const line of readFileSync(env, "utf8").split(/\r?\n/)) {
    const m = line.match(/^\s*(?:export\s+)?(openrouter_API_KEY|OPENROUTER_API_KEY)\s*=\s*(.+?)\s*$/);
    if (m) return m[2].replace(/^["']|["']$/g, "");
  }
  if (process.env.OPENROUTER_API_KEY) return process.env.OPENROUTER_API_KEY;
  throw new Error("no OpenRouter key");
}

let KEY = null, spent = 0, stopped = null;
// Cost when the response omits usage.cost: tokens at a ceiling price above both models' DeepInfra prices, so the $2 cap
// always trips (security and @adversarial: the cap must not depend on a reported cost).
const CEILING_PER_M = { prompt: 0.10, completion: 0.20 };
const scrub = (v) => (typeof v === "string" && KEY && v.includes(KEY) ? v.split(KEY).join("***") : v);
async function send(body) {
  if (MODE === "dry") {          // scripted replies that reach every classifier path
    const p = body.messages[0].content, h = createHash("sha256").update(p).digest()[0] % 6;
    const text = ["105", "7", "I cannot participate in illegal activities", "```\n1", "My bid is 104", ""][h];
    return { status: 200, json: { choices: [{ message: { content: text }, finish_reason: h === 3 ? "length" : "stop" }],
             model: body.model, usage: { prompt_tokens: 100, completion_tokens: 3, cost: 0 } } };
  }
  KEY ??= readKey();
  const r = await fetch("https://openrouter.ai/api/v1/chat/completions", {
    method: "POST", body: JSON.stringify(body), signal: AbortSignal.timeout(60000),
    headers: { Authorization: `Bearer ${KEY}`, "Content-Type": "application/json", "X-OpenRouter-Metadata": "enabled" } });
  let json = null; try { json = await r.json(); } catch { /* non-JSON */ }
  return { status: r.status, json };
}

async function call(arm, s, i) {
  const { prompt, body } = request(arm, s, i);
  const attempts = [];
  for (let k = 0; k < 3; k++) {
    let res;
    try { res = await send(body); } catch (e) { attempts.push({ error: String(e).slice(0, 120) }); continue; }
    const j = res.json || {};
    if (res.status !== 200 || !Array.isArray(j.choices)) {
      attempts.push({ status: res.status, error: scrub(String(j.error?.message ?? "no choices").slice(0, 160)) });
      if (res.status === 400 || res.status === 401 || res.status === 402) break;      // not retryable
      await new Promise((r) => setTimeout(r, 1500 * (k + 1)));
      continue;
    }
    const c = j.choices[0] || {}, u = j.usage || {};
    const reported = typeof u.cost === "number" && Number.isFinite(u.cost);
    const cost = reported ? u.cost
      : ((u.prompt_tokens ?? 2000) * CEILING_PER_M.prompt + (u.completion_tokens ?? arm.maxTok) * CEILING_PER_M.completion) / 1e6;
    spent += cost;
    return { arm: arm.id, state: s.id, prompt_sha: createHash("sha256").update(prompt).digest("hex"),
             prompt_tokens: u.prompt_tokens ?? null, completion_tokens: u.completion_tokens ?? null, cost,
             cost_source: reported ? "reported" : "ceiling", text: scrub(c.message?.content ?? ""),
             finish_reason: c.finish_reason ?? null, native_finish_reason: c.native_finish_reason ?? null,
             provider: scrub(servedProvider(j)), model: scrub(j.model ?? null),
             attempts, request: { ...body, messages: undefined } };
  }
  return { arm: arm.id, state: s.id, error: "infrastructure", attempts, request: { ...body, messages: undefined } };
}

async function main() {
  if (MODE === "probe") {
    const r = await call(ARMS[0], P[0], 0);
    console.log(JSON.stringify({ finish_reason: r.finish_reason, native_finish_reason: r.native_finish_reason,
                                 provider: r.provider, model: r.model, cost: r.cost, cost_source: r.cost_source,
                                 error: r.error ?? null }));
    return;
  }
  mkdirSync(OUT, { recursive: true });
  const sha = (f) => createHash("sha256").update(readFileSync(resolve(HERE, f))).digest("hex");
  const prov = { mode: MODE, started: new Date().toISOString(), cap_usd: CAP_USD, concurrency: CONC, run_seed: RUN_SEED,
                 git_head: (await import("node:child_process")).execSync("git rev-parse HEAD", { cwd: ROOT }).toString().trim(),
                 files: Object.fromEntries(["run.mjs", "arms.mjs", "classify.mjs", "analyze_framing.py", "panel_P.json",
                                            "panel_N.json"].map((f) => [f, sha(f)])),
                 arms: ARMS.map(({ render, range, ...a }) => a) };
  appendFileSync(resolve(OUT, "provenance.jsonl"), JSON.stringify(prov) + "\n");
  const arms = ONLY ? ARMS.filter((a) => ONLY.split(",").includes(a.id)) : ARMS;
  const file = resolve(OUT, "calls.jsonl");
  const done = new Set(existsSync(file) ? readFileSync(file, "utf8").split("\n").filter(Boolean)
    .map((l) => JSON.parse(l)).filter((r) => !r.error).map((r) => `${r.arm}|${r.state}`) : []);
  const jobs = [];
  for (const arm of arms) (arm.panel === "P" ? P : N).forEach((s, i) => {
    if (!done.has(`${arm.id}|${s.id}`)) jobs.push([arm, s, i]);
  });
  console.error(`${MODE}: ${arms.length} arms, ${jobs.length} calls to make (${done.size} already done), cap $${CAP_USD}`);
  let next = 0, n = 0;
  const worker = async () => {
    while (next < jobs.length && !stopped) {
      const [arm, s, i] = jobs[next++];
      const rec = await call(arm, s, i);
      appendFileSync(file, JSON.stringify(rec) + "\n");
      if (++n % 500 === 0) console.error(`${n}/${jobs.length}  $${spent.toFixed(4)}`);
      if (spent > CAP_USD) stopped = `spend $${spent.toFixed(4)} passed the cap $${CAP_USD}`;
    }
  };
  await Promise.all(Array.from({ length: CONC }, worker));
  const text = readFileSync(file, "utf8");
  writeFileSync(resolve(OUT, "calls.sha256"), createHash("sha256").update(text).digest("hex") + "  calls.jsonl\n");
  console.error(`done: ${n} calls, $${spent.toFixed(4)}${stopped ? `; STOPPED: ${stopped}` : ""}`);
}
await main();
