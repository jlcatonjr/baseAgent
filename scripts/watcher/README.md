# baseAgent Hourly GitHub Watcher — Phase 1

Implements the Phase 1 scope of `2026-W51-baseagent-github-watcher-phase1` (`SEC-IM-BAWATCH-DESIGN-2026-12-14`, conditions 2, 3, 4, 5, 8, 9, 10, 11, 12).

## Components
- `baseagent_watcher.py`: Portable `mkdir` lock with stale-PID recovery, watermarks under `~/.config/baseagent-watcher/`, zero-token fast path when nothing is new, numeric-ID collaborator allowlist (`jlcatonjr`, `jsschuler`, `selfreferencing`) verified via the GitHub API, kill switch (`STOP` file + unretracted `HALT` on `baseagent-watcher` in `references/security-decisions.log.csv`, cleared only by explicit `RETRACT`), daily PR/attempt/budget caps plus reply rate caps (`3/h`, `10/d`), deterministic `GitHubAppExecutor` (Keychain private-key lookup, per-action downscoped installation tokens, `fleet-agent[bot]` identity and `baseAgent`-only scope assertion), Condition 5 reply safety scan (no links, images, foreign `@mentions`, or S-5 leaks), Condition 8 runtime dev-sandbox assertion before invoking the dev path, and S-8 clean JSONL logs (redacting local home paths and hostnames) with 3-hour heartbeat staleness check.
- `triage-recipe.yaml`: JSON-only classifier on `qwen/qwen4-35b-a3b` (`extensions: []`, no shell/developer tools).
- `dev-remediation-recipe.yaml`: Bounded dev/remediation recipe on `z-ai/glm-5.3` intended for the separate low-privilege macOS user created by IM's operator script.
- `send-draft.sh`: Operator interactive `SEND` script (`collab-watch/367` pattern). Re-checks both `STOP` and `references/security-decisions.log.csv` (`--check-kill-switch`), validates Condition 5 reply safety (`--validate-draft`), prompts for `SEND`, and posts via `baseagent_watcher.py --send-draft` as `fleet-agent[bot]`. Nothing is sent automatically in Phase 1.
- `installers/`: `launchd` (`StartInterval 3600`) and `systemd` (`OnCalendar=hourly`) unit files shipped as files only — installed exclusively by an IM operator script (which substitutes `__BASEAGENT_REPO_DIR__` with the absolute checkout path).

## Phase 2 & Phase 3 Hooks (Disabled in Phase 1)
- `AUTO_SEND_ENABLED = False` — Phase 2 auto-send requires collaborator consent and a signed Rule 11 authorization.
- `AUTO_MERGE_ENABLED = False` — Phase 3 auto-merge into `dev` requires a signed dev-merge authorization on `origin/dev`, per-PR `@security` PASS, and a signed Rule 11 authorization.
