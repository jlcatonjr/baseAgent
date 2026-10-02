**Subject:** Spec v3.0 / v0.9: approval stands; harness-a12-v2 cut; your second message; WebAssembly progress; two notes for the analysis before the freeze

*Draft for Jim to review and send. The message itself contains no LLM outcomes. It points to report #18, which was released
on 2 October, and that release is covered by the A0 note.*

Hi Kevin (cc John),

Thank you for v3.0 and v0.9. I've read both, along with the new analysis code.

**Where we stand.** No study call has been made. Experiment 1 is a frozen, pre-registered design:

- 44,000 control runs, with no violations;
- a production layer in the harness that is sealed and replayable;
- an analysis that gives each model eight contrasts against random and informed traders, at 0.625% each. The verdicts
  are follows, adds or subtracts, and each claim now carries its temperature-zero robustness label.

The controls are already informative. Taking every profitable crossing does worse than random trading (0.884 against
0.952 in the symmetric world), and the lopsided world leaves real room for price discovery (ZI-C's error is 11.8,
GD's 2.4).

The distinctive contribution is to ask Gode and Sunder's question of LLM traders directly: they are measured against
zero-intelligence traders, not against humans, with equivalence as a claim the design can make. The expected cost for
the roster is $904 to $1,427, with a ceiling of $2,613.

**My responses:**

1. **The spec.** My three corrections are in, and the $2,613 ceiling is stated, so my approval carries over to v3.0
   and v0.9. Your branch is merged into `main` as sent.
2. **The tag.** You approved the K13 items without edits, which was the condition for the tag, so
   `harness-a12-v2` is cut and pushed. You can re-pin to v12 whenever you're ready.
   - All 35 pinned files match the re-pin manifest at the tag, so its hashes and steps stand as written.
   - The final live drift check was clean: 7 snapshots, 0 blocking. The only advisories are two status changes for
     gemma-3-27b at providers we don't pin.
3. **The four names.** They are:
   - `approved_plan.t0_screen_outcome`
   - `t0_screen_closed.reason`
   - `SCREEN_RESULT.t0.json` (`passed`, `unusable`, `prompts`, `cutoff`)
   - `meta.draw` and `meta.distribution`

   All four are where your analysis expects them at `d458a43`, and they don't change in the tag. The tag also adds a
   harness test that pins them (`tests/test_agenticcapital_analysis_contract.py`), so a rename on my side fails my
   tests before it reaches your analysis. All 166 of your tests pass here too.

**On your second message.**

- **The design.** Agreed: no change. Your traders choose among described offers, and the screen is the right gate for
  the untested role-plus-menu combination.
- **The order.** The tag came first, and it's done (item 2 above). On the battery side, recommendation 4 is done (today),
  and items 2 and 3 come next, with John, for the ports. It isn't on Experiment 1's path, since your screen decides
  whether llama enters, but it touches llama, so you should know its shape:
  - **What it varies:** llama only (mistral-nemo as a control), on fixed panels of zi states.
    - **Framing:** "continuous double auction" role, "market for one good" role, or no role.
    - **Answer:** a free integer, a price picked from a list, or an index into the same list.
  - **The cap:** every 8-token failure is classified as truncation, prose or refusal. It ran at T=0 and T=1 and cost
    $0.02.
  - **What it doesn't use:** your prompts, panel, worlds or screen seed. Nor is it your prompt: it gives no value
    sentence, earnings or rules.
  - **Why it matters to you anyway:** its "market for one good" menu arm is the battery's nearest analogue to llama's
    screen, and it is built like a screen. So the results were sealed until llama's screens were recorded.
  - **Released at your request (2 October, about 19:30 EDT):** report #18 is
    `Projects/LLMWorkflowReliabilityABM/18-framing-answer-cap-substudy.md`, and a note for your A0 log is
    `Projects/AgenticCapital/integration/a0-log-note-report18-release-2026-10-02.md`.
    - **Integrity:** every released file matches the hashes committed while it was sealed
      (`experiments/battery/framing_substudy/SEALED.sha256`). The raw results file is
      `85298b76ec2d68a3e3b2b511cb03e6d4833cd7269365315ce7e07262442fa2b0`.
    - **The pre-registration** was committed before any paid call (`da997ba`).
    - **llama's own screens** came out as the sub-study's nearest analogue arm suggested: pass at T=0, fail at T=1.
      The prompts differ, so read that as agreement in direction only (report #18 §8).
- **The disclosure.** Could it name the commit of report #16 you read? v2 was committed at 03:45 EDT (`fc689b9`).
  Appendix B, the decision-accuracy measure, was added at 10:12 EDT (`9f8621f`), and it is closer to your outcomes than
  reply usability is.

**WebAssembly: where it stands today, and what comes next** (John, this is mostly for your porting work). Report
#17 found that the battery's six WebAssembly builds all ran one shared JavaScript model. Today's work fixes that, and the full certification has passed.
Every check below is against each language's own native port, with stub backends, requiring an exact match, and with
no paid calls. The detail is in report #17 §10.

- **Done today:** the models of all six languages now run entirely inside WebAssembly, each matching its own native
  port exactly.
  - **All six:** certified on a clean build. This afternoon's full certification passed every check across all 18
    language × model pairs over ten seeds, with no mismatches (DGA is deferred, for cost).
  - **Python:** these are the first real Python models in the battery's WebAssembly tier. They run in embedded
    CPython and match a new native Python port. Their component can see network and file interfaces, which the host
    blocks; none was used.
  - **Endo.js:** it comes in two builds, plain and SES-hardened. In the SES build, code in one agent's compartment
    cannot reach another agent's decider or the host.
  - **Julia:** a restatement of each model in a small allocation-free subset of Julia, compiled without the Julia
    runtime.
  - **The command route:** C, C++ and Rust also compile to plain WebAssembly programs that match native, including in
    a locked-down `wasmtime` sandbox with no files, network or environment. That's the first real
    native-against-WebAssembly comparison with the model held fixed.
- **Also done this afternoon:**
  - a per-language confinement statement (report #17 §11), saying which layer enforces what;
  - report #16's language axis re-analysed with the six old WebAssembly cells counted as one implementation
    (Appendix C);
  - the certified builds wired into the battery runner, with the old names kept as aliases;
  - hostile probes running inside the C, C++, Rust and Python components, with a static check for Julia.
- **A security fix**, found by the in-component deny probe: WebAssembly guests had been handed the host's environment
  variables, which can hold the API key, and the real stdout channel. They now get an empty environment, and their
  stdout goes to stderr. The key is in no tracked file, and the guests had no network or file access to send it
  anywhere.
- **Two caveats:**
  - Matching the native port exactly can't catch a bug both share. That rests on the native ports' own comparison
    with the reference.
  - Some builds aren't bit-identical across checkouts, so a paid run must use builds made and certified in the same
    checkout.
- **Next:**
  1. retire the shared JavaScript model from the language comparison;
  2. the security clearance.

  A paid re-run comes last, in phases. About $110 is approved for the first certified wave; anything beyond it is
  decided once stub runs measure each build's decision count.
- **For you, Kevin:**
  - Experiment 1 doesn't depend on any of this.
  - With the certification passed, the sealed sub-study gets a small, pre-registered addition. The certified builds
    reproduce the native prompts exactly, so instead it adds the prompts of the shared JavaScript model the battery
    actually ran. Its results stay sealed on the same terms.

**Two notes for the analysis.** Both are your call. If you take them, they should land before the analysis is frozen
at the re-pin.

- **The argmax check fails open.** `decisions_only_argmax` skips any receipt whose `meta` has no `draw`. If the field
  were ever renamed, the check would report 0 replies checked and pass. I tested this: with the key renamed and every
  choice deliberately not the argmax, there was no error. The backend sets `draw` today, so current runs are checked.
  But you might count a usable reply without `draw` as unverifiable, or stop when usable replies exist and none was
  checked.
- **C5's verdicts overlap.** If T=1 says "adds materially" and T=0 says "adds", or the reverse, the label is
  "temperature-dependent". Yet the two verdicts point the same way; only the materiality differs. The code follows
  A10's "both resolved and differ", so the question is whether same-direction verdicts should count as agreeing.
  C1–C4 are unaffected.


Best,
Jim
