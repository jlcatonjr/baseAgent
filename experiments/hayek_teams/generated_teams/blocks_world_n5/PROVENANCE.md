# Frozen `agentteams` Team Provenance: `baseAgent-BlocksWorld-n5`

- **Domain:** `blocks_world` (`n=5`)
- **Generation Protocol:** one-shot + 2 audit/revision rounds (offline, pre-simulation)
- **Frozen SHA-256 Digest:** `7bcb06d3aeff8c08`
- **Schema Validation:** `agentteams.brief_schema.schema_errors(brief) == []` (PASS)
- **Participants:** `orchestrator, excavation-expert, placement-expert, security, quality-auditor, adversarial`

## Offline Audit & Revision Log

### Round 0 — One-shot brief compilation
- **Resulting Digest:** `657c052aa72342ed`

### Round 1 — Audit Round 1 (@security + @quality-auditor) & Revision
- **Finding (@quality-auditor):** Orchestrator prompt lacked explicit prefix-vs-mismatch routing criteria between excavation-expert and placement-expert.
  - **Revision:** Added bottom-up matched_prefix routing criterion to @orchestrator.
- **Finding (@security):** Security gate did not explicitly bind HALT to 'Your legal moves' membership and premature-done checks.
  - **Revision:** Bound @security HALT explicitly to 'Your legal moves' and matched_prefix < n.
- **Resulting Digest:** `c2a127ebe270a042`

### Round 2 — Audit Round 2 (@adversarial) & Final Freeze
- **Finding (@adversarial):** After moving exact move-reversal checks to deterministic @security, LLM @adversarial still confused consecutive same-direction moves (e.g. 2->1 followed by 2->1) with reversal cycles.
  - **Revision:** Appended same-direction disambiguation guidance to @adversarial.
- **Resulting Digest:** `7bcb06d3aeff8c08`
