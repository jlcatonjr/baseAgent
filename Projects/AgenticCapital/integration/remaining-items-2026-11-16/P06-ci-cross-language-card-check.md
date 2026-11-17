# P06: Run the cross-language `cda.zi` card check in CI

*Status: v3, approved by Jim on 2026-11-16 with all recommended defaults (METAPLAN §9) · 2026-11-16 · item #6 of script-harness-remaining-items-2026-11-16.md (EV 4) · owner group C (CI)*

## 1. Problem and evidence
`tests/test_script_smoke.py` Part B, `test_cda_zi_card_follower_matches_each_language[port]` (`:139-149`), runs each
port's v15 batch program on three runs (`RUNS`, `:93`) and checks its stream hashes equal a Python run where every
trader is in script mode and follows its `cda.zi` card (`_script_mode_sha`, `:96-116`). A port whose binary is missing
skips (`_runnable`, `:128-136`).

- **Where it runs today.** Only the `pytest` job of `tests.yml` runs the suite. It installs Julia (`tests.yml:52-58`)
  and nothing else; it builds no port. From `_runnable` and `conformance/ports.json`: `python-ref` (python3) and
  `julia` (no build step; `batch.jl`) run; `endojs` runs on the runner image's unpinned Node (it is not set up there);
  `c`, `cpp`, `rust`, `wasm` skip as "not built". This is derived from the code, not from CI logs; step 1 confirms it.
- **Locally** (this machine, binaries built): all 7 cells pass in 8 s.
- **`conformance.yml` already builds every port** (read in full, 88 lines): one `port` job, matrix
  `[python-ref, c, cpp, rust, wasm, julia, endojs]` (`:44-47`), toolchains pinned and checked (Rust 1.98.0 `:58-62`,
  wasmtime 36.0.16 sha256 `:63-70`, Julia 1.12.7 sha256 `:71-78`, Node 24.21.0 `:79-82`), then
  `cda_v15_port_conformance.py --port <p> --build ...` on PRs (`:83-85`) and nightly (`:86-88`). It never installs
  pytest and never runs `tests/`. Triggers: PRs to `main`, `dev/main`, `release/1.0` with paths `ports/**`,
  `conformance/**`, `docs/specs/**`, `baseagent/markets/**`, `experiments/harness/cda_v15_*`, the workflow itself
  (`:19-27`); nightly cron; push to `release/1.0`.
- **Gap in the paths.** A change to `augment/script/**` or `baseagent/script_mode.py` alters the card follower but does
  not trigger the workflow.

## 2. Goal and non-goals
Goal: in CI every one of the 7 cells runs against that port's freshly built binary and fails (never skips) if it cannot.
Non-goals: script mode in the ports (item #17); the four other seams' cells (they skip by design, `:154-158`); moving
the v15 conformance itself; the wasmtime 50 move (`wasmtime-50-2026-11-16.plan.md` covers the Rust crates, not this pin).

## 3. Design
Minimal: two steps appended to the existing `port` job, reusing the binary its conformance step just built (same
runner, same workspace; no artifacts, no new job, no new matrix).

```yaml
      - name: Test dependencies (hash-locked, as tests.yml)
        run: python -m pip install --require-hashes -r .github/ci-requirements.txt
      - name: Script-card follower matches this port (tests/test_script_smoke.py Part B)
        env:
          SCRIPT_SMOKE_REQUIRE_PORT: ${{ matrix.port }}
        run: >-
          python -m pytest -q -rs -p no:cacheprovider
          "tests/test_script_smoke.py::test_cda_zi_card_follower_matches_each_language[${{ matrix.port }}]"
```

The steps run after either conformance step (both build), so on PRs and nightly alike; on a conformance failure they
do not run (the job is already red).

**Skip-safe (exact gate).** In the test, `if why:` becomes:

```python
if why:
    if os.environ.get("SCRIPT_SMOKE_REQUIRE_PORT") == port:
        pytest.fail(why)          # required here: never a skip
    pytest.skip(why)
```

The gate is exact string equality with the cell's own port; when it matches there is no skip path. Locally and in
`tests.yml` (variable unset) nothing changes. Selecting one node id means a renamed test collects nothing and pytest
exits 5, which also fails the step. A unit test covers both directions: with `_runnable` monkeypatched to return a
reason, the cell **fails** when the variable equals the port, and **skips** when it is unset or names another port.

**Paths.** Add `augment/script/**`, `baseagent/script_mode.py`, `tests/test_script_smoke.py` and
`tests/test_script_seams.py` (it supplies `Obedient`, `:33`) to the `pull_request.paths` list. Consequence, stated so it
is not mistaken for a bypass or a surprise: a PR touching only `augment/script/**` now runs the whole 7-job matrix
(fast conformance subset plus this check), and the merge scripts, which require every check on the head green, will
require those jobs too. That is the intended effect.

**Runtime.** Per matrix job: pip install of the hash-locked set (pytest, numpy, scipy, cryptography, about 20–40 s),
the module fixture's 3 Python script-mode runs, and 3 port runs. Locally 8 s for all 7 cells; in CI expect under 2
minutes a job, Julia's start-up the slowest, all 7 in parallel. Against a 90-minute timeout (`:43`) and PR fast subsets
measured in minutes, negligible. Optional: install only `pytest`'s locked wheels to save the numpy/scipy download
(decision 2).

**Security block rewrite.** The header (`:11-16`) says the ports "build offline (no crates, no packages)", which stays
true of the builds, but this job has never installed Python packages. Rewrite the block to name the new egress
explicitly: *this job now also installs `.github/ci-requirements.txt` from PyPI with `--require-hashes` (every
transitive dependency pinned and hashed, as `tests.yml`), only to run one pytest node per port; the port builds stay
offline.* Also name the step's inputs (three synthetic v15 runs, no Experiment 1 record; D9 corpus guard unchanged).

## 4. Steps
| step | agent | action | inputs | outputs | depends_on |
|---|---|---|---|---|---|
| 1 | orchestrator | confirm which cells skip in CI today (read-only: a recent `tests.yml` run log via `gh run view --log`, or a local shallow clone with no built ports and `-rs`) | CI logs | note | |
| 2 | orchestrator | test edit: exact `SCRIPT_SMOKE_REQUIRE_PORT == port` gate → `pytest.fail`; unit test both ways (fail on match, skip otherwise) | step 1 | test file | 1 |
| 3 | @security | clearance of the workflow change, **recorded before step 4** (C-5): no new action, token read-only, new PyPI egress hash-locked as in tests.yml, rewritten security block, path-list consequence | draft diff | clearance row in `references/security-decisions.log.csv` | 2 |
| 4 | orchestrator | edit `conformance.yml` (two steps, paths, header) | step 3 | workflow | 3 |
| 5 | @code-hygiene, @adversarial, @conflict-auditor | review | diff | findings | 4 |
| 6 | orchestrator | before merge: live negative check, `SCRIPT_SMOKE_REQUIRE_PORT=<an unbuilt port>` locally (and once in a throwaway CI run of the PR, then reverted) must fail; then all 7 matrix jobs run the step and pass | PR | evidence + green run | 5 |
| C1 | @orchestrator | closing block (standard, every plan): merge `origin/dev/main` in; resolve any `references/security-decisions.log.csv` conflict append-only (dev/main's exact bytes plus this branch's own rows; verify 0 lines removed) | branch | merged branch | 6 |
| C2 | @orchestrator | regenerate artifacts: `python -m augment.script check` and `docs`, `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer | C1 | regenerated files | C1 |
| C3 | @orchestrator | full pytest with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17) | C2 | log | C2 |
| C4 | @orchestrator | X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) run **locally** before the PR, log attached to it; it needs the pinned wheels and is not a CI job | C3 | log | C3 |
| C5 | @orchestrator | once P09 has landed: `tests/test_public_site_exposure.py` green; role nouns, not personal names, in docstrings and CHANGELOG bullets | C3 | pass | C3 |
| C6 | @orchestrator | merge with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the exact head; any security-log merge append-only, 0 lines removed | C4, C5 | merge | C4, C5 |
| C7 | @conflict-auditor | close-out | C6 | findings | C6 |
| C8 | @work-summarizer | daily summary in `workSummaries/daily/` (Rule 10) | C7 | summary | C7 |

## 5. Files touched
- edit `.github/workflows/conformance.yml` (steps after `:88`; paths `:21-27`; header `:11-16`)
- edit `tests/test_script_smoke.py` (`:140-143` and `import os`)
- read `conformance/ports.json`, `.github/ci-requirements.txt`, `.github/workflows/tests.yml`,
  `experiments/harness/cda_v15_port_conformance.py`, `tests/test_script_seams.py`

No overlap with P04, P05 or P07 files. P04 and P07 edit `baseagent/markets/**`, which triggers this workflow, so their
PRs will exercise the new step once it lands.

## 6. Acceptance
- On the PR, each of the 7 `port` jobs shows the new step with `1 passed` and no skip.
- The unit test passes both ways (fail on match, skip otherwise).
- Live negative check before merge: with `SCRIPT_SMOKE_REQUIRE_PORT` set to an unbuilt port, the cell fails.
- `tests.yml` unchanged and green; locally `pytest tests/test_script_smoke.py` still skips unbuilt ports.
- Nightly run (next cron after merge) shows the step passing in all 7 jobs.
- **Closing block (standard, every plan).**
  - `origin/dev/main` merged in last; the regenerated artifacts (`python -m augment.script check|docs`,
    `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer) are committed and clean;
  - the full suite passes with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17);
  - X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) passes for v20 and v22, run locally before
    the PR, with its log attached (it needs the pinned wheels; it is not a CI job);
  - once P09 has landed, `tests/test_public_site_exposure.py` is green, with role nouns, not personal names,
    in docstrings and CHANGELOG bullets;
  - merged with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the
    exact head;
  - every security-log merge is append-only: dev/main's exact bytes plus this branch's own rows, with 0 lines
    removed (checked);
  - @conflict-auditor has closed out, and @work-summarizer has updated the daily summary (Rule 10).

## 7. Governance
CI/workflow edit: `@security` clearance recorded **before** the edit (C-5; project rule). Actions stay SHA-pinned, no
new third-party action, read-only token, no secrets. A skipped CI check counts as a fail: the design makes the cell
fail rather than skip inside this job; the workflow itself is path-filtered (it does not run, rather than skip, on
unrelated PRs, as today). PR to `dev/main`. D9: inputs are synthetic runs; the corpus guard (`:55-57`) is unchanged.
S-10: no new dependency; the existing hash-locked file is reused. If decision 2(b) is chosen, the new smaller lock is
a new dependency set and must pass the current Rule S-10 (`.claude/CLAUDE.md` on `dev/main`, "Rule S-10 and the first-party toolchain group (2026-11-14)", lines 386-390: the rendered `@security` text since #352, i.e. the 14-day release cooldown, the latest-stable rule, and the carve-out for a release fixing a scan-detected vulnerability; the first-party group's exemption covers none of these PyPI packages), plus the OSV/GHSA search and Rule S-9's identity check, before it is
used. No paid calls. **@security: CONDITIONAL
PASS** on conditions (1)–(5) in the table below.

## 8. Decisions needed from Jim (and Kevin)
1. Placement. (a) steps in the existing `port` job; (b) a separate job per port downloading built binaries as
   artifacts; (c) build the ports in `tests.yml`. **Recommended: (a)**: cheapest, reuses the build, no artifacts.
2. Dependencies. (a) the full `ci-requirements.txt`; (b) a smaller hash-locked file with pytest and its three
   dependencies only, which must first pass the current S-10 (`.claude/CLAUDE.md`, 2026-11-14 section, lines 386-390). **Recommended: (a)** (no new lock, no S-10 round).
3. Also run on `release/1.1` PRs? `conformance.yml` does not trigger there today. **Recommended: no change in this
   plan**; raise separately.

## 9. Risks
- Node or Julia start-up variance lengthens jobs slightly; bounded by the job timeout.
- `endojs` in `tests.yml` keeps running on the runner's unpinned Node; a Node change there could flake locally-green
  code. Out of scope; noted.
- A future change to the v15 code identity vector (`docs/specs/cda-v15-vectors/vectors.json`) breaks every cell at
  once; that is the intended signal.

## 10. Estimate
K2. About two hours plus the CI wait and the `@security` round trip. **Metaplan v2 wave:** W0 (its own PR, after the
@security clearance). Independent of P04, P05, P07; landing it before the P07+P04 PR (a soft preference) lets that PR
prove the ports still match. In P10a#1.
- **Rule 9 passes:** 14 steps including the closing block C1–C8, so 13 passes of the remaining steps through @adversarial and 13 through @conflict-auditor (26 read-only reviews), one after each step but the last.


## Changes after audit
| finding | fix |
|---|---|
| @security 1: header says "no packages"; PyPI install is new egress | §3 security block rewrite names it |
| @security 2: exact gate, no skip fallback; tests both ways; live negative check | §3 gate code; step 2 unit test; step 6 and §6 negative check before merge |
| @security 3: a smaller lock must pass S-10 | §7 and decision 2 (v3: cites the current 2026-11-14 rule) |
| @security 4: broader paths run the matrix on `augment/script/**`-only PRs | §3 Paths: stated as intended |
| @security 5: clearance before the edit | step 3 recorded before step 4 (C-5) |

## Changes after metaplan audit
- S-10: §7 and decision 2 cite the current rendered rule (`.claude/CLAUDE.md`, "Rule S-10 and the first-party
  toolchain group (2026-11-14)", lines 386-390) instead of the 2026-10-29 ruling, which that section now carries.
- §10: metaplan v2 wave W0; soft-before P07+P04; in P10a#1.
- §4, §6: the standard closing block (C1–C8); §10: Rule 9 pass count.
