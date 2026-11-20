# Plan B is cleared, the drift check, and the release

**To:** Kevin (John for the record). **From:** Jim, prepared with Claude, 19 November 2026;
revised 20 November, before sending, to report the release as it now stands.
**Answers:** your email of 19 November (round 3; kept verbatim in `email-2026-11-19-round3.md` in this folder on
`dev/main`; recorded in `decisions.csv`).

---

Hi Kevin,

Thanks. Your two answers are recorded:
- the code card is a pilot comparison, not registered cells;
- your D26 approval covers plan B.

## 1. Plan B is cleared to run

Plan B is the 1,200 calls of plan A plus the three `cda.zi.code` fixtures at the same three settings and caps:
- 11 cards, 1,650 calls, with a worst case of $2.4653 against your $5 cap;
- plan_sha256 `afdd668b2d14aea830a903f18b322977fef13d866b90672b057a3655d6c0ded7`.

It replaces plan A, which was never run. The approval file on `main` now names plan B, and `@security` gave the live
spend a PASS. Plan A's hash no longer runs.

## 2. The drift check

I reproduced what you saw. The three blocking drifts are the endpoints amazon-bedrock/us-east-1, azure/eu and
azure/us, which OpenRouter now lists as amazon-bedrock/global and azure. The run never calls them: fallbacks are off,
and every call is pinned to the `openai` endpoint. That endpoint showed no blocking drift, and the status advisory you
saw on it had cleared when I checked. I ran the check again on 20 November: in the pinned mode below it exits 0, with
the three moved endpoints as advisory lines and nothing on `openai`. The endpoint's health can change within the
hour, though, so check it yourself just before you start.

**Why not re-freeze.** Luna's frozen snapshot is pinned by Experiment 1's uniformity manifest, its tests and its
recorded final controls. Rewriting it would change Experiment 1's recorded design inputs.

**What I did instead.** The drift check has a pinned-endpoint mode, `--pinned`, for Experiment 2:
- every blocking check stays on the endpoint we call, including the dated model name that pins the version for
  your X12;
- the model-level reasoning object still blocks;
- if the pinned endpoint stops being served, it still blocks;
- changes on endpoints we never call are reported as advisory, marked "not pinned".

The default, without `--pinned`, is unchanged, so Experiment 1's semantics stand. `@security` reviewed it: PASS.
Please read any advisory lines before a run; a new endpoint under the `openai` name, for instance, would show
there.

## 3. How to run plan B

From your checkout of `dev/main`, in a terminal (the live run refuses without one). The approval file is on both
`main` and `dev/main`, and the live run checks it, and the `@security` row, against `origin/main`, so fetch first:

```
git fetch origin && git checkout origin/dev/main
python experiments/harness/check_snapshot_drift.py --pinned openai/gpt-6-luna      # must exit 0
python experiments/exp2/reasoning_pilot.py --seam cda.zi.choose --seam cda.zi.code  # dry run: must print afdd668b...
python experiments/exp2/reasoning_pilot.py --seam cda.zi.choose --seam cda.zi.code --live
```

Your OpenRouter key goes in the `.env` at the root of the checkout you run from, as `OPENROUTER_API_KEY=`.

**If the endpoint is degraded.** The run stops at the first call that fails, or that is served by another provider
or model. Running the same command again from the same checkout resumes: it skips the calls already recorded, so no
recorded call is repeated (a call stopped for its provider was paid for but not recorded, so it runs again). A failed attempt stays counted
against the cap, so a badly degraded endpoint could push the total spend toward the $5 cap, though never past it.
That is why I'd start when OpenRouter shows the `openai` endpoint healthy.

The summary is `tmp/exp2-reasoning-pilot/calls-afdd668b2d14.summary.json`, written when the run completes. Please
send it to us.

## 4. The release: two milestones

You were right to ask: my note and the letter disagreed, because they ran two things together. One is the
**software release**, baseAgent v1.2.0. The other is the point at which **Experiment 2 is ready for its confirmatory
runs**. They are gated by different work, so they can't share a date.

| | Milestone 1: baseAgent v1.2.0 | Milestone 2: Experiment 2's confirmatory runs |
|---|---|---|
| What it is | The framework release: toolchain pins, release files and a signed tag | The point at which the complete battery for publication can run |
| Where it stands (20 November) | The toolchain pins, mathAgents v1.2.0 among them, merged into `main`; the release branch is cut; the first release candidate (rc.1) is under review | The production driver is built and on `main`, so it ships in v1.2.0 |
| What it still waits on | rc.1 passing its checks, then my signed tag | The wording, frozen after the comprehension battery and its one revision (X10); the pins minted into the approval; the counts from the planning pilot |
| When | Once rc.1 passes and I sign the tag. My note's "today" was too quick | When those three are in |
| What waits for it | None of Experiment 2's pilots | The confirmatory runs only |

"The battery" also meant two things:
- **The comprehension battery** is a pilot (X6, X10). It needs no release. Its 1,056 items are built and checked
  offline. The runner that asks the model is not built yet. When it is, it goes through the same gates as plan B:
  a plan hash, your approval of the spend, and a `@security` row. It runs after the reasoning pilot, once we've
  read that summary and fixed the reasoning setting (X18).
- **The complete battery for publication** is the confirmatory run. It runs on the release that carries Milestone 2.
  v1.2.0 is close, and the wording, pins and counts still wait on the pilots, so expect that release to be a 1.2.x
  after v1.2.0. The confirmatory runs pin its tag and wheel, and no pilot run is pooled with them.

So plan on this order:
1. the reasoning pilot, now;
2. the comprehension battery, once its runner and approval are in;
3. the planning pilot, through the production driver;
4. the confirmatory runs, on the release that carries all of it.

The planning pilot also needs one more gate before it can run. Experiment 2's configuration stays marked as a
draft until registration, and the driver refuses paid runs on a draft. A pilot-only gate will let the planning
pilot through without opening the confirmatory path; I'll send it with the comprehension runner.

Thanks, Kevin.

Jim
