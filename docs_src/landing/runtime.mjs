// Production runtime for the unified baseAgent landing page (docs_src/landing/runtime.mjs).
// Wires directly to the site's vendored Endo.js port (../explorer/endojs/) under SES lockdown and ../explorer/api.json.

import {
  Agent, Model, Grid, makeLocaleView, CapabilityError, makeEndowment,
  maybeHarden, markAugmentation, sesActive
} from "../explorer/endojs/core/index.mjs";
import { ENGINES, ENGINE_ORDER, READ_ONLY, describeEndowment } from "../explorer/endojs/engines.mjs";

export {
  Agent, Model, Grid, makeLocaleView, CapabilityError, makeEndowment,
  maybeHarden, markAugmentation, sesActive, ENGINES, ENGINE_ORDER, READ_ONLY, describeEndowment
};

export const BASE_CONFIG = Object.freeze({
  apiJson: "./explorer/api.json",
  siteRoot: "./",
  explorerUrl: "./explorer/index.html",
  repoUrl: "https://github.com/jlcatonjr/baseAgent"
});

export const HONEST_CEILING_TEXT =
  "In Python, least authority is enforced by the object graph and augment.CapabilityManager logic — not a runtime security boundary (reflection can reach around it), and plain-agent endowment lookups have not been benchmarked. In 1.0.1, raw LocaleView.neighbours() returned agent objects; from 1.1, minting with expose= returns read-only facets, the raw default warns as deprecated, and an Endowment refuses to pair an augmentation with a raw view (facets become the default in 2.0). In a mixed model, every LocaleView must pass expose= so a plain agent cannot traverse a raw neighbour reference to an augmented agent's handle. For untrusted augmented agents in production, the operator must add a runtime confinement layer: an SES compartment (as in the Endo.js port running on this page), a WebAssembly component, or a Linux-verified OS sandbox.";

export const GLOSSARY = {
  "POLA": "Principle of Least Authority: an agent can affect only what is reachable from its endowment. Asking for anything not granted raises CapabilityError.",
  "endowment": "The immutable set of capabilities granted to an agent at construction. augmented() returns a new endowment and never mutates the original.",
  "authority root": "The Model instance that owns the simulation world and mints every capability handed downward to agents. Agents hold no back-reference to the model.",
  "confused deputy": "A security flaw where a privileged component misuses its authority on behalf of an untrusted caller. Augmented agents hold only a ModelAccess handle bound to their own id and budget, never the LLM backend.",
  "caveat": "A narrowing restriction attached to a ModelAccess handle (e.g., max_prompt_len, max_calls, expires_after_tick). Caveats only narrow; revocation takes effect on the next call and fails closed.",
  "SES lockdown": "Hardened JavaScript's lockdown() freezes realm intrinsics before framework code loads so minted capabilities are tamper-proof via harden().",
  "augmented tier": "Optional LLM or Goose harness capability granted à la carte. Plain agents hold none and pay zero LLM-mediation or confinement cost, provided their interactions stay off the mediated boundary.",
  "WASM sandbox": "Layer B confinement: compiles an augmented agent to a WebAssembly Component bound to the augmented-agent WIT world (Wasmtime 48). The LLM backend and host filesystem are absent from the guest instance; the host validates every request.",
  "WIT": "WebAssembly Interface Types (wit/baseagent-abm.wit): language-neutral contract defining plain-agent, firm-agent, and augmented-agent worlds and their capability imports.",
  "no ambient inheritance": "Agents do not inherit their Model's privileges or ambient globals. Authority flows strictly downward through explicit Endowment grants; calling the model never leaks the model's authority.",
  "tools": "External LLM or Goose harness tools live outside the WASM sandbox and are reached only through mediated ModelAccess / GatewayClient handles with budgets and caveats."
};

export const WASM_WALKTHROUGH = [
  {
    step: 1,
    title: "No ambient inheritance: authority flows downward only",
    terms: ["authority root", "endowment", "no ambient inheritance"],
    body: "Unlike classic OOP ABMs where agents hold `self.model` and inherit ambient access to the whole world, `Model` mints an immutable `Endowment` at construction. Asking for anything outside it throws `CapabilityError`.",
    scenario: "plain",
    focusNode: "endowment",
    nextTeaser: "Next: wrap an LLM-driven agent inside the WASM sandbox."
  },
  {
    step: 2,
    title: "Layer B: the WASM Component Sandbox isolates untrusted guests",
    terms: ["WASM sandbox", "WIT"],
    body: "An LLM-augmented agent is compiled to a WebAssembly Component bound to `augmented-agent` in `wit/baseagent-abm.wit` (Wasmtime 48). The host checks every move, read, and market post; the LLM backend and host OS are absent from the guest's memory.",
    scenario: "wasm",
    focusNode: "wasm",
    nextTeaser: "Next: see what happens when a prompt-injected agent tries to escape or steal budget."
  },
  {
    step: 3,
    title: "Complete mediation: tools & LLMs live outside the sandbox",
    terms: ["confused deputy", "caveat", "tools"],
    body: "A prompt-injected guest cannot bypass `CapabilityManager` or spend another agent's budget. Every LLM or Goose tool call crosses `ModelAccess` (with narrowing `CaveatSet` and fail-closed `revoke()`) through `GatewayClient`.",
    scenario: "attack",
    focusNode: "capmgr",
    nextTeaser: "Next: compare how WASM, Endo.js/SES, Rust, and Python enforce the same WIT contract."
  },
  {
    step: 4,
    title: "One WIT contract across WASM, Endo.js/SES, Rust, and Python",
    terms: ["SES lockdown", "POLA"],
    body: "Every port implements `baseagent-abm.wit`: **WASM** isolates guest instances (Layer B), **Endo.js/SES** hardens closures in Compartments (Layer A, running live here), **Rust** checks ownership at compile time, and **Python** uses object-graph discipline backed by OS Layer C.",
    scenario: "ports",
    focusNode: "ports",
    nextTeaser: "Ready: test your intuition with a 1-tap check below, or explore any node freely."
  }
];

export const WASM_RECALL_QUIZ = {
  question: "Quick check: a prompt-injected guest inside the WASM sandbox tries to read the LLM API key or spend another agent's budget. What stops it?",
  options: [
    {
      id: "a",
      label: "The WASM instance has no backend/host access, and ModelAccess binds each call to one agent ID + budget",
      correct: true,
      feedback: "Correct. Layer B (WASM Component) removes the backend and filesystem from guest memory, while CapabilityManager binds every ModelAccess handle to one agent ID, budget, and CaveatSet (confused-deputy safe)."
    },
    {
      id: "b",
      label: "Python's __slots__ blocks reflection inside the same process",
      correct: false,
      feedback: "Not quite—that's the Honest Ceiling. In a single Python process, reflection can reach around __slots__ (`test_honest_ceiling_reflection_can_reach_backend_in_python`). Runtime isolation requires Layer A (SES), Layer B (WASM), or Layer C (OS)."
    },
    {
      id: "c",
      label: "Plain ABM agents are also sandboxed in WASM to prevent leaks",
      correct: false,
      feedback: "Not quite. Plain agents hold no LLM capability and pay zero WASM/confinement overhead—their limit is their endowment (fast native path)."
    }
  ]
};

export const WASM_SCENARIOS = {
  wasm: {
    id: "wasm",
    label: "WASM Sandbox (Layer B)",
    summary: "An LLM-augmented agent runs inside an isolated WebAssembly Component bound to wit/baseagent-abm.wit (augmented-agent world). The host validates every move/read/post; the LLM backend and host OS are physically absent from the guest instance.",
    activeNodes: ["model", "endowment", "wasm", "guest", "capmgr", "tools"],
    activeEdges: ["e-model-endow", "e-endow-guest", "e-guest-capmgr", "e-capmgr-tools"],
    blockedEdges: ["e-attack-inherit", "e-attack-direct"]
  },
  plain: {
    id: "plain",
    label: "Plain Agent (Fast Path)",
    summary: "A plain ABM agent holds only { rng, locale, market } in the plain-agent WIT world. It holds no model-access import and pays zero LLM mediation or sandbox confinement cost.",
    activeNodes: ["model", "endowment", "guest", "ports"],
    activeEdges: ["e-model-endow", "e-endow-guest"],
    blockedEdges: []
  },
  attack: {
    id: "attack",
    label: "Prompt-Injection / Escape Blocked",
    summary: "A prompt-injected guest tries to (1) inherit Model authority, (2) bypass CapabilityManager to call the LLM/tools directly, or (3) spend another agent's budget. All three fail closed at the WASM sandbox, Endowment, and CapabilityManager boundaries.",
    activeNodes: ["wasm", "guest", "capmgr", "endowment"],
    activeEdges: ["e-guest-capmgr"],
    blockedEdges: ["e-attack-inherit", "e-attack-direct"]
  },
  ports: {
    id: "ports",
    label: "Multi-Port Stack (WASM · Endo.js · Rust)",
    summary: "One WIT contract (baseagent-abm.wit) realized across languages: Wasmtime 48 Component isolation (Layer B), Endo.js SES Compartments & harden() (Layer A), Rust compile-time ownership (ports/rust/), Python object-graph discipline, and Linux OS confinement (Layer C).",
    activeNodes: ["wasm", "ports", "endowment", "capmgr"],
    activeEdges: ["e-model-endow", "e-endow-guest", "e-guest-capmgr"],
    blockedEdges: []
  }
};

export const WASM_NODES = {
  model: {
    id: "model",
    short: "Authority Root (Model)",
    tag: "NO AMBIENT INHERITANCE",
    tip: "Owns the world (Grid, Market) and mints every capability downward. Agents never hold a model back-reference and never inherit Model authority.",
    detail: "The Model is the sole authority root. Unlike traditional OOP ABMs where agents hold `self.model` and inherit ambient access to every grid cell or peer, baseAgent passes authority strictly downward via explicit Endowment grants.",
    protocols: ["baseagent.Model", "RandomActivation", "No ambient inheritance"],
    ceiling: "In 1.0.1, raw LocaleView.neighbours() returned neighbour objects; from 1.1+, minting with `expose=` returns read-only facets and Endowment refuses raw views beside an augmentation.",
    related: ["endowment", "guest", "wasm"],
    explore: [
      { label: "Inspect Model in API", action: "api:Model" },
      { label: "Run Schelling live", action: "model:schelling" },
      { label: "Concepts docs", href: "./concepts/" }
    ]
  },
  endowment: {
    id: "endowment",
    short: "Endowment & Capabilities",
    tag: "POLA-BY-NAME",
    tip: "Immutable per-agent capability map ({ rng, locale, market, firm }). Reaching for anything ungranted throws CapabilityError.",
    detail: "An Endowment is an unforgeable, immutable map of name→capability handles handed at construction. `augmented()` returns a new endowment without mutating the original. Capabilities encapsulate private state (closures in Endo.js, owned fields in Rust).",
    protocols: ["Endowment", "CapabilityError", "LocaleView(expose=...)", "markAugmentation()"],
    ceiling: "Python enforces via object graph (discipline + trust); Endo.js enforces via closure capture + SES `harden()`; Rust enforces via compile-time ownership.",
    related: ["model", "guest", "wasm", "ports"],
    explore: [
      { label: "Test CapabilityError live", action: "view:endowments" },
      { label: "Inspect Endowment API", action: "api:Endowment" },
      { label: "Designing capabilities", href: "./guides/designing-capabilities/" }
    ]
  },
  wasm: {
    id: "wasm",
    short: "WASM Component Sandbox",
    tag: "LAYER B · WASMTIME 48 · WIT",
    tip: "WebAssembly Component isolation boundary bound to wit/baseagent-abm.wit. The LLM backend and host OS are not in the guest instance; the host validates every call.",
    detail: "Layer B confinement compiles a potentially adversarial augmented agent into a WebAssembly Component bound to the `augmented-agent` world in `wit/baseagent-abm.wit`. The host checks every move, read, and market post before it touches world state and counts refusals. Because the LLM backend and host filesystem are never linked into the guest instance, reflection or memory bugs cannot reach them.",
    protocols: ["WebAssembly Component Model", "wit/baseagent-abm.wit", "Wasmtime 48", "Host validation"],
    ceiling: "Side channels (timing/CPU/memory) and exfiltration through prompt text to the LLM endpoint remain permanent limits; the host itself is trusted (`wasm/boundary-evidence.md`).",
    related: ["guest", "endowment", "capmgr", "ports"],
    explore: [
      { label: "Read WIT contract", href: "./reference/wit/" },
      { label: "Security model", href: "./security-model/" },
      { label: "Ports overview", href: "./ports/" }
    ]
  },
  guest: {
    id: "guest",
    short: "Agent Guest (Plain vs Augmented)",
    tag: "OOP STATE + STEP()",
    tip: "Plain agents run natively with zero LLM/sandbox overhead. Augmented agents are treated as potentially adversarial and confined inside Layer A/B/C.",
    detail: "Every agent is first an ordinary OOP ABM agent with state and `step()`. In `baseagent-abm.wit`, the ONLY difference between `plain-agent` and `augmented-agent` is whether the world imports `model-access`. Plain agents stay off the mediated boundary and pay no confinement tax.",
    protocols: ["baseagent.Agent", "plain-agent world", "augmented-agent world", "firm-agent world"],
    ceiling: "Plain agents are not sandboxed—their limit is their endowment. Endowment lookup overhead in Python has not been benchmarked.",
    related: ["wasm", "endowment", "capmgr", "model"],
    explore: [
      { label: "Run Sugarscape live", action: "model:sugarscape" },
      { label: "Inspect Agent API", action: "api:Agent" },
      { label: "The augmented tier", href: "./augmented-tier/" }
    ]
  },
  capmgr: {
    id: "capmgr",
    short: "CapabilityManager & ModelAccess",
    tag: "COMPLETE MEDIATION · NO CONFUSED DEPUTY",
    tip: "Single mediation site holding the LLM backend. Mints per-agent ModelAccess handles with budgets, narrowing CaveatSets, and fail-closed revocation.",
    detail: "An augmented agent never holds `ModelBackend`—only a `ModelAccess` caretaker handle bound to its own agent id and spend budget. One agent's handle cannot spend another's (confused-deputy safe). `CaveatSet` restrictions (`max_calls`, `max_prompt_len`, `deny_substring`, `expires_after_tick`) only narrow authority, and `revoke()` fails closed on the next call.",
    protocols: ["augment.CapabilityManager", "ModelAccess", "CaveatSet", "Call-time revocation"],
    ceiling: "In a single Python process without Layer A/B/C confinement, reflection can reach a handle's backend (`test_honest_ceiling_reflection_can_reach_backend_in_python`).",
    related: ["wasm", "guest", "tools", "endowment"],
    explore: [
      { label: "Inspect CapabilityManager API", action: "api:CapabilityManager" },
      { label: "Inspect CaveatSet API", action: "api:CaveatSet" },
      { label: "Adding an LLM guide", href: "./guides/adding-an-llm/" }
    ]
  },
  tools: {
    id: "tools",
    short: "Tools, Goose Harness & LLM Backend",
    tag: "EXTERNAL TO SANDBOX · GATEWAYCLIENT",
    tip: "External LLM endpoints and Goose tool harnesses sit strictly outside the WASM sandbox, reached only through GatewayClient and sealed profiles.",
    detail: "Whether an augmented agent calls a stateless LLM endpoint or an agentic Goose tool harness, the provider credentials, network sockets, and host tools never enter the WASM sandbox. Requests traverse `GatewayClient` with size caps, prompt SHA-256 logging, and `sealed_backend` profile verification.",
    protocols: ["augment.GatewayClient", "ModelBackend", "Goose harness", "augment.sealed"],
    ceiling: "Whatever an agent puts into a prompt reaches the LLM endpoint. Experiment 1 LLM arms can be re-run under the runbook, not reproduced bit-for-bit to a trace hash.",
    related: ["capmgr", "wasm"],
    explore: [
      { label: "Inspect GatewayClient API", action: "api:GatewayClient" },
      { label: "Read Exp 1 Manuscript", action: "view:manuscripts" },
      { label: "Script harness guide", href: "./guides/script-harness/" }
    ]
  },
  ports: {
    id: "ports",
    short: "Multi-Port & Confinement Stack",
    tag: "ENDO.JS (SES) · RUST · PYTHON · OS LAYER C",
    tip: "Layer A: Endo.js SES Compartments + harden(). Layer B: WASM / Wasmtime 48. Layer C: Linux OS sandbox. Rust enforces POLA via compile-time ownership.",
    detail: "Every port implements `wit/baseagent-abm.wit` and emits `baseagent-trace/v1`:\n• **Endo.js / SES (Layer A):** Closure capture + `lockdown()` / `harden()` + SES `Compartment` (running live in this browser).\n• **WASM / Wasmtime 48 (Layer B):** Component instance isolation for untrusted augmented guests.\n• **Rust (`ports/rust/`):** Compile-time ownership of endowment fields + `Result` reach bounds.\n• **C / C++ / Julia / Python:** Idiomatic ports; C/C++/Python rely on OS Layer C (`serve/deploy/confine-run.sh`, verified on Linux) for untrusted agents.",
    protocols: ["Endo.js + SES", "Rust ownership", "Wasmtime 48", "OS confine-run.sh", "baseagent-trace/v1"],
    ceiling: "OS launcher `confine-run.sh` is enforcement-verified on Linux only (seccomp/Landlock not yet added). C bounds are a return-code contract only.",
    related: ["wasm", "endowment", "model"],
    explore: [
      { label: "Ports comparison", href: "./ports/" },
      { label: "Porting guide", href: "./guides/porting/" },
      { label: "Stability & Honest Ceiling", href: "./stability/#honest-ceiling" }
    ]
  }
};

export const DOCS_NAV = [
  { group: "Get started", items: [
    { label: "Who is baseAgent for", href: "./who-is-it-for/", desc: "Four audiences, tailored paths, and when not to use baseAgent." },
    { label: "Install & first model", href: "./getting-started/", desc: "pip install -e . (Python 3.11+, zero runtime deps) and a minimal endowed model." },
    { label: "Tutorial: ZI vs LLM traders", href: "./tutorial/", desc: "Build a double-auction study comparing rule-based and LLM traders." },
    { label: "FAQ", href: "./faq/", desc: "Install, versions, LLMs, cost, languages, related frameworks, Experiment 1." },
  ]},
  { group: "How it works & Models", items: [
    { label: "Architecture", href: "./architecture/", desc: "The pieces, one step of a run, and where each rule is enforced." },
    { label: "Concepts", href: "./concepts/", desc: "Agents, endowments, the model as authority root, schedulers, space." },
    { label: "The augmented tier", href: "./augmented-tier/", desc: "LLM capabilities, caveats, budgets, and fail-closed revocation." },
    { label: "Security model", href: "./security-model/", desc: "What least authority protects against, confinement layers, and limits." },
    { label: "Six Reference Models", href: "./models/", desc: "Schelling, Sugarscape, Sugarscape DGA, ZI Traders, CDA Market, Axtell Firms." },
    { label: "Guides", href: "./guides/", desc: "Writing a model, designing capabilities, script harness, reproducibility, porting, visualizing." },
    { label: "Ports", href: "./ports/", desc: "Python reference, Endo.js/SES browser baseline, C bare-metal port, WIT." },
  ]},
  { group: "Reference & Project", items: [
    { label: "Full API Reference (MkDocs)", href: "./api-reference/", desc: "Static multi-page reference for all 22 public modules." },
    { label: "Glossary, WIT, CLI & Schemas", href: "./reference/glossary/", desc: "Glossary, command-line checks, script-card contract, trace format, JSON schemas." },
    { label: "Stability & Honest Ceiling", href: "./stability/", desc: "Public surface policy, deprecation rules, and security boundaries." },
    { label: "Known limitations", href: "./known-limitations/", desc: "Python reflection ceiling, LocaleView facets, OS sandbox Linux verification." },
    { label: "Classic Explorer", href: "./explorer/index.html", desc: "Standalone 4-view Endo.js explorer (legacy route preserved)." },
  ]}
];

export const AUDIENCES = {
  abm: {
    id: "abm",
    label: "ABM Modeller",
    tagline: "Coming from NetLogo, Mesa, MASON, Repast, or Agents.jl",
    summary: "Write ordinary OOP agents with state and step(), scheduled by one capability-blind scheduler, with grids, seeded RNG substreams, Model.collect metrics, and six reference models. Each agent's Endowment makes its influence explicit (within the two 1.x limits: LocaleView requires expose= for read-only facets, and Python reflection can reach around the object graph). Plain agents hold no LLM capability and pay no LLM-mediation cost.",
    snippet: `from baseagent import Agent

class Trader(Agent):
    def step(self):
        rng = self.cap("rng")        # RNGStream wrapping stdlib random
        market = self.cap("market")  # MarketHandle, no model back-ref
        market.post_bid(rng.randint(10, 50))`,
    nextLinks: [
      { label: "Run Sugarscape live", action: "model:sugarscape" },
      { label: "Test Endowments", action: "view:endowments" },
      { label: "Install & first model", href: "./getting-started/" },
      { label: "ABM modellers path", href: "./who-is-it-for/#abm-modellers" },
    ]
  },
  econ: {
    id: "econ",
    label: "LLM Economist",
    tagline: "Running mixed plain + LLM-trader market experiments",
    summary: "baseagent.markets.cda ships three institutions (harness, kevin_cda, call), rule-based strategies (ZI-C, ZI-U, TAKE, ZIP, GD), information treatments as capabilities, and an opt-in LLM tier with ScriptedBackend for offline testing. Experiment 1's control runs reproduce exactly to a trace hash; its LLM arms can be re-run under the runbook (not reproduced bit-for-bit to a trace hash).",
    snippet: `from augment import CapabilityManager, CaveatSet, ScriptedBackend, max_prompt_len

mgr = CapabilityManager(ScriptedBackend(["bid 42"]))
handle = mgr.grant(
    "llm_7",
    budget=25,
    caveats=CaveatSet(max_prompt_len(2000)),
)
# Agent holds only handle — never the backend or another agent's budget.`,
    nextLinks: [
      { label: "Run ZI Traders live", action: "model:zi" },
      { label: "Read Exp 1 Manuscript", action: "view:manuscripts" },
      { label: "Tutorial: ZI vs LLM", href: "./tutorial/" },
      { label: "LLM experiments path", href: "./who-is-it-for/#llm-experiments" },
    ]
  },
  ztree: {
    id: "ztree",
    label: "Experimental Economist (z-Tree)",
    tagline: "Translating z-Tree treatments into reproducible agent-based models",
    summary: "ZTreeTranslation (a contributor guide in the repository, not a packaged API) shows how to translate human-subject z-Tree treatments into POLA-endowed agents across C, C++, Rust, Python, Julia, JS, and Endo.js/SES. Semantic claims are pinned to the z-Tree 4.1 manual (worked examples: public-goods game and contracts-table double auction; verification against a live z-Tree installation has not been run).",
    snippet: `from baseagent.markets.cda import CDAMarketModel

# Example: endowment-scoped information treatments in baseagent.markets.cda
# "exp1:A" grants private valuation + rules only; "exp1:B" adds order-book access.
model = CDAMarketModel(
    seed=42, institution="kevin_cda", information="exp1:B"
)`,
    nextLinks: [
      { label: "Run ZI Traders live", action: "model:zi" },
      { label: "Browse markets.cda API", action: "api:baseagent.markets.cda" },
      { label: "Concepts", href: "./concepts/" },
      { label: "Who is it for (z-Tree)", href: "./who-is-it-for/#ztree" },
    ]
  },
  ocap: {
    id: "ocap",
    label: "OCap / Security Researcher",
    tagline: "Evaluating POLA, confused-deputy safety, and confinement layers",
    summary: "Inspect every security property alongside its enforcing layer, strength, and tests. Augmented agents never hold the LLM backend (confused-deputy safe in mixed populations provided every LocaleView uses expose=), ModelAccess is bound to one agent id, caveats only narrow, and revoke() fails closed (enforced by logic in Python; runtime confinement requires an operator-built SES, WebAssembly, or Linux-verified OS sandbox).",
    snippet: `// Real Endo.js under SES lockdown() running in this page:
const locale = makeLocaleView(grid, pos, { expose: ["kind"] });
const end = model.endow({ rng, locale });
const a1 = new Agent("a1", end);
a1.cap("grid"); // -> throws CapabilityError
// Python enforces via object graph; runtime confinement needs SES/WASM/OS.`,
    nextLinks: [
      { label: "Open Endowment Lab", action: "view:endowments" },
      { label: "Security model", href: "./security-model/" },
      { label: "Security researchers path", href: "./who-is-it-for/#security" },
      { label: "Stability & Honest Ceiling", href: "./stability/#honest-ceiling" },
    ]
  }
};

let _apiCache = null;
export async function loadApiData() {
  if (_apiCache) return _apiCache;
  const res = await fetch(BASE_CONFIG.apiJson);
  if (!res.ok) throw new Error(`Failed to load api.json (HTTP ${res.status}).`);
  _apiCache = await res.json();
  return _apiCache;
}

export function realmStatus() {
  return globalThis.__realm || (sesActive && sesActive() ? "SES // LOCKED" : "UNHARDENED");
}

export function esc(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function fmtNum(v, digits = 3) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
  const n = Number(v);
  if (Number.isInteger(n)) return n.toLocaleString();
  return n.toFixed(digits);
}

export function makeStandInModelCap(agentId = "a1") {
  const raw = {
    agentId,
    budgetRemaining: 10,
    caveats: ["max_calls(10)", "max_prompt_len(2000)"],
    standIn: true,
    ask(prompt) {
      return `[stand-in reply for ${agentId}; Endo.js core has no CapabilityManager] "${String(prompt).slice(0, 40)}"`;
    }
  };
  markAugmentation(raw);
  return maybeHarden(raw);
}

export function createSandboxAgent(grants = { rng: true, locale: true, model: false, rawLocale: false }) {
  const m = new Model(42);
  const grid = new Grid(5, 5, true);
  const neighbour = new Agent("a2", m.endow({}));
  neighbour.kind = "plain";
  grid.place(neighbour, [2, 3]);

  const agent = new Agent("a1");
  agent.kind = "sandbox";
  grid.place(agent, [2, 2]);

  const caps = {};
  if (grants.rng) caps.rng = m.rngSubstream("a1");
  if (grants.locale) {
    caps.locale = grants.rawLocale
      ? makeLocaleView(grid, agent, 1, true, 1)
      : makeLocaleView(grid, agent, 1, true, 1, { expose: ["kind"] });
  }
  if (grants.model) caps.model = makeStandInModelCap("a1");

  const endowment = m.endow(caps);
  agent.endowment = endowment;
  return { model: m, grid, agent, endowment };
}

export function augmentSandboxAgent(sb) {
  const beforeNames = sb.agent.endowment.names();
  const originalEndowment = sb.agent.endowment;
  const standIn = makeStandInModelCap(sb.agent.aid);
  try {
    const nextEndowment = originalEndowment.augmented({ model: standIn });
    const nextAgent = new Agent(sb.agent.aid, nextEndowment);
    return {
      ok: true,
      originalEndowment,
      nextEndowment,
      nextAgent,
      beforeNames,
      afterNames: nextEndowment.names(),
      originalStillUnchanged: !originalEndowment.has("model"),
      pyEquiv: 'new_end = endowment.augmented(model=handle)  # original endowment unchanged'
    };
  } catch (err) {
    return {
      ok: false,
      errorName: err?.name || "Error",
      message: err?.message || String(err),
      pyEquiv: 'endowment.augmented(model=handle)  # raises TypeError if already held or paired with raw LocaleView'
    };
  }
}

export function peekEndowment(endowment) {
  const keys = Object.keys(endowment);
  const frozen = Object.isFrozen(endowment);
  const names = endowment.names();
  return {
    publicKeys: keys,
    frozen,
    names,
    summary: `Object.keys(endowment) → [${keys.join(", ")}] · Object.isFrozen → ${frozen} · Private map is closure-captured. names(): [${names.join(", ") || "none"}].`,
    pyEquiv: "endowment.names()  # Python __slots__ + MappingProxyType (logic, not a runtime VM boundary)"
  };
}

export function reachCapability(agent, capName, readOnlyMode = false) {
  try {
    const cap = agent.cap(capName);
    const keys = cap && typeof cap === "object" ? Object.keys(cap) : [];
    let sample = "";
    if (capName === "rng") {
      sample = readOnlyMode
        ? "rng not called in read-only inspection (would advance model PRNG)"
        : (typeof cap.random === "function" ? `rng.random() → ${cap.random().toFixed(4)}` : `methods: [${keys.join(", ")}]`);
    } else if (capName === "locale" && typeof cap.here === "function") {
      const pos = cap.here();
      const nbrs = cap.neighbours ? cap.neighbours() : [];
      const exposeLabel = Array.isArray(cap.expose) ? `expose: [${cap.expose.map((x) => `'${x}'`).join(", ")}]` : "raw agent objects (deprecated 1.1)";
      sample = `locale.here() → [${pos.join(", ")}], neighbours() → ${JSON.stringify(nbrs)} (${exposeLabel})`;
    } else if (capName === "model" && typeof cap.ask === "function") {
      sample = `model.ask("bid?") → ${cap.ask("bid?")}`;
    } else if (READ_ONLY[capName]?.length) {
      const reads = READ_ONLY[capName].filter((m) => typeof cap[m] === "function").map((m) => `${m}() → ${JSON.stringify(cap[m]()).slice(0, 48)}`);
      sample = reads.join("; ") || `methods: [${keys.join(", ")}]`;
    } else {
      sample = `methods: [${keys.join(", ")}]`;
    }
    return {
      ok: true,
      capName,
      frozen: Object.isFrozen(cap),
      message: `Granted (${Object.isFrozen(cap) ? "SES hardened" : "unfrozen"})`,
      sample,
      pyEquiv: `agent.cap("${capName}")`
    };
  } catch (err) {
    const isCapErr = err instanceof CapabilityError || (err && err.name === "CapabilityError");
    return {
      ok: false,
      capName,
      errorName: isCapErr ? "CapabilityError" : (err?.name || "Error"),
      message: err?.message || String(err),
      pyEquiv: `agent.cap("${capName}")  # raises CapabilityError`
    };
  }
}

/** Find the agent at grid coordinate (gx, gy) for both Schelling (cells) and Sugarscape/DGA (markers). */
export function agentAtCell(run, gx, gy) {
  if (!run) return null;
  if (typeof run.markers === "function") {
    return run.markers().find((m) => m.x === gx && m.y === gy) || null;
  }
  if (typeof run.cells === "function") {
    return run.cells().find((c) => c.x === gx && c.y === gy && c.aid !== undefined) || null;
  }
  return null;
}

export function describeCellAt(run, engineId, gx, gy) {
  if (!run || !run.spatial) return null;
  const cells = typeof run.cells === "function" ? run.cells() : [];
  const cell = cells.find((c) => c.x === gx && c.y === gy) || null;
  const hit = agentAtCell(run, gx, gy);

  if (engineId === "schelling") {
    if (!cell || cell.aid === undefined) {
      return { title: `Cell (${gx}, ${gy})`, body: "Empty cell" };
    }
    const status = cell.flag ? "Unsatisfied (wants to move)" : "Satisfied";
    return {
      title: `Agent #${cell.aid} · Cell (${gx}, ${gy})`,
      body: `Group ${(cell.group || 0) + 1} · ${status}`
    };
  }
  if (engineId === "sugarscape") {
    const sugar = cell ? fmtNum(cell.sugar, 1) : "0";
    if (!hit) return { title: `Cell (${gx}, ${gy})`, body: `Sugar field: ${sugar}` };
    const info = typeof run.inspect === "function" ? run.inspect(hit.aid) : null;
    const rows = info?.rows ? info.rows.filter(([k]) => k !== "cell").slice(0, 3).map(([k, v]) => `${k}: ${v}`).join(" · ") : "";
    return {
      title: `Agent #${hit.aid} · Cell (${gx}, ${gy})`,
      body: `Cell sugar: ${sugar}${rows ? " | " + rows : ""}`
    };
  }
  if (engineId === "dga") {
    const sugar = cell ? fmtNum(cell.sugar, 1) : "0";
    const spice = cell ? fmtNum(cell.spice, 1) : "0";
    if (!hit) return { title: `Cell (${gx}, ${gy})`, body: `Sugar: ${sugar} · Spice: ${spice}` };
    const info = typeof run.inspect === "function" ? run.inspect(hit.aid) : null;
    const rows = info?.rows ? info.rows.filter(([k]) => k !== "cell").slice(0, 3).map(([k, v]) => `${k}: ${v}`).join(" · ") : "";
    return {
      title: `Agent #${hit.aid} · Cell (${gx}, ${gy})`,
      body: `Cell (${sugar} sugar, ${spice} spice)${rows ? " | " + rows : ""}`
    };
  }
  return { title: `Cell (${gx}, ${gy})`, body: hit ? `Agent #${hit.aid}` : "Empty" };
}

/**
 * Spatial ABM Canvas Renderer:
 * - Schelling ("categorical"): colored squares + center dot when unsatisfied
 * - Sugarscape ("sugar"): warm amber sugar resource field + CRISP DOTS for every agent via run.markers()
 * - Sugarscape DGA ("twogood"): amber sugar + violet spice resource field + CRISP DOTS for every agent via run.markers()
 */
export function drawSpatialModel(canvas, run, engineId, selectedAid = null, isDark = false, cursor = null) {
  const ctx = canvas.getContext("2d");
  const sp = run.spatial;
  if (!sp) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const rect = canvas.getBoundingClientRect();
  const size = Math.max(220, Math.floor(rect.width || 360));
  if (canvas.width !== size * dpr || canvas.height !== size * dpr) {
    canvas.width = size * dpr;
    canvas.height = size * dpr;
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

  const cw = size / sp.width;
  const ch = size / sp.height;

  const themeBg = (typeof getComputedStyle === "function" && getComputedStyle(canvas).getPropertyValue("--code-bg").trim()) || "";
  ctx.fillStyle = themeBg || (isDark ? "#08080a" : "#f4f4f6");
  ctx.fillRect(0, 0, size, size);

  const cells = typeof run.cells === "function" ? run.cells() : [];

  // 1. Resource / categorical cell layer
  if (sp.kind === "sugar") {
    for (const c of cells) {
      const s = Math.min(1, (c.sugar || 0) / 4);
      if (s > 0) {
        ctx.fillStyle = isDark
          ? `rgba(245, 158, 11, ${0.10 + s * 0.50})`
          : `rgba(217, 119, 6, ${0.08 + s * 0.44})`;
        ctx.fillRect(c.x * cw, c.y * ch, Math.ceil(cw), Math.ceil(ch));
      }
    }
  } else if (sp.kind === "twogood") {
    for (const c of cells) {
      const s = Math.min(1, (c.sugar || 0) / 4);
      const p = Math.min(1, (c.spice || 0) / 4);
      if (s > 0 || p > 0) {
        const r = Math.round((isDark ? 16 : 244) + s * (isDark ? 215 : -10) - p * (isDark ? 10 : 105));
        const g = Math.round((isDark ? 16 : 244) + s * (isDark ? 135 : -85) - p * (isDark ? 5 : 115));
        const b = Math.round((isDark ? 20 : 246) - s * (isDark ? 15 : 190) + p * (isDark ? 195 : 8));
        ctx.fillStyle = `rgb(${Math.max(0,Math.min(255,r))},${Math.max(0,Math.min(255,g))},${Math.max(0,Math.min(255,b))})`;
        ctx.fillRect(c.x * cw, c.y * ch, Math.ceil(cw), Math.ceil(ch));
      }
    }
  } else if (sp.kind === "categorical") {
    const palette = isDark ? ["#60a5fa", "#f97316", "#34d399"] : ["#2563eb", "#dc552c", "#0f9f74"];
    for (const cell of cells) {
      const px = cell.x * cw, py = cell.y * ch;
      ctx.fillStyle = palette[(cell.group || 0) % palette.length];
      ctx.fillRect(px + 1, py + 1, Math.max(2, cw - 2), Math.max(2, ch - 2));
      if (cell.flag) {
        ctx.fillStyle = isDark ? "#050506" : "#ffffff";
        ctx.beginPath();
        ctx.arc(px + cw / 2, py + ch / 2, Math.max(1.5, Math.min(cw, ch) * 0.18), 0, Math.PI * 2);
        ctx.fill();
      }
      if (selectedAid !== null && cell.aid === selectedAid) {
        ctx.strokeStyle = isDark ? "#facc15" : "#09090b";
        ctx.lineWidth = 2.2;
        ctx.strokeRect(px + 0.5, py + 0.5, cw - 1, ch - 1);
      }
    }
  }

  // Subtle grid lines for spatial models
  ctx.strokeStyle = isDark ? "rgba(255,255,255,0.045)" : "rgba(9,9,11,0.055)";
  ctx.lineWidth = 0.5;
  const step = sp.width > 35 ? 2 : 1;
  for (let i = step; i < sp.width; i += step) {
    ctx.beginPath(); ctx.moveTo(i * cw, 0); ctx.lineTo(i * cw, size); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(0, i * ch); ctx.lineTo(size, i * ch); ctx.stroke();
  }

  // 2. Agent Dots Layer for Sugarscape & Sugarscape DGA (via run.markers())
  if (typeof run.markers === "function") {
    const markers = run.markers();
    const dotR = Math.max(2.2, Math.min(cw, ch) * 0.36);
    for (const m of markers) {
      const cx = m.x * cw + cw / 2;
      const cy = m.y * ch + ch / 2;
      const isSel = selectedAid !== null && m.aid === selectedAid;

      ctx.beginPath();
      ctx.arc(cx, cy, isSel ? dotR * 1.45 : dotR, 0, Math.PI * 2);
      ctx.fillStyle = isSel ? "#38bdf8" : (isDark ? "#fafafa" : "#111113");
      ctx.fill();
      ctx.lineWidth = isSel ? 1.8 : 0.9;
      ctx.strokeStyle = isDark ? "rgba(5,5,6,0.85)" : "rgba(255,255,255,0.9)";
      ctx.stroke();
    }
  }

  // 3. Keyboard navigation cursor reticle
  if (cursor) {
    ctx.strokeStyle = isDark ? "#38bdf8" : "#1d4ed8";
    ctx.lineWidth = 2;
    ctx.setLineDash([3, 2]);
    ctx.strokeRect(cursor.x * cw + 1, cursor.y * ch + 1, Math.max(3, cw - 2), Math.max(3, ch - 2));
    ctx.setLineDash([]);
  }
}

export function bindSpatialKeyboard(canvas, getRun, getCursor, setCursor, onInspect, onRedraw) {
  canvas.tabIndex = 0;
  canvas.setAttribute("role", "application");
  canvas.setAttribute("aria-label", "Interactive spatial world grid. Use arrow keys to move cursor and Enter to inspect agent.");
  canvas.addEventListener("keydown", (e) => {
    const run = getRun();
    if (!run || !run.spatial) return;
    const sp = run.spatial;
    let cur = getCursor() || { x: Math.floor(sp.width / 2), y: Math.floor(sp.height / 2) };
    if (e.key === "ArrowRight") cur = { x: (cur.x + 1) % sp.width, y: cur.y };
    else if (e.key === "ArrowLeft") cur = { x: (cur.x - 1 + sp.width) % sp.width, y: cur.y };
    else if (e.key === "ArrowDown") cur = { x: cur.x, y: (cur.y + 1) % sp.height };
    else if (e.key === "ArrowUp") cur = { x: cur.x, y: (cur.y - 1 + sp.height) % sp.height };
    else if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      const hit = agentAtCell(run, cur.x, cur.y);
      if (hit) onInspect(hit.aid);
      return;
    } else return;
    e.preventDefault();
    setCursor(cur);
    onRedraw();
  });
}

export function modelLegendHtml(engineId) {
  if (engineId === "schelling") {
    return `<span class="leg-item"><i style="background:#60a5fa"></i>Group 1</span>
            <span class="leg-item"><i style="background:#f97316"></i>Group 2</span>
            <span class="leg-item"><i style="background:#34d399"></i>Group 3</span>
            <span class="leg-item">● center dot = unsatisfied</span>`;
  }
  if (engineId === "sugarscape") {
    return `<span class="leg-item"><i style="background:#f59e0b"></i>Sugar field (0–4)</span>
            <span class="leg-item">● white/ink dot = agent</span>`;
  }
  if (engineId === "dga") {
    return `<span class="leg-item"><i style="background:#f59e0b"></i>Sugar</span>
            <span class="leg-item"><i style="background:#7c5cff"></i>Spice</span>
            <span class="leg-item">● dot = trading agent</span>`;
  }
  if (engineId === "zi") {
    return `<span class="leg-item"><i style="background:var(--accent)"></i>Trade price</span>
            <span class="leg-item"><i style="background:var(--ok)"></i>CE p* / Demand</span>
            <span class="leg-item"><i style="background:var(--err)"></i>Supply</span>`;
  }
  return `<span class="leg-item"><i style="background:var(--accent)"></i>Firm headcount (rank-size &amp; top firms)</span>`;
}

/**
 * Rich Monitoring Visualizations for Non-Spatial Models (no geography/map):
 * - "zi" (Zero-Intelligence Traders): Live Transaction Price Monitor vs. Competitive Equilibrium p* + Supply/Demand Step Curves
 * - "axtell" (Axtell Firms): Live Rank-Size Distribution Curve + Top Firms Headcount Bars
 */
export function renderNonSpatialHtml(run, engineId) {
  if (engineId === "zi") {
    const trades = typeof run.trades === "function" ? run.trades() : [];
    const cePrice = run.ce?.price ?? null;
    const ceQty = run.ce?.quantity ?? null;
    const agents = run.model?.agents || [];
    const buyers = agents.filter((a) => a.role === "buyer").map((a) => a.valuation).sort((a, b) => b - a);
    const sellers = agents.filter((a) => a.role === "seller").map((a) => a.valuation).sort((a, b) => a - b);

    const maxP = Math.max(100, ...trades.map((t) => t.price || 0), ...buyers, ...sellers, cePrice || 0) * 1.06;

    // Panel 1: Live Trade Prices across Periods
    const w = 440, h = 185, pl = 34, pr = 14, pt = 18, pb = 26;
    const iw = w - pl - pr, ih = h - pt - pb;
    const recent = trades.slice(-90);
    const py = (p) => pt + ih - (Math.max(0, p) / maxP) * ih;

    // Period boundary guides
    let periodLines = "";
    if (recent.length > 1) {
      let prevP = recent[0].period;
      recent.forEach((t, i) => {
        if (t.period !== prevP) {
          const x = pl + (i / (recent.length - 1)) * iw;
          periodLines += `<line x1="${x.toFixed(1)}" y1="${pt}" x2="${x.toFixed(1)}" y2="${pt + ih}" stroke="var(--border)" stroke-dasharray="2 3"/>`;
          prevP = t.period;
        }
      });
    }

    const tradeLinePts = recent.map((t, i) => {
      const x = pl + (recent.length > 1 ? (i / (recent.length - 1)) * iw : iw / 2);
      return `${x.toFixed(1)},${py(t.price).toFixed(1)}`;
    }).join(" ");

    const dots = recent.map((t, i) => {
      const x = pl + (recent.length > 1 ? (i / (recent.length - 1)) * iw : iw / 2);
      const diff = cePrice !== null ? ` (${t.price >= cePrice ? "+" : ""}${fmtNum(t.price - cePrice, 1)} vs p*)` : "";
      return `<circle cx="${x.toFixed(1)}" cy="${py(t.price).toFixed(1)}" r="3.6" fill="var(--accent)" opacity="0.92" style="cursor:pointer;" data-viz-title="Period ${t.period} · Trade #${t.k + 1}" data-viz-body="Price: ${esc(t.price)}${esc(diff)}"><title>Period ${t.period}, trade #${t.k + 1}: price ${t.price}</title></circle>`;
    }).join("");

    const ceY = cePrice !== null ? py(cePrice) : null;
    const ceLine = ceY !== null
      ? `<line x1="${pl}" y1="${ceY.toFixed(1)}" x2="${w - pr}" y2="${ceY.toFixed(1)}" stroke="var(--ok)" stroke-dasharray="5 4" stroke-width="1.5"/>
         <line x1="${pl}" y1="${ceY.toFixed(1)}" x2="${w - pr}" y2="${ceY.toFixed(1)}" stroke="transparent" stroke-width="10" style="cursor:help;" data-viz-title="Competitive Equilibrium" data-viz-body="CE price p* = ${esc(fmtNum(cePrice, 1))}, quantity q* = ${esc(fmtNum(ceQty, 0))}"/>
         <text x="${w - pr}" y="12" text-anchor="end" font-size="10" font-family="var(--mono)" fill="var(--ok)">CE p* = ${fmtNum(cePrice, 1)} (q* = ${fmtNum(ceQty, 0)})</text>`
      : "";

    // Panel 2: Supply & Demand Step Schedule
    const sw = 440, sh = 140, spl = 34, spr = 14, spt = 16, spb = 24;
    const siw = sw - spl - spr, sih = sh - spt - spb;
    const maxQ = Math.max(buyers.length, sellers.length, 1);
    const qx = (q) => spl + (q / maxQ) * siw;
    const spy = (p) => spt + sih - (Math.max(0, p) / maxP) * sih;

    const stepPath = (vals) => {
      if (!vals.length) return "";
      let d = `M ${qx(0).toFixed(1)} ${spy(vals[0]).toFixed(1)}`;
      vals.forEach((v, i) => {
        d += ` L ${qx(i + 1).toFixed(1)} ${spy(v).toFixed(1)}`;
        if (i + 1 < vals.length) d += ` L ${qx(i + 1).toFixed(1)} ${spy(vals[i + 1]).toFixed(1)}`;
      });
      return d;
    };
    const demandPath = stepPath(buyers);
    const supplyPath = stepPath(sellers);
    const eqDot = cePrice !== null && ceQty !== null
      ? `<circle cx="${qx(ceQty).toFixed(1)}" cy="${spy(cePrice).toFixed(1)}" r="4.8" fill="var(--accent)" stroke="var(--bg)" stroke-width="1.5" style="cursor:help;" data-viz-title="Equilibrium Intersection" data-viz-body="p* = ${esc(fmtNum(cePrice, 1))} · q* = ${esc(fmtNum(ceQty, 0))} units"/>`
      : "";

    return `<div style="display:grid;gap:0.75rem;">
      <svg viewBox="0 0 ${w} ${h}" class="nonspatial-svg" role="img" aria-label="Zero-intelligence trader transaction prices vs competitive equilibrium">
        <text x="${pl}" y="12" font-size="10" font-family="var(--mono)" fill="var(--muted)">TRANSACTION PRICES (${trades.length} total, period ${run.t()}/25)</text>
        <line x1="${pl}" y1="${pt + ih}" x2="${w - pr}" y2="${pt + ih}" stroke="var(--border-strong)"/>
        <line x1="${pl}" y1="${pt}" x2="${pl}" y2="${pt + ih}" stroke="var(--border-strong)"/>
        <text x="${pl - 5}" y="${pt + 4}" text-anchor="end" font-size="9.5" font-family="var(--mono)" fill="var(--muted)">${Math.round(maxP)}</text>
        <text x="${pl - 5}" y="${pt + ih}" text-anchor="end" font-size="9.5" font-family="var(--mono)" fill="var(--muted)">0</text>
        ${periodLines}
        ${ceLine}
        ${recent.length > 1 ? `<polyline fill="none" stroke="var(--accent)" stroke-width="1.2" opacity="0.45" points="${tradeLinePts}"/>` : ""}
        ${dots || `<text x="${w / 2}" y="${pt + ih / 2 + 4}" text-anchor="middle" font-size="11.5" font-family="var(--mono)" fill="var(--muted)">Press Step or Play to execute market periods</text>`}
        <text x="${w / 2}" y="${h - 6}" text-anchor="middle" font-size="9.5" font-family="var(--mono)" fill="var(--muted)">Trade sequence (recent ${recent.length}) · hover points for details</text>
      </svg>

      <svg viewBox="0 0 ${sw} ${sh}" class="nonspatial-svg" role="img" aria-label="Market supply and demand step schedules">
        <text x="${spl}" y="11" font-size="10" font-family="var(--mono)" fill="var(--muted)">INDUCED SUPPLY &amp; DEMAND SCHEDULE</text>
        <line x1="${spl}" y1="${spt + sih}" x2="${sw - spr}" y2="${spt + sih}" stroke="var(--border-strong)"/>
        <line x1="${spl}" y1="${spt}" x2="${spl}" y2="${spt + sih}" stroke="var(--border-strong)"/>
        ${demandPath ? `<path d="${demandPath}" fill="none" stroke="var(--ok)" stroke-width="2"/><path d="${demandPath}" fill="none" stroke="transparent" stroke-width="10" style="cursor:help;" data-viz-title="Induced Demand (${buyers.length} buyers)" data-viz-body="Private valuations from ${esc(buyers[0] ?? '—')} down to ${esc(buyers.at(-1) ?? '—')}"/>` : ""}
        ${supplyPath ? `<path d="${supplyPath}" fill="none" stroke="var(--err)" stroke-width="2"/><path d="${supplyPath}" fill="none" stroke="transparent" stroke-width="10" style="cursor:help;" data-viz-title="Induced Supply (${sellers.length} sellers)" data-viz-body="Private costs from ${esc(sellers[0] ?? '—')} up to ${esc(sellers.at(-1) ?? '—')}"/>` : ""}
        ${eqDot}
        <text x="${sw - spr - 115}" y="11" text-anchor="end" font-size="9.5" font-family="var(--mono)" fill="var(--ok)">Demand (${buyers.length})</text>
        <text x="${sw - spr}" y="11" text-anchor="end" font-size="9.5" font-family="var(--mono)" fill="var(--err)">Supply (${sellers.length})</text>
        <text x="${sw / 2}" y="${sh - 6}" text-anchor="middle" font-size="9.5" font-family="var(--mono)" fill="var(--muted)">Quantity (units) · hover curves for reservation values</text>
      </svg>
    </div>`;
  }

  if (engineId === "axtell") {
    const allFirms = typeof run.firms === "function" ? run.firms() : [];
    const topFirms = allFirms.slice(0, 10);
    const maxS = Math.max(1, ...allFirms.map((f) => f.size || 0));

    // Panel 1: Rank-Size Distribution Curve (SVG)
    const w = 440, h = 150, pl = 38, pr = 14, pt = 18, pb = 24;
    const iw = w - pl - pr, ih = h - pt - pb;
    const sample = allFirms.slice(0, 60);
    const pts = sample.map((f, i) => {
      const x = pl + (sample.length > 1 ? (i / (sample.length - 1)) * iw : iw / 2);
      const y = pt + ih - (f.size / maxS) * ih;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    }).join(" ");
    const areaPts = sample.length > 1
      ? `${pl},${pt + ih} ${pts} ${(pl + iw).toFixed(1)},${pt + ih}`
      : "";

    const totalPop = allFirms.reduce((s, f) => s + (f.size || 0), 0) || 1;
    const barsHtml = topFirms.length
      ? `<div class="firms-bars" role="list" aria-label="Top firms by headcount">
          ${topFirms.map((f, idx) => {
            const pct = ((f.size / totalPop) * 100).toFixed(1);
            return `
            <div class="firm-row" role="listitem" style="cursor:help;" data-viz-title="Rank #${idx + 1} · Firm F${esc(f.firm)}" data-viz-body="${esc(f.size)} agents (${pct}% of ${totalPop} total)">
              <span class="mono">#${idx + 1} · F${esc(f.firm)}</span>
              <div class="firm-track"><i style="width:${Math.max(4, (f.size / maxS) * 100)}%"></i></div>
              <span class="mono" style="text-align:right">${esc(f.size)} agents</span>
            </div>`;
          }).join("")}
        </div>`
      : `<p class="mono" style="color:var(--muted);font-size:0.82rem;margin:0;">Press Step or Play to form firms.</p>`;

    return `<div style="display:grid;gap:0.75rem;">
      <svg viewBox="0 0 ${w} ${h}" class="nonspatial-svg" role="img" aria-label="Firm rank-size distribution">
        <text x="${pl}" y="12" font-size="10" font-family="var(--mono)" fill="var(--muted)">FIRM RANK-SIZE DISTRIBUTION (${allFirms.length} active firms, period ${run.t()}/40)</text>
        <line x1="${pl}" y1="${pt + ih}" x2="${w - pr}" y2="${pt + ih}" stroke="var(--border-strong)"/>
        <line x1="${pl}" y1="${pt}" x2="${pl}" y2="${pt + ih}" stroke="var(--border-strong)"/>
        <text x="${pl - 5}" y="${pt + 4}" text-anchor="end" font-size="9.5" font-family="var(--mono)" fill="var(--muted)">${maxS}</text>
        <text x="${pl - 5}" y="${pt + ih}" text-anchor="end" font-size="9.5" font-family="var(--mono)" fill="var(--muted)">0</text>
        ${areaPts ? `<polygon points="${areaPts}" fill="var(--accent)" opacity="0.14"/>` : ""}
        ${sample.length > 1 ? `<polyline fill="none" stroke="var(--accent)" stroke-width="2" points="${pts}"/>` : ""}
        ${sample.slice(0, 20).map((f, i) => {
          const x = pl + (sample.length > 1 ? (i / (sample.length - 1)) * iw : iw / 2);
          const y = pt + ih - (f.size / maxS) * ih;
          const pct = ((f.size / totalPop) * 100).toFixed(1);
          return `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="3.4" fill="var(--accent)" style="cursor:pointer;" data-viz-title="Rank #${i + 1} · Firm F${esc(f.firm)}" data-viz-body="${esc(f.size)} agents (${pct}% of population)"><title>Rank ${i + 1} (Firm ${f.firm}): ${f.size} agents</title></circle>`;
        }).join("")}
        <text x="${w / 2}" y="${h - 6}" text-anchor="middle" font-size="9.5" font-family="var(--mono)" fill="var(--muted)">Firm rank (1 = largest, top ${sample.length}) · hover points for details</text>
      </svg>
      <div style="background:var(--code-bg);border:1px solid var(--border);border-radius:8px;padding:0.65rem 0.8rem;">
        <div class="mono" style="font-size:0.72rem;color:var(--muted);margin-bottom:0.45rem;text-transform:uppercase;letter-spacing:0.06em;">Top 10 Firms by Headcount (hover rows for share)</div>
        ${barsHtml}
      </div>
    </div>`;
  }

  return `<p style="color:var(--muted)">Model active.</p>`;
}

export function renderSparklineSvg(values, color = "var(--accent)", label = "", unit = "", timeUnit = "step") {
  const w = 180, h = 44, pad = 4;
  if (!values || values.length < 2) {
    return `<svg viewBox="0 0 ${w} ${h}" class="spark" role="img" aria-label="${esc(label)}"><line x1="${pad}" y1="${h / 2}" x2="${w - pad}" y2="${h / 2}" stroke="var(--border)" stroke-dasharray="3 3"/></svg>`;
  }
  const nums = values.filter((v) => v !== null && v !== undefined && !Number.isNaN(Number(v))).map(Number);
  if (nums.length < 2) return `<svg viewBox="0 0 ${w} ${h}" class="spark"></svg>`;
  const min = Math.min(...nums), max = Math.max(...nums), span = max - min || 1;
  const pts = nums.map((v, i) => {
    const x = pad + (i / (nums.length - 1)) * (w - pad * 2);
    const y = h - pad - ((v - min) / span) * (h - pad * 2);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(" ");
  const encoded = nums.map((v) => Number(v.toFixed(4))).join(",");
  return `<svg viewBox="0 0 ${w} ${h}" class="spark" style="cursor:crosshair;" data-spark-label="${esc(label)}" data-spark-unit="${esc(unit)}" data-spark-tunit="${esc(timeUnit)}" data-spark-vals="${encoded}" role="img" aria-label="${esc(label)}: min ${fmtNum(min, 2)}, max ${fmtNum(max, 2)}, latest ${fmtNum(nums.at(-1), 2)}">
    <rect x="0" y="0" width="${w}" height="${h}" fill="transparent"/>
    <polyline fill="none" stroke="${color}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" points="${pts}"/>
  </svg>`;
}

export function renderSeriesTableHtml(eng, history) {
  const len = (history[eng.series[0]?.name] || []).length;
  if (!len) return `<p style="color:var(--muted);font-size:0.84rem;">No steps recorded yet.</p>`;
  const start = Math.max(0, len - 25);
  const rows = [];
  for (let i = len - 1; i >= start; i--) {
    rows.push(`<tr><td>${i}</td>${eng.series.map((s) => `<td>${fmtNum(history[s.name]?.[i], 3)}</td>`).join("")}</tr>`);
  }
  return `<div class="table-scroll"><table class="series-table">
    <thead><tr><th>${esc(eng.timeUnit)}</th>${eng.series.map((s) => `<th>${esc(s.label)} (${esc(s.unit)})</th>`).join("")}</tr></thead>
    <tbody>${rows.join("")}</tbody>
  </table></div>`;
}

export function renderSymbolDetailHtml(mod, sym, opts = {}) {
  const srcPath = sym.source || mod.source;
  const repoSrc = srcPath ? `${BASE_CONFIG.repoUrl}/blob/main/${srcPath}${sym.line ? "#L" + sym.line : ""}` : null;
  const membersHtml = sym.members?.length
    ? `<h4 style="margin:0.85rem 0 0.35rem;font-size:0.84rem;">Members (${sym.members.length})</h4>
       <ul style="list-style:none;padding:0;margin:0;display:grid;gap:0.3rem;font-size:0.82rem;">
         ${sym.members.slice(0, 12).map((m) => `<li style="border-bottom:1px solid var(--border);padding-bottom:0.25rem;"><code>${esc(m.name)}${esc(m.signature || "")}</code> ${m.summary ? `<span style="color:var(--muted)">— ${esc(m.summary)}</span>` : ""}</li>`).join("")}
       </ul>`
    : "";
  const jsHtml = sym.endojs
    ? `<p style="margin:0.5rem 0;font-size:0.84rem;color:var(--text-2);"><strong>Endo.js counterpart:</strong> <code>${esc(sym.endojs.name)}</code> (<code>${esc(sym.endojs.source)}</code>)</p>`
    : "";
  const notCovHtml = mod.not_covered?.length
    ? `<p style="margin:0.65rem 0 0;font-size:0.8rem;color:var(--muted);">Exported by <code>__all__</code> but not covered by <code>STABILITY.md</code>: ${mod.not_covered.map((n) => `<code>${esc(typeof n === "string" ? n : n.name)}</code>${n.reason ? ` (${esc(n.reason)})` : ""}`).join(", ")}</p>`
    : "";
  const tryBtn = (sym.name === "Endowment" || sym.name === "CapabilityError" || sym.name === "Agent") && opts.onTryEndowmentId
    ? `<div style="margin-top:0.85rem;">
         <span class="meta-tag" style="display:block;margin-bottom:0.35rem;">Open in this app</span>
         <div class="action-group-app">
           <button type="button" class="btn sm primary" id="${esc(opts.onTryEndowmentId)}">▶ Try in Endowments Lab</button>
         </div>
       </div>`
    : "";
  return `
    <div style="display:flex;gap:0.45rem;flex-wrap:wrap;align-items:center;margin-bottom:0.45rem;">
      <span class="mono" style="font-size:0.74rem;font-weight:700;color:var(--accent);">${esc(mod.group)}</span>
      <span class="mono" style="font-size:0.72rem;padding:0.12rem 0.45rem;border-radius:999px;border:1px solid var(--border);color:var(--muted);">${esc(sym.kind)}</span>
      <span class="mono" style="font-size:0.72rem;color:var(--ok);">STABILITY.md public</span>
    </div>
    <h3 class="mono" style="font-size:1.18rem;margin:0.2rem 0 0.6rem;overflow-wrap:anywhere;">${esc(mod.module)}.${esc(sym.name)}</h3>
    ${sym.signature ? `<pre><code>${esc(sym.name)}${esc(sym.signature)}</code></pre>` : ""}
    ${jsHtml}
    <p style="margin:0.75rem 0;color:var(--text-2);white-space:pre-line;font-size:0.9rem;">${esc(sym.doc || sym.summary || "No docstring.")}</p>
    ${membersHtml}
    ${notCovHtml}
    ${tryBtn}
    <div class="action-group-docs">
      <span class="docs-label">Read doc page</span>
      <a class="doc-link" href="${BASE_CONFIG.siteRoot}api-reference/${esc(mod.slug)}/">Full module page ↗</a>
      ${repoSrc ? `<a class="doc-link" href="${esc(repoSrc)}" target="_blank" rel="noopener">Source on GitHub ↗</a>` : ""}
    </div>
  `;
}

export function parseExplorerHash(defaultView = "overview") {
  let raw = location.hash.replace(/^#\/?/, "");
  if (raw === "schelling" || raw.startsWith("schelling?")) raw = raw.replace(/^schelling/, "models/schelling");
  if (raw === "endowment" || raw.startsWith("endowment?")) raw = raw.replace(/^endowment/, "endowments");
  const [path, query = ""] = raw.split("?");
  const parts = path ? path.split("/").map((s) => { try { return decodeURIComponent(s); } catch { return s; } }) : [];
  return { view: parts[0] || defaultView, parts, query };
}
