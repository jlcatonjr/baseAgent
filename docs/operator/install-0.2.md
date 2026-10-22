# Installing baseAgent 0.2 for Experiment 1, pinned to a commit

Plan item T3-2. Experiment 1's 0.2 driver (`Projects/AgenticCapital/experiment1/sim/ac_sim02.py`) can import baseAgent
0.2 from an installed package instead of a repository checkout. Its code identity is then computed from the installed
files. That identity equals the identity of a checkout at the same commit: the same keys, the same file hashes, and the
same `harness_head` (the commit). The 0.1 driver (`ac_sim.py`) and its nested clone (`experiment1/baseAgent`) are
unchanged; the records of 0.1 stay attached to v0.1.0.

Paid runs on the 0.2 driver stay refused until the T5-1 approval artifact binds the declared release commit (`DECLARED_COMMIT`; v16 declares v0.2.3). Everything below is
offline: nothing is downloaded, and no key is read.

## Why a hash-pinned wheel, not `git+https://…@<sha>`

A requirement such as `baseagent @ git+https://github.com/jlcatonjr/baseAgent.git@<sha>` names the commit, and pip
records it in the installation's `direct_url.json` (`vcs_info.commit_id`, PEP 610). It cannot be combined with
`--require-hashes`, though: pip has no hash for a version-control checkout, so a hash-checking install refuses VCS
requirements. It also needs the network and access to the private repository at install time.

The procedure therefore builds a wheel from the commit, records the wheel's SHA-256, and installs that file with
`--require-hashes`. pip checks the wheel's SHA-256 before it installs anything.

The commit travels inside the wheel as `baseagent/_commit_stamp.txt`. In the repository that file holds the
placeholder `$Format:%H$`. `.gitattributes` marks it `export-subst`, so `git archive <sha>` replaces the placeholder
with the full commit SHA. git writes the commit, not the person building the wheel. A wheel built from a working tree
keeps the placeholder and names no commit, so its identity is never verified.

The identity also accepts `vcs_info.commit_id` from a VCS install, for development. If both sources name a commit, they
must agree.

## Procedure

Use the full 40-character SHA. T5-1 records the same SHA as `DECLARED_COMMIT`. In the commands below, `$REPO` is a
clone of baseAgent that holds the commit, `$SHA` is the commit, and `$PY` is a Python of 3.11 or later with
setuptools 64 or later installed. Building offline needs `--no-build-isolation`, so setuptools must already be there.

1. Export the build inputs at the commit, and check the stamp:

   ```bash
   mkdir -p build/src
   git -C "$REPO" archive --format=tar -o build/src.tar "$SHA" -- pyproject.toml setup.py .gitattributes \
       README.md LICENSE NOTICE baseagent augment \
       experiments/harness/llm_uniformity.json experiments/harness/uniformity_policy_pin.py \
       experiments/harness/evidence/manifest_preflight_2026-10-02_core_probe.json.gz \
       experiments/harness/evidence/manifest_preflight_2026-10-02_core_probe_gemini-int31.json.gz
   tar -xf build/src.tar -C build/src
   grep -qx "$SHA" build/src/baseagent/_commit_stamp.txt && echo "stamp OK"
   ```

   `setup.py` copies the uniformity manifest and its policy pin into the wheel as
   `baseagent/production/_harness/`. These are byte-identical copies, and the identity keys them by their repository
   paths.

   Since 0.2.3 the list also names the evidence files of the manifest's `reasoning_reporting` rows (the two
   `experiments/harness/evidence/manifest_preflight_2026-10-02_*.json.gz` files). `setup.py` ships each one
   byte-identically at its repository path under `baseagent/production/_harness/`, and the conformance gate reads
   them there. 0.2.1 and 0.2.2 shipped none, so the gate failed closed on an installed wheel. `setup.py` reads the
   list from the manifest itself and checks each file's SHA-256 against it, so a file missing from the export, or a
   different one, fails the build. If a later manifest names another evidence file, add it to this list.

2. Build the wheel offline, and record its hash:

   ```bash
   SOURCE_DATE_EPOCH=$(git -C "$REPO" show -s --format=%ct "$SHA") \
     "$PY" -m pip wheel --no-deps --no-build-isolation --no-index -w build/wheels build/src
   shasum -a 256 build/wheels/baseagent-*.whl
   ```

   Build the wheel directly from the exported tree, as here. `python -m build` (sdist, then a wheel from the sdist)
   is not supported: the sdist does not carry `experiments/harness/`, so the build fails closed.

   With `SOURCE_DATE_EPOCH` set, the same build tools give the same wheel. Two rebuilds with setuptools 75.1.0 had
   the same SHA-256. Record the hash, the setuptools and `packaging` versions, and the SHA together.

   The `packaging` version probably matters too (a likely cause, not yet tested). setuptools 71 and later use the build
   environment's own `packaging` when one is installed, and its version may format the `proofs` extra's direct
   reference differently. The published v0.2.3 wheel
   writes `mathagents@ git+ssh://…` in `dist-info/METADATA`; a rebuild elsewhere wrote `mathagents @ git+ssh://…`
   (Kevin Vallier, 20 October). Only METADATA and its RECORD line differed; the other 88 files were byte-identical.
   That difference is benign, but it changes the hash. For paid runs, install only the published wheel (the release
   asset, sha256 `366a59c5…`): the preflight and `identity.require_paid_v02` refuse any other hash.

3. Write a one-line requirements file. Use an absolute `file://` URL:

   ```text
   baseagent @ file:///ABSOLUTE/PATH/build/wheels/baseagent-0.2.7-py3-none-any.whl --hash=sha256:<the recorded hash>
   ```

4. Install it, never as an editable install:

   ```bash
   "$PY" -m venv .venv-exp1
   .venv-exp1/bin/python -m pip install --no-index --no-deps --require-hashes -r requirements-baseagent.txt
   ```

5. Run the driver on the installed package. Use `-I`, so that neither the current directory nor a user site can
   supply a second `baseagent`:

   ```bash
   EXP1_FRAMEWORK=installed .venv-exp1/bin/python -I -c "
   import sys; sys.path.insert(0, 'Projects/AgenticCapital/experiment1/sim')
   import ac_sim02 as S; print(S.FRAMEWORK_SOURCE, S.CODE_ID['harness_head'])"
   ```

   It prints `installed <SHA>` when the installed files match RECORD and the driver, the prompts and the configuration
   are unmodified in their own checkout. Otherwise it prints `None`, and paid work is refused.

`EXP1_FRAMEWORK` is `checkout` or `installed`. If it is unset, the driver uses the checkout when it sits in one that
holds `baseagent/`, and the installed package otherwise. The driver imports only packaged names
(`baseagent.markets.*`, `baseagent.production.*`, `augment.*`), so it runs the same way on both.

## What is verified, and what is refused

On an installed framework, `identity.compose_v02` and `identity.require_verified_v02` do the following:

- They take the commit from `direct_url.json`'s `vcs_info.commit_id`, or from the commit stamp. The stamp counts only
  when RECORD lists it and its hash matches. If both sources name a commit and they differ, the check raises.
- They record `harness_head` as that commit only when three conditions hold:
  - every framework file of the identity matches its RECORD hash (the import closure, the manifest, the pin and the
    endpoint snapshots);
  - the driver, the prompts and the configuration are tracked and unmodified in one git checkout;
  - the commit equals the declared one. A different declared commit raises.
- They refuse an editable install (`direct_url.json` `dir_info.editable`).
- They refuse a `baseagent` or `augment` package loaded from anywhere but the distribution's files.
- They refuse any framework module (`baseagent`, `augment`, `models`, `experiments`) that resolves outside the
  distribution or is missing from its RECORD.
- They refuse a file modified after loading: the identity is recomputed, and it must be unchanged.

`experiments/harness/t32_installed_identity.py` checks all of this end to end. It builds the wheel from
`git archive <commit>`, installs it with `--require-hashes` into a scratch venv, and compares the result with a sparse
clone at the commit. It also checks the refusals: no commit declared, another commit declared, a file modified, a
wrong wheel hash, and an editable install. The evidence is in
`experiments/harness/evidence/t32_installed_identity_2026-10-12.json`.

## Dependencies and Rule S-10

The base install has no dependencies (`dependencies = []`). The wheel holds only baseAgent's own `baseagent` and
`augment` packages, the two harness data copies, the manifest's evidence files (since 0.2.3) and the stamp. Installing with `--no-index --no-deps` fetches no
third-party release, so the S-10 checks (known vulnerabilities and the 14-day release cooldown) have no runtime
package to vet.

The one build tool is the setuptools already installed in `$PY`. It cleared S-10 when it was installed, and the
procedure installs nothing new into the build environment. Record its version with the wheel's hash.

## Limits

- **Where the guarantee comes from.** The commit-to-content binding comes from `git archive`. The `--require-hashes`
  pin protects install time, and RECORD protects against changes after installation. Anyone who can write to
  `site-packages` can rewrite a file and RECORD together. That is the same honest ceiling as a checkout, whose
  working tree and `.git` are equally writable (STABILITY.md, "Honest ceiling").
- **Two independent checks.** Rebuild the wheel from the SHA and compare its SHA-256 with the recorded one. Or
  compare the installed identity with a checkout's at the SHA, as the T3-2 harness does.
- **Required at T5-1 (@security, T3-2 condition 1).** T5-1 declares the wheel's SHA-256 alongside the commit, and
  the paid path's verification checks it against `direct_url.json` `archive_info.hashes.sha256`, the hash pip checked
  at install time (`identity.check_wheel_hash`, already tested; not yet wired in). Until T5-1 does both, paid runs on
  the 0.2 driver stay refused.
