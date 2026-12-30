# Frozen `agentteams` Team Provenance: `baseAgent-Hanoi-n4`

- **Domain:** `hanoi` (`n=4`)
- **Generation Protocol:** one-shot + 2 audit/revision rounds (offline, pre-simulation)
- **Frozen SHA-256 Digest:** `68299163da4a5ed2`
- **Schema Validation:** `agentteams.brief_schema.schema_errors(brief) == []` (PASS)
- **Participants:** `orchestrator, small-disks-expert, large-disks-expert, security, quality-auditor, adversarial`

## Offline Audit & Revision Log

### Round 0 — One-shot brief compilation
- **Resulting Digest:** `33c9147577047cca`

### Round 1 — Audit Round 1 (@security + @quality-auditor) & Revision
- **Finding (@quality-auditor):** Orchestrator lacked explicit largest-unplaced-disk delegation rule between small-disks-expert and large-disks-expert.
  - **Revision:** Added largest-disk-not-on-C delegation rule to @orchestrator.
- **Finding (@security):** Security HALT condition was not explicitly bound to 'Your legal moves'.
  - **Revision:** Bound @security HALT directly to 'Your legal moves' membership.
- **Resulting Digest:** `05bb2169edd19cfc`

### Round 2 — Audit Round 2 (@adversarial) & Final Freeze
- **Finding (@adversarial):** LLM @adversarial rejected necessary temporary non-monotonic moves off Peg C when unblocking larger disks.
  - **Revision:** Appended explicit non-monotonicity permission for unblocking moves to @adversarial.
- **Resulting Digest:** `68299163da4a5ed2`
