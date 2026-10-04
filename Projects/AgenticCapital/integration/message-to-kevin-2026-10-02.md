**SUPERSEDED 4 October by `message-to-kevin-2026-10-04-combined.md`. Do not send this draft.**

**Subject:** Report #18 released; thanks for v3.1; WebAssembly status

*Draft for Jim to send, rewritten at about 19:45 EDT on 2 October. The earlier draft, which Kevin's re-pin and v3.1
overtook, is in git history. This message contains LLM results from report #18, which Kevin asked to have released.
The A0 note below covers them.*

Hi Kevin (cc John),

**In brief:**
- **Report #18 is released** as you asked, with a note for your A0 log. llama's official screens agree in direction
  with its nearest analogue.
- **Thanks for v3.1 and the re-pin.** An approval request for the next tag (`harness-a12-v3`) comes to you before
  it is cut.
- **WebAssembly:** the models of all six languages now run inside WebAssembly and are certified against their native
  ports. A paid re-run waits on a budget.
- **Other work under way** is listed at the end, including a few scoring questions coming to you both.

**Report #18 is released, as you asked.**
- **The report:** `Projects/LLMWorkflowReliabilityABM/18-framing-answer-cap-substudy.md`. Its data is in
  `experiments/battery/framing_substudy/released/`. Every file matches the hashes we committed while it was sealed.
- **For your A0 log:** `Projects/AgenticCapital/integration/a0-log-note-report18-release-2026-10-02.md`. It also says
  that my side saw the main results on 2 October, before llama's official screens ran. Your side saw none of them
  until now.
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
- **The new tag:** `harness-a12-v3` (your R5 items, the new roster's snapshots, and `finish_reason` recorded on every
  call) is under way. Before it is cut, an approval request comes to you
  (`Projects/AgenticCapital/integration/harness-a12-v3-approval-request.md`). It asks for eight decisions, each with
  a recommendation:
  - sampling exceptions for the new providers;
  - gemini's fixed `top_k`;
  - dropping gemma-3-12b as a reserve, since its only endpoint is bf16;
  - the seed rule;
  - a reasoning-breach halt;
  - how reasoning tokens are reported;
  - five departures from report #19 §6;
  - the screen failure labels.

  Once you've answered, the tag is cut, and you can switch over as you planned.

**WebAssembly** (John, for your porting work): the full progress table is
`Projects/LLMWorkflowReliabilityABM/wasm-remediation-progress-2026-10-02.md`.
- **Done:** the models of all six languages now run inside WebAssembly (C, C++, Rust, Python, Endo.js in plain and SES
  forms, and Julia). Every pair of Schelling, Sugarscape and zi is certified exactly against its native port, and
  the full certification passed this afternoon.
- **Still to do:** retire the old shared JavaScript model, a security clearance, and a paid re-run. The paid re-run
  waits on a budget decision.
- **A security fix:** WebAssembly guests had been handed the host's environment variables, and they no longer are.
- **Your experiment:** Experiment 1 doesn't depend on any of this.

**What else is under way here:**
- **Experiment 1's next tag** (`harness-a12-v3`): endpoint snapshots for the new roster; `finish_reason` and a
  reasoning check on every call; failure labels for unusable replies; and a preflight. The approval request above
  comes first.
- **WebAssembly:**
  - retire the old shared JavaScript model;
  - a security review before any paid run on the new builds;
  - running the components under the `wasmtime` sandbox;
  - a design for confining each augmented agent separately (one instance per agent, or compartments).
- **The battery:**
  - one combined paid wave, once I set a budget. It re-runs the battery measuring decision accuracy, and it covers
    the new WebAssembly builds;
  - a stricter spending cap, and fixes to the aggregators and the dashboard;
  - a difference between the native Rust and Julia ports, being tracked down.
- **Coming to you both:** a few questions about how decision accuracy should be scored (the TAKE benchmark and
  Schelling).
- **Future work, no runs:** a design note on testing thinking models under structured output (report #20), as you
  suggested for spec v3.2.

Best,
Jim
