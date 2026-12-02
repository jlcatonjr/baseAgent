# Turn paths for the T51 models (for Kevin)

These files make, from each T51 model's run journals, the per-turn gains, each period's trades (turn, buyer id,
seller id) and its stop cause (`baseagent-turn-paths/v2`), which the analytics app's Within-period speed page and
the speed statistics, including the trade-arrival hazard, need. No price, quote, prompt or reply is written. Nothing here calls a model or reads a key; the journals are read only, and each one
must hash to its published result's `trace_sha` or the model's file is not written.

For each model you ran (the configuration and run checkout are in `results/t51/README.md`, "The analyses"):

```bash
CHECKOUT=/path/to/that/run/checkout \
MODEL_DIR=/path/to/the/folder/with/<cell>_<phase>_<seed>.result.json/and/journals \
CONFIG=experiment1_vNN.json \
PY=/path/to/that/run/checkout/.venv-exp1/bin/python \
/bin/bash -p /path/to/this/folder/run-t51-turn-paths.sh
```

Add `CHECK_ONLY=1` first to run only the checks. Each run writes `~/exp1-turn-paths/t51/<model>.turn_paths.json` once.
These are LLM-arm outcome data: keep them outside every repository, and send them with their SHA-256 values for the
release that will cover them.
