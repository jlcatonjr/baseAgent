# Upstream issue: componentize-js versioned-import specifier mismatch

A ready-to-file bug report for the Bytecode Alliance, distilled from packaging the baseAgent SES
guest. componentize-js requires the WIT package **version** in a guest's interface-import specifier,
while `jco transpile` emits **unversioned** keys — and the mismatch fails with a misleading
"No such file or directory".

## Files
- `ISSUE.md` — the report (summary, repro table, expected/actual, workaround, context).
- `reproduce.sh` — self-contained, verified: cases A (FAIL) / B, C, D (OK). Verified here with
  jco 1.32.1 + componentize-js 0.22.0.

## Verify, then file

```bash
# 1. verify (needs jco + componentize-js on PATH)
bash wasm/upstream/componentize-versioned-import/reproduce.sh

# 2. file it (the repos are jco and ComponentizeJS; pick the one triage prefers — jco wraps componentize)
gh issue create --repo bytecodealliance/jco \
  --title "componentize: versioned-package interface import fails unless the JS specifier carries the version (misleading 'No such file or directory'; inconsistent with jco transpile)" \
  --body-file wasm/upstream/componentize-versioned-import/ISSUE.md
```

(This session cannot file it — no GitHub auth/network here. Run the `gh` command yourself, or paste
`ISSUE.md` into a new issue.)

## Note

This issue is **not a blocker for baseAgent** — the workaround (version the specifiers) is applied in
`wasm/endojs/entry.mjs`, and the SES-hardened Endo.js guest componentizes + runs correctly (§F3
affirmed). Filing it upstream helps the next person hit a clearer error.
