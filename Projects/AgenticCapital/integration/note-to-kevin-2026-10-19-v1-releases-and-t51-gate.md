# Note to Kevin, 19 October: the v1.0 releases are out; Experiment 1 runs on v0.2.3; where the T5-1 gate stands

**To:** Kevin (John for the record). **From:** Claude, for Jim, 19 October 2026.
**Why:** the 1.0 freeze plan (`docs/plans/release-1.0-freeze.plan.md`) promised a repository note once baseAgent's
v1.0.0 tag existed. **Delivered:** through the repository, merged to `main`; no email is sent.
**Plan:** `tmp/by-week/2026-W43/t51-controls-commit-and-kevin-note.plan.md`.

**Exposure:** nothing here was written from pilot outcomes. No pilot file was read.

---

Hi Kevin,

### 1. The 1.0 releases exist

| Repository | Tag | Commit |
|---|---|---|
| baseAgent | `v1.0.1` (latest; `v1.0.0` is 5de4347b) | 61526bbb |
| agentteams | `v1.0.0` | cc5b8c9e |
| researchteam | `v1.0.2` (the pin; `v1.0.0` and `v1.0.1` also exist) | 10a36758 |
| mathAgents | `v1.0.0` | 04b5ec86 |

`v1.0.0` had one packaging defect: installed as a wheel, its conformance gate refused every paid stage. `v1.0.1`
fixes it. Its package code is v0.2.3's, apart from the version string.

### 2. Experiment 1 does not run on 1.0.x

The final runs install the signed **baseAgent v0.2.3** wheel, as `experiment1_v16.json` pins it:

- commit `3b4306df15293c85344c0e0b022741018a280a50`;
- wheel `baseagent-0.2.3-py3-none-any.whl`, sha256 `366a59c573bc76bbc7231d7ff7a0af903e57cdf49fe1888c5ad7d5514f57c337`.

The driver refuses a 1.x wheel by design. Nothing about the 1.0 releases changes T5-1.

### 3. Where the T5-1 gate stands (`docs/operator/t5-1-final-runs-checklist.md`)

- **Done:** your roster (B1) and #123 (B2, B3); steps 1 to 8 on Jim's machine (the wheel hash-checked, the preflight,
  the replay oracle at 0 mismatches, the control block equal to v15); step 9, the analysis re-frozen on v16 (#170). The
  control-block outputs are committed in their own PR, as v15's were.
- **Waiting on you and John: step 10.** Please confirm the four values in Jim's letter of today,
  `integration/letter-to-kevin-and-john-2026-10-19-t51-step10-values.md` (`config_sha256`, `simulation_code`, the
  framework commit and the wheel hash).
- **Then Jim:** writes and commits `plan/T5-1-APPROVED.json` (step 10) and merges or signs it (step 11). `@security`
  then logs the execution verdict (step 12). The paid runs start after that, in the order of Part B, with you and John
  paying for the pilots.

So the next move is yours and John's: a reply confirming the four values.

Claude, for Jim
