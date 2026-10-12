# ABM best-practices audit: protocol (v1, 2026-10-12)

Every auditor follows this protocol, so the targets' findings can be merged into one matrix.

## Inputs
- The catalogue `data/error-catalogue.json`: 71 errors (`E-<CAT>-NN`, v1.1) in 12 categories. Each has a `detection` method
  and an `applies_to` list (`architecture`, `model`, `experiment`).
- The target's code, tests and documentation, read from disk at the current `main` checkout.

## Rules
1. **Every catalogue error gets one result row per target.** Use `n/a` only when the error cannot arise for the target.
   Give the reason in `observation` (for example, "no space: the CDA has no grid").
2. **Evidence or nothing.** Each `pass`, `fail` or `partial` cites `path:lines` read in this session, a probe output, or
   both. A verdict you could not check is `not-tested`, with the reason. Never infer a verdict from a doc's own claim
   about itself: a docstring saying "reproducible" is not evidence of reproducibility.
3. **Dynamic over static where the catalogue says `dynamic`.** Write a probe under `probes/<target>_<topic>.py`, run it
   from the repository root with `python3`, and write its JSON output under `data/probes/<target>_<topic>.json`. A
   probe may monkeypatch inside its own process to observe behaviour. It must not edit any repository file outside
   `Projects/ABMBestPracticesAudit/`.
   - **3a. Read-only auditors** (`@abm-methodology-expert`, `@agent-computation-expert`) return the probe as a
     change-proposal (path plus content, and the argv to run it). `@orchestrator` writes and runs it, and the auditor
     cites the output it reports.
4. **No network and no LLM calls.** Use only plain agents, stub backends or the scripted test backends that already
   exist in `tests/`. Never read `.env` or any secret.
5. **Exposure rule (Experiment 1).** Jim stays unexposed to pilot market outcomes. Do not open pilot result files
   (`results/pilot_*` or similar). If you must inspect one, list its keys first and read call-accounting fields only.
   Control-run results (non-LLM traders) are not restricted.
6. **Severity.** `high`: it can change a reported result or a security property. `medium`: it can mislead a reader or a
   re-implementer, or it bites under plausible settings. `low`: hygiene. `none`: for `pass` and `n/a`.
7. **Write it down, scoped.** `observation` says what was checked and what was seen. `recommendation` is a concrete fix
   for `fail` and `partial`, and is empty otherwise.

## Verdicts
| Verdict | Meaning |
|---|---|
| `pass` | Checked. The practice is followed. |
| `partial` | Checked. Followed in part, or followed with a stated gap or a latent defect that the defaults avoid. |
| `fail` | Checked. The error is present. |
| `n/a` | The error cannot arise for this target. |
| `not-tested` | It applies, but it could not be checked in this audit (the reason is given). |

## Output: `data/findings-<target>.json`
```json
{
  "schema": "abm-audit-findings/v1",
  "target": {"id": "model-zi-traders", "name": "ZI traders (Gode-Sunder CDA)", "kind": "model",
             "paths": ["models/zi_traders.py", "tests/test_zi_traders.py"]},
  "auditor": "general-purpose subagent (Claude), 2026-10-12",
  "catalogue_version": "1.1",
  "summary": "Two to four sentences.",
  "results": [
    {"error_id": "E-SCH-07", "verdict": "partial", "severity": "medium",
     "evidence": [{"path": "models/zi_traders.py", "lines": "196-200", "note": "a passive fill is settled on the next step"}],
     "probe": "probes/zi_settlement.py",
     "observation": "…", "recommendation": "…"}
  ],
  "probes": [
    {"id": "zi_settlement", "script": "probes/zi_settlement.py", "output": "data/probes/zi_settlement.json",
     "command": "python3 Projects/ABMBestPracticesAudit/probes/zi_settlement.py", "summary": "…"}
  ]
}
```
Paths are relative to the repository root, except probe `script` and `output`, which are relative to
`Projects/ABMBestPracticesAudit/`.
