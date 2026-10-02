// experiments/battery/native_augmented_host.mjs — the Route-C AUGMENTED host driver (native-LLM seam).
//
// Spawns a native ABM binary in `--augmented` mode and MEDIATES each per-agent decision: for every
// "ASK <n>" the binary prints on stdout, the host asks an injected backend for an index in [0,n) and
// writes it back on the binary's stdin; an out-of-range / unparseable answer is sent as -1, and the
// binary FAILS CLOSED to its rule. Mediation is entirely host-side (the native binary never reaches a
// provider) — the native counterpart of wasm/demo/model-hosts.mjs's model-access seam. Zero-spend with a
// stub backend; the same driver runs a real ModelBackend for the paid battery.
//
// Protocol (see ports/c/core/ba_augmented.h):
//   binary -> host:  "ASK <n>"                     host -> binary: "<idx>\n"  (0<=idx<n, or -1 => rule)
//   binary -> host:  "END seg0=<f> segF=<f>"       (final metrics; other stdout is idle in this mode)
//   The rich-context and described ASK lines end with " rule <k>" (the rule's own pick). The host strips it
//   before building the prompt (the LLM never sees it) and uses it only to score accuracy
//   (wasm/demo/decision-accuracy.mjs). A binary built before the suffix existed simply scores no accuracy.
import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { existsSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { newAccuracy, scoreDecision } from "../../wasm/demo/decision-accuracy.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");

// A stub backend (ModelBackend: answer(prompt,opts)->string). "first" always picks index 0 (a legal move);
// "bad" is unparseable -> the binary fails closed to the rule (proves the fallback path).
export function makeStub(kind = "first") {
  const rec = { first: null, calls: 0 };
  const answer = (prompt) => {
    rec.calls++; if (rec.first == null) rec.first = prompt;
    if (kind === "bad") return "not-an-int";
    return "0";
  };
  return { backend: { answer }, rec };
}

// Shared prompt builder — IDENTICAL text to wasm/demo/model-hosts.mjs so the LLM sees the same decision
// regardless of substrate. `fracs` are the per-option same-kind fractions (option 0 = STAY). `mode`
// "rich" (default) lists each option with its pre-computed fraction; "minimal" gives only the count.
export function buildSchellingPrompt(n, fracs, mode = "rich") {
  if (mode === "minimal" || !fracs || !fracs.length) {
    return `Choose one of ${n} legal options; reply ONLY an integer index in [0,${n - 1}].`;
  }
  const opts = fracs.map((f, k) => k === 0 ? `0: STAY (fraction ${f.toFixed(2)})` : `${k}: move (fraction ${f.toFixed(2)})`);
  return "Pick the option with the highest same-kind fraction (pre-computed). Reply with ONLY the integer index.\n"
    + opts.join("\n");
}

// v1-strict UNIFIED index parser — identical rule across native/WASM/python hosts.
// Canonical reference + fixtures: experiments/battery/tests/parse_index_ref.mjs (24/24, JS==python).
// Strip a <think>/fence block; trim; accept only if the whole trimmed reply is a whole-token integer
// OR its first whitespace-delimited token is (/^-?\d+$/, NOT parseInt-prefix); range-check [0,n).
// Returns "" on reject (fail-closed — never a string carrying a stray digit) or "<idx>".
export function parseIndexStrict(raw, n) {
  if (raw == null) return "";
  let s = String(raw);
  if (s === "") return "";
  s = s.replace(/<think(?:ing)?>[\s\S]*?<\/think(?:ing)?>/i, "");
  s = s.replace(/```[a-zA-Z]*\n?/g, "").replace(/```/g, "");
  s = s.trim();
  if (s === "") return "";
  const TOK = /^-?\d+$/;
  let tok;
  if (TOK.test(s)) tok = s;
  else { const first = s.split(/\s+/)[0]; if (TOK.test(first)) tok = first; else return ""; }
  const idx = parseInt(tok, 10);
  if (!Number.isInteger(idx) || idx < 0 || idx >= n) return "";
  return String(idx);
}

// v1-strict integer-in-[lo,hi] parser (the zi PRICE seam) — SAME token rule as parseIndexStrict, range
// [lo,hi] inclusive; mirrors wasm/demo/model-hosts.mjs::parseIntInRangeStrict and python
// augment.llm_choice.parse_int_in_range. Returns the integer or null (caller fails closed).
export function parseIntInRangeStrict(raw, lo, hi) {
  if (raw == null) return null;
  let s = String(raw);
  if (s === "") return null;
  s = s.replace(/<think(?:ing)?>[\s\S]*?<\/think(?:ing)?>/i, "");
  s = s.replace(/```[a-zA-Z]*\n?/g, "").replace(/```/g, "");
  s = s.trim();
  if (s === "") return null;
  const TOK = /^-?\d+$/;
  let tok;
  if (TOK.test(s)) tok = s;
  else { const first = s.split(/\s+/)[0]; if (TOK.test(first)) tok = first; else return null; }
  const v = parseInt(tok, 10);
  if (!Number.isInteger(v) || v < lo || v > hi) return null;
  return v;
}

// The accuracy spec (wasm/demo/decision-accuracy.mjs) for an index-seam ASK line, or null when the line
// carries no rule pick. `parts` is the line with the rule suffix already stripped.
function accuracySpec(tag, isDesc, n, ruleIndex, parts) {
  if (ruleIndex === undefined || !Number.isInteger(ruleIndex)) return null;
  if (isDesc) {
    const nf = tag === "dgadesc" ? 3 : 2, feats = parts.slice(3);
    const features = []; for (let k = 0; k < n; k++) features.push(feats.slice(k * nf, k * nf + nf).join(","));
    return { kind: "described", n, ruleIndex, features };
  }
  return { kind: "schelling", n, ruleIndex };       // rich-context ASK: schelling (option 0 = STAY)
}

export function runNativeAugmented(bin, args, backend, { toolMode = "tool", promptMode = "rich", capture = false, contentless = false } = {}) {
  return new Promise((res, rej) => {
    const child = spawn(bin, [...args, "--augmented"], { stdio: ["pipe", "pipe", "inherit"] });
    const rl = createInterface({ input: child.stdout });
    const out = { code: null, asks: 0, accepted: 0, fallbacks: 0, metrics: {}, captures: [], ...newAccuracy() };
    rl.on("line", (line) => {
      if (line.startsWith("ASK ")) {
        out.asks++;
        // "ASK <n> [f0 f1 ...]"  — n options + optional per-option context (same-kind fractions).
        // "ASK <n> zi <role> <lo> <hi> <bid> <ask> <ceiling>" — NODE-UP zi price seam: the guest emits
        //   the market state so the host builds the SAME role-framed price prompt python does; the LLM
        //   replies a raw price in [lo,hi], parsed strictly and returned to the guest as index = price-lo
        //   (the guest computes price = lo + idx, so its actuation is unchanged).
        // "ASK <n> dgadesc <s0> <sp0> <d0> ..." / "ASK <n> sugdesc <s0> <d0> ..." — NODE-UP described-index
        //   seams: the guest emits each option's DATA features so the host builds the SAME encode_choices
        //   prompt python does (augment.llm_choice.encode_choices), and the LLM replies an index.
        let parts = line.trim().split(/\s+/);
        // Strip the trailing " rule <k>" (the rule's pick) BEFORE anything reads the features/fractions.
        let ruleIndex;
        if (parts.length >= 2 && parts[parts.length - 2] === "rule") {
          ruleIndex = parseInt(parts[parts.length - 1], 10);
          parts = parts.slice(0, -2);
        }
        const n = parseInt(parts[1], 10) || 0;
        const tag = parts[2];
        const isZi = tag === "zi";
        const isDesc = tag === "dgadesc" || tag === "sugdesc";
        let idx = -1;
        let rawAns = "";
        // FAIL-CLOSED: any backend error (per-cell/global cap, curl failure, bad JSON) degrades this
        // decision to the rule (-1) — never crash the mediation loop (mirrors the WASM host's try/catch).
        try {
          let prompt, lo = 0, hi = 0;
          if (isZi) {
            const role = parts[3]; lo = +parts[4]; hi = +parts[5];
            const bid = +parts[6], ask = +parts[7], ceiling = +parts[8];
            const q = (x) => (x < 0 ? "None" : String(x));   // guest emits -1 for None (no standing bid/ask)
            prompt = `You are a ${role} in a continuous double auction. Public state: `
              + `best bid=${q(bid)}, best ask=${q(ask)}, ceiling=${ceiling}.\n`
              + `Reply with ONLY a single integer between ${lo} and ${hi} (inclusive).`;
          } else if (isDesc && contentless) {
            // CONTENTLESS regime: ignore the emitted features, emit the bare-count prompt (uniform
            // format-ability reference). The guest still receives an index and actuates unchanged.
            prompt = buildSchellingPrompt(n, [], "minimal");
          } else if (isDesc) {
            const feats = parts.slice(3).map(Number);        // per-option feature values, flat
            const nf = tag === "dgadesc" ? 3 : 2;            // dga: sugar/spice/distance; sugarscape: sugar/distance
            const lines = ["Choose ONE option. Reply with ONLY the integer index of your choice.", "index: description"];
            for (let k = 0; k < n; k++) {
              const b = k * nf;
              lines.push(nf === 3
                ? `${k}: sugar=${feats[b]} spice=${feats[b + 1]} distance=${feats[b + 2]}`
                : `${k}: sugar=${feats[b]} distance=${feats[b + 1]}`);
            }
            prompt = lines.join("\n");
          } else {
            const fracs = parts.slice(2).map(Number).filter((x) => Number.isFinite(x));
            prompt = buildSchellingPrompt(n, fracs, promptMode);
          }
          rawAns = String(backend.answer(prompt, { toolMode }) ?? "");
          if (isZi) {
            const v = parseIntInRangeStrict(rawAns, lo, hi);
            if (v != null) {
              idx = v - lo; out.accepted++;
              scoreDecision(out, { kind: "take", role: parts[3], lo, hi, bestBid: +parts[6], bestAsk: +parts[7] }, v);
            } else out.fallbacks++;
          } else {
            const p = parseIndexStrict(rawAns, n);        // v1-strict (index seam: schelling + described)
            if (p !== "") {
              idx = parseInt(p, 10); out.accepted++;
              scoreDecision(out, accuracySpec(tag, isDesc, n, ruleIndex, parts), idx);
            } else out.fallbacks++;                        // -1 => binary uses the rule (fail-closed)
          }
        } catch { idx = -1; out.fallbacks++; }
        if (capture) out.captures.push({ raw: rawAns.slice(0, 512), n });  // text only, never headers/key
        child.stdin.write(idx + "\n");
      } else if (line.startsWith("END ")) {
        // Generic metrics: "END k1=v1 k2=v2 ..." -> out.metrics{}. (schelling: seg0/segF; sugarscape:
        // population/gini; zi: ce_price/mean_price/trades; dga: population.)
        for (const tok of line.slice(4).trim().split(/\s+/)) {
          const eq = tok.indexOf("="); if (eq < 0) continue;
          out.metrics[tok.slice(0, eq)] = +tok.slice(eq + 1);
        }
      }
    });
    child.on("error", rej);
    child.on("close", (code) => { out.code = code; try { child.stdin.end(); } catch {} res(out); });
  });
}

// The native-augmented registry: NATIVE_AUGMENTED[cell][seam] = { cmd, pre, args }. `cmd` is the
// executable (a repo-relative binary, or an interpreter on PATH like "julia"); `pre` are leading args
// (e.g. the Julia script path, resolved repo-relative); `args` are per-seam extras (e.g. dga --split).
// A cell/seam absent here has no native-augmented seam yet.
export const NATIVE_AUGMENTED = {
  "c-native": {
    schelling:  { cmd: "ports/c/build/schelling",  pre: [], args: [] },
    sugarscape: { cmd: "ports/c/build/sugarscape", pre: [], args: [] },
    zi:         { cmd: "ports/c/build/zi_traders", pre: [], args: [] },
    dga:        { cmd: "ports/c/build/dga",         pre: [], args: ["--split"] },
  },
  "cpp-native": {
    schelling:  { cmd: "ports/cpp/build/schelling",  pre: [], args: [] },
    sugarscape: { cmd: "ports/cpp/build/sugarscape", pre: [], args: [] },
    zi:         { cmd: "ports/cpp/build/zi_traders", pre: [], args: [] },
    dga:        { cmd: "ports/cpp/build/dga",         pre: [], args: ["--split"] },
  },
  "rust-native": {
    schelling:  { cmd: "ports/rust/target/release/schelling",  pre: [], args: [] },
    sugarscape: { cmd: "ports/rust/target/release/sugarscape", pre: [], args: [] },
    zi:         { cmd: "ports/rust/target/release/zi_traders", pre: [], args: [] },
    dga:        { cmd: "ports/rust/target/release/dga",         pre: [], args: ["--split"] },
  },
  "julia-native": {
    schelling:  { cmd: "julia", pre: ["ports/julia/models/schelling.jl"],  args: [] },
    sugarscape: { cmd: "julia", pre: ["ports/julia/models/sugarscape.jl"], args: [] },
    zi:         { cmd: "julia", pre: ["ports/julia/models/zi_traders.jl"], args: [] },
    dga:        { cmd: "julia", pre: ["ports/julia/models/dga.jl"],         args: ["--split"] },
  },
  "endojs-native": {
    // JS in-process under node — the same stdio seam, no WASM. All 4 seams via one augmented.mjs entry
    // (dga = the sugarscape_exchange two-good model).
    schelling:  { cmd: "node", pre: ["ports/endojs/augmented.mjs"], args: ["--seam", "schelling"] },
    sugarscape: { cmd: "node", pre: ["ports/endojs/augmented.mjs"], args: ["--seam", "sugarscape"] },
    zi:         { cmd: "node", pre: ["ports/endojs/augmented.mjs"], args: ["--seam", "zi"] },
    dga:        { cmd: "node", pre: ["ports/endojs/augmented.mjs"], args: ["--seam", "dga"] },
  },
};

// CLI: node native_augmented_host.mjs [--bin ports/c/build/schelling] [--steps 20] [--seed 42] [--stub first|bad]
if (import.meta.url === `file://${process.argv[1]}`) {
  const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
  const bin = resolve(ROOT, flag("bin", "ports/c/build/schelling"));
  const steps = flag("steps", "20"), seed = flag("seed", "42"), stubKind = flag("stub", "first");
  if (!existsSync(bin)) { console.error("binary absent (build it first):", bin); process.exit(2); }
  const stub = makeStub(stubKind);
  const r = await runNativeAugmented(bin, ["--steps", steps, "--seed", seed], stub.backend);
  console.log(`\nROUTE-C AUGMENTED (native-LLM) — ${bin.split("/").slice(-3).join("/")}  stub=${stubKind}`);
  console.log(`  mediated decisions: asks=${r.asks}  accepted=${r.accepted}  fallback=${r.fallbacks}`);
  console.log(`  metrics: ${JSON.stringify(r.metrics)}   exit=${r.code}`);
  console.log(`  prompt[0]: ${(stub.rec.first || "").slice(0, 64)}`);
  console.log(`\n  ${r.asks > 0 && r.code === 0 ? "GREEN — native binary routed every decision through the injected backend" : "REVIEW"}\n`);
}
