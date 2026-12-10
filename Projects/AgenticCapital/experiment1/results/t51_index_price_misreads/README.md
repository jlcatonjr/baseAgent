# T5-1: menu prices read as option numbers

A diagnostic for Experiment 1 version 1.0, from Jim's script-prompt proposal of 27 October 2026
(`proposals/SCRIPT_PROMPT_PROPOSAL_2026-10-27.md`, section 4.4). It contains reply-format counts from the LLM arms'
confirmatory runs, and no prompt, market measure or contrast.

The model replies with an option number, and `parse_index` accepts any integer in [0, n). A reply that gives the price
10, 15 or 20 instead is read as option 10, 15 or 20 when the menu is long enough, and decodes to another price without
a flag. In a shorter menu the same reply is out of range and is recorded as unusable, so those cases are caught.

`T51_INDEX_PRICE_MISREADS.json` was written on 27 October 2026 by `experiments/harness/t51_index_price_misreads.py`
with configuration v20 (the menus of v16 to v20 are identical), over each model's current cohort: gpt-4o-mini
(cohort 1), Gemma 4 31B (`gemma-4-31b-it-deepinfra`, cohort 1), gemini-3.1-flash-lite (cohort 3) and jev-1.13
(cohort 1). Every journal was checked against the hash its result records, and every rebuilt menu against the
recorded decision. The journals are not in the repository, so the tool runs where they are kept.

| Model | Calls | Usable | Price replies caught | Upper bound on misreads (share of usable) | Estimated misreads |
|---|---:|---:|---:|---:|---:|
| gpt-4o-mini | 721,794 | 718,988 | 1,827 | 10,673 (1.48%) | about 570 to 4,300 |
| Gemma 4 31B | 720,873 | 720,773 | 11 | 19,800 (2.75%) | about 0 |
| gemini-3.1-flash-lite | 920,717 | 919,498 | 38 | 42,317 (4.60%) | about 0 to 20 |
| jev-1.13 | 1,659,902 | 1,659,902 | 0 | 135,438 (8.16%) | 0 |

The upper bound counts every usable choice of options 10, 15 or 20 whose price is also on the menu, so it includes
ordinary choices (jev-1.13 often picks the last option of a full menu, option 20). The estimates use the price replies
that were caught: the short-menu rate of price replies applied to the long-menu calls, and the long-menu caught price
replies scaled by the short-menu ratio of price replies at 10 to 20 to those at 25 or more. Only gpt-4o-mini gives
price replies in any number (1,793 of its 1,827 were 10, 15 or 20 in menus of ten options or fewer). Whether its
misreads change any classification has not been tested.
