# Pin evidence: agenticstats v0.2.0-beta.1 (the `stats` extra), 2026-11-19

Replaces the pin of 2026-11-17 (`58071879`, `references/pin-evidence/2026-11-17-agenticstats.md`, which stays as the
record of that pin). Operator rulings, 2026-11-19, Jim's exact words: in baseagent-b3's session, "Add it to the signed
group" and "Yes, pin the beta"; in IM-8d's picker, "Add agenticStats" and "Pin the beta now". agenticStats joined the
first-party toolchain group at sequence 3 (#414).

## The release

- **Source:** `git+ssh://git@github.com/jlcatonjr/agenticStats.git@7a4dc22c32bdff994dd8ae4c1c9519ac4902b1ff`: the
  peeled commit of the tag `v0.2.0-beta.1`, pinned by full SHA because a tag can be moved. A first-party private
  repository (canonical name `jlcatonjr/agenticStats`, GitHub API, 2026-11-19).
- **Tag check** (the first-party tag check, `.claude/CLAUDE.md`, S-10 section): fetched over SSH into a fresh bare
  repository with hooks and fsmonitor off. Tag object `295876055eeb1939d97f2c9b9d7926dc1ef74aa5`, annotated, peeled to
  `7a4dc22c32bdff994dd8ae4c1c9519ac4902b1ff`; `git verify-tag` against `~/.config/agentteams/allowed_signers`: Good
  signature, release key `SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM`. Also verified by IM
  (SEC-IM-AS-TAG202-2026-11-19).
- **Commit:** committed 2026-11-19T10:11:17-05:00 by jlcatonjr, 60 commits after `58071879`.
- **A pre-release.** The version from the tag is `0.2.0b1` (setuptools-scm). The group exempts first-party releases from
  the 14-day cooldown only; the latest-stable rule still applies, so this pin rests on the `@security` clearance
  `stats-pin-agenticstats-0.2.0b1` (root log, 2026-11-19), which covers:
  - **scope:** the `stats` extra and commit `7a4dc22c` only;
  - **sunset:** it lapses at agenticStats' first stable release, to which the pin moves in a reviewed PR;
  - **no carry-over:** a move to `v0.2.0-beta.2`, an rc or any other pre-release needs a new clearance.
- **S-9 check:** `agentteams --verify-toolchain-pin` reads `NAME=owner/repo@SHA` lines in a lockfile, and this pin is in
  `pyproject.toml`, so it cannot check it in place. Run against a scratch lockfile holding the same pin
  (`agenticstats=jlcatonjr/agenticStats@7a4dc22c…`, `agenticstats.tag=v0.2.0-beta.1`), it fails closed by design:
  "v0.2.0-beta.1 is not a final release tag (the latest-stable rule: a pre-release needs a recorded @security clearance,
  which this check does not read)". The tag's signature, name and peel are verified by the tag check above; the
  clearance it asks for is this PR's `@security` row.

## The package at that commit

- **Build:** `setuptools.build_meta`, with exact build requirements `setuptools==84.2.1`, `setuptools-scm==10.3.4`,
  `vcs-versioning==2.6.0`, `packaging==26.3`. There is no `setup.py`, `setup.cfg` or `MANIFEST.in`.
- **Runtime dependencies (unchanged since `58071879`):** `numpy>=2.0`, `scipy>=1.13`, `pandas>=2.2`,
  `statsmodels>=0.14`, `pyyaml>=6`; `requires-python>=3.11`.
- **Code review:** nothing in `src/agenticstats` imports `urllib`, `requests`, `socket`, `subprocess`, `http`, `ftplib` or
  `smtplib`, and nothing calls `os.system`, `Popen`, `exec` or `eval`. Importing the package reads its version from the
  installed metadata and does nothing else. The console script `agenticstats-catalog` writes catalogue files only when
  run. Changes in `src/` since `58071879`: `multilabel.py` (new, 67 lines), `selection.py` (new, 68 lines),
  `timeseries/unitroot.py` (5 lines).

## Dependencies: Rule S-10 (2026-11-19)

The group does not cover agenticStats' own third-party dependencies or build requirements: they keep the full rule.
PyPI release dates and the OSV querybatch (PyPI, `MAL-*` included) on 2026-11-19:

| Package | Pinned | Age | Latest stable past the cooldown | OSV |
|---|---|---|---|---|
| numpy | 2.5.4 | 39 d | 2.5.4 (2.5.5 is 3 d old) | none |
| scipy | 1.18.1 | 89 d | 1.18.1 | none |
| **pandas** | **3.1.1** (was 3.1.0) | 15 d (first upload 2026-11-04T15:05:30Z) | 3.1.1 | none |
| statsmodels | 0.15.0 | 83 d | 0.15.0 | none |
| PyYAML | 6.0.3 | 419 d | 6.0.3 | none |
| patsy | 1.0.3 | 81 d | 1.0.3 | none |
| formulaic | 1.2.2 | 169 d | 1.2.2 | none |
| interface_meta | 2.0.1 | 202 d | 2.0.1 | none |
| narwhals | 2.28.0 | 22 d | 2.28.0 (2.29.0 is 1 d old) | none |
| packaging | 26.3 | 106 d | 26.3 | none |
| python-dateutil | 4.0.0 | 17 d | 4.0.0 | none |
| typing_extensions | 4.16.0 | 139 d | 4.16.0 | none |
| tzdata | 2026.6 | 21 d | 2026.6 | none |
| wrapt | 2.5.2 | 20 d | 2.5.2 (2.6.0.dev1 is a pre-release) | none |
| setuptools (build) | 84.2.1 | 29 d | 84.2.1 | none |
| setuptools-scm (build) | 10.3.4 | 56 d | 10.3.4 | none |
| vcs-versioning (build) | 2.6.0 | 43 d | 2.6.0 | none |

- **Constraints file:** `Projects/AgenticCapital/Statistics/stats-constraints.txt`. One change: pandas 3.1.0 → 3.1.1,
  which cleared the cooldown on 2026-11-18. It rides along because moving the pin re-vets the extra's whole set, and
  S-10's latest-stable rule then takes the latest stable release past the cooldown; an unconstrained resolve of
  `.[stats]` also picks 3.1.1. agenticStats `7a4dc22c` does not require it (its floor is `pandas>=2.2`). Everything
  else is unchanged; numpy 2.5.5 and narwhals 2.29.0 stay held until they clear the cooldown.
- **`vcs-versioning` is new to the set** (a build requirement since agenticStats moved to setuptools-scm). Its identity:
  it is a package in the PyPA `pypa/setuptools-scm` repository (`vcs-versioning/pyproject.toml`, `name =
  "vcs-versioning"`), released there as tag `vcs-versioning-v2.6.0`; PyPI lists the same author as setuptools-scm
  (Ronny Pfannschmidt) and the same source repository.
- **Build isolation** fetches the four build requirements at their exact versions from PyPI; the install does not use
  `--require-hashes` (the advisory of 2026-11-17 stands: acceptable for an optional extra).

## Install checks (2026-11-19, pip 26.2.2, fresh venvs)

- `pip install --dry-run --report -c Projects/AgenticCapital/Statistics/stats-constraints.txt ".[stats]"`
  (Python 3.14.6): agenticstats 0.2.0b1, baseagent 1.2.0.dev0 and the 14 pinned third-party packages, nothing else.
- A real install with the constraints on Python 3.13.12 and 3.14.6: identical package sets (14 third-party packages
  plus agenticstats); `pip check` clean on both; `direct_url.json` records commit
  `7a4dc22c32bdff994dd8ae4c1c9519ac4902b1ff`.
- `agenticstats.inference.bounded_mean` imports on both; `kl_upper_bound(0, 50, 0.05)` equals the closed form
  `1 - 0.05**(1/50)` (0.058155); `bounded_mean_bound` runs. The function names in
  `Projects/AgenticCapital/Statistics/AGENTICSTATS.md` hold at this commit.
- `.[dev,proofs,stats]` with the constraints resolves on Python 3.14 without conflict.

## Not changed

- No baseAgent code imports agenticstats; the extra stays out of the base install and every CI job.
- `toolchain.lock` and the `proofs` pin are untouched.
