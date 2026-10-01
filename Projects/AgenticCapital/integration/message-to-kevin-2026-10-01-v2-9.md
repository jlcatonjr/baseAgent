**Subject:** Spec v2.9 / v0.8: approved, with three small edits and a few suggestions

*Draft for Jim to review and send.*

Hi Kevin (cc John),

Thank you for the approvals and for v2.9 and v0.8, which are merged into `main` as you sent them.

**I approve Parts A v2.9 and B–D v0.8.** Three small stale lines to fix in the next draft:
1. A0 says that two models were removed; with qwen3-14b it is three.
2. C4 still says the allocations are "for Kevin and Jim to fix".
3. B1 item 3 says "the temperature-0 cell", singular; there are now three.

**Your two gap rules: accepted, with suggestions** (your science, so edit freely):
- **(a) Unresolved at T=1, resolved at T=0.** Agreed: it stays unresolved, and the T=0 result is reported as
  description. One suggestion. As written, a T=0 result that is itself unresolved still earns
  "temperature-robust", which overstates it. I'd use three labels: **"agrees at T=0"** (both resolved, the same),
  **"not contradicted at T=0"** (T=0 unresolved), and **"temperature-dependent"** (both resolved, different). No
  claim or error rate changes.
- **(b) Passes the screen only at T=1.** Agreed: it runs its core cells only, and its contrasts are not checked at
  T=0. I'd add three things:
  1. report the T=0 screen's count, worded differently from C6/C7's "no cell";
  2. run both screens before the plan freeze, so that the T=0 reserve is fixed first;
  3. send money freed by a failed T=0 screen to unallocated funds, never into larger confirmatory cells.

  The reverse case is excluded, as A8 says, and I'd report both screens.
- **Jev's label:** agreed. Two small additions: the analysis checks that each returned choice is the argmax of the
  recorded probabilities, and Jev's contrasts read "no T=0 variant" rather than the failed-screen wording.

**Allocations:** confirmed as v0.8 has them: $2,300 in total (haiku $1,550), a reserve of $3,334, and $4,366
unallocated, re-allocated after each pilot. Could you state the 5% retry allowance next to the protocol ceiling?
With it, the ceiling is about $2,610.

**Done on my side, on `main`:**
- The T=0 cells have their own robustness entry point (`run_robustness`). It runs only after a passed T=0 screen,
  and a completeness check confirms every T=0 cell finished. Your optional extensions are separate, and a failed T=0
  screen doesn't block them.
- The plan now reserves the T=0 cells' cost: only the remaining runs of the cells your config declares, priced at
  the pilot's cost per run with a 1.25 margin.
- Plan approval needs the T=0 screen's recorded outcome. A T=0 screen stopped by infrastructure can be closed as
  "not completed", with a reason (`close_t0_screen`), so your core cells still go ahead, as A8 says.
- The production layer and your analysis now read one definition of the T=0 cells and runs. The analysis checks T=0
  runs against the t0 profile recorded at their screen. Before, it would have rejected haiku's T=0 runs.
- Haiku's core profile states `temperature: null` (the request is unchanged), so every profile passes v12's key
  check.

Your tests (57 + 77 + 27) pass, and the 44,000 controls reproduce. For your approval, each in its own layer
(`K13-revision-breadcrumbs.md`):
- the 1.25 margin;
- `close_t0_screen`;
- the analysis change, which changes your analysis hash, so it is re-frozen at the re-pin;
- the interim pin `ac-k13-test-pin` (`d458a43`).

**Next: `harness-a12-v2`.** The re-pin manifest is ready, with the sha256 of every pinned file and the steps for
your single re-pin to v12:
https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/integration/harness-a12-v2-repin.md

I'll tell you as soon as the tag is cut.

Best,
Jim
