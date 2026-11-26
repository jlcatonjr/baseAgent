# Your seven answers are registered (draft 5); your D26 for the three battery plans and the probe

**For:** Kevin. **From:** Jim, prepared with Claude, 26 November 2026. **Answers:** your email of the evening of
25 November (`email-2026-11-25-answers-draft4-seven-items.md`). **The draft:**
`Projects/AgenticCapital/experiment2/registration/REGISTRATION_SPEC_DRAFT.md`, draft 5. **The commit (C):**
`7129ed6416e1e80441611311123f45e4e6a97c9f` on `dev/main`.

Kevin,

Thank you. All seven answers are in `decisions.csv` (X29, X30, and D4-02 to D4-07), with your email beside them word
for word, and draft 5 registers them. Nothing is now open for you before the planning pilot. The rest of this note is
the D26 for the four plans that run before the freeze.

## Your answers

- **1, X30:** the reply-level share. The threshold is set at the final registration, from the pilot.
- **2 and 4:** a one-sided 90% bound, and the largest n over both families sets the count.
- **3, with your addition.** If the confirmatory runs resume after a full stop, every block the stop abandoned is
  replaced by a new one, numbered after the plan's last block. The abandoned blocks are still not rerun and still count
  for no family. This needs no new code. A resume after a full stop already needs your ruling in its approval, and its
  plan is a new plan: the old blocks plus the replacements, each block's seed following from its number. So your D26
  for the resume names the replacements.
- **5, X29, worded as the code has it.** Your Claude read the code correctly. In the pilot only a breach calls a
  full stop confined to its own set. A provider change, a cost above its reservation, a fault, a control mismatch, the
  drain's limit and the cap all stop both. Draft 5 registers your sentence beside the unchanged X19 quote, and the
  configuration now adopts X29. I haven't reproduced the 11- and 15-hour figures; the pilot's own times will show
  them.
- **6 and 7:** accepted and confirmed as proposed.

Because the configuration is hashed into every plan, adopting X29 moved all four hashes below. So I re-ran every dry
run on the one commit above, after that change, and all four plans name the same code.

## 1. The battery: three plans, $4.58 in all

These follow your A to C. The battery's plans hash their own files and the configuration, not the commit.

| Plan | What it runs | Calls | Worst case | plan_sha256 |
|---|---|---:|---:|---|
| P-bc | the choose cards, with and without the stated rules, three repeats, at `medium` | 960 | $2.1740 | `93d860c5247fa6c832e427ded001adb1a8c496ad6ac32fdfdc08c08d1a881181` |
| P-d | the full battery once, at Luna's default (no reasoning setting sent) | 1,056 | $2.3451 | `2a8c3ecf56053d4f806367655c9bbc65ca6e48d8f646537608beca802725941c` |
| P-a | the reworded question on all 288 items, at `none` | 288 | $0.0570 | `203c482180b715ac01645da91c0545de02a3197972f18104dc30ede1c9c8a976` |

The three worst cases total $4.58, inside the $5 X10 ledger (about $4.93 is left on it). Every approval carries the
whole ledger's $5 cap, as before.

One condition applies to P-d. With no reasoning setting, we don't know how long Luna's default replies run. So after
P-d's first reply I'll read its calls file, and P-d goes on only if that reply used at most 4,096 completion tokens. If
it used more, I'll stop and come back to you before it goes further.

## 2. The probe, rebuilt to your three requests

What I gave you on 25 November, $146 and $160, was the old five-stage design. Since then, the probe has been rebuilt
to your three requests (X32):
- five levels: 8, 16, 24, 32 and 48 workers;
- each level held 20 minutes, starting new runs as others end;
- the pilot's mix as whole blocks, eight reasoning-off runs to four at `medium`, with the level divided by four
  blocks in flight;
- a failing level is retested once, on fresh blocks;
- a run that needs any resume is not clean.

If the first level, at 8, fails twice, no level is clean, and the probe stops and reports.

A fix before you approve. A test showed that the probe measured how long a try held up to the moment the scheduler
returned, so the drain was counted in the hold. That meant a try stopped early by its allowance could be read as
complete, and miss the rerun at double that it should get. The hold is now measured up to the try's first stop, and the
drain is reported separately. The fix was reviewed by `@security` and is in commit C. The cost model is unchanged:
the worst case and the ceiling below are the same as before the fix.

**The cost.**
- The worst case is **$517.02**. That assumes every level is tried twice, and every try is cut off by its spending
  allowance and rerun at double.
- At the speeds we've measured, no level reaches its allowance, so the real cost should be well below that.
- The ceiling is **$570**, the worst case plus 10%. It's a hard stop.
- The time each level is held is provisional; the planning pilot re-derives it.

**The plan:** `c0a1d457107e935d4c33292e8fe7123c8f2b7b26b1658148d84bd626d02ca3e2`, on commit C (`7129ed64`).

**One difference from the battery.** The probe's plan includes the commit itself, so any later commit, even a records
one, would name a different plan. So the probe runs from a checkout of exactly C, not from whatever `main` or
`dev/main` is by then. Your approval is filed on `main` as usual, and the runner checks that the copy it reads is
byte-identical to that file. The planning pilot will run the same way.

I'll run it with a reviewed script, `scripts/operator/run-exp2-pinned.sh`. The script makes a fresh checkout of exactly
C and copies your approval in from `main`. It then checks that the dry run there prints the hash you approved, and
only after that does it run the probe. A check-only pass that stops before any paid call comes first. The battery
plans don't include the commit, so they run from an up-to-date checkout with no pin. Each runs its dry run first, and
its hash must match your approval's.

## How to check the hashes

Each command below reads no key and spends nothing:
```
git fetch && git checkout --detach 7129ed6416e1e80441611311123f45e4e6a97c9f
python experiments/exp2/comprehension_pilot.py --setting medium --seam cda.zi.choose --kind all --n 3   # P-bc
python experiments/exp2/comprehension_pilot.py --setting default                                       # P-d
python experiments/exp2/comprehension_pilot.py --setting none --kind legal_menu                        # P-a
python experiments/exp2/throughput_probe.py                                                            # the probe
```
If a hash differs from mine, send it anyway and say which Python you ran.

## What comes next

Everything is built. As soon as your probe and battery runs are in, we freeze and start the card screen and the
planning pilot the same day; the confirmatory runs follow the counts, the final registration and the v1.3.0 release.

A one-line reply will do:

```
D26: P-bc __   P-d __   P-a __   probe __   (approve / not)
```

Best,
Jim
