# Failure kinds and how each harness handles them

## Battery (experiments/battery/*.mjs)
- **Infrastructure failure of a call** (curl error, HTTP error, bad JSON, timeout 40 s): `mediate()` in
  `openrouter_backend.mjs` catches it, books the call's reservation as `unsettled`, records a denial
  (`backend-unavailable` or `error`) and returns `""`. **No retry of that call.** The driver treats `""` as "no
  valid answer → use the rule", so that decision is made by the rule. Because the per-cell cap counts only
  successful calls (`ledger.cell.calls` grows in `note()`), the cell keeps asking at later decisions until 400
  calls have succeeded: the cell is complete, but a few decisions were rule-made.
  - Count per cell: `unsettled / reservation`, reservation = `((body_bytes+64)·ppM + maxTokens·cpM)/1e6` (chat)
    or `(body_bytes+512)·ppM/1e6` (jev). Estimated, because body bytes are not recorded per call.
- **Unusable output** (the model answered, the strict parser rejects the reply): also falls back to the rule
  for that decision; counted in `failure_label_counts` (labels from `failure_labels.mjs`: `out_of_range_other`,
  `visible_reasoning_cut`, `prose_complete`, `reasoning_leak`, `echoed_option_line`, `index_with_punctuation`)
  and in `format_ok` / `reliability`. `finish_reason_counts.length` marks truncation at `maxTokens`.
- **Cell interruption** (operator SIGINT/SIGTERM, the 3,600 s cell watchdog, exit 1): the pool kills the cell and
  writes an error row charged at its upper bound; an error row is never "done", so the resume **reruns the whole
  cell with the same seed**. Final data hold one completed row per cell.

## Experiment 1 (experiments/agenticcapital_production/decider.py; config/experiment1_v15.json `llm`)
- **Infrastructure failure:** "retried up to infra_retries times (2), all attempts recorded; then the run halts
  and resumes by re-driving the recorded prefix". A failed attempt is "settled" at its reservation. After three
  failed attempts at one opportunity, `InfrastructureInterrupt`: the run halts; the driver resumes it (90 s
  later, up to 40 resume rounds per launch), replaying the journal and re-asking **the same opportunity**. No
  substitution: the market path is the one it would have been with no failure (given the reply received).
- **Unusable reply:** "uses up the opportunity and submits nothing; no substitution". This is model behaviour,
  scored, and part of the outcome — not missing data.
- **The 5% rule** (Part A item 22; Part B, B2 item 1): an endpoint with more than 5% infrastructure failures is
  reported to Kevin and Jim before anything more runs on it.
