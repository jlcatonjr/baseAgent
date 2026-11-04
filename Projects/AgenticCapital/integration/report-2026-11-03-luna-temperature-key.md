# Report, 3 November 2026: why a market run refuses Luna's profile, and the fix

**For:** Jim Caton and Kevin Vallier. **Question:** would a date-specific slug fix the refusal Kevin reported on
3 November? **Exposure:** written from code, configuration, the manifest and offline fixtures. No Experiment 1 result,
journal or call log was read, and no model was called.

## Findings

- **A date-specific slug does not fix it.** Kevin's diagnosis is right: Luna's frozen profile has no `temperature` key,
  and v21 requires one. The slug is already present.
- **The fault is in the 0.2.8 entry prepared in Jim's session.** It left the key out. That session's rehearsal never
  built a market run's manifest, so it did not catch this.
- **The fix is one line:** `"temperature": null` in Luna's manifest profile, the form `claude-haiku-4.5` already uses.
  Temperature is still not sent, and the request is byte-identical.
- **The fix fits Experiment 1's pin,** but it can't run under v21. It needs baseAgent 0.2.9, configuration v22, a new
  approval and a new cohort. Running it is Kevin's decision.

## The cause

`ac_sim02.resolve_arm` requires every key in `llm.profile_keys` (`provider`, `slug`, `temperature`, `max_tokens`) to be
present. A null value is accepted. `llm_runner.manifest` calls it when a market run's manifest is built, before the run's
records are opened. The screen code doesn't call it. Of the 25 profiles in the manifest, only
Luna's is refused.

## The slug test

Run on the real code under v21:

| Luna's profile | Run manifest | Builds a backend | `check_manifest` |
|---|---|---|---|
| Alias, as frozen in 0.2.8 | Refused | Yes | Passes |
| Dated slug only | Refused | No: no frozen snapshot | Fails |
| Alias + `temperature: null` | Passes | Yes | Passes |
| Dated slug + `temperature: null` | Passes | No: no frozen snapshot | Not run |

OpenRouter's public listing accepts `openai/gpt-6-luna-20260922`, and returns the same model under the alias. The drift
check already treats a change in the dated model as blocking, so a dated slug would add little. It would also need a
new snapshot and manifest entry, and Kevin's probes were made on the alias.

## The pin

| Check | Result |
|---|---|
| v20 on the 0.2.7 wheel | Preflight passes; `c7429726` / `148991ed`, equal to its approval |
| v21 on the 0.2.8 wheel | Preflight passes; `76476759` / `dae6d452`, equal to its approval |
| v16 to v21, their approvals, the analysis files | Not changed by this work |
| Policy pin | Unchanged, `fd3313f8` |
| Manifest | Only Luna's `profile` and `note` differ from 0.2.8 |
| Luna's digests | `params_digest` `f03f9eb8` and `context_digest` `1f326bad` unchanged |
| Analysis identity on the 0.2.9 wheel, registered analysis code | `881628d9`, the registered value |

The other models keep their own configurations and wheels.

## The four values for v22

These are from a local rehearsal on the 0.2.9 wheel. Kevin's setup script must reproduce them.

| Value | |
|---|---|
| Configuration `experiment1_v22.json` | `bc775b66984f7274fba6dfe565ab1395897f5c2b00c0cc0ab4ed7aa0fff4a189` |
| `simulation_code` | `8321a1ec314fb0c36be9c9c9c55a676eb5506895cecbe711caddfbef2bf4d4cc` |
| Framework commit (tag `v0.2.9`) | `6fac2e35fdef92b7b06818020e6155790b7a9640` |
| Wheel | `375ce763dbda7395d2da9a992f0af8826354d1a3c1a0f72a6f2d0703d4559cd0` |

## Offline rehearsal

Luna now runs in the operator-script end-to-end test (`tests/test_t51_e2e.py`), which uses scripted transports only.

- **Without the fix,** the test stops when a market run's manifest is built, with Kevin's error:
  `an LLM arm needs a frozen model profile with provider, slug, temperature, max_tokens`.
- **With the fix,** it passes every stage: screen, pilot, plan, approval, confirmatory runs, side stages, comparator
  block and analysis. That holds on `main`'s analysis code and on the registered analysis code.
- **Under v22,** a one-off copy of the test also passed with a new cohort after the first screen and the registered
  analysis code.

These sizes are reduced and the replies are fixtures. The rehearsal shows that the stages accept Luna. It says nothing
about how Luna will behave, or about the provider.

## What changes for Kevin if he goes ahead

- **Cohort.** The v21 identity differs, so the runner refuses until `new-cohort` runs. The v21 records move to
  `cohort1/` and stay in the ledger, and their spending still counts. The screen is withdrawn, so Luna needs a new one.
- **Comparator block.** `run_controls02.py --final` must run again under v22.
- **Disclosure.** The withdrawn cohort and the reason are reported (amendment addendum).

## One wording point in the frozen analysis

For a chat model with no temperature-zero entry, `analyze.robustness_report` gives the label `not checked at T=0: the
temperature-zero screen has no recorded outcome`. "Not checked at T=0" is what the amendment says, but the stated reason
is generic: Luna has no temperature-zero variant at all. Changing it would change the frozen analysis identity, so the
label stays and the paper gives the real reason.

## What this doesn't establish

- I had Kevin's description of the refusal, not his error text or records. His description matches what I reproduced.
- Later paid stages can still stop for reasons fixtures can't show, such as provider failures or drift.
- 0.2.9's tag, its published wheel and these values on Kevin's machine are still to come.
