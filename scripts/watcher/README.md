# baseAgent Hourly GitHub Watcher — Phase 1

Implements the Phase 1 scope of `2026-W51-baseagent-github-watcher-phase1` (`SEC-IM-BAWATCH-DESIGN-2026-12-14`, conditions 2, 3, 4, 5, 8, 9, 10, 11, 12).

## Components
- `baseagent_watcher.py`: Portable `mkdir` lock with stale-PID recovery, watermarks under `~/.config/baseagent-watcher/`, zero-token fast path when nothing is new, numeric-ID collaborator allowlist (`jlcatonjr`, `jsschuler`, `selfreferencing`), kill switch (`STOP` file + unretracted `HALT` on `baseagent-watcher` in `references/security-decisions.log.csv`), daily PR/attempt/budget caps, deterministic `GitHubAppExecutor`, and S-8 clean JSONL logs (`actions-report.log`, `watcher-alerts.log`, 3-hour heartbeat check).
- `triage-recipe.yaml`: JSON-only classifier on `qwen/qwen4-35b-a3b` (`extensions: []`, no shell/developer tools).
- `dev-remediation-recipe.yaml`: Bounded dev/remediation recipe on `z-ai/glm-5.3` intended for the separate low-privilege macOS user created by IM's operator script.
- `send-draft.sh`: Operator interactive `SEND` script (`collab-watch/367` pattern). Nothing is sent automatically in Phase 1.
- `installers/`: `launchd` (`StartInterval 3600`) and `systemd` (`OnCalendar=hourly`) unit files shipped as files only — installed exclusively by an IM operator script.

## Phase 2 & Phase 3 Hooks (Disabled in Phase 1)
- `AUTO_SEND_ENABLED = False` — Phase 2 auto-send requires collaborator consent and a signed Rule 11 authorization.
- `AUTO_MERGE_ENABLED = False` — Phase 3 auto-merge into `dev` requires a signed dev-merge authorization on `origin/dev`, per-PR `@security` PASS, and a signed Rule 11 authorization.
