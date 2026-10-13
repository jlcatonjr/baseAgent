# Starting a new study on baseAgent 0.2 (integration plan item T5-4)

A study that starts now pins **baseAgent 0.2.1**, the latest 0.2 release (0.2.0 stays valid for a study already pinned to it):
- commit `c420114626a2a96b83f2cbfa86d0888399293243`, tag `v0.2.1`;
- wheel `baseagent-0.2.1-py3-none-any.whl`, sha256 `8748a5f46a3f0b5e65377bd64804e083f442e22460b673f841f632d3303fbfe7`
  (built offline from the tag, as `docs/operator/release-0.2.0.md` describes).

It follows the tutorial's Route B (`docs/tutorials/zi-vs-llm-on-baseagent.md`), using the documented names only
(`STABILITY.md`), never the deprecated 0.1 aliases (`docs/migration-0.1-to-0.2.md`).

## Steps

1. **Install the pinned wheel**, hash-checked (`docs/operator/install-0.2.md`, steps 2 and 3):
   ```text
   baseagent @ file:///ABSOLUTE/PATH/baseagent-0.2.1-py3-none-any.whl --hash=sha256:8748a5f46a3f0b5e65377bd64804e083f442e22460b673f841f632d3303fbfe7
   ```
   `pip install --require-hashes --no-deps -r requirements.txt`. Never use an editable install.
2. **Record the pin** in the study's configuration: the commit, the tag, the wheel's sha256 and the framework version.
   The version string alone does not name a code tree (`CHANGELOG.md`, `[0.1.0]`).
3. **Compute the study's code identity** with `baseagent.production.identity` (`compose_v02` for a driver modelled on
   Experiment 1's `sim/ac_sim02.py`). Check that the installed identity names the 0.2.1 commit (`harness_head`) and
   that every framework file matches RECORD (`tests/test_installed_02.py` shows how).
4. **Use the documented market and protocol:**
   - `baseagent.markets.cda` (the v15 market, `CDAMarketModel` and `v15.run`);
   - the information views for any LLM tier;
   - `augment.llm_choice`: choose `SUBSTITUTE` or `NO_QUOTE` explicitly, and say why;
   - endowment custody, with a finite per-trader budget, for model handles;
   - the shared gateway (`serve/llm_gateway.py`) when calls come from another language.
5. **Make runs checkable.**
   - Draw randomness only through the model's streams.
   - Save full event streams.
   - Check any reimplementation of the market with `experiments/harness/cda_v15_port_conformance.py`.

## What is not covered

Runtime confinement for agents that use tools or run code (plan item T5-5) is not part of 0.2. A study that gives
agents tools needs the Wasm or OS confinement layer first, and a `@security` review.
