# Pin evidence: agenticstats @ 58071879 (the `stats` extra), 2026-11-17

- **Source:** `git+ssh://git@github.com/jlcatonjr/agenticStats.git@58071879b6882412083448a128b16d4517fd15cc`. That
  is agenticStats `main` after its PR #1, dated 2026-11-17, and a first-party private repository. It is pinned to a
  commit, not a tag: agenticStats has no signed release yet. A pin move needs a reviewed PR.
- **Declared dependencies:** `numpy>=2.0`, `scipy>=1.13`, `pandas>=2.2`, `statsmodels>=0.14`, `pyyaml>=6`;
  `requires-python>=3.11`.
- **Resolution:** `pip install --dry-run --report` for `.[stats]` on Python 3.13 and 3.14 (pip 26.2.2). Both give the
  same 14 third-party packages. Python 3.11 and 3.12 weren't available locally; CI never installs the extra.
- **Rule S-10:** OSV querybatch (including MAL-*), PyPI upload dates and the latest cleared stable release, 2026-11-17.

| Package | Unconstrained pick | Pinned | Why |
|---|---|---|---|
| numpy | 2.5.5 (2 d) | 2.5.4 (38 d) | cooldown |
| pandas | 3.1.1 (13 d) | 3.1.0 (26 d) | cooldown |
| narwhals | 2.29.0 (0 d) | 2.28.0 (21 d) | cooldown |
| wrapt | 2.6.0.dev1 (pre-release) | 2.5.2 (19 d) | latest stable; formulaic allows pre-releases on Python 3.13+ (`wrapt>=1.17.0rc1`) |

- **Unchanged, each already the latest cleared stable release:** scipy 1.18.1, statsmodels 0.15.0, PyYAML 6.0.3,
  patsy 1.0.3, formulaic 1.2.2, interface_meta 2.0.1, packaging 26.3, python-dateutil 4.0.0, typing_extensions 4.16.0,
  tzdata 2026.6.
- **No OSV entry for any package,** at either version.
- **Constraints file:** `Projects/AgenticCapital/Statistics/stats-constraints.txt`. With it, both Python versions resolve
  to exactly the pinned set.
- **Install check:** a real install on 3.13 with the constraints.
  - `pip check` is clean, and `direct_url.json` records commit 58071879.
  - `kl_upper_bound`, `kl_lower_bound` and `bounded_mean_bound` import and run.
- **Conflicts:** baseAgent's base install has no dependencies. `.[dev,proofs,stats]` with the constraints resolves on
  Python 3.13 without conflict: 28 packages, from a `--dry-run` resolve.

## agenticstats itself (the @security clearance, 2026-11-17)

- **Commit:** `58071879b6882412083448a128b16d4517fd15cc`, committed 2026-11-17T20:52:55-05:00 by jlcatonjr: the merge
  of agenticStats PR #1. `git ls-remote` on 2026-11-17 showed it as the head of `main`.
- **Cooldown:** the commit is 0 days old, so it hasn't cleared S-10's 14-day cooldown. It has no signed tag. It isn't
  in the first-party toolchain group, and D54 doesn't cover it.
- **The reason for the clearance:**
  - it is first-party code in an operator-owned repository;
  - it is pinned by full SHA, which is immutable and satisfies S-9's identity check, as the `proofs` pin does;
  - the extra is opt-in, outside the base install and every CI job.
  - Recorded as a `@security` clearance in `references/security-decisions.log.csv`.
- **Package review at that commit:**
  - The build is `setuptools.build_meta` (`setuptools>=69`). There's no `setup.py` or `setup.cfg`, and no custom
    build commands.
  - The one console script, `agenticstats-catalog` (`agenticstats.catalog.cli:main`), writes catalogue files only when
    run.
  - Nothing in `src/agenticstats` imports `urllib`, `requests`, `socket`, `subprocess` or `http`. The only network
    reference is a NIST URL in a docstring. Importing the package runs no code beyond defining `__version__`.
- **Advisory (@security):** build isolation fetches `setuptools` unpinned, and the install doesn't use
  `--require-hashes`. That's acceptable for an optional extra.
