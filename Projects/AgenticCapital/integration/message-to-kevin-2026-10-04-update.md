**Subject:** `harness-a12-v3`: how we're proceeding (object by Thursday 8 October); your Lean project and Lean 4.34.1, your call; mathAgents proof checks added (switch them off if you prefer); progress

*Draft for Jim to send. Strip this paragraph before sending.*
*Outcome (5 Oct): not emailed. Kevin read this letter in the repository (as of `da4d57a`) and answered all four
requests in `kevin-reply-2026-10-05-update.md` (`b312a57`).*
- *It replaces the combined email of 4 October (`message-to-kevin-2026-10-04-combined.md`), which was never sent, and
  so also its two sources (the 2 October message and the 3 October documentation note).*
- *§1 is the AC-G1b notice (wording at `c1252ae`), with three corrections made after review:
  - "keeps exactly the roster you chose" is now accurate about qwen;
  - "the merge" is described as done;
  - the window closes at the end of **Thursday 8 October**, which gives two working days if this goes out by Monday
    5 October. If it goes out later, move the date (subject, "In brief", §1 and "What I need").*
- *After sending, record the send time and closing date in `harness-a12-v3-repin.md` and
  `jim-decision-2026-10-04-ac-g1b.md`.*
- *For Kevin's A0 log: §4 quotes report #18's results, released on 2 October and covered by the A0 note.*

Hi Kevin (cc John),

**In brief:**
- **Before we tag `harness-a12-v3`** (§1): what the providers document changes the roster unless we read it as below.
  We're proceeding with option (b), which keeps the roster you named (qwen included), unless you object by the end
  of **Thursday 8 October**.
  To be plain: (b) departs from the strict reading of your answer to item 1 and from R11 of 30 September ("'The API
  has no such parameter' does not conform by inference alone"), so this is yours to overrule.
- **No deadline on the rest:**
  - a decision for you: whether to move your Lean project to Lean/Mathlib 4.34.1 (§2);
  - the mechanized proof checks from mathAgents are now added (§3). They're on by default, and either of you can
    switch them off on your own machine with one line in `.env`.
- **Progress** (§4–§6):
  - the `harness-a12-v3` live preflight passed;
  - report #18 in short;
  - the models of all six languages run inside WebAssembly, certified, and a paid battery wave on them is about a
    third done.

## 1. `harness-a12-v3`: what the providers document, and how we're proceeding

Thank you for the answers to the eight decisions. As you asked, here is what the providers' documentation says
before we tag.

**First, a correction.** The decisions table (row 1) said OpenAI "applies no top-k or min-p truncation at all". We
can't source that: OpenAI's documentation doesn't mention `top_k` or `min_p` at all. We withdraw the claim.

**What each provider documents for the settings we can't send**

| Provider (model) | Setting | Documented value | Source |
|---|---|---|---|
| OpenAI (gpt-4o-mini, gpt-4.1-mini) | frequency and presence penalties | **0**, matching the standard | OpenAI's official OpenAPI spec, `CreateChatCompletionRequest`: `default: 0` for both. The current reference page shows the range only. |
| OpenAI | `top_k`, `min_p` | **Not documented** | Neither appears in the API reference, the spec or the SDK. |
| Nebius (qwen3-30b-a3b-instruct-2507) | penalties | **0**, matching the standard | Nebius API reference, "Create chat completion": `default: 0` for both. |
| Nebius | `min_p` | **Not documented** | It is absent from the API reference and from Nebius's sample request of "all supported fields". |
| Google AI Studio (gemini-2.5-flash-lite) | frequency and presence penalties | **Not documented** | The Gemini API and Vertex references give ranges, not defaults. |
| Google AI Studio | `min_p` | **Not documented** | No such parameter. Google describes its sampling as top-k, then top-p, then temperature. |
| Google AI Studio | `top_k` | **64**, the deviation you approved | Vertex model page: "topK: 64 (fixed)". The AI Studio page states no value. |

**What your rule does with this.** Read strictly ("drop any provider whose value can't be documented"):
- **qwen drops:** Nebius doesn't document `min_p`.
- **gpt-4o-mini and gpt-4.1-mini drop:** OpenAI doesn't document `top_k` or `min_p`. gpt-4o-mini is in the roster
  today under the 30 September exception R18, so this would remove a current model.
- **gemini:** its penalties and `min_p` are undocumented. You asked us to tell you before tagging, so we are.

The strict roster would be gemma-3-27b, llama-3.3-70b and Jev.

**How a setting that isn't part of the provider's API should count.** There are three cases:
1. **The setting doesn't exist in the provider's API** (OpenAI `top_k` and `min_p`; Google and Nebius `min_p`). The
   documented sampling pipeline has no such stage, but no document says "not applied".
2. **The setting exists, but its default isn't documented** (Google's penalties). OpenRouter doesn't pass them to
   Google AI Studio, so we can't set them.
3. **The setting is documented with a different value** (Google's `top_k` = 64). You've decided this one:
   a recorded deviation.

**Options:**
- **(a) Strict.** Only an explicit statement of the value counts. The roster becomes gemma-3-27b, llama-3.3-70b and
  Jev.
- **(b) Case 1 counts as documented-off, and case 2 is recorded as a deviation for gemini, as with `top_k`.** The
  roster stays gpt-4o-mini, gemma-3-27b, Jev, llama-3.3-70b, gemini and qwen, with gpt-4.1-mini in reserve. A5 and the
  limitations would record:
  - "where a provider's API has no such setting, the sampler is taken as not applied";
  - gemini's undocumented penalties.
- **(c) Case 1 counts as documented-off, but case 2 drops gemini.** The roster becomes gpt-4o-mini, gemma-3-27b, Jev,
  llama-3.3-70b and qwen, with gpt-4.1-mini taking the frontier role.

**We're proceeding with (b), unless you object by the end of Thursday 8 October.**
- **Why (b):** it keeps the roster you named, including qwen, which the strict reading of your item 1 would drop.
  In case 1 there is no setting that could differ from the standard, which is a different risk from a documented
  different value, and the rule applies to every provider alike. gemini's penalties are recorded as a deviation, as
  its `top_k` already is.
- **What it adds to the spec:** A5 and the limitations record two things:
  - "where a provider's API has no such setting, the sampler is taken as not applied";
  - gemini's undocumented penalties.

  We also move gpt-4o-mini from its R18 exception to the same documented basis, so all OpenAI models are treated
  alike.
- **What happens meanwhile:** everything up to the tag has gone ahead: the manifest, the re-pin (provisional), the
  live preflight and the merge. The tag waits until you agree or the window closes.
- **If you'd rather have (a) or (c),** say so and we'll switch before tagging. (c) drops gemini, and gpt-4.1-mini
  takes the frontier role. (a) leaves gemma-3-27b, llama-3.3-70b and Jev.

**Everything else proceeds as you decided:**
- int31 seeds for every chat model;
- the halt, with fixture cohorts checked from your v13 switch-over;
- gemma-3-12b dropped;
- the labels.

The probe's actual spend was $0.0012. A further $0.0011 was reserved for calls that failed and was never charged.

## 2. Your Lean project and Lean/Mathlib 4.34.1: your call

`Projects/AgenticCapital/lean` is on Lean and Mathlib v4.32.1. The mathAgents project (the Lean proof tooling I work
on alongside baseAgent) trialled a move to v4.34.1 on a copy of the repository. The trial changed nothing in the
repository. The version is still v4.32.1; the one lakefile change already made is described under (b). The trial's patch and notes are in my local mathAgents checkout. They aren't on GitHub yet, and no one on
our side has reviewed them beyond the trial itself.

**What the trial found:**
- **One proof breaks.** It is inside the private theorem `settled_order_spread` in `ZITCallAuction.lean`. Core
  changed the form of the lemma `List.getElem_take`, and the fix is one tactic line,
  `rw [← hget]; exact (List.getElem_take).symm`. **No theorem statement changes.**
- **The bumped copy passes a full kernel check.** It covers all 649 declarations, including the 230 theorems in your
  sources. The kernel replay is clean, and every theorem depends only on `propext`, `Classical.choice` and
  `Quot.sound`. There are 10 deprecation warnings and no errors.
- **The lakefile changes:**
  - the Mathlib pin moves to `v4.34.1`;
  - the empty `Zitcheck` library is removed, since it has no sources and is why a plain `lake build` fails today;
  - the default target becomes `AgenticCapital`;
  - a `lake-manifest.json` is committed, pinning the exact Mathlib commit.
- **Version mentions are updated** in the README (whose build command becomes a plain `lake build`), the
  `*_MANIFEST.md` headers and pinned revisions, `STATUS.md` and the companion note. Historical lines are left as they
  are.

**Two checks remain before anything merges:**
1. **A statement comparison.** Every theorem's statement on 4.32.1 is compared with 4.34.1. 249 statements are
   expected on each side: your 230 theorems plus 19 propositional structure fields. The comparison tool has so far
   run only on 4.34.1. If it fails on the 4.32.1 side, I'll tell you rather than skip the check.
2. **A screen of the core and Mathlib definitions your statements rely on,** for changes between the two versions.

Anything either check flags comes to you before merging.

**Your options:**
- **(a) Move to 4.34.1.**
  - **What it gets you:** the current toolchain, which is the one mathAgents itself runs on.
  - **What it costs:**
    - each machine fetches a new Mathlib cache;
    - any Lean work you have open elsewhere would need rebasing;
    - 10 deprecation warnings appear, none of them errors.
  - **How it would go:** we apply it on a branch, in its own commit labelled for your approval, run both checks,
    and send you anything flagged. Merging waits for your OK. If you'd rather apply it yourself, the proof fix is
    one line, and I'll send the patch.
- **(b) Stay on 4.32.1 for now.**
  - **What it gets you:** nothing changes, nothing needs checking, and the proofs stay exactly as they were
    accepted.
  - **The lakefile is already changed, without changing the version.** This was for §3, in commit `59147bb`,
    labelled for your approval:
    - the empty `Zitcheck` library is removed;
    - an empty `AgenticCapitalWIP` library is added (one new file, `AgenticCapitalWIP.lean`, two comment lines);
    - a `lake-manifest.json` pins Mathlib v4.32.1 exactly.

    A plain `lake build` now works. If you'd like it reverted, `git revert 59147bb` does it, but that also turns
    the §3 checks off, since they need the WIP library and the manifest.

The bump touches only `Projects/AgenticCapital`: its Lean directory, `STATUS.md` and the companion note. None of
`harness-a12-v3`'s pinned files is there, so Experiment 1 is unaffected either way.

## 3. mathAgents proof checks: added, and yours to switch off

**What it is.** mathAgents packages the checks we have run by hand on your theorems:
- **A kernel gate:** one command builds the project, scans for `sorry` and other escape hatches, replays every proof
  in Lean's kernel, and checks that no theorem depends on axioms beyond the three above.
- **Name checks:** they confirm that every `[Lean: name]` cited in prose resolves to a real declaration.
- **A staged pipeline for new results,** with human gates on fidelity and axioms. Its nine agents are held back
  for now: they can edit files and run commands, so they wait for my signed decision.

**Where it stands: added to baseAgent on 5 October, on Lean v4.32.1.** The version is unchanged.
- **First kernel-gate run:** PASS. All 649 declarations were audited, including your 230 theorems; all are proved,
  none is open, and every axiom is within the three standard ones. The name
  index, registries and preferences checks also pass.
- **No statement was changed, and none changes without your approval.**
- **Your existing theorems get only the kernel gate and the name checks.** The full pipeline applies only to new
  results and to any existing theorems you choose.
- **What it added to your project:**
  - a small configuration file (`Projects/AgenticCapital/mathagents.toml`) and its lock file;
  - an empty work-in-progress library (`AgenticCapitalWIP`) for proofs under way;
  - the lakefile change in §2 (commit `59147bb`);
  - a few contract files from the harness (schemas, registries, the gate's documentation).

  Your existing `.lean` files are untouched. The only new one is the empty `AgenticCapitalWIP.lean`.

**If you'd rather not use it, switch it off on your machine.** The switch is per machine and on by default, and
using it changes nothing for anyone else. In practice it starts out off for you both: the package installs from
the private mathAgents repository, so it can't install until I give you read access.
- **Off:** add this line to the `.env` file at the repository root (create the file if needed):

  ```bash
  MATHAGENTS_ENABLED=0
  ```

  `false`, `no` and `off` also work. The file is machine-local and gitignored, and only this one line of it is used.
- **On again:** set the line to `1` (or `true`, `yes`, `on`), or delete it.
- **Precedence:** an environment variable of the same name overrides `.env`.
- **Check it:** `mathagents status` prints `off` and exits 3.
- **When off:**
  - the gate commands (and, once added, the pipeline agents) refuse to run, and nothing is reported as passed;
  - building and editing the Lean project by hand works exactly as before.
- **Or don't install it.** Install baseAgent without the `proofs` extra (`pip install -e .`), and the pipeline is
  simply absent on that machine.
- **What it doesn't cover.** The switch governs your own machine only. It doesn't stop the checks running on mine.

**CI is separate.** A gate workflow is in the repository but inert; it shows as skipped until I enable it.
- Once enabled, it checks every Lean change, including yours, whatever a machine's `.env` says.
- I won't enable it without your agreement, and it would be an advisory check, not one that blocks merging.

**Setting up on your machine:** `docs/mathagents-integration-startup.md` covers it, step by step:
- installing, with or without the checks;
- fetching Mathlib's cache;
- running the gates;
- the switch;
- troubleshooting.

Tell me if you want read access to mathAgents, and which existing theorems, if any, you'd want the full pipeline
for.

## 4. Report #18 in short, and thanks for v3.1

**Report #18** was released on 2 October, as you asked.
- **The report:** `Projects/LLMWorkflowReliabilityABM/18-framing-answer-cap-substudy.md`. Its data is in
  `experiments/battery/framing_substudy/released/`, and every file matches the hashes committed while it was sealed.
- **For your A0 log:** `Projects/AgenticCapital/integration/a0-log-note-report18-release-2026-10-02.md`. It records
  that my side saw the main results before llama's official screens ran, and that your side saw none before the
  release.
- **The short version:** llama's drop to 0.28 on role-framed price prompts reproduces (0.229). It is mainly about the
  form of the answer, not the trader.
  - With a free integer, llama is usable 0.20–0.65 of the time, depending on the role sentence.
  - With the same prices listed as options, it is usable 0.93–1.00.
  - The "continuous double auction" role draws refusals. A 64-token cap doesn't help: llama answers inside a sentence.
  - mistral-nemo is near 1.0 everywhere.
- **Against your screens:** the arm closest to Experiment 1's format ("market for one good" with a menu) had 4 unusable
  replies in 240 at T=0 and 12 at T=1. llama's official screens came out the same way: pass at T=0 (1 in 240), fail
  at T=1 (15). The prompts differ, so read that as agreement in direction only.

**Thanks for v3.1 and the re-pin.**
- **The two notes:** good to see both adopted (the argmax check now fails closed, and C5's nested verdicts have their
  own rule).
- **The re-pin manifest:** thanks for catching that it named only the simulation's configuration path. `analyze.py`
  and `planner.py` read the configuration too. Future manifests will list every file that reads it.

## 5. WebAssembly (John, for your porting work)

The progress table as of 2 October is `Projects/LLMWorkflowReliabilityABM/wasm-remediation-progress-2026-10-02.md`.
It predates the JavaScript retirement below.
- **Done:**
  - The models of all six languages now run inside WebAssembly: C, C++, Rust, Python, Endo.js in plain and SES
    forms, and Julia.
  - Every pair of Schelling, Sugarscape and zi is certified exactly against its native port. The full certification
    passed on 2 October.
  - The old shared JavaScript model is out of the default runs.
- **A security fix:** WebAssembly guests had been handed the host's environment variables. They no longer are.
- **Running:** a paid battery wave that measures the new WebAssembly builds and decision accuracy.
  - It has about 8,200 cells, an estimate of about $62, and approval.
  - On 3 October it was stopped after its first WebAssembly cells failed: the timeout was too short for live runs,
    and the host didn't handle a closed pipe. The timeout was fixed, the bookkeeping reconciled, and the wave resumed
    on 4 October. The pipe handling will be hardened after the wave.
  - By the afternoon of 4 October it was about a third done, at about $8.50.
- **Your experiment:** Experiment 1 doesn't depend on any of this.

## 6. What else is under way here

- **Experiment 1's next tag** (`harness-a12-v3`):
  - Your eight decisions are applied, except that item 1 follows (b) pending your answer in §1. The branch is merged.
  - The live preflight passed on 4 October. All six roster and reserve chat models passed at both temperatures, with
    zero reasoning tokens by the providers' own counts and exact provider and model strings. Twelve calls hit DeepInfra
    rate limits, a capacity matter; $0.005 in all.
  - `finish_reason` is recorded on every chat reply that reports one.
  - The tag, the final re-pin document and your switch to v13 wait for your answer in §1.
- **WebAssembly:** running the components under the `wasmtime` sandbox, and a design for confining each augmented
  agent separately (one instance per agent, or compartments).
- **The battery:** fixes to the aggregators and the dashboard, and a difference between the native Rust and Julia
  ports, now traced to how each derives its seeds (no port changed).
- **Coming to you both:** the questions about how decision accuracy should be scored (the TAKE benchmark and
  Schelling). They aren't ready yet and will come separately.
- **Future work, no runs:** a design note on testing thinking models under structured output (report #20), as you
  suggested for spec v3.2.
- **Housekeeping:** your 11 `agentic-capital-*` branches on our repository are all fully merged into `main`. May we
  delete them, or would you rather delete them yourself?

**What I need from you:**
1. **§1, only if you object to (b):** by the end of Thursday 8 October.
2. **§2:** (a) move to 4.34.1, or (b) stay. If (b), say whether to keep the lakefile fix.
3. **§3:** whether you'll keep the proof checks on or switch them off, whether you need access to mathAgents, and
   which theorems, if any, you'd want the full pipeline for. A word is enough.
4. **Your branches:** delete them, or leave them for you.

Best,
Jim
