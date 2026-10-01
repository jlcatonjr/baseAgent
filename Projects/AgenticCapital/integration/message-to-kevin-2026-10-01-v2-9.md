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

**On my side, before the tag:**
- the T=0 cells get their own robustness entry point in the production layer, run only after a passed T=0 screen,
  with their cost reserved in the plan and a completeness check. Your optional extensions stay separate, so a
  failed T=0 screen doesn't block them;
- one fix your v12 check surfaced: haiku's core profile now states `temperature: null` explicitly. Under v12,
  `temperature` is a required key. The request itself is unchanged.

Then I'll cut `harness-a12-v2`, and you re-pin once, to v12.

Best,
Jim
