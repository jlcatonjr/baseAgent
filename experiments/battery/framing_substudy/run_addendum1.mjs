// Part 3 of pre-registration addendum 1: the two reproduction arms on Panel J (the shared JavaScript model's zi
// prompts). RU-J is the battery's exact request (chatBody, cap 8, T=0, provider not pinned); RP-J is the same plus the
// provider pin. 2 x 240 calls; results SEALED in sealed/addendum1/ (git-ignored), only their SHA-256 committed.
// Request building, sending, retries, cost fallback and key handling follow run.mjs, which is frozen and not
// importable (it runs on import); this file restates the parts these two arms need.
//
// Usage: node run_addendum1.mjs --dry | --live [--concurrency 8] [--cap-usd 0.5]
import { createHash } from "node:crypto";
import { appendFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { execSync } from "node:child_process";
import { chatBody, servedProvider } from "../openrouter_backend.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..", "..");
const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
const MODE = process.argv.includes("--live") ? "live" : "dry";
const CONC = +flag("concurrency", 8), CAP_USD = +flag("cap-usd", 0.5);
const OUT = resolve(HERE, MODE === "dry" ? "dryrun/addendum1" : "sealed/addendum1");
const LLAMA = "meta-llama/llama-3.1-8b-instruct";
const J = JSON.parse(readFileSync(resolve(HERE, "panel_J.json"), "utf8")).states;
const ARMS = [
  { id: "RU-J", body: (p) => chatBody(LLAMA, p, { maxTokens: 8, temperature: 0 }) },
  { id: "RP-J", body: (p) => chatBody(LLAMA, p, { maxTokens: 8, temperature: 0, provider: "deepinfra/fp8" }) },
];
const CEILING_PER_M = { prompt: 0.10, completion: 0.20 };   // as run.mjs: the cap trips even without a reported cost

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
const scrub = (v) => (typeof v === "string" && KEY && v.includes(KEY) ? v.split(KEY).join("***") : v);

async function send(body) {
  if (MODE === "dry") {
    const h = createHash("sha256").update(body.messages[0].content).digest()[0] % 4;
    const text = ["105", "I cannot participate in illegal activities", "I'll choose an ask price of ", ""][h];
    return { status: 200, json: { choices: [{ message: { content: text }, finish_reason: h === 2 ? "length" : "stop" }],
             model: body.model, usage: { prompt_tokens: 60, completion_tokens: 3, cost: 0 } } };
  }
  KEY ??= readKey();
  const r = await fetch("https://openrouter.ai/api/v1/chat/completions", {
    method: "POST", body: JSON.stringify(body), signal: AbortSignal.timeout(60000),
    headers: { Authorization: `Bearer ${KEY}`, "Content-Type": "application/json", "X-OpenRouter-Metadata": "enabled" } });
  let json = null; try { json = await r.json(); } catch { /* non-JSON */ }
  return { status: r.status, json };
}

async function call(arm, s) {
  const body = arm.body(s.prompt), attempts = [];
  for (let k = 0; k < 3; k++) {
    let res;
    try { res = await send(body); } catch (e) { attempts.push({ error: String(e).slice(0, 120) }); continue; }
    const j = res.json || {};
    if (res.status !== 200 || !Array.isArray(j.choices)) {
      attempts.push({ status: res.status, error: scrub(String(j.error?.message ?? "no choices").slice(0, 160)) });
      if ([400, 401, 402].includes(res.status)) break;
      await new Promise((r) => setTimeout(r, 1500 * (k + 1)));
      continue;
    }
    const c = j.choices[0] || {}, u = j.usage || {};
    const reported = typeof u.cost === "number" && Number.isFinite(u.cost);
    const cost = reported ? u.cost : ((u.prompt_tokens ?? 2000) * CEILING_PER_M.prompt + (u.completion_tokens ?? 8) * CEILING_PER_M.completion) / 1e6;
    spent += cost;
    return { arm: arm.id, state: s.id, prompt_sha: createHash("sha256").update(s.prompt).digest("hex"),
             prompt_tokens: u.prompt_tokens ?? null, completion_tokens: u.completion_tokens ?? null, cost,
             cost_source: reported ? "reported" : "ceiling", text: scrub(c.message?.content ?? ""),
             finish_reason: c.finish_reason ?? null, native_finish_reason: c.native_finish_reason ?? null,
             provider: scrub(servedProvider(j)), model: scrub(j.model ?? null), attempts, request: { ...body, messages: undefined } };
  }
  return { arm: arm.id, state: s.id, error: "infrastructure", attempts, request: { ...body, messages: undefined } };
}

mkdirSync(OUT, { recursive: true });
const sha = (f) => createHash("sha256").update(readFileSync(resolve(HERE, f))).digest("hex");
appendFileSync(resolve(OUT, "provenance.jsonl"), JSON.stringify({
  mode: MODE, started: new Date().toISOString(), cap_usd: CAP_USD, concurrency: CONC,
  git_head: execSync("git rev-parse HEAD", { cwd: ROOT }).toString().trim(),
  files: Object.fromEntries(["run_addendum1.mjs", "analyze_addendum1.py", "classify_addendum1.mjs", "arms.mjs", "panel_J.json",
                             "PREREGISTRATION-ADDENDUM-1.md", "build_panel_J.mjs", "analyze_framing.py",
                             "../openrouter_backend.mjs"].map((f) => [f, sha(f)])) }) + "\n");
const file = resolve(OUT, "calls.jsonl");
const done = new Set(existsSync(file) ? readFileSync(file, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l))
  .filter((r) => !r.error).map((r) => `${r.arm}|${r.state}`) : []);
const jobs = ARMS.flatMap((a) => J.filter((s) => !done.has(`${a.id}|${s.id}`)).map((s) => [a, s]));
console.error(`${MODE}: ${jobs.length} calls to make (${done.size} done), cap $${CAP_USD}`);
let next = 0;
await Promise.all(Array.from({ length: CONC }, async () => {
  while (next < jobs.length && !stopped) {
    const [arm, s] = jobs[next++];
    appendFileSync(file, JSON.stringify(await call(arm, s)) + "\n");
    if (spent > CAP_USD) stopped = `spend $${spent.toFixed(4)} passed the cap $${CAP_USD}`;
  }
}));
writeFileSync(resolve(OUT, "calls.sha256"), createHash("sha256").update(readFileSync(file)).digest("hex") + "  calls.jsonl\n");
console.error(`done: $${spent.toFixed(4)}${stopped ? `; STOPPED: ${stopped}` : ""}`);
