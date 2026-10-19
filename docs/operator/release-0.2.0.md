# Releasing baseAgent 0.2.0 (integration plan item T3-3)

*Patch releases of 0.2 (0.2.1 onward) follow the same steps with their own version and tag in place of `0.2.0`.*

The 0.2.0 release is cut only after Jim merges the 0.2 integration line into `main` (#108) and then this
release-preparation pull request. Each push of a tag needs its own `@security` verdict, logged in
`references/security-decisions.log.csv` before it runs (the terms are the same as for `v0.1.0`).

0. **Until the tag exists, a tree that reports `0.2.0` is a release candidate.** The version string alone does not
   name a code tree (CHANGELOG, `[0.1.0]`); name it by its commit. The tag goes on exactly the commit recorded in step 1.
1. **Name the commit.** On `main`, record the release commit's full SHA: `git rev-parse HEAD`. Use the commit that
   contains this file and `__version__ = "0.2.0"`.
2. **Date the changelog.** Replace "release candidate (dated when the annotated tag `v0.2.0` is cut ...)" in
   `CHANGELOG.md` with the date, in a one-line commit. The release commit is that commit.
3. **CI green on that commit.** `.github/workflows/tests.yml` must pass on the pull request that produced it.
4. **Build the wheel from the commit, offline, and record its hash.** Follow `docs/operator/install-0.2.md`,
   Procedure steps 1 and 2, verbatim (`$REPO`, `$SHA` and `$PY` as defined there; `$SHA` is the full SHA from step 1):

   ```bash
   mkdir -p build/src
   git -C "$REPO" archive --format=tar -o build/src.tar "$SHA" -- pyproject.toml setup.py .gitattributes \
       README.md LICENSE NOTICE baseagent augment \
       experiments/harness/llm_uniformity.json experiments/harness/uniformity_policy_pin.py \
       experiments/harness/evidence/manifest_preflight_2026-10-02_core_probe.json.gz \
       experiments/harness/evidence/manifest_preflight_2026-10-02_core_probe_gemini-int31.json.gz
   tar -xf build/src.tar -C build/src
   grep -qx "$SHA" build/src/baseagent/_commit_stamp.txt && echo "stamp OK"

   SOURCE_DATE_EPOCH=$(git -C "$REPO" show -s --format=%ct "$SHA") \
     "$PY" -m pip wheel --no-deps --no-build-isolation --no-index -w build/wheels build/src
   shasum -a 256 build/wheels/baseagent-*.whl
   ```

   Record the wheel's SHA-256, the setuptools version and the commit together. Experiment 1's re-pin (T5-1) declares
   both the commit and this hash (`@security`, T3-2).
5. **Tag.** First check that `v0.2.0` exists neither locally nor on origin. Then create an annotated tag on the
   recorded SHA, `git tag -a v0.2.0 <sha> -m "baseAgent 0.2.0"`, and push exactly
   `git push origin v0.2.0`. Never move or force-push it.
6. **Verify.**
   - `git ls-remote origin refs/tags/v0.2.0^{}` gives the recorded SHA.
   - The tutorial's two routes run on the tagged commit.
   - `python3 experiments/harness/cda_v15_conformance.py` and the replay oracle on the 0.2 driver
     (`experiments/harness/t31_driver_acceptance.py`) pass on it.
7. **Then T5-1:** re-pin Experiment 1's final runs to the commit and the wheel hash, re-freeze the analysis plan, and
   record the amendment, with John's and Kevin's agreement (D21, D26).
