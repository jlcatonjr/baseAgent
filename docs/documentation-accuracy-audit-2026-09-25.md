# Documentation accuracy audit — docs/ infrastructure references

**Date:** 2026-09-25 · **Auditor:** 7 parallel agents (by doc-group), consolidated under Claude
**Scope:** every `docs/**` file; focus = baseAgent INFRASTRUCTURE claims (paths, commands, scripts,
symbols, config values, counts, contracts) verified against the live repo.
**Result:** ~400 infrastructure claims verified ACCURATE; the WRONG/STALE findings are below.
**Legend:** ✅ fixed this session · 📌 deferred (dated point-in-time snapshot — left as history) · ⏳ pending

**Applied this session (living docs):** core-arch (4), WASM `G-validation-evidence` path (16) + interface/world
count (4 files), retrieval (`corpus-query`→`query_source_corpus.py`, code-index cache path, `references/library`
→per-project, `build_bibliography_draft.py`/`@referee` removed, `pyproject.toml`→upstream ×4), agentteams
`gitignore-preservation-handoff` removed, macos-installation (Keychain key, `supply_chain_verifier`→
`scripts.supply_chain_pins`, control-plane paths ×2 blocks, `supply_chain_pins verify` subcommand ×2 docs),
known-issues char counts, beginners `pytest tests/`→46-subset wording (2 canonical files).
**Second remediation pass (this session):** `chunks.jsonl` — RESOLVED by fixing the DOCS (it is
anchors-only, but the upstream-managed `.gitignore` deliberately ignores it; the committed durable layer
is the manifests) — the managed `.gitignore` was NOT edited; macos fabricated `verify_pins` block →
rewritten to the real `verify_pins(manifest, resolver)->AttestationRecord` (raises on mismatch) + CLI
schema-check + the looser-mac-manifest caveat; macos `verify_decision_signing` output → real 7-check
`[ok]`/`ALL CHECKS PASSED (7/7)` + env-key prerequisite; macos pin names `goose-binary/ollama-runtime/
model-reference`→`goose/ollama/model`; `backend-integration.spec.md` `answer()` +`*, sampling`; beginners
"full repo suite 71" → "handbook-scoped subset" (SKELETON + reference/part-vi).
**Still deferred (point-in-time snapshots — deliberately not rewritten):** rc6→rc7, brief.json counts,
autosync ref, goose-Gate-6 "unbuilt" claims, test-count drift in dated reports, the citation-plan DEFECT
count (the living protocol doc is already correct). Code sync item (not a doc fix): stale
`wasm/rust/wit/baseagent-abm.wit` (missing `firm`).

---

## A. Core architecture
- ✅ `multi-substrate-architecture.md:117` — seam site `schelling.c:127` → `schelling.c:156` (in `schelling_step`; :127 was the endowment-struct brace).
- ✅ `multi-substrate-cost-scope.md:65,68` — "11 substrates" → 12 (manifest + arch doc both say 12); schelling-all `~$18`→`~$20`, FULL `~$117`→`~$125`.
- ✅ `agent-infrastructure-authority.md:21` — removed `.github/agents/.github/**` (does not exist); kept `.agentteams-backups/**`.
- ✅ `modeling-vs-production.md:14` — dropped stale exact count "pytest tests/ → 59 passed" (suite is now ~637 fns).

## B. baseAgentWASM doc-set
- ✅ `SKELETON/SOURCES/reference/README/for-*` (16 refs) — bare `development/G-validation-evidence.md` → `Projects/CapabilityArchitecture/development/G-validation-evidence.md`.
- ⏳ `SKELETON.md:95`, `reference/part-ii:10`, `for-researchers/part-ii:20` — "four capability interfaces, two worlds" → the WIT (`wit/baseagent-abm.wit`) declares FIVE interfaces (+`firm`) and THREE worlds (+`firm-agent`). (Root cause of the doc's "4/2": the stale Rust crate copy `wasm/rust/wit/baseagent-abm.wit` omits `firm`/`firm-agent` — a separate sync item.)

## C. Retrieval / literature / citation (living protocols)
- ⏳ `retrieval-surfaces.md:25,36`, `source-corpus-protocol.md:92` — `bash …bridge.sh corpus-query` does NOT exist → use `python3 scripts/query_source_corpus.py`.
- ⏳ `retrieval-surfaces.md:25,94`, `source-corpus-protocol.md:43-47` — `references/corpus/chunks.jsonl` described as "committed" but it is GITIGNORED (`.gitignore:65`).
- ⏳ `source-corpus-protocol.md:50-51` — `scripts/build_bibliography_draft.py` does not exist.
- ⏳ `source-corpus-protocol.md:114` — `docs/referee-protocol.md` + `@referee` agent do not exist.
- ⏳ `on-the-fly-retrieval-profile.md:97`, `citation-claim-audit-protocol.md:111`, `news-perspective-protocol.md:89`, `code-api-vector-index-integration-handoff.md:13` — "this repo's own pyproject.toml / research group" — baseAgent has NO pyproject.toml (derived repo; the group is upstream `researchteam`).
- ⏳ `retrieval-surfaces.md:24`, `code-api-vector-index-integration-handoff.md:49` — `references/library/*.jsonl` → per-project `Projects/<project>/references/library/*.jsonl`.
- ⏳ `retrieval-surfaces.md:22` — code-index cache is `.github/agents/references/code-index/` (not `references/code-index/`).
- 📌 `citation-claim-audit-integration-plan.md:36-37` — DEFECT codes listed as 2; shipped script has 4 (`[DUP][META][LINK][REFURL]`). (Plan doc — protocol doc already correct.)
- 📌 `code-index-integration-plan.md:35`, `citation-claim-audit-integration-plan.md:220` — describe UPSTREAM `agentteams-sync.yml`; baseAgent's derived workflow delegates to `scripts/agentteams_autosync_gate.sh`.

## D. agentteams / goose / confinement
- ⏳ `agentteams-update-policy.md:163` — `docs/gitignore-preservation-handoff.md` does not exist → remove ref.
- 📌 `agentteams-update-policy.md:12` — autosync ref `61849fb` → now `f3a8b8c…` (point-in-time).
- 📌 `agentteams-cli-remediation-plan.md:75-88` — brief.json now 19 keys / authority 10 / style 13, and DOES carry the archetype roster (plan premise partly obsolete).
- 📌 several — `agentteams 1.0.0rc6` → `1.0.0rc7`.
- 📌 goose-confinement trio (README/HANDOFF/audit/plan) — "grep goose empty / Goose deny-test unbuilt" is now FALSE: `serve/deploy/layerc-escape-tests.sh` Gate 6 implements it.
- 📌 `integration-audit.report.md:102` — `goose_adapter.py` `GOOSE_SANDBOX="1"` now at line 191 (was :146).

## E. Security specs / runbooks / install (macos-installation-protocol.md is the outlier)
- ⏳ `macos-installation-protocol.md:417,965` — `from serve.deploy.supply_chain_verifier import …` (module does not exist) → `from scripts.supply_chain_pins import load_manifest, verify_pins`.
- ⏳ `macos-installation-protocol.md:467,478,533,785,976` — Keychain service `baseAgent-gv1-signing-key` → `baseagent-decision-key` (env `AGENTTEAMS_DECISION_SIGNING_KEY`).
- ⏳ `macos-installation-protocol.md:625-631,830-845` — control-plane paths `augment/agent-privilege.json|roster.json|ledger.json` do not exist → `references/agent-privilege.json`, `references/security-approvers.txt`, `references/security-decisions.log.csv`, `.claude/hooks/constitutional-gate.py`.
- ⏳ `macos-installation-protocol.md:419-423,511-519` — fabricated `verify_pins(manifest)` result-loop + fabricated verify_decision_signing output → real `verify_pins(manifest, resolver, …)` (raises on mismatch) and real `[ok] … ALL CHECKS PASSED (7/7)` output.
- ⏳ `linux-vm-development-plan.md:346`, `lima-vm-agentic-protocol.md:707,966` — `python3 -m scripts.supply_chain_pins verify …` has no `verify` subcommand → drop `verify` (positional `<manifest>`; digest verify is programmatic).
- 📌 `macos-installation-protocol.md:408-411` — pin names `goose-binary/ollama-runtime/model-reference` → `goose/ollama/model`.
- 📌 `specs/backend-integration.spec.md:20` — `def answer(self, prompt)` → add `*, sampling=None`.
- Cross-doc: `sandbox/confine-run.sh` vs `serve/deploy/confine-run.sh` have drifted (non-identical); the runbook's sha-pin parity narrative names only the serve/ copy.

## F. Status / planning (mostly dated snapshots — 📌)
- ⏳ `known-issues/copilot-agent-body-30k-limit.md:21,22` — char counts stale: orchestrator ~51,833→~69,900; security ~47,880→~50,400 (both still >30k).
- 📌 test-count drift in dated docs: `partC-operator-decisions.md:90` goose_adapter 9→25; `remaining-development-items.md` secrets 9→12, supervisor 25→26, alert_binding 14→15, acceptance_battery 15→17.
- 📌 point-in-time suite totals (open-items-*, p1-closeout-*, agent-harness-handoff) — left as history.

## G. baseAgentForBeginners doc-set
- ⏳ `SKELETON.md:82-88,374`, `SOURCES.md:17,34`, `reference/part-ii:117`, `reference/part-iv:57`, `reference/part-vi:174` (+ audience projections) — "the full suite is 46 / 71 pytest tests" / "`pytest tests/` (46 tests)" → these are a CURATED modeling-core subset; `pytest tests/` now collects ~637. Reword to "modeling-core subset (46 tests)" without implying `pytest tests/` yields 46. (Root sources `baseagent/README.md`, `ports/README.md` also say "→ 46 passed" — upstream flag.)

---

## Notes
- **📌 = deliberately not rewritten**: dated point-in-time reports/plans, where a stale count is
  accurate-as-of-its-date; rewriting them destroys their snapshot value. Fix-forward is via a new dated
  doc, not history edits.
- The parser edits made THIS session to `native_augmented_host.mjs`/`model-hosts.mjs`/`llm_choice.py`
  orphaned **no** doc claim (no doc described the old index-parser), so nothing there needed correcting.
</content>
