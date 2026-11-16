# baseAgent 1.1.0: what changed, and what came from the other libraries

To Kevin and John, from Jim. 11 November 2026.

This note contains no Experiment 1 outcomes.

## In short

- **baseAgent 1.1.0 is released.**
  - **Tag:** `v1.1.0`, cut on 11 November 2026 on the new `release/1.1` branch and signed with the release key.
  - **It's the first release since 1.0.1** (19 October).
  - **Nothing breaks:** a model written for 1.0 still runs.
  - **Why 1.1.0:** its number matches the agentteams, researchteam and mathAgents 1.1.0 releases it uses. The "2.0.0" label we discussed on 6 November was dropped on 9 November, and no 2.0.0 was ever made.
- **Everything is on one line now.** Three bodies of work used to live on separate branches. All three are on `main` and in 1.1.0:
  - the Experiment 1 work;
  - the data-visualization (analytics) application;
  - the AgenticCapital alignment work.
- **Experiment 1 is untouched by this release.** Its final runs stay pinned to the baseAgent 0.2.x wheels they ran on, and 1.1.0 moves none of those pins.
- **The three libraries baseAgent builds on also moved to 1.1:**
  - agentteams, which runs the agent teams;
  - researchteam, which keeps this repository's research tooling in sync;
  - mathAgents, the Lean proof pipeline, which is now public.

## 1. What changed in baseAgent

### Experiment 1

- **Experiment 1 v1.0 is closed.**
  - **Records:** the final runs, the model replacements and the approvals for configurations v16 to v22 were merged into `main` between 20 October and 6 November. That includes your results pull request #314, merged on 6 November.
  - **The baseAgent version each configuration ran on stays fixed:**
    - v16 ran on the v0.2.3 wheel;
    - v17 to v22 ran on v0.2.4 to v0.2.9.

    Those wheels and their tags live on `release/0.2`. Each 0.2.x release was also merged forward into `main`.
- **How to reproduce it:** `Projects/AgenticCapital/experiment1/REPRODUCING-v1.0.md`. It names the anchor commit, which framework version each configuration ran on, which run and analysis belongs to which model, and what must never be deleted.
- **Reproduce Experiment 1 from those 0.2.x tags and wheels, never from `main` or from 1.1.0.** 1.1.0 changes no Experiment 1 configuration and moves no Experiment 1 pin.

### The data-visualization application (analytics)

- **Where it came from:** it was built on its own branch (`feat/analytics-v1`), separately from the Experiment 1 work, and merged into `main` on 3 November (#280). It ships in 1.1.0 as an **experimental** feature: its pages and file formats may still change in 1.x.
- **What it is:**
  - a small results server that runs on your own machine (`python -m baseagent.analytics.results`);
  - a set of browser pages that read results folders and show them. Nothing is uploaded.
  - **The pages:**
    - **Results:** pick a folder, an experiment, families and runs.
    - **One family:** every run of one setting, with the average line and each run against the median and the mean.
    - **Compare families:** two or more settings side by side, with Student-t and Welch intervals, described rather than tested.
    - **One run.**
    - **Run accounting:** which runs completed, failed or were cut short, and the LLM call accounting.
    - **Replay:** a run's trace.
    - **Versions:** which code produced the data.
    - **Conformance.**
  - **Accessibility:** two rounds of usability review (navigation, keyboard use, chart settings that stay in view, clearer next steps).
- **Experiment 1 in the application:**
  - An **Experiment 1 importer** turns the controls and T51 records into experiments the pages can open: runs, periods, LLM call accounting and the recorded checks.
  - **The importer opens only data covered by a signed release record.** Every page showing released data carries a banner naming that release. This is the exposure rule built into the tool: nothing about Experiment 1's results reaches a page unless you two have released it.
- **How to see your results there:** `Projects/AgenticCapital/integration/instructions-for-kevin-and-john-2026-11-11-results-in-the-app.md` (merged on 10 November, #330). There are three steps:
  1. you release the data to me;
  2. I write and sign the release record;
  3. you install, import and open.
- **One known problem:** the importer's `--events` option looks for final event files in a folder named `events_vN/`, but the final records sit in `events_final_vN/`. So `--events` copies no event files for final records. Everything else imports. The fix is queued for a 1.1.x patch.

### The AgenticCapital alignment work

- **The branch:** `dev/agenticcapital-alignment` carried the work that aligns AgenticCapital with baseAgent's model template. Kevin agreed to merging it on 6 November, and it was merged into `main` on 7 November (#317).
- **What it brought:**
  - an **experimental tool-call chat backend** (`augment.backends.tool_chat`), in which each decision is one sealed tool call;
  - the **script-prompt battery** that uses it.

  Both are exploratory: they are not part of Experiment 1 or its identity, and the tool-call backend isn't part of baseAgent's public interface.
- **The safeguards around the branch** were the pre-push hook, the merge check that required Kevin's review, and the merge rule in our instructions. They stopped anyone from merging it without both of you. Now that the branch is merged, they will be retired in a follow-up change on `main`.

### Changes to the framework itself

These matter if you write or read model code.

- **What an agent can see and reach is now fixed when its view is created.**
  - **Seeing:** an agent sees only within its radius.
  - **Moving:** it moves only to its own cell or to an empty cell within its move radius.
  - **Errors:** a request outside those limits is refused with an error, not quietly allowed.

  The Python and Endo.js cores enforce this, and so do the C, C++, Rust and Julia ports and the WebAssembly hosts. Every shipped model's output is byte-for-byte unchanged.
- **Read-only neighbour views.** A view can now return read-only copies of selected neighbour attributes ("facets") instead of the neighbour objects themselves, and can count an attribute with `tally`.
  - **Who uses them:** every model in the repository.
  - **For LLM-augmented agents:** an agent that holds an LLM capability can't be given a view that returns neighbour objects.
  - **Deprecation:** returning neighbour objects still works, with a warning. Facets become the default in 2.0.
- **Granting capabilities.** Adding a capability an agent already holds is now refused rather than silently replacing it. Replacing one is a separate, explicit call (`replaced`).
- **A documentation site and API explorer.**
  - **The site:** getting started (with a ZI-versus-LLM tutorial), how it works, a page per reference model, guides, the security model, and known limitations.
  - **The explorer:** it runs Schelling, Sugarscape, Sugarscape with trade, the ZI traders and the Axtell firms in the browser, where you can change settings and inspect any agent.
  - **Where it is:** it is published once the repository is public; until then it builds from the repository.

## 2. What came from the other libraries

baseAgent pins each library to the exact commit of a signed release tag, and I verified each signature before moving the pin. Each move is recorded in the security log, with my signed rows for the two line moves.

### agentteams v1.1.0 (9 November)

agentteams generates and governs the agent teams that work in this repository: the instructions, the permissions and the security reviewer.

- **Codex works again, under strict limits.** baseAgent had switched off its Codex team for 1.0. Under 1.1, every agent Codex starts can only read; only the orchestrating agent writes, and only through a launcher that checks its own files.
  - **Still to come in 1.2:** the mathAgents proof agents are not yet operational on Codex.
- **One set of project rules, on every tool.** The rules in our instructions are now copied by agentteams itself into the files that Copilot, Goose and Codex read, so every tool works under the same rules. This replaces a stopgap script of ours.
- **A 14-day cooldown on outside packages is back.** A package release must be 14 days old before we adopt it.
  - **Exceptions:** our own linked repositories (agentteams, researchteam, mathAgents), and fixes for vulnerabilities the scanner found.
- **New vulnerability scanning:** a daily known-vulnerability scan, with optional, tightly bounded automatic fixes.

### researchteam v1.1.0 and v1.1.1 (9 November)

researchteam keeps this repository's research tooling (citation checks, sync, toolchain lock) current with the upstream template.

- **1.1.0** pins agentteams 1.1.0, and adds the managed documentation and hardening from the 1.1 line.
- **1.1.1 fixes the automatic sync.** It had offered a stable install a release candidate, which is how an automatic pull request proposed moving baseAgent onto a candidate (#324). I closed that pull request without merging it. The automatic sync is switched back on and now follows final releases only.

### mathAgents v1.1.0 (10 November)

mathAgents is the Lean proof pipeline: the nine proof agents and the kernel gates used for Kevin's ZIT theorems.

- **It is now public and licensed Apache-2.0.** baseAgent installs it from the public repository, so the private deploy key CI used is gone.
- **It moves to agentteams and researchteam 1.1.0,** like baseAgent.
- **A limitation we had recorded (D68) is resolved.** mathAgents' pilot instructions to its proof agents, which mention a file-writing tool, now apply only where the project grants that tool. baseAgent grants none, so the proof agents stay read-only here.
- **It has a documentation site of its own.**
- **The Lean toolchain stays v4.34.1** (Kevin's decision of 6 October).

## 3. What is not in 1.1.0

These were deferred to a 1.1.x patch or to `main` (my decision of 11 November):

- a researchteam housekeeping sync;
- removing an outdated cooldown section from our instructions;
- removing a leftover "Codex is frozen" setting;
- re-checking the list of agents the orchestrator can call;
- a Codex follow-up item;
- the `--events` path fix above.

`main` is now version 1.2.0.dev0.

## 4. What you need to do

- **To stay current:** nothing.
- **To install baseAgent for your own work:** install the signed tag `v1.1.0`, not a branch (`STABILITY.md`, `docs/CONTRIBUTING.md`).
- **To open Experiment 1's results in the application:** follow the three steps in the 11 November instructions.
- **To reproduce Experiment 1:** use `REPRODUCING-v1.0.md` and the 0.2.x wheels, not 1.1.0.

Full details are in `CHANGELOG.md`, under `[1.1.0]`.
