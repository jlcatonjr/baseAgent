**Subject:** Spec v3.0 / v0.9: approval stands; harness-a12-v2 cut; your second message; WebAssembly progress; two notes for the analysis before the freeze

*Draft for Jim to review and send. It contains no LLM outcomes, so nothing needs adding to A0's log.*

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
    screen, and it is built like a screen. So by default the results are **sealed until llama's screens are
    recorded**.
    - **The run is done.** The raw results file's SHA-256 is
      `85298b76ec2d68a3e3b2b511cb03e6d4833cd7269365315ce7e07262442fa2b0`.
    - **The manifest:** `experiments/battery/framing_substudy/SEALED.sha256` in the repository lists it with the
      derived files (the classification, the analysis, the audit and report #18).
    - **The pre-registration** was committed before any paid call (`da997ba`).
    - If you'd rather have the results sooner, for your disclosure, say so.
- **The disclosure.** Could it name the commit of report #16 you read? v2 was committed at 03:45 EDT (`fc689b9`).
  Appendix B, the decision-accuracy measure, was added at 10:12 EDT (`9f8621f`), and it is closer to your outcomes than
  reply usability is.

**WebAssembly: where it stands today, and what comes next** (John, this is mostly for your porting work). Report
#17 found that the battery's six WebAssembly builds all ran one shared JavaScript model. Today we started fixing that.
Every check below is against each language's own native port, with stub backends, requiring an exact match, and with
no paid calls. The detail is in report #17 §10.

- **Done and certified:**
  - C and Rust compile unchanged to WebAssembly, and C++ with one change that leaves its native build identical. All
    three match their native ports exactly, including in a locked-down `wasmtime` sandbox with no files, network or
    environment. That's the first real native-against-WebAssembly comparison with the model held fixed.
  - The C and C++ models now run entirely inside WebAssembly and match native exactly. Each component imports only
    the decision call and its language's WASI allow-list.
- **Committed, with the final certification report to come:**
  - the Rust models inside WebAssembly;
  - the Python models, running in embedded CPython inside WebAssembly and matching a new native Python port exactly.
    These are the first real Python models in the battery's WebAssembly tier. Their component can see network and
    file interfaces, which the host blocks; none was used.
- **Feasible, not yet certified:** a Julia zi model runs inside WebAssembly and matches native Julia on 40 of 40
  cells. It isn't yet a full component.
- **Built, not yet committed:**
  - the Endo.js models inside WebAssembly;
  - a check that one agent's SES compartment can't reach another's inside the Endo.js component.
- **Next, roughly in this order:**
  1. commit the Endo.js models and certify everything above on a clean build;
  2. finish Julia: zi as a full component, then Schelling and Sugarscape;
  3. run the full certification across all 18 language × model pairs (DGA is deferred, for cost), then a rule-only
     comparison across ports;
  4. retire the shared JavaScript model from the language comparison;
  5. the security clearance and a confinement statement;
  6. re-analyse report #16, which can happen at any time.

  A paid re-run comes last, in phases. About $110 is approved for the first certified wave; the rest is decided once
  stub runs measure each build's decision count.
- **For you, Kevin:**
  - Experiment 1 doesn't depend on any of this.
  - The sealed sub-study's reproduction panel adds the WebAssembly ports once Julia zi and the full certification
    pass.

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
