# Plan: basic script prompt battery + Experiment 1 / baseAgent ZI template conformity (2026-10-27)

Request (Jim):
1. Prepare a basic prompt template that gives the LLM the script and inputs a non-LLM agent uses; review it with Jim;
   then run a small battery with the experiment's baseline model and compare with results so far.
2. Enumerate all features of the model used for Experiment 1 and of baseAgent's template ZI model; plan conformity.

Constraints found:
- D9 (integration plan PLAN.md:23): LLM-arm records stay unread until John and Kevin release them; Jim stays unexposed.
  Comparison with existing LLM-arm results is therefore Jim's/John's/Kevin's decision, raised at review; nothing read.
- Experiment 1 at 0.2 (ac_sim02.py, configs v16-v20) runs on baseagent/markets/cda (kevin_cda), not zi_traders.py.
- Paid calls only after Jim's review and approval; key read from .env via experiments/harness/_live_spend.read_env_key;
  hard spend cap; outputs outside Experiment 1's results/ and ledger (exploratory, never pooled).

Outputs:
- Projects/AgenticCapital/experiment1/exploratory/script_prompt_battery/ (renderer, golden prompts, README; later the battery
  driver and its records)
- Projects/AgenticCapital/integration/zi-template-conformity-2026-10-27/ (feature enumeration and conformity plan)
