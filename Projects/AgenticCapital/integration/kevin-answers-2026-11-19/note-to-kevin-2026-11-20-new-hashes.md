# Your two flags, new hashes for the battery, and X23

**For:** Kevin. **From:** Jim, prepared with Claude, 20 November 2026. **Answers:** your email of 20 November with the
X23 choices and the battery's D26 (`email-2026-11-20-x23-and-battery-d26.md` in this folder; recorded in
`decisions.csv` as X23 and X10).

Kevin,

Thanks. Your Claude was right on both points, and the second one changes what I need from you.

## 1. The cap

Every X10 approval will carry the $5 cap of the whole X10 ledger, as plan B's did. The runner's documentation now says
so.

## 2. The plan hash now covers the gate code

We fixed it before filing anything. The comprehension plan now records the sha256 of every file that enforces its gate,
bounds its spend or handles the key:
- the shared controls;
- K2's worst-case formula and the frozen snapshot;
- the spend arithmetic and key reader;
- the transport;
- the cause scrubber;
- the runner and the battery.

If any of them changes, `--live` names another plan and refuses. `@security` asked for the last three to be added to
the planning pilot's plan as well, so both runners are now covered the same way.

This changes both of your hashes. The plans you approved are superseded and nothing was filed for them. The calls,
items and worst cases are unchanged:

| Plan | Calls | Worst case | New plan_sha256 (my dry run) |
|---|---:|---:|---|
| full battery, `--setting none` | 1,056 | $0.2191 | `9dc274672f53bbc450650fd3ef816a85c4f4301f10af4dc133b0d891d9d114d0` |
| choose cards, `--setting low --seam cda.zi.choose` | 256 | $0.5802 | `b76524c4d4d2dbddfc20d22efbe1b3b95706def5ead7035b98a4f3da99e515a0` |

**What I need from you:**
1. Pull `dev/main` at the commit that carries this note.
2. Run the drift check and the two dry runs again. They read no key and spend nothing:
   ```
   python experiments/harness/check_snapshot_drift.py --pinned openai/gpt-6-luna
   python experiments/exp2/comprehension_pilot.py --setting none
   python experiments/exp2/comprehension_pilot.py --setting low --seam cda.zi.choose
   ```
3. Send me the two hashes your runs print, with your D26 naming them. `@security` requires your approval to name the
   hash it covers, so the earlier D26 can't be carried over.

If your hashes differ from mine, send them anyway and say which Python you ran; a different hash means a file differs,
and we'll find which.

Then I'll file the approvals one at a time, `none` first, each with its `@security` row on `main`. I'll tell you when
each is in.

## 3. X23

Recorded as you chose it: `low` effort, ZI-C and ZI-U on the choose cards, and the confirmatory runs per cell. Next I'll
write the design for your approval. Two questions it will put to you, with costs:
- **A pilot block for the X23 cells.** The planning pilot measures variance at `none`, and the variance at `low` may
  differ. Do the X23 cells need their own pilot block before the counts are fixed?
- **A spend ceiling.** At `low`, each call cost 7 to 10 times what it cost at `none` in the reasoning pilot, so X23's
  runs will be the largest spend in the experiment. They get their own item, ledger, approval and ceiling, as the
  planning pilot does.

The design will also show that the confirmatory cells' identity doesn't change when X23's cells are added. X23 ships in
v1.3.0 with the confirmatory runs. It doesn't hold up the battery or the planning pilot.

## 4. The order

1. Your new hashes and D26; then the battery at `none`, then the choose cards at `low`.
2. The wording revision, the rerun and the freeze (X10).
3. The X23 design, for your approval.
4. The planning pilot (its dry run's hash also changed with this fix; take it from a dry run made just before you
   approve).
5. The confirmatory runs and X23, on v1.3.0.

Best,
Jim
