# Plan: script-prompt battery, tool-off arm (2026-10-27, on dev/agenticcapital-alignment)

Jim's decisions: both gpt-4o-mini and gemini-3.1-flash-lite (frozen core profiles from experiments/harness/llm_uniformity.json),
small size, $5 hard cap; the model runs the script (draw unchanged), reply = a menu price; RNG tool switchable.

Scope of this step: the tool-OFF arm only. (Superseded in part: the RNG-tool arm was then built on the branch,
`tool_chat.py` and `battery.py --tool`, and has not been run.) The frozen ChatBackend seals every request, so native tool calling needs a
sealed multi-turn extension to the production backend: a separate framework step with @security and @code-hygiene.

Parts (symmetric world, configs v15-v20 parameters):
- decisions: 30 traders x {ZI-C menu, ZI-U menu} x 10 calls per model (600 calls per model);
- markets: 5 runs (seeds 910001-910005), kevin_cda, 20 turns, quiescence 8, 5 periods, ZI-C menus, all 30 traders LLM;
- controls: the same 5 seeds with the ZI-C rule (offline, free).
Spend: reserve before each call, settle after (ledger in the records folder); refuse past the cap; unusable reply = no quote.
Records: exploratory only, never pooled with Experiment 1. Paid calls only after Jim's go.
