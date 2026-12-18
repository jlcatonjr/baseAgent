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
  "In Python, least authority is enforced by object-graph logic rather than a runtime boundary, and a test shipped in the repository demonstrates how reflection can reach around it. When a model mixes plain and LLM-augmented agents, every LocaleView must be minted with expose= so that a plain agent cannot reach an LLM handle through a neighbor (a requirement beside any LLM capability since 1.1, and the default in 2.0). Rule-based runs reproduce from a seed within a single port and Python minor version, whereas LLM runs can be re-executed under their runbook but do not replay to a trace hash. Across language ports, hash-for-hash stream equivalence is verified only for the v15 continuous double-auction market across five native ports and a WASI build.";

export const GLOSSARY = {
  "POLA": "Under the Principle of Least Authority, an agent can affect only what is reachable from its explicit endowment, and any request for an ungranted capability raises CapabilityError.",
  "endowment": "An endowment is the immutable map of capabilities granted to an agent at construction. Calling augmented() returns a new endowment without mutating the original grant.",
  "authority root": "The Model instance serves as the authority root by owning the simulation state and minting every capability passed downward to agents, none of which hold a back-reference to the model.",
  "confused deputy": "A confused deputy arises when a privileged component misuses its authority on behalf of an untrusted caller. Augmented agents hold a ModelAccess handle bound to their own identifier and budget rather than the LLM backend, a property demonstrated by named tests (though mixed models also require expose= on every LocaleView).",
  "caveat": "A caveat is a restriction attached to a ModelAccess handle (such as max_prompt_len, max_calls, or expires_after_tick). Caveats can only narrow an existing handle, while revocation takes effect on the next call and fails closed.",
  "SES lockdown": "Hardened JavaScript's lockdown() freezes realm intrinsics before framework code loads, ensuring that capabilities frozen with harden() cannot be mutated by their holders.",
  "augmented tier": "The augmented tier provides optional LLM or Goose-harness capabilities granted to selected agents. Because plain agents hold no augmentation handle, their steps bypass CapabilityManager and incur no LLM-mediation or sandbox overhead (though endowment-lookup overhead in Python has not been benchmarked).",
  "WASM sandbox": "In Layer B confinement, an augmented agent is compiled to a WebAssembly Component bound to the augmented-agent WIT world and executed inside a deployer-built Wasmtime host (compiled WASM artifacts are not shipped in the repository). Because the LLM backend and host filesystem are absent from guest memory, every external action must pass host validation.",
  "WIT": "WebAssembly Interface Types (wit/baseagent-abm.wit) define the language-neutral interface contract separating the plain-agent, firm-agent, and augmented-agent worlds by their capability imports.",
  "no ambient inheritance": "Authority flows strictly downward from the Model through explicit Endowment grants, so agents do not inherit their model's privileges or ambient globals when invoking granted handles.",
  "tools": "External LLM endpoints and Goose tool harnesses sit outside the sandbox boundary and are reachable only through mediated ModelAccess and GatewayClient handles subject to budgets and caveats."
};

export const WASM_WALKTHROUGH = [
  {
    step: 1,
    title: "Downward authority through explicit endowments",
    terms: ["authority root", "endowment", "no ambient inheritance"],
    body: "Whereas traditional object-oriented ABMs hand each agent a `self.model` reference with ambient access to the simulation, baseAgent has `Model` mint an immutable `Endowment` for each agent at construction. Requesting any capability outside that grant raises `CapabilityError`.",
    scenario: "plain",
    focusNode: "endowment",
    nextTeaser: "Step 2 examines how a deployer-built WebAssembly host isolates an untrusted LLM agent."
  },
  {
    step: 2,
    title: "WebAssembly component isolation for untrusted LLM agents (Layer B)",
    terms: ["WASM sandbox", "WIT"],
    body: "An LLM-augmented agent can be compiled to a WebAssembly Component bound to the `augmented-agent` world in `wit/baseagent-abm.wit` and run inside a deployer-built Wasmtime harness (compiled WASM builds are not distributed in the repository). Because the LLM backend and host operating system are absent from guest memory, the host validates every spatial query and market action before state changes occur.",
    scenario: "wasm",
    focusNode: "wasm",
    nextTeaser: "Step 3 traces how mediated handles block prompt-injected escape attempts and cross-agent budget spend."
  },
  {
    step: 3,
    title: "Mediated LLM and tool calls outside the guest boundary",
    terms: ["confused deputy", "caveat", "tools"],
    body: "Within a WebAssembly component, a prompt-injected guest cannot bypass `CapabilityManager` or spend another agent's budget (whereas in plain Python this separation is architectural logic rather than a runtime boundary). Every LLM or Goose tool request passes through `ModelAccess` to `CapabilityManager`, which enforces narrowing `CaveatSet` rules and fail-closed `revoke()` checks before calling a backend such as `GatewayClient`.",
    scenario: "attack",
    focusNode: "capmgr",
    nextTeaser: "Step 4 compares how WebAssembly, Endo.js under SES, Rust, and Python realize the shared WIT contract."
  },
  {
    step: 4,
    title: "One WIT interface across language ports and confinement layers",
    terms: ["SES lockdown", "POLA"],
    body: "Each port follows `baseagent-abm.wit` with its own enforcement mechanism. A deployer-built Wasmtime host isolates guest component memory (Layer B), while Endo.js under SES freezes capability closures with `harden()` in this page (Layer A) and Rust enforces ownership at compile time. Python enforces capability scope through object-graph structure and can be paired with a deployer-built operating-system sandbox (Layer C, verified on Linux).",
    scenario: "ports",
    focusNode: "ports",
    nextTeaser: "Answer the check below to test how these boundaries interact, or switch to free exploration."
  }
];

export const WASM_RECALL_QUIZ = {
  question: "Suppose a prompt-injected guest inside a WebAssembly component attempts to read the LLM API key or spend another agent's budget. Which mechanism prevents it?",
  options: [
    {
      id: "a",
      label: "Guest memory excludes the backend and host OS, while ModelAccess binds each handle to a single agent identifier and budget",
      correct: true,
      feedback: "Correct. Layer B component isolation keeps the backend and filesystem out of guest memory, while CapabilityManager binds each ModelAccess handle to one agent identifier, budget, and CaveatSet (a confused-deputy property demonstrated by named tests)."
    },
    {
      id: "b",
      label: "Python's __slots__ prevents reflection within the host process",
      correct: false,
      feedback: "Incorrect. Within a single Python process, reflection can reach around __slots__, as demonstrated by `test_honest_ceiling_reflection_can_reach_backend_in_python`. Runtime isolation against untrusted code requires an external boundary such as SES (Layer A), a WebAssembly component host (Layer B), or an operating-system sandbox (Layer C)."
    },
    {
      id: "c",
      label: "Plain rule-based agents also run inside WebAssembly sandboxes to block leaks",
      correct: false,
      feedback: "Incorrect. Plain agents hold no LLM capability and therefore bypass both the LLM checkpoint and any runtime sandbox, operating directly against their endowments (whose lookup overhead has not been benchmarked)."
    }
  ]
};

export const WASM_SCENARIOS = {
  wasm: {
    id: "wasm",
    label: "WASM Sandbox (Layer B)",
    summary: "An LLM-augmented agent runs inside a deployer-built WebAssembly Component host bound to the augmented-agent world in wit/baseagent-abm.wit. Because the LLM backend and host operating system are absent from the guest instance, every spatial read or market order must clear host validation.",
    activeNodes: ["model", "endowment", "wasm", "guest", "capmgr", "tools"],
    activeEdges: ["e-model-endow", "e-endow-guest", "e-guest-capmgr", "e-capmgr-tools"],
    blockedEdges: ["e-attack-inherit", "e-attack-direct"]
  },
  plain: {
    id: "plain",
    label: "Plain Agent (No LLM Checkpoint)",
    summary: "A plain rule-based agent operates in the plain-agent WIT world with only simulation capabilities such as rng, locale, or market. Because its world omits the model-access import, it bypasses both the LLM checkpoint and any sandbox boundary.",
    activeNodes: ["model", "endowment", "guest", "ports"],
    activeEdges: ["e-model-endow", "e-endow-guest"],
    blockedEdges: []
  },
  attack: {
    id: "attack",
    label: "Prompt-Injection Refusal",
    summary: "When a prompt-injected guest attempts to inherit Model authority, call the LLM backend directly, or spend another agent's budget, the API blocks each path because the agent holds no model reference and its ModelAccess handle is bound to a single agent identifier and budget without exposing the backend. Because Python reflection can still reach around those objects (as a shipped test demonstrates), runtime enforcement against untrusted code requires a deployer-built WebAssembly, SES, or operating-system sandbox.",
    activeNodes: ["wasm", "guest", "capmgr", "endowment"],
    activeEdges: ["e-guest-capmgr"],
    blockedEdges: ["e-attack-inherit", "e-attack-direct"]
  },
  ports: {
    id: "ports",
    label: "Multi-Port Stack (WASM · Endo.js · Rust)",
    summary: "The language ports follow a common WIT contract (baseagent-abm.wit) across distinct enforcement mechanisms: component isolation in a deployer-built Wasmtime harness (Layer B), closure hardening under Endo.js and SES (Layer A), compile-time ownership in Rust (ports/rust/), and object-graph discipline in Python (optionally wrapped in a deployer-built Linux operating-system sandbox at Layer C).",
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

export const BIB_STANDARDS = [
  "Each model's founding bibliography separates the initial conceptual introduction from the canonical spatial or algorithmic formalization and the primary empirical benchmark.",
  "Every follow-on entry must contribute a specific analytical advance (such as a formal proof, an empirical test, an independent replication, or a boundary critique), excluding passing citations.",
  "Follow-on selections prioritize peer-reviewed journal articles, refereed conference proceedings, and academic monographs, while canonical working papers and technical reports carry explicit tier labels.",
  "Every DOI was checked against its title, publication year, and venue at compilation, while works without a DOI link to stable institutional archives (JSTOR, JASSS, Brookings, HPE Labs, IFAAMAS, or the authors' repository archive for the provisional DGA working paper).",
  "Each model's bibliography includes studies that test boundary conditions or identify where the founding result breaks down.",
  "Selections span early methodological consolidation and subsequent extensions across independent research groups.",
  "Repository-curated entries record their provenance, flagging working papers co-authored by project contributors alongside independent peer-reviewed literature."
];

export const MODEL_BIBLIOGRAPHIES = {
  schelling: {
    title: "Schelling Segregation",
    shortFounding: "Schelling (1969, 1971)",
    founding: [
      {
        authors: "Schelling, Thomas C.",
        year: 1969,
        title: "Models of Segregation",
        venue: "The American Economic Review 59 (2): 488–493",
        tier: "Peer-reviewed",
        delta: "Founding",
        linkLabel: "JSTOR 1823701",
        url: "https://www.jstor.org/stable/1823701",
        note: "Schelling introduces the tipping and bounded-neighborhood models in which pronounced aggregate sorting emerges even when individuals hold only mild preferences against local minority status."
      },
      {
        authors: "Schelling, Thomas C.",
        year: 1971,
        title: "Dynamic Models of Segregation",
        venue: "The Journal of Mathematical Sociology 1 (2): 143–186",
        tier: "Peer-reviewed",
        delta: "Canonical spatial formulation",
        linkLabel: "DOI: 10.1080/0022250X.1971.9989794",
        url: "https://doi.org/10.1080/0022250X.1971.9989794",
        note: "This paper develops the two-dimensional checkerboard lattice, tolerance schedules, and local threshold movement rules implemented in baseAgent's Schelling engine."
      }
    ],
    substantive: [
      {
        authors: "Clark, William A. V.",
        year: 1991,
        title: "Residential Preferences and Neighborhood Racial Segregation: A Test of the Schelling Segregation Model",
        venue: "Demography 28 (1): 1–19",
        tier: "Peer-reviewed",
        delta: "Empirical test",
        linkLabel: "DOI: 10.2307/2061333",
        url: "https://doi.org/10.2307/2061333",
        note: "Using multi-city U.S. survey responses, Clark tests Schelling's threshold schedule and finds that empirical own-group preferences produce marked residential segregation even when households accept integrated neighborhoods."
      },
      {
        authors: "Zhang, Junfu",
        year: 2004,
        title: "Residential Segregation in an All-Integrationist World",
        venue: "Journal of Economic Behavior & Organization 54 (4): 533–550",
        tier: "Peer-reviewed",
        delta: "Formal proof",
        linkLabel: "DOI: 10.1016/j.jebo.2003.03.005",
        url: "https://doi.org/10.1016/j.jebo.2003.03.005",
        note: "Zhang recasts residential sorting as a stochastic evolutionary game with endogenous housing prices and proves that segregation remains the unique stochastically stable state even when all agents prefer integration."
      },
      {
        authors: "Bruch, Elizabeth E., and Robert D. Mare",
        year: 2006,
        title: "Neighborhood Choice and Neighborhood Change",
        venue: "American Journal of Sociology 112 (3): 667–709",
        tier: "Peer-reviewed",
        delta: "Empirical + ABM extension",
        linkLabel: "DOI: 10.1086/507856",
        url: "https://doi.org/10.1086/507856",
        note: "By pairing discrete-choice mobility estimates from survey data with spatial simulations, Bruch and Mare show that continuous preference functions alter aggregate sorting dynamics relative to Schelling's step threshold."
      },
      {
        authors: "Fossett, Mark",
        year: 2006,
        title: "Ethnic Preferences, Social Distance Dynamics, and Residential Segregation: Theoretical Explorations Using Simulation Analysis",
        venue: "Journal of Mathematical Sociology 30 (3–4): 185–273",
        tier: "Peer-reviewed",
        delta: "Multi-group extension",
        linkLabel: "DOI: 10.1080/00222500500544052",
        url: "https://doi.org/10.1080/00222500500544052",
        note: "Fossett generalizes the checkerboard lattice to multi-ethnic populations subject to housing-market constraints and status differences, testing how neighborhood radius and mobility rules affect equilibrium segregation."
      },
      {
        authors: "Vinković, Dejan, and Alan Kirman",
        year: 2006,
        title: "A Physical Analogue of the Schelling Model",
        venue: "Proceedings of the National Academy of Sciences 103 (51): 19261–19265",
        tier: "Peer-reviewed",
        delta: "Formal analysis",
        linkLabel: "DOI: 10.1073/pnas.0609371103",
        url: "https://doi.org/10.1073/pnas.0609371103",
        note: "The discrete Schelling lattice is mapped onto a continuous physical surface-tension analog that accounts for cluster coarsening and phase separation."
      },
      {
        authors: "Pancs, Romans, and Nicolaas J. Vriend",
        year: 2007,
        title: "Schelling's Spatial Proximity Model of Segregation Revisited",
        venue: "Journal of Public Economics 91 (1–2): 1–24",
        tier: "Peer-reviewed",
        delta: "Critique / boundary",
        linkLabel: "DOI: 10.1016/j.jpubeco.2006.03.008",
        url: "https://doi.org/10.1016/j.jpubeco.2006.03.008",
        note: "Analytical proofs and simulation runs demonstrate that stark segregation persists even when agents hold strictly single-peaked preferences centered on 50/50 neighborhood integration."
      }
    ]
  },
  sugarscape: {
    title: "Sugarscape",
    shortFounding: "Epstein & Axtell (1996)",
    founding: [
      {
        authors: "Epstein, Joshua M., and Robert L. Axtell",
        year: 1996,
        title: "Growing Artificial Societies: Social Science from the Bottom Up",
        venue: "Brookings Institution Press / The MIT Press (Ch. 2, ISBN 9780262550253)",
        tier: "Book",
        delta: "Founding",
        linkLabel: "DOI: 10.7551/mitpress/3374.001.0001",
        url: "https://doi.org/10.7551/mitpress/3374.001.0001",
        note: "Chapter 2 introduces the baseline Sugarscape environment, combining a regrowing resource field (rule G) with heterogeneous agent vision and metabolism (rule M) to generate carrying capacity and skewed wealth distributions."
      }
    ],
    substantive: [
      {
        authors: "Axtell, Robert, Robert Axelrod, Joshua M. Epstein, and Michael D. Cohen",
        year: 1996,
        title: "Aligning Simulation Models: A Case Study and Results",
        venue: "Computational and Mathematical Organization Theory 1 (2): 123–141",
        tier: "Peer-reviewed",
        delta: "Replication / docking",
        linkLabel: "DOI: 10.1007/BF01299065",
        url: "https://doi.org/10.1007/BF01299065",
        note: "By re-implementing Axelrod's cultural dissemination model on Sugarscape, the authors establish model-alignment ('docking') methods and show how spatial ABMs can depend on subtle scheduling and tie-breaking choices."
      },
      {
        authors: "Epstein, Joshua M.",
        year: 1999,
        title: "Agent-Based Computational Models and Generative Social Science",
        venue: "Complexity 4 (5): 41–60",
        tier: "Peer-reviewed",
        delta: "Methodological foundation",
        linkLabel: "DOI: 10.1002/(SICI)1099-0526(199905/06)4:5<41::AID-CPLX9>3.0.CO;2-F",
        url: "https://doi.org/10.1002/(SICI)1099-0526(199905/06)4:5<41::AID-CPLX9>3.0.CO;2-F",
        note: "Epstein articulates the methodological program of generative social science ('if you didn't grow it, you didn't explain it'), drawing on Sugarscape's emergent wealth skew and carrying capacity as primary examples."
      },
      {
        authors: "Axtell, Robert L., Joshua M. Epstein, Jeffrey S. Dean, et al.",
        year: 2002,
        title: "Population Growth and Collapse in a Multiagent Model of the Kayenta Anasazi in Long House Valley",
        venue: "Proceedings of the National Academy of Sciences 99 (suppl. 3): 7275–7279",
        tier: "Peer-reviewed",
        delta: "Empirical extension",
        linkLabel: "DOI: 10.1073/pnas.092080799",
        url: "https://doi.org/10.1073/pnas.092080799",
        note: "The Artificial Anasazi study adapts Sugarscape's spatial resource-harvesting rules to paleoclimatic and archaeological records from Long House Valley to evaluate demographic growth, settlement clustering, and collapse."
      },
      {
        authors: "Lansing, J. Stephen",
        year: 2002,
        title: "'Artificial Societies' and the Social Sciences",
        venue: "Artificial Life 8 (3): 279–292",
        tier: "Peer-reviewed",
        delta: "Critique / assessment",
        linkLabel: "DOI: 10.1162/106454602320991864",
        url: "https://doi.org/10.1162/106454602320991864",
        note: "Lansing examines Epstein and Axtell's artificial-society program and identifies where bottom-up spatial simulation complements or departs from closed-form social theory."
      },
      {
        authors: "Bigbee, Anthony, Claudio Cioffi-Revilla, and Sean Luke",
        year: 2007,
        title: "Replication of Sugarscape Using MASON",
        venue: "Agent-Based Approaches in Economic and Social Complex Systems IV (Springer): 183–190",
        tier: "Peer-reviewed",
        delta: "Cross-platform replication",
        linkLabel: "DOI: 10.1007/978-4-431-71307-4_20",
        url: "https://doi.org/10.1007/978-4-431-71307-4_20",
        note: "An independent replication of Sugarscape in MASON surfaces underspecified implementation details (including tie-breaking, activation order, and growback timing) and tests which aggregate regularities remain invariant."
      },
      {
        authors: "Izquierdo, Luis R., Segismundo S. Izquierdo, José Manuel Galán, and José Ignacio Santos",
        year: 2009,
        title: "Techniques to Understand Computer Simulations: Markov Chain Analysis",
        venue: "Journal of Artificial Societies and Social Simulation 12 (1): 6",
        tier: "Peer-reviewed",
        delta: "Formal analysis & boundary",
        linkLabel: "JASSS 12/1/6",
        url: "https://www.jasss.org/12/1/6.html",
        note: "Representing Sugarscape foraging and starvation as a finite-state Markov chain reveals how strict versus weak boundary inequalities (sugar <= 0 versus sugar < 0) alter long-run survival."
      }
    ]
  },
  dga: {
    title: "Sugarscape with Trade (DGA)",
    shortFounding: "Epstein & Axtell (1996, Ch. 4) · Johnson et al. (2025)",
    founding: [
      {
        authors: "Epstein, Joshua M., and Robert L. Axtell",
        year: 1996,
        title: "Growing Artificial Societies: Social Science from the Bottom Up (Ch. 4: Sugar and Spice)",
        venue: "Brookings Institution Press / The MIT Press (ISBN 9780262550253)",
        tier: "Book",
        delta: "Founding exchange substrate",
        linkLabel: "DOI: 10.7551/mitpress/3374.001.0001",
        url: "https://doi.org/10.7551/mitpress/3374.001.0001",
        note: "Chapter 4 adds a second resource (spice), Cobb-Douglas welfare, reservation prices derived from marginal rates of substitution, and local bilateral exchange (rule T)."
      },
      {
        authors: "Johnson, Zachary, James Lee Caton Jr., Dragan Miljkovic, and Veeshan Rayamajhee",
        year: 2025,
        title: "The Market Algorithm as Distributed Genetic Algorithm",
        venue: "Working Paper, North Dakota State University (provisional)",
        tier: "Working paper",
        delta: "DGA formulation · project-author provenance",
        linkLabel: "NDSU Sugarscape Archive",
        url: "https://github.com/zacharyejohnson/Academics/tree/main/Sugarscape",
        note: "Building on Chapter 4 bilateral exchange, this working paper introduces heritable trading parameters (target ratio γ, reproduction threshold θ, and mutation rate r) alongside social herding to model market exchange as a distributed genetic algorithm."
      }
    ],
    substantive: [
      {
        authors: "Alchian, Armen A.",
        year: 1950,
        title: "Uncertainty, Evolution, and Economic Theory",
        venue: "Journal of Political Economy 58 (3): 211–221",
        tier: "Peer-reviewed",
        delta: "Evolutionary foundation",
        linkLabel: "DOI: 10.1086/256940",
        url: "https://doi.org/10.1086/256940",
        note: "Alchian grounds economic selection in realized survival and imitation rather than individual profit maximization, providing the theoretical basis for the DGA model's non-optimizing breeds and herding rules."
      },
      {
        authors: "Holland, J. H.",
        year: 1962,
        title: "Outline for a Logical Theory of Adaptive Systems",
        venue: "Journal of the ACM 9 (3): 297–314",
        tier: "Peer-reviewed",
        delta: "GA foundation",
        linkLabel: "DOI: 10.1145/321127.321128",
        url: "https://doi.org/10.1145/321127.321128",
        note: "Holland sets out the formal structure of population-level adaptive search and genetic operators that underlies the distributed genetic-algorithm interpretation of decentralized trade."
      },
      {
        authors: "Booker, L. B., D. E. Goldberg, and J. H. Holland",
        year: 1989,
        title: "Classifier Systems and Genetic Algorithms",
        venue: "Artificial Intelligence 40 (1–3): 235–282",
        tier: "Peer-reviewed",
        delta: "Classifier-system extension",
        linkLabel: "DOI: 10.1016/0004-3702(89)90050-7",
        url: "https://doi.org/10.1016/0004-3702(89)90050-7",
        note: "Classifier systems combine genetic search with local credit assignment among rule-governed agents, clarifying how bounded traders can evolve heritable exchange rules through local survival."
      },
      {
        authors: "Axtell, Robert",
        year: 2005,
        title: "The Complexity of Exchange",
        venue: "The Economic Journal 115 (504): F193–F210",
        tier: "Peer-reviewed",
        delta: "Formal exchange analysis",
        linkLabel: "DOI: 10.1111/j.1468-0297.2005.01001.x",
        url: "https://doi.org/10.1111/j.1468-0297.2005.01001.x",
        note: "Axtell generalizes decentralized bilateral exchange to interaction graphs and analyzes its computational complexity, transient price dispersion, and non-Walrasian convergence without a central auctioneer."
      },
      {
        authors: "Felin, Teppo, Stuart Kauffman, Roger Koppl, and Giuseppe Longo",
        year: 2014,
        title: "Economic Opportunity and Evolution: Beyond Landscapes and Bounded Rationality",
        venue: "Strategic Entrepreneurship Journal 8 (4): 269–282",
        tier: "Peer-reviewed",
        delta: "Evolutionary critique",
        linkLabel: "DOI: 10.1002/sej.1184",
        url: "https://doi.org/10.1002/sej.1184",
        note: "The authors challenge fixed-landscape optimization in evolutionary economics, a critique reflected in the contrast between static Cobb-Douglas traders and open-ended evolving behavioral breeds."
      },
      {
        authors: "Bowles, Samuel, Alan Kirman, and Rajiv Sethi",
        year: 2017,
        title: "Retrospectives: Friedrich Hayek and the Market Algorithm",
        venue: "Journal of Economic Perspectives 31 (3): 215–230",
        tier: "Peer-reviewed",
        delta: "Market-algorithm synthesis",
        linkLabel: "DOI: 10.1257/jep.31.3.215",
        url: "https://doi.org/10.1257/jep.31.3.215",
        note: "This retrospective interprets Hayek's dispersed-knowledge argument as a distributed market algorithm executed through local bilateral trades, connecting Austrian price theory to the DGA model."
      }
    ]
  },
  zi: {
    title: "Zero-Intelligence Traders",
    shortFounding: "Gode & Sunder (1993)",
    founding: [
      {
        authors: "Gode, Dhananjay K., and Shyam Sunder",
        year: 1993,
        title: "Allocative Efficiency of Markets with Zero-Intelligence Traders: Market as a Partial Substitute for Individual Rationality",
        venue: "Journal of Political Economy 101 (1): 119–137",
        tier: "Peer-reviewed",
        delta: "Founding",
        linkLabel: "DOI: 10.1086/261868",
        url: "https://doi.org/10.1086/261868",
        note: "Gode and Sunder introduce unconstrained (ZI-U) and budget-constrained (ZI-C) zero-intelligence traders in a continuous double auction, showing that market rules and a no-loss constraint produce near-complete allocative efficiency without individual optimization."
      }
    ],
    substantive: [
      {
        authors: "Gode, Dhananjay K., and Shyam Sunder",
        year: 1997,
        title: "What Makes Markets Allocationally Efficient?",
        venue: "The Quarterly Journal of Economics 112 (2): 603–630",
        tier: "Peer-reviewed",
        delta: "Formal decomposition",
        linkLabel: "DOI: 10.1162/003355397555307",
        url: "https://doi.org/10.1162/003355397555307",
        note: "This follow-on analysis decomposes residual inefficiency under ZI-C trading into extra-marginal transactions, path dependence in trade order, and unexecuted intra-marginal surplus."
      },
      {
        authors: "Cliff, Dave, and Janet Bruten",
        year: 1997,
        title: "Minimal-Intelligence Agents for Bargaining Behaviors in Market-Based Environments",
        venue: "Technical Report HPL-97-91, Hewlett-Packard Laboratories",
        tier: "Technical report",
        delta: "Critique & ZIP extension",
        linkLabel: "HPE Labs Archive PDF",
        url: "https://www.labs.hpe.com/techreports/97/HPL-97-91.pdf",
        note: "After showing that ZI-C transaction prices fail to converge when supply and demand schedules are asymmetric, Cliff and Bruten introduce adaptive Zero-Intelligence-Plus (ZIP) margin updates that restore convergence."
      },
      {
        authors: "Gjerstad, S., and J. Dickhaut",
        year: 1998,
        title: "Price Formation in Double Auctions",
        venue: "Games and Economic Behavior 22 (1): 1–29",
        tier: "Peer-reviewed",
        delta: "Belief-based GD extension",
        linkLabel: "DOI: 10.1006/game.1997.0576",
        url: "https://doi.org/10.1006/game.1997.0576",
        note: "Belief-based (GD) traders estimate bid and ask acceptance probabilities from recent order history, producing rapid price convergence to competitive equilibrium in double auctions."
      },
      {
        authors: "Brewer, Paul J., Maria Huang, Brad Nelson, and Charles R. Plott",
        year: 2002,
        title: "On the Behavioral Foundations of the Law of Supply and Demand: Human Convergence and Robot Randomness",
        venue: "Experimental Economics 5 (3): 179–208",
        tier: "Peer-reviewed",
        delta: "Experimental human-vs-ZI test",
        linkLabel: "DOI: 10.1023/A:1020871917917",
        url: "https://doi.org/10.1023/A:1020871917917",
        note: "Laboratory experiments compare human subjects against ZI-C robots under asymmetric and shifting schedules to separate institutional discipline from strategic adaptation."
      },
      {
        authors: "Farmer, J. Doyne, Paolo Patelli, and Ilija I. Zovko",
        year: 2005,
        title: "The Predictive Power of Zero Intelligence in Financial Markets",
        venue: "Proceedings of the National Academy of Sciences 102 (6): 2254–2259",
        tier: "Peer-reviewed",
        delta: "Empirical financial validation",
        linkLabel: "DOI: 10.1073/pnas.0409157102",
        url: "https://doi.org/10.1073/pnas.0409157102",
        note: "Zero-intelligence order-flow equations estimated on London Stock Exchange limit-order books account for observed bid-ask spreads and price-diffusion rates."
      },
      {
        authors: "Ladley, Daniel",
        year: 2012,
        title: "Zero Intelligence in Economics and Finance",
        venue: "The Knowledge Engineering Review 27 (2): 273–289",
        tier: "Peer-reviewed",
        delta: "Comparative benchmark synthesis",
        linkLabel: "DOI: 10.1017/S0269888912000173",
        url: "https://doi.org/10.1017/S0269888912000173",
        note: "Ladley surveys two decades of zero-intelligence market research across continuous double auctions, call markets, and limit-order books, comparing ZI-C against ZIP, GD, and human subjects."
      }
    ]
  },
  axtell: {
    title: "Axtell Firms",
    shortFounding: "Axtell (1999)",
    founding: [
      {
        authors: "Axtell, Robert L.",
        year: 1999,
        title: "The Emergence of Firms in a Population of Agents: Local Increasing Returns, Unstable Nash Equilibria, and Power Law Size Distributions",
        venue: "Working Paper No. 3, Center on Social and Economic Dynamics, Brookings Institution (SFI WP 99-03-019)",
        tier: "Working paper",
        delta: "Founding",
        linkLabel: "Brookings Permalink",
        url: "https://www.brookings.edu/articles/the-emergence-of-firms-in-a-population-of-agents-local-increasing-returns-unstable-nash-equilibria-and-power-law-size-distributions/",
        note: "Axtell formulates an endogenous firm-formation model in which agents with Cobb-Douglas income-leisure preferences sort into teams under local increasing returns and equal-sharing free-riding, generating power-law firm-size distributions."
      }
    ],
    substantive: [
      {
        authors: "Axtell, Robert L.",
        year: 2001,
        title: "Zipf Distribution of U.S. Firm Sizes",
        venue: "Science 293 (5536): 1818–1820",
        tier: "Peer-reviewed",
        delta: "Empirical Zipf benchmark",
        linkLabel: "DOI: 10.1126/science.1062081",
        url: "https://doi.org/10.1126/science.1062081",
        note: "U.S. Census Bureau microdata establish that empirical firm sizes follow a Zipf power law across six orders of magnitude, providing the target distribution for Axtell's agent-based firm model."
      },
      {
        authors: "Delli Gatti, Domenico, Corrado Di Guilmi, Edoardo Gaffeo, Gianfranco Giulioni, Mauro Gallegati, and Antonio Palestrini",
        year: 2005,
        title: "A New Approach to Business Fluctuations: Heterogeneous Interacting Agents, Scaling Laws and Financial Fragility",
        venue: "Journal of Economic Behavior & Organization 56 (4): 489–512",
        tier: "Peer-reviewed",
        delta: "Macro-credit extension",
        linkLabel: "DOI: 10.1016/j.jebo.2003.10.012",
        url: "https://doi.org/10.1016/j.jebo.2003.10.012",
        note: "Incorporating credit networks and balance-sheet fragility into agent-based firm dynamics reproduces power-law firm sizes alongside tent-shaped growth rates and aggregate output fluctuations."
      },
      {
        authors: "Bottazzi, Giulio, and Angelo Secchi",
        year: 2006,
        title: "Explaining the Distribution of Firm Growth Rates",
        venue: "RAND Journal of Economics 37 (2): 235–256",
        tier: "Peer-reviewed",
        delta: "Empirical growth-rate constraint",
        linkLabel: "DOI: 10.1111/j.1756-2171.2006.tb00014.x",
        url: "https://doi.org/10.1111/j.1756-2171.2006.tb00014.x",
        note: "Bottazzi and Secchi derive a stochastic micro-mechanism for Laplace (tent-shaped) firm growth-rate distributions and variance scaling that constrains empirical calibration of firm-dynamics ABMs."
      },
      {
        authors: "Gabaix, Xavier",
        year: 2011,
        title: "The Granular Origins of Aggregate Fluctuations",
        venue: "Econometrica 79 (3): 733–772",
        tier: "Peer-reviewed",
        delta: "Analytical macro proof",
        linkLabel: "DOI: 10.3982/ECTA8769",
        url: "https://doi.org/10.3982/ECTA8769",
        note: "Gabaix proves that when firm sizes follow Axtell's heavy-tailed Zipf distribution, idiosyncratic shocks to large firms do not cancel out in the aggregate and instead drive macroeconomic fluctuations."
      },
      {
        authors: "Guerrero, Omar A., and Robert L. Axtell",
        year: 2013,
        title: "Employment Growth through Labor Flow Networks",
        venue: "PLoS ONE 8 (5): e60808",
        tier: "Peer-reviewed",
        delta: "Empirical network extension",
        linkLabel: "DOI: 10.1371/journal.pone.0060808",
        url: "https://doi.org/10.1371/journal.pone.0060808",
        note: "Finnish employer-employee microdata are used to embed Axtell's firm-formation mechanism in empirical labor-flow networks and test worker-mobility dynamics."
      },
      {
        authors: "Axtell, Robert L.",
        year: 2016,
        title: "120 Million Agents Self-Organize into 6 Million Firms: A Model of the U.S. Private Sector",
        venue: "Proceedings of AAMAS '16: 806–816",
        tier: "Refereed conference",
        delta: "1:1 U.S. scale-up",
        linkLabel: "IFAAMAS Proceedings PDF",
        url: "https://www.ifaamas.org/Proceedings/aamas2016/pdfs/p806.pdf",
        note: "Axtell scales the 1999 team-production model to 120 million worker agents and 6 million firms, matching U.S. empirical distributions for firm size, firm age, job tenure, and labor flows."
      }
    ]
  }
};

export const DOCS_NAV = [
  { group: "Get started", items: [
    { label: "Who is baseAgent for", href: "./who-is-it-for/", desc: "Guidance by research role, recommended starting paths, and cases where baseAgent is the wrong tool." },
    { label: "Install & first model", href: "./getting-started/", desc: "Editable installation from a Git checkout or signed tag (Python 3.11+ with zero runtime dependencies, not distributed on PyPI) and a minimal endowed model." },
    { label: "Tutorial: ZI vs LLM traders", href: "./tutorial/", desc: "Walkthrough of a continuous double-auction study comparing zero-intelligence and LLM traders." },
    { label: "FAQ", href: "./faq/", desc: "Answers on installation, version pins, LLM costs, language ports, related ABM frameworks, and Experiment 1." },
  ]},
  { group: "How it works & Models", items: [
    { label: "Architecture", href: "./architecture/", desc: "Core modules, the execution sequence of a simulation step, and which layer enforces each constraint." },
    { label: "Concepts", href: "./concepts/", desc: "Agents, endowments, the model as authority root, capability-blind scheduling, and spatial views." },
    { label: "The augmented tier", href: "./augmented-tier/", desc: "Opt-in LLM handles, narrowing caveats, per-agent budgets, and fail-closed call-time revocation." },
    { label: "Security model", href: "./security-model/", desc: "Threat assumptions, confused-deputy separation, external confinement layers, and permanent limits." },
    { label: "Six Reference Models", href: "./models/", desc: "Implementations of Schelling segregation, Sugarscape, Sugarscape with trade (DGA), ZI traders, the CDA market, and Axtell firms." },
    { label: "Guides", href: "./guides/", desc: "Practical guides covering model construction, capability design, the script harness, reproducibility, porting, and visualization." },
    { label: "Ports", href: "./ports/", desc: "The Python reference package, the browser Endo.js/SES port, native ports in C, C++, Rust, and Julia, and the shared WIT and trace specifications." },
  ]},
  { group: "Reference & Project", items: [
    { label: "Full API Reference (MkDocs)", href: "./api-reference/", desc: "Static multi-page reference covering all 22 versioned public modules." },
    { label: "Glossary, WIT, CLI & Schemas", href: "./reference/glossary/", desc: "Terminology definitions, command-line verification tools, the script-card contract, and JSON trace schemas." },
    { label: "Stability & Honest Ceiling", href: "./stability/", desc: "Semantic-versioning commitments, deprecation policy, and the boundary between architectural logic and runtime sandboxing." },
    { label: "Known limitations", href: "./known-limitations/", desc: "Details on Python reflection, LocaleView neighbor facets, and Linux-only verification of the OS sandbox wrapper." },
    { label: "Classic Explorer", href: "./explorer/index.html", desc: "Standalone four-view Endo.js simulation explorer preserved at its original route." },
  ]}
];

export const AUDIENCES = {
  abm: {
    id: "abm",
    label: "ABM Modeler",
    tagline: "Coming from NetLogo, Mesa, MASON, Repast, or Agents.jl",
    summary: "You write ordinary agents with state and step(), supported by spatial grids, seeded random substreams, metric collection, and six canonical reference models. The plain modeling path is complete and tested, while each agent's Endowment makes explicit which parts of the world it can touch (though endowment-lookup overhead in Python has not been benchmarked). Within the 1.x series, neighbor views require expose= beside any LLM capability, and Python reflection can reach around endowments inside a single process.",
    snippet: `from baseagent import Agent

class Trader(Agent):
    def step(self):
        rng = self.cap("rng")        # RNGStream wrapping stdlib random
        market = self.cap("market")  # MarketHandle, no model back-ref
        market.post_bid(rng.randint(10, 50))`,
    nextLinks: [
      { label: "Run Sugarscape live", action: "model:sugarscape" },
      { label: "Open Endowments Lab", action: "view:endowments" },
      { label: "Install & first model", href: "./getting-started/" },
      { label: "ABM modelers path", href: "./who-is-it-for/#abm-modellers" },
    ]
  },
  econ: {
    id: "econ",
    label: "LLM Economist",
    tagline: "Running mixed rule-based and LLM-trader market experiments",
    summary: "In baseAgent, the capability grant itself serves as an experimental treatment variable. The baseagent.markets.cda package provides three double-auction institutions, standard rule-based strategies (ZI-C, ZI-U, TAKE, ZIP, and GD), information treatments delivered as capabilities, and an opt-in LLM tier with an offline ScriptedBackend. Rule-based arms reproduce to a trace hash from pinned releases, whereas LLM arms can be re-executed under the runbook but do not replay identically.",
    snippet: `from augment import CapabilityManager, CaveatSet, max_prompt_len
from augment.sealed import ScriptedBackend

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
    tagline: "Translating z-Tree human-subject treatments into agent-based models",
    summary: "ZTreeTranslation is a contributor-level guide in the repository (rather than a packaged Python module) that maps z-Tree 4.1 tables and stages onto endowed agents across C, C++, Rust, Python, Julia, JavaScript, and Endo.js under SES. It works through a public-goods game and a contracts-table double auction, though its mappings have not yet been tested against a live z-Tree installation.",
    snippet: `# z-Tree subject -> baseAgent agent (sketch; see the
# ZTreeTranslation guide in the repository)
from baseagent import Agent, Model

class Subject(Agent):
    def step(self):
        rng = self.cap("rng")                # the only grant
        self.contribution = rng.randint(0, 20)  # scripted policy stand-in

m = Model(seed=1)
for i in range(4):
    m.add(Subject(i, m.endow(rng=m.rng_substream(i))))
m.run(10)`,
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
    tagline: "Evaluating least authority, confused-deputy separation, and confinement layers",
    summary: "The documentation pairs each security claim with its enforcing layer and the named tests that exercise it. Augmented agents hold a ModelAccess handle bound to a single agent identifier and budget rather than the LLM backend, with caveats that only narrow authority and fail-closed revocation on the next call. Confused-deputy separation is demonstrated by tests rather than formally proven (and requires expose= on every LocaleView in mixed models), while runtime confinement against untrusted code requires a deployer-built SES, WebAssembly, or operating-system sandbox rather than plain Python alone.",
    snippet: `// Real Endo.js under SES lockdown() running in this page:
const model = new Model(42), grid = new Grid(5, 5, true);
const a1 = new Agent("a1"); grid.place(a1, [2, 2]);
const locale = makeLocaleView(grid, a1, 1, true, 1, { expose: ["kind"] });
a1.endowment = model.endow({ rng: model.rngSubstream("a1"), locale });
a1.cap("grid"); // -> throws CapabilityError`,
    nextLinks: [
      { label: "Open Endowments Lab", action: "view:endowments" },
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
      pyEquiv: 'endowment.augmented(model=handle)  # raises ValueError if "model" is already held or a raw LocaleView is present'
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
    pyEquiv: "endowment.names()  # Python: __slots__ + a private dict copy (discipline, not a runtime boundary)"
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
