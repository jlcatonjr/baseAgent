# llama-3.3-70b at Cloudflare fp8: informational probe (9 October 2026)

Context: `Projects/AgenticCapital/integration/followups-gemma-llama-2026-10-09.md`, T3 (b). Not a screen.

- Invocation (from the repository root, Jim's key read in-process from `.env`):
  `MODEL=llama-3.3-70b-instruct EXTRA_PROFILE='{"min_p":0}' python3.12 -I probe_model.py <repo> <out.jsonl> P4-cloudflare-c1 cloudflare/fp8 60 1`
- Request: the manifest's llama-3.3-70b-instruct core profile with the provider set to `cloudflare/fp8` and `min_p` 0
  added (the fallback would send all eight standard parameters); built by the harness's sealed backend on the frozen
  snapshot. One call at a time, one attempt each.
- Result: 0 of 60 failed, all served by Cloudflare, median 690 ms, 20:57:29 to 20:58:24 UTC.
- Files: `probe_records.jsonl` (per call), `probe_model.py` (the script), `endpoints_llama_2058Z.json` (OpenRouter's
  public endpoint listing, read after the probe).
- `@security` PASS (security log, 9 October). Cost about $0.010 (Jim's spend ledger).
