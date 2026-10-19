**Subject: Two confirmations for Experiment 1 (PR #151)**

John,

To start the Experiment 1 final runs, Kevin and I need you to confirm two things. Both are in PR #151: https://github.com/jlcatonjr/baseAgent/pull/151

**1. Who sees results, and from when.** Kevin wrote this on 19 October:

> "From the first paid stage under T5-1, results are committed to the repository whenever a stage completes (each model's screens, pilot and plan, and each main-run cell), at least every eight hours while paid runs are in progress, and at once after any halt; from then on Jim and John may see them. Run sizes are fixed by the frozen plans, and no decision rule depends on these looks."

The commits go through pull requests to `main`. It's in section 1 of the amendment (`spec/AMENDMENT-T5-1-0.2.0-draft.md`).

**2. The move to baseAgent 0.2.3.** The final runs install the signed v0.2.3 package (commit `3b4306df`) instead of v0.2.2. v0.2.2 had a packaging defect. Installed as a wheel, it didn't contain the evidence files its model manifest names, so the conformance check failed closed and refused every paid stage. v0.2.3 ships those files inside the package.

Only three framework files changed: `conformance.py`, `identity.py` and `uniformity_manifest.py`. The change is limited to where they look for those files. Nothing in the market, the agents, the prompts or the analysis changed. In v16 only the version pin moves. Its new SHA-256 is `36333465549a521d4bfd0d0f101501ac4b01bac25f4193ebf4372202cb7b2df7`.

Your corrected Bayesian plan and your A0 statement are in the same PR, verbatim.

A "yes to both" by reply is enough. After that, I re-freeze the analysis with your files and send you and Kevin the final values to check before any paid run.

Thanks,
Jim
