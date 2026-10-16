"""Source of data/items.json: the integration plan's work items (python3 scripts/items_source.py). Edit here.

Each item is a node of the plan DAG (figures/dags/plan_source.py draws it). Fields:
  tier          0 versioning and safety net · 1 specifications, reviews and additions that touch no pinned file ·
                2 baseAgent 0.2: one v15 market · 3 Experiment 1 on 0.2 and the 0.2.0 release · 4 cross-port
                conformance · 5 the final runs, and after (labels in TIERS below)
  depends_on    items that must be done first (the plan DAG's edges); a tier never precedes a dependency's tier
  touches       files or directories changed; `pinned` is computed against Experiment 1's pinned set
  version       "0.1" (allowed on the frozen 0.1 line: documentation and additive tooling only) or "0.2"
  components    integration-matrix rows whose depth or annotation the item changes; "-> depth" marks a depth change
                (drawn in I2), any other text an annotation at the same depth
  refs          findings and gaps this item answers (integration review G-xx/C-xx; ABM audit KF-xx; DAG findings)
"""
import json
import pathlib

D = pathlib.Path(__file__).resolve().parents[1] / "data"
# Experiment 1's pinned set: experiments/agenticcapital_production/identity.py:22-31
PINNED = ["models/zi_traders.py", "augment/llm_choice.py", "augment/manager.py", "augment/caveat.py", "augment/harness.py",
          "baseagent/agent.py", "baseagent/capability.py", "baseagent/model.py", "baseagent/scheduler.py",
          "augment/backends/__init__.py", "augment/backends/openrouter.py", "augment/backends/reply.py",
          "augment/backends/uniformity.py", "augment/backends/uniformity_manifest.py", "experiments/harness/llm_uniformity.json",
          "experiments/harness/uniformity_policy_pin.py", "augment/backends/snapshots/", "experiments/agenticcapital_production/"]

I = []


def item(iid, tier, title, what, why, depends_on, touches, version, verifier, effort, risk, owner, components=None,
         refs=(), decision=None, exp1_effect="none"):
    pinned = sorted({t for t in touches for p in PINNED if t == p or t.startswith(p) or (p.endswith("/") and t.startswith(p))})
    I.append(dict(id=iid, tier=tier, title=title, what=what, why=why, depends_on=list(depends_on), touches=list(touches),
                  pinned=pinned, version=version, verifier=verifier, effort=effort, risk=risk, owner=owner,
                  components=components or {}, refs=list(refs), decision=decision, exp1_effect=exp1_effect))


ORACLE = ("the replay oracle (T0-3) reports zero mismatches: every control seed in the v15 seed blocks re-runs to its "
          "normalized trace hash, and every saved event stream replays to the same trades")
VECT = "the specification's period-rule and per-strategy draw-sequence vectors pass (the full oracle runs at T2-10)"
FIXT = ("until John and Kevin release the results this covers control runs and scripted fixtures only (D9); LLM-arm "
        "replay in the ports is shown after release (T5-2)")
SEC = "@security verdict logged before execution"
PR = "delivered as its own branch and pull request; Jim merges (D19)"
KEVIN = ("Kevin approves it in Jim's consolidated report, made once all changes are tested and validated (D26); "
         "the work proceeds before that")

# ------------------------------------------------------------------------------------------------ Tier 0
item("T0-1", 0, "Freeze the code behind Experiment 1's record as version 0.1",
     "Create an annotated tag v0.1.0 on commit 281a8de (the same commit as harness-a12-v5) and branch release/0.1 from it. "
     "Never move the tag or force-push; exclude release/0.1 from branch clean-ups. In CHANGELOG.md record that 0.1 is that "
     "commit and that the version string alone does not name a code tree (harness-a12-v1 predates _version.py; v1 to v5 "
     "differ). release/0.1 takes framework documentation and security fixes only.",
     "D16. Experiment 1's pilot, screens and control runs came from this commit; they stay attached to v0.1.0 when the "
     "experiment moves to 0.2 for its final runs (D21).", [], ["git tag v0.1.0 (at 281a8de)", "git branch release/0.1", "CHANGELOG.md"],
     "0.1", "`git rev-parse v0.1.0^{commit}` is 281a8de; in a clean checkout of v0.1.0 Experiment 1's offline identity "
     "preflight passes and one recorded control seed re-runs to its recorded trace_sha", "S", "low", "Jim", refs=["D16"], decision=f"Pushing a tag and a branch: {SEC}.")
item("T0-2", 0, "Open version 0.2 for development",
     "After v0.1.0 is on origin: main reports 0.2.0.dev0 (PEP 440); CHANGELOG.md opens `[0.2.0] — Unreleased`; STABILITY.md "
     "states that 0.1 is commit 281a8de, that Experiment 1 moves to 0.2 before its final runs (T5-1), and that ports report "
     "the framework version, the specification version (v15), the Experiment 1 configuration version it was checked "
     "against, and the conformance level they meet.",
     "D16, D21.", ["T0-1"], ["baseagent/_version.py", "CHANGELOG.md", "STABILITY.md"], "0.2",
     "main reports 0.2.0.dev0; v0.1.0 still reports 0.1.0", "S", "low", "Jim", refs=["D16"])
item("T0-3", 0, "Build the replay oracle",
     "A tool that checks any candidate implementation (Python 0.2, a port, the Wasm component) against Experiment 1's record: "
     "(a) re-run every control seed of the v15 seed blocks and compare the normalized trace hash; (b) replay every saved "
     "event stream from its recorded decisions and compare the trades. The normalized hash is the trace hash of the stream "
     "without the `start` event's `code` field, which carries the code identity and so differs for every candidate "
     "(ac_sim.py:307-308); the reference values come from re-running each seed at v0.1.0, confirming the recorded "
     "trace_sha, then normalizing. Offline only: no keys, no .env, scratch copies outside the "
     "repository, reports scanned for local paths. Input allowlist: control results and scripted fixtures; it refuses pilot "
     "directories, LLM-arm records and results/final/ until release (D9).",
     "The acceptance test for every change that touches behaviour, in Python and in every port (D3).",
     ["T0-1"], ["experiments/harness/exp1_replay_oracle.py (new)", "tests/test_exp1_replay_oracle.py (new)"], "0.1",
     "run against v0.1.0 itself: zero mismatches", "L", "medium", "Jim", refs=["D3", "D9"], decision=f"Runs experiment code: {SEC}.")
item("T0-4", 0, "Run the tests and the DAG checks in CI",
     "A GitHub Actions workflow on pull requests for main and release/0.1: pytest (tests needing the nested clone, results "
     "files or live calls skip), figures/dags tests, `build_all.py --check`, and on release/0.1 a guard that the pinned files "
     "are unchanged from v0.1.0. Read-only permissions, no secrets, pull_request only, actions pinned to commit SHAs, "
     "persist-credentials false, timeout and concurrency; no live or paid calls (such tests skip); no proofs extra; never "
     "MATHAGENTS_ENABLED. (Port toolchains join in T4-8.)",
     "No CI runs the Python tests today (ABM audit KF-11).", ["T0-1"], [".github/workflows/tests.yml (new)"], "0.1",
     "the workflow passes on release/0.1 and on main", "S", "low", "Jim", refs=["ABM audit KF-11", "D11"],
     decision=f"A new workflow: {SEC}, as for lean-gates.yml.")
item("T0-5", 0, "Make the integration graph a regression check",
     "A test that rebuilds I1 from the code and compares each component's depth with what the completed tiers promise "
     "(I2 is the target before the final runs).", "Makes 'what changed in the integration' a computed fact.",
     ["T0-4"], ["figures/dags/tests/test_integration_regression.py (new)", "Projects/AgenticCapital/integration/baseagent-integration-plan-2026-10-12/data/item-status.json (new)"], "0.1",
     "passes on main; fails when a depth regresses", "S", "low", "Jim", refs=["DAG toolkit"])
# ------------------------------------------------------------------------------------------------ Tier 1
item("T1-1", 1, "Name baseAgent in the paper",
     "Add the \"Software\" subsection (citation, URL and section filled), stating that model calls are mediated and sealed, not "
     "sandboxed, and that the Lean results are mirrored by tested checks. Revise it at the 0.2.0 release.",
     "Integration review G-01, G-10.", [], ["Projects/AgenticCapital/paper/manuscript.Rmd"], "0.1",
     "the text matches the review's supported-claims list", "S", "low", "Paper authors", refs=["G-01", "G-10"],
     decision="John and Kevin review the text in Jim's consolidated report (D26).")
item("T1-2", 1, "Document the patterns Experiment 1 uses",
     "In augment/README.md (not pinned): client custody of model handles, and the decision protocol's no-substitution mode.",
     "Integration review G-05, G-09.", ["T0-1"], ["augment/README.md"], "0.1", "both patterns documented", "S", "low", "Jim",
     components={"C-08": "adapted (documented)", "C-09": "adapted (documented)"}, refs=["G-05", "G-09"])
item("T1-3", 1, "Export saved event streams to baseagent-trace/v1",
     "A read-only exporter for the saved streams, validated by `python -m baseagent.checks.trace`, so the viewer can show "
     "Experiment 1 runs; same allowlist as T0-3. Exported traces are scanned for local paths (S-8) and are not "
     "published before release.", "Integration review G-06.", ["T0-1"],
     ["experiments/harness/exp1_trace_export.py (new)"], "0.1", "every exported trace passes the check runner", "M", "low", "Jim",
     components={"C-13": "parallel (+ exporter)"}, refs=["G-06"])
item("T1-4", 1, "Add baseAgent's check runners to the preflight",
     "Run `baseagent.checks.manifest` and `checks.drift` against the uniformity manifest and snapshots as an extra offline "
     "preflight; record the reports.", "Uses provenance tooling built since the pin.", ["T0-1"],
     ["operator runbook (Experiment 1 README, Parts B-D)"], "0.1", "both runners PASS on the roster", "S", "low", "Jim",
     components={"C-12": "parallel (+ baseAgent checks)"}, refs=["framework inventory item 4"],
     decision="John and Kevin review the runbook change in Jim's consolidated report (D26).")
item("T1-5", 1, "Write the tutorial and glossary",
     "A tutorial for the pathway (replicate Experiment 1; build a new double-auction study on models/cda), a new "
     "docs/glossary.md (the senses of \"harness\": the review counted six, the glossary finds seven), the harness-a12 tags in the changelog, and a proposed fix to "
     "Experiment 1's README (Python 3.9 there; 3.11 needed). Updated at the 0.2.0 release.",
     "Integration review G-08.", ["T0-2"], ["docs/tutorials/zi-vs-llm-on-baseagent.md (new)", "docs/glossary.md (new)"], "0.2",
     "a reader outside the project reproduces one control cell from the tutorial alone", "M", "low", "Jim", refs=["G-08"])
item("T1-6", 1, "Write the v15 specification",
     "One document, with test vectors taken from v0.1.0 runs, that defines: the worlds and schedules; the order book and "
     "matching; the period rules (turn cap, quiet stop, capacity stop, end-of-period settlement and book expiry, the "
     "transition check, the stop cause); the strategies (ZI-C and ZI-U grid menus, TAKE, ZIP with its parameters, GD with "
     "its window and beliefs); the LLM decision seam and each tier's information set; the canonical event stream and its "
     "trace hash, which is ac_sim v15's event schema exactly apart from `start.code`, with floats serialized as Python's "
     "`repr`; and the conformance levels (replay, draw-level, statistical). Test vectors come from control runs and scripted "
     "fixtures only (D9).",
     "D4: the source of truth every implementation conforms to; the ports and the Wasm component are built from it.",
     ["T0-1", "T1-7"], ["docs/specs/cda-v15.spec.md (new)", "docs/specs/cda-v15-vectors/ (new)"], "0.1",
     "every test vector reproduces at v0.1.0; Kevin approves", "L", "medium", "Jim, with Kevin", refs=["D4", "D13"],
     decision=KEVIN + ".")
item("T1-7", 1, "Specify the shared generator, with test vectors",
     "Document CPython's generator exactly as Experiment 1 uses it: MT19937, seeding from a string (SHA-512 path), "
     "integer seeding (init_by_array over the 32-bit words of abs(seed)), which seeds Model.rng and so the scheduler's "
     "shuffle (baseagent/model.py:49), random(), getrandbits (including k > 32), randint (via _randbelow), choice and "
     "shuffle, and baseAgent's substream seed string as it stands at 281a8de (read from that commit, not from main); name "
     "the CPython version that generates the vectors, and publish vectors for every operation.",
     "D6: lets every port reproduce Experiment 1's control runs from their seeds.", ["T0-1"],
     ["docs/specs/rng-cpython-mt19937.spec.md (new)", "docs/specs/rng/ (reference, vector generator and vectors; new)", "tests/test_rng_vectors.py (new)"], "0.1",
     "the vectors regenerate byte-identically from CPython", "M", "low", "Jim", refs=["D6"])
item("T1-8", 1, "Security review of the shared gateway",
     "@security compares where the shared LLM gateway should run (a 127.0.0.1 service around the production layer, inside "
     "serve/, or another option), with keys staying in the Python process, and returns a recommendation and conditions.",
     "D18.", [], ["references/security-decisions.log.csv (verdict)", "docs/reviews/llm-gateway-placement-2026-10-12.security-review.md (new)"], "0.1", "a logged verdict with conditions", "S", "medium",
     "@security, Jim", refs=["D8", "D18", "D25"], decision="Done: @security recommended a Unix-domain socket gateway with 10 conditions, and Jim chose it (D25).")
item("T1-9", 1, "Write the new API request",
     "A request, in the style of docs/specs/baseagent-api.request.md, to package and document the v15 market (models/cda), "
     "the decision protocol, the sealed-backend recipe, the production layer and the gateway as versioned API.",
     "D15: the pathway and the ports are the outside consumers the deferral waited for.", [],
     ["docs/specs/baseagent-api-0.2.request.md (new)"], "0.1", "Jim approves the request", "S", "low", "Jim", refs=["D15"])
# ------------------------------------------------------------------------------------------------ Tier 2
item("T2-1", 2, "models/cda: the v15 period rules",
     "Bring the kevin_cda institution to the v15 specification's period rules (turn cap, quiet and capacity stops, "
     "settlement and expiry at period end, the transition check, the stop cause).",
     "D14: models/cda becomes the single Python market; it already takes schedules and strategies as arguments.",
     ["T1-6", "T0-2"], ["models/cda/model.py", "models/cda/market.py"], "0.2", VECT, "M", "medium", "Jim, with Kevin",
     refs=["D14", "G-03", "G-07"], decision=KEVIN + ".")
item("T2-2", 2, "models/cda: the v15 strategies",
     "Bring ZI-C, ZI-U, TAKE, ZIP (with the published parameters and tuning) and GD to the v15 specification.",
     "D14.", ["T1-6", "T0-2"], ["models/cda/strategies.py"], "0.2", VECT, "L", "medium", "Jim, with Kevin", refs=["D14", "G-07"],
     decision=KEVIN + ".")
item("T2-3", 2, "models/cda: the canonical event stream",
     "Emit the specification's canonical event stream and trace hash (and a baseagent-trace/v1 view); save full streams for "
     "every run (D7).", "The trace hash is what the oracle and every port compare.", ["T2-1"],
     ["models/cda/model.py", "models/cda/trace.py (new)"], "0.2", "streams match the spec's vectors", "M", "low", "Jim",
     refs=["D3", "D7"])
item("T2-4", 2, "Information views for Experiment 1's tiers",
     "Extend models/cda's information views so that every input to Experiment 1's tier A and tier B prompts (the book, the "
     "own-quote flag, the quote history, the trade count) is a granted view, and Kevin's prompt renderer reads the views. "
     "Each view is a read-only attenuation with no path to mutate state; the default is deny; a test shows a trader "
     "without the view cannot read the input.",
     "Integration review C-19; makes the information set enforced.", ["T2-1"], ["models/cda/information.py"], "0.2",
     "rendered prompts are byte-identical to v0.1.0's for the scripted fixtures", "M", "medium", "Jim, with Kevin",
     refs=["C-19"], decision=f"Changes what agents can read: {SEC} (POLA review).")
item("T2-5", 2, "Model access through the endowment",
     "The production layer takes each trader's ModelAccess from its endowment (Endowment.augmented), keeping journal-before-"
     "call; a finite per-trader budget is required (an opt-out is recorded); the handle holds no credential and is "
     "revocable; plain agents get no ModelAccess; tests use the scripted backend only. It serves models/cda's LLM traders.",
     "Integration review G-05.", ["T1-2", "T2-1"], ["experiments/agenticcapital_production/decider.py", "models/cda/model.py"], "0.2",
     "Kevin's production tests pass; scripted-run journals match v0.1.0 after removing wall, latency_ms and the code identity",
     "M", "medium", "Jim, with Kevin", refs=["G-05"], decision=f"{SEC} (confused-deputy review); Kevin's tests are the gate.")
item("T2-6", 2, "The no-substitution mode in the decision protocol",
     "Add Experiment 1's mode (an unusable reply is a recorded no-quote) to augment/llm_choice as a named option.",
     "Integration review G-09.", ["T1-2", "T0-2"], ["augment/llm_choice.py"], "0.2",
     "classify_reply's outcomes equal the new mode's on every fixture", "S", "low", "Jim", refs=["G-09"],
     decision=f"Pinned augment/ file: {SEC} (POLA); @code-hygiene audit before merge.")
item("T2-7", 2, "Remove the framework's dependency on a model",
     "Move mutate_boolean out of models/sugarscape_genetics so augment/harness.py imports no model; re-export it.",
     "The only upward dependency in the package DAG (A1).", ["T0-2"], ["augment/harness.py", "models/sugarscape_genetics.py"], "0.2",
     "A1 has no upward edge; Sugarscape tests unchanged", "S", "low", "Jim", refs=["DAG A1"],
     decision=f"Pinned augment/ file: {SEC}; @code-hygiene audit before merge.")
item("T2-8", 2, "Promote the API",
     "Implement the approved request (T1-9): package and document models/cda, llm_choice, the backend recipe, the production "
     "layer and the gateway client (placed as T1-8 decides); STABILITY.md entries.", "D15.", ["T1-9", "T2-6", "T1-8"],
     ["pyproject.toml", "augment/__init__.py", "STABILITY.md", "docs/"], "0.2", "the tutorial uses only documented names",
     "M", "medium", "Jim", refs=["D15", "G-02"])
item("T2-9", 2, "Migration guide and deprecations",
     "How to move a model or experiment from 0.1 to 0.2, and a deprecation policy for the 0.1 workarounds (private fills, "
     "the class swap, the constructor rebuild).", "Users of 0.1 need a path.", ["T2-1", "T2-4", "T2-5"],
     ["docs/migration-0.1-to-0.2.md (new)"], "0.2", "every 0.1 workaround has a documented replacement", "S", "low", "Jim")
item("T2-10", 2, "models/cda reproduces Experiment 1's control record",
     "Run the oracle on models/cda: every control seed of the v15 blocks re-runs to its recorded trace hash, and every saved "
     "stream replays to the same trades.", "The proof that converging on models/cda changes nothing in the science.",
     ["T2-1", "T2-2", "T2-3", "T0-3"], ["(oracle run; report)"], "0.2", ORACLE, "M", "high", "Jim, with Kevin",
     refs=["D3", "D14"], decision=KEVIN + " of the oracle report.")
# ------------------------------------------------------------------------------------------------ Tier 3
item("T3-1", 3, "Experiment 1's driver on models/cda",
     "Replace the market and strategy code in sim/ac_sim.py with models/cda (0.2); keep Kevin's prompts, decider, analysis "
     "and records; save full streams for every run (D7); add models/cda/ to the code identity (identity.py HARNESS_FILES), so "
     "the market the final runs use is inside it. Accepted on the oracle (controls), byte-identical scripted prompts, "
     "and scripted-run journals equal after removing wall, latency_ms and the code identity.",
     "D14, D21: the final runs use the integrated framework.", ["T2-10", "T2-4", "T2-5", "T2-6", "T0-5"],
     ["Projects/AgenticCapital/experiment1/sim/ (0.2 driver)", "experiments/agenticcapital_production/identity.py"], "0.2", ORACLE, "L", "high", "Jim, with Kevin",
     components={"C-16": "-> native", "C-03": "-> native", "C-04": "-> native", "C-06": "-> native", "C-19": "-> native", "C-20": "-> native",
                 "C-08": "-> native", "C-09": "-> native"}, refs=["G-03", "G-04", "D21"],
     decision=f"The code identity changes: {SEC}; " + KEVIN + ".")
item("T3-2", 3, "Install baseAgent instead of a nested clone",
     "Experiment 1 imports baseAgent 0.2 as an installed package pinned to a commit SHA; the code identity is computed from "
     "the installed files (the 0.1 computation stays unchanged).", "The nested clone is the first obstacle a newcomer meets.",
     ["T3-1", "T2-8"], ["experiments/agenticcapital_production/identity.py", "pyproject.toml"], "0.2",
     "the identity of an installed 0.2 equals that of a checkout at the same SHA, and `require_verified_harness` passes on "
     "the installed package (commit from direct_url.json plus file hashes); installed with --require-hashes from a SHA, no "
     "editable installs, dependencies clear Rule S-10", "M", "medium", "Jim, with Kevin",
     components={"C-12": "parallel (installed)"}, decision=f"Code identity is a provenance control: {SEC}; " + KEVIN + ".")
item("T3-3", 3, "Release 0.2.0",
     "Cut 0.2.0 once Tiers 2 and 3 are merged: annotated tag on a named SHA recorded before the push, never moved or "
     "force-pushed; changelog, migration guide, tutorial and the "
     "paper's software paragraph updated.", "The release Experiment 1's final runs pin (T5-1).",
     ["T2-7", "T2-8", "T2-9", "T3-1", "T3-2", "T0-4", "T1-1", "T1-5"], ["git tag v0.2.0", "CHANGELOG.md", "docs/"], "0.2",
     "CI green on the tagged SHA; the tutorial runs on 0.2.0", "S", "low", "Jim", decision=f"Pushing a release tag: {SEC}.")
# ------------------------------------------------------------------------------------------------ Tier 4
PORTS = [("T4-3", "C", "ports/c/"), ("T4-4", "C++", "ports/cpp/"), ("T4-5", "Rust", "ports/rust/"),
         ("T4-6", "Julia", "ports/julia/"), ("T4-7", "Endo.js / SES", "ports/endojs/")]
item("T4-1", 4, "The shared generator in every port and the Wasm component",
     "Implement T1-7's generator in C, C++, Rust, Julia, Endo.js and the Wasm component; each passes the CPython vectors.",
     "D6.", ["T1-7", "T2-10", "T2-4", "T3-1"], [p for _, _, p in PORTS] + ["wasm/"], "0.2", "every implementation passes every vector",
     "M", "medium", "Jim", refs=["D6", "D13"])
item("T4-2", 4, "The v15 market as one Wasm component",
     "Implement the specification once (one source language) as a Wasm component hosted from Python and Node.",
     "D5: one binary everyone can run.", ["T4-1"], ["wasm/ (cda-v15 component, new)"], "0.2",
     "draw-level and replay conformance on the fast subset, with IEEE-identical arithmetic and Python-identical float text",
     "L", "medium", "Jim", refs=["D5"])
for iid, lang, path in PORTS:
    item(iid, 4, f"The v15 market natively in {lang}",
         f"Implement the specification (market, period rules, strategies, canonical event stream) in the {lang} port on its "
         "existing core, on T4-1's generator.", "D5, D10: independent implementations for docking.", ["T4-1"], [path], "0.2",
         "draw-level and replay conformance on the fast subset, with IEEE-identical arithmetic (no FMA contraction or "
         "fast-math) and Python-identical float text, both checked by vectors", "L", "medium", "Jim", refs=["D5", "D10"])
item("T4-8", 4, "Cross-port conformance in CI",
     "A conformance suite and CI jobs: every pull request runs a fast subset in every port and the Wasm component; a nightly "
     "job runs the full control seed blocks (normalized trace hashes) and the replay corpus (saved streams and fixtures). "
     "Supply chain: actions pinned to SHAs; toolchains pinned (rust-toolchain.toml, Julia Manifest.toml, npm lockfile with "
     "`npm ci --ignore-scripts`, a pinned C/C++ compiler image, Wasm tools at fixed versions with checksums); no `curl | sh` "
     "installers; every dependency clears Rule S-10; read-only token, no secrets, pull_request and schedule triggers only; "
     "cache keys from lockfiles and pull requests never write the cache. The corpus allowlist is T0-3's, and a CI guard "
     "fails if conformance/ holds pilot, LLM-arm or results/final/ paths (D9).",
     "D11; the evidence for the companion report.", ["T4-2", "T4-3", "T4-4", "T4-5", "T4-6", "T4-7", "T0-4"],
     [".github/workflows/conformance.yml (new)", "conformance/ (new)"], "0.2", "green on main for every port", "M", "medium", "Jim",
     components={"C-17": "unused by Experiment 1 (ports conformant)"}, refs=["D11"], decision=f"A new workflow with port toolchains: {SEC}.")
item("T4-9", 4, "The shared gateway and the ports' LLM clients",
     "Build the gateway where T1-8 places it; give every port a client; ports replay recorded LLM decisions (controls and "
     "fixtures only until release, D9) and can make new calls through the gateway.", "D8.", ["T1-8", "T2-5"],
     ["(gateway location per T1-8)", "ports/*/ (clients)"], "0.2",
     "a scripted run through the gateway from every port gives identical journals (minus volatile fields); the T1-8 "
     "review's 10 conditions hold (D25); the gateway binds a Unix-domain socket only and each client needs a token; keys stay in the Python process and never "
     "reach a port; each client has a budget, a rate cap and a termination condition; journal-before-call is kept; CI "
     "never reaches the gateway; " + FIXT, "L", "high", "Jim",
     refs=["D8", "D18"], decision=f"Handles credentials and paid calls: {SEC}.")
# ------------------------------------------------------------------------------------------------ Tier 5
item("T5-1", 5, "Re-pin Experiment 1 on 0.2 (v0.2.1) and run the final experiments",
     "Move Experiment 1's configuration to the 0.2 release SHA (v0.2.1, D32) (a new configuration version and code identity); re-freeze the "
     "analysis plan (a new simulation_code and analysis hash, because analyze.py hashes the configuration and requires every "
     "run's code_sha to equal the plan's; the procedure is unchanged) and have it re-approved; record the change as an "
     "amendment in the specification Parts A to D; then start the final runs. Every final-block run, the comparator "
     "controls included, runs at 0.2.1. A run-level spend cap and termination condition apply; keys stay in the "
     "operator's process; no agent reads .env.",
     "D21: all changes are integrated before the final set of experiments.", ["T3-1", "T3-2", "T3-3", "T4-8", "T4-9"],
     ["Projects/AgenticCapital/experiment1/config/ (new version)", "spec amendment"], "0.2",
     "the oracle passes on the pinned 0.2.1; preflights pass", "S", "high", "Jim, John and Kevin",
     decision=f"The re-pin, the re-frozen analysis plan and the amendment: John and Kevin agree; {SEC}; logged in "
     "references/security-decisions.log.csv. Cross-port integration at this point covers controls and scripted fixtures "
     "only (D9, D23). The port gate has a timebox: a port not conformant by the agreed date goes to Jim, Kevin and John "
     "to decide (D22).",
     exp1_effect="moves the final runs to 0.2.1; the 0.1 record stays on v0.1.0")
item("T5-2", 5, "Add the LLM-arm records to conformance after release",
     "Once John and Kevin release the results, add the LLM-arm records (pilot and final runs) to the replay corpus.",
     "D9.", ["T5-1"], ["conformance/ (corpus)"], "0.2", "every port replays every released LLM-arm run", "M", "low", "Jim",
     decision=f"John and Kevin release the results; {SEC} before the records are committed (S-1/S-8 scan; the release "
     "covers publication).")
item("T5-3", 5, "The companion report on cross-port reproduction",
     "A technical report the paper cites: the specification, the conformance levels, and results for every port.",
     "D12.", ["T4-8", "T5-2"], ["Projects/AgenticCapital/paper/ (companion report, new)"], "0.2",
     "every claim cites a conformance run", "M", "low", "Jim, with John and Kevin", refs=["D12"])
item("T5-4", 5, "Future studies pin 0.2",
     "New studies pin the latest 0.2 release SHA (v0.2.1 as of D32) and follow the tutorial.", "Completes the pathway.", ["T3-3"], ["new studies"], "0.2",
     "a new study's identity names a 0.2 release SHA", "S", "low", "Jim")
item("T5-5", 5, "Confinement where agents gain tools",
     "If a study gives LLM agents tools or code, run them under the Wasm or OS confinement layer.",
     "D2 (future confinement); keeps the claim 'mediated, not sandboxed' honest until then.", ["T5-4", "T4-2"],
     ["wasm/", "sandbox/"], "0.2", "the confinement probes pass for that study's world", "L", "high", "Jim",
     components={"C-15": "unused (native for new studies)"}, refs=["G-10", "D2"])

# --- consistency (fail-closed): dependencies exist; tiers never decrease along a dependency; 0.1 items touch no pinned file
ids = {x["id"] for x in I}
errors = []
for x in I:
    for d in x["depends_on"]:
        if d not in ids:
            errors.append(f"{x['id']}: unknown dependency {d}")
        elif next(y for y in I if y["id"] == d)["tier"] > x["tier"]:
            errors.append(f"{x['id']}: depends on a later tier ({d})")
    if x["version"] == "0.1" and x["pinned"]:
        errors.append(f"{x['id']}: a 0.1 item touches pinned files {x['pinned']}")
if errors:
    raise SystemExit("PLAN INVALID:\n  " + "\n  ".join(errors))
TIERS = {0: "Versioning and safety net", 1: "Specifications, reviews and additions that touch no pinned file",
         2: "baseAgent 0.2: one v15 market", 3: "Experiment 1 on 0.2 and the 0.2.0 release",
         4: "Cross-port conformance", 5: "The final runs, and after"}
(D).mkdir(parents=True, exist_ok=True)
(D / "items.json").write_text(json.dumps({"schema": "integration-plan/v1", "date": "2026-10-12", "status": "revision 2 (maximal integration, decisions D1 to D53)",
                                          "tiers": TIERS, "pinned_set": PINNED, "items": I}, indent=1, ensure_ascii=False) + "\n")
print(len(I), "items; tiers:", {t: sum(1 for x in I if x["tier"] == t) for t in TIERS})
