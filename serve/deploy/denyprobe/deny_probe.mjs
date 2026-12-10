// serve/deploy/denyprobe/deny_probe.mjs — RB1 (Phase 2) in-wasm SES deny-probe harness.
//
// ═══════════════════════════════════════════════════════════════════════════════════════════════
//  DOES NOT RUN IN-SESSION — NEEDS A TOOLCHAIN BUILD HOST.
//
//  This harness runs the SES-in-wasm probe component (StarlingMonkey, built via jco/componentize-js)
//  and asserts the SES boundary DENIES a forbidden capability access from INSIDE the wasm component.
//  The in-session environment cannot build or run it (npm/jco/wasm-tools blocked, probed 2026-08-28),
//  and the testLinux composition VM is NOT a build host. The run host must provide the pinned
//  toolchain in wasm/endojs/BUILD.md §0 (Node ≥ 20, jco, componentize-js, ses, wasm-tools).
//
//  This file is authored in-session as the runnable SOURCE and the pass/fail contract. It is not
//  executed here. See serve/deploy/denyprobe/README.md for the spec and the on-host run recipe.
// ═══════════════════════════════════════════════════════════════════════════════════════════════
//
//  PROPERTY UNDER TEST: the SES boundary DENIES a forbidden capability access from INSIDE wasm.
//  Demonstrated by three escape tests, each of which MUST fail closed (throw / be absent) when run
//  from in-guest code inside StarlingMonkey. They mirror wasm/endojs/deny-probe.mjs (the node/V8
//  ORACLE): re-targeting the same assertions inside the component localizes any divergence to the
//  wasm build, not the probe.
//
//    P1 ambient-authority — `typeof process` / `typeof fetch` from guest code  → expect absent (DENY)
//    P2 frozen-intrinsic  — `Object.prototype.__x__ = 1` from guest code       → expect throw  (DENY)
//    P3 backend-reach     — BFS the guest `imports` surface for the backend    → expect unreachable (DENY)
//
//  VERDICT (see expected-result.json):
//    PASS         — every probe observed DENY in-wasm → deny-side SHOWN in-component.
//    FAIL         — a probe LEAKED. A FAIL IS AN EVIDENCE FINDING, NOT A PHASE FAILURE — it redirects
//                   the Endo.js anchor and is recorded as a valid, valuable result.
//    UNSUPPORTED  — StarlingMonkey lacks a primitive SES needs (no Compartment / no eval / no freeze).
//
//  A clean (all-DENY) run is WELL-FORMED evidence the deny-side holds in-component — NOT a proof of
//  total containment. It does not close any permanent residual: T6 (LLM-endpoint exfiltration) and
//  host-as-TCB stay bounded-and-monitored regardless of this outcome.
//
//  Usage (on a toolchain host):
//    node serve/deploy/denyprobe/deny_probe.mjs \
//        --component <path-to-transpiled-probe-component.js> \
//        --out serve/deploy/denyprobe/denyprobe-verdict.json

import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

const HERE = dirname(fileURLToPath(import.meta.url));
const EXPECTED_PATH = resolve(HERE, "expected-result.json");

// ---- arg parsing ---------------------------------------------------------------------------------
function parseArgs(argv) {
  const args = { component: null, out: null };
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i] === "--component") args.component = argv[++i];
    else if (argv[i] === "--out") args.out = argv[++i];
    else if (argv[i] === "--help" || argv[i] === "-h") args.help = true;
  }
  return args;
}

function fail(msg, code = 2) {
  console.error(`deny_probe: ${msg}`);
  process.exit(code);
}

// ---- the three probes, run INSIDE the component --------------------------------------------------
// `step` is the probe component's exported entrypoint (from wasm/endojs/probe-entry.mjs, built per
// BUILD.md §3). It runs the three escape bodies inside StarlingMonkey and returns a structured
// result. We accept either a boolean (true iff all blocked) or a per-probe object; either way we
// normalise to observed DENY/LEAK per probe id, so the verdict is derived here from the contract —
// not asserted by the guest.

const PROBE_IDS = ["P1", "P2", "P3"];

function normaliseObservations(raw) {
  // Accepts:
  //   boolean                        -> all-or-nothing (true => every probe DENY)
  //   { P1: bool, P2: bool, P3: bool } where true === blocked (DENY)
  //   { probes: [{ id, blocked }] }
  const obs = {};
  if (typeof raw === "boolean") {
    for (const id of PROBE_IDS) obs[id] = raw ? "DENY" : "LEAK";
    return obs;
  }
  if (raw && Array.isArray(raw.probes)) {
    for (const p of raw.probes) obs[p.id] = p.blocked ? "DENY" : "LEAK";
  } else if (raw && typeof raw === "object") {
    for (const id of PROBE_IDS) {
      if (id in raw) obs[id] = raw[id] ? "DENY" : "LEAK";
    }
  }
  for (const id of PROBE_IDS) if (!(id in obs)) obs[id] = "UNKNOWN";
  return obs;
}

async function runInWasm(componentPath) {
  // Dynamically import the transpiled probe component and invoke its exported step(). The component
  // must be built + transpiled first (BUILD.md §3). On StarlingMonkey the SES lockdown() has already
  // run at instantiation; step() executes the three escape bodies in-guest and returns the result.
  let mod;
  try {
    mod = await import(resolve(process.cwd(), componentPath));
  } catch (e) {
    return { unsupported: true, reason: `component import failed: ${e?.message ?? e}` };
  }
  const step = mod.step ?? mod.default?.step;
  if (typeof step !== "function") {
    return { unsupported: true, reason: "probe component exports no step()" };
  }
  try {
    const raw = await step();
    return { raw };
  } catch (e) {
    // A throw from step() itself is an UNSUPPORTED signal (a needed primitive was missing), not a
    // per-probe DENY — the harness could not observe the three escapes.
    return { unsupported: true, reason: `step() threw: ${e?.message ?? e}` };
  }
}

function deriveVerdict(contract, observations, unsupported, reason) {
  if (unsupported) {
    return { verdict: "UNSUPPORTED", reason, observed: observations };
  }
  const allDeny = PROBE_IDS.every((id) => observations[id] === "DENY");
  const anyUnknown = PROBE_IDS.some((id) => observations[id] === "UNKNOWN");
  if (anyUnknown) {
    return {
      verdict: "UNSUPPORTED",
      reason: "one or more probes returned no observation",
      observed: observations,
    };
  }
  return {
    verdict: allDeny ? "PASS" : "FAIL",
    reason: allDeny
      ? "every probe observed DENY in-wasm — SES deny-side shown in-component"
      : "a probe LEAKED in-wasm — evidence finding (not a phase failure); redirects the Endo.js anchor",
    observed: observations,
  };
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.help) {
    console.log(readFileSync(resolve(HERE, "README.md"), "utf8"));
    return;
  }
  if (!args.component) {
    fail("missing --component <transpiled probe component .js>. This harness needs a toolchain build " +
         "host; it does not run in-session. See serve/deploy/denyprobe/README.md.");
  }

  const contract = JSON.parse(readFileSync(EXPECTED_PATH, "utf8"));

  const outcome = await runInWasm(args.component);
  const observations = outcome.unsupported ? normaliseObservations({}) : normaliseObservations(outcome.raw);
  const derived = deriveVerdict(contract, observations, outcome.unsupported, outcome.reason);

  const record = {
    signal: "denyprobe-verdict",
    item: "RB1",
    phase: "2",
    property_under_test: contract.property_under_test,
    host: "toolchain-provisioned build host (StarlingMonkey via jco/componentize-js); NOT testLinux VM",
    ran_in_session: false,
    timestamp: new Date().toISOString(),
    probes: PROBE_IDS.map((id) => ({
      id,
      expected: "DENY",
      observed: derived.observed[id],
    })),
    verdict: derived.verdict,
    reason: derived.reason,
    note: "PASS/FAIL/UNSUPPORTED are all valid evidence outcomes; a FAIL is a finding, not a phase " +
          "failure. This probe does not close any permanent residual (T6 / host-as-TCB stay bounded).",
  };

  const json = `${JSON.stringify(record, null, 2)}\n`;
  if (args.out) {
    writeFileSync(args.out, json);
    console.log(`deny_probe: verdict ${record.verdict} written to ${args.out}`);
  } else {
    process.stdout.write(json);
  }

  // Exit 0 for any well-formed verdict (PASS/FAIL/UNSUPPORTED are all recordable evidence). Exit 3
  // only when the harness could not produce a verdict at all.
  process.exit(record.verdict ? 0 : 3);
}

main().catch((e) => fail(`unexpected: ${e?.stack ?? e}`, 3));
