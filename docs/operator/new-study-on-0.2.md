# Starting a new study on baseAgent 0.2.0 (integration plan item T5-4)

A study that starts now pins **baseAgent 0.2.0**:
- commit `a7815c5e5cab65c294b1aa6df76590128f8f5266`, tag `v0.2.0`;
- wheel `baseagent-0.2.0-py3-none-any.whl`, sha256 `b83805d49b60b88fd384591b4f9538511c00f6743eb664ac1a8065f66ebea28c`
  (built offline from the tag, as `docs/operator/release-0.2.0.md` describes).

It follows the tutorial's Route B (`docs/tutorials/zi-vs-llm-on-baseagent.md`), using the documented names only
(`STABILITY.md`), never the deprecated 0.1 aliases (`docs/migration-0.1-to-0.2.md`).

## Steps

1. **Install the pinned wheel**, hash-checked (`docs/operator/install-0.2.md`, steps 2 and 3):
   ```text
   baseagent @ file:///ABSOLUTE/PATH/baseagent-0.2.0-py3-none-any.whl --hash=sha256:b83805d49b60b88fd384591b4f9538511c00f6743eb664ac1a8065f66ebea28c
   ```
   `pip install --require-hashes --no-deps -r requirements.txt`. Never use an editable install.
2. **Record the pin** in the study's configuration: the commit, the tag, the wheel's sha256 and the framework version.
   The version string alone does not name a code tree (`CHANGELOG.md`, `[0.1.0]`).
3. **Compute the study's code identity** with `baseagent.production.identity` (`compose_v02` for a driver modelled on
   Experiment 1's `sim/ac_sim02.py`). Check that the installed identity names the 0.2.0 commit (`harness_head`) and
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

Runtime confinement for agents that use tools or run code (plan item T5-5) is not part of 0.2.0. A study that gives
agents tools needs the Wasm or OS confinement layer first, and a `@security` review.
