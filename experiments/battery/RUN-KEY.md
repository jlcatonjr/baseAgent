# Selecting the OpenRouter API key for battery runs

`scripts/run_battery.sh` lets you choose **which** OpenRouter key a battery run uses **without changing
the system-registered key**. The selected key is injected into the runner's process environment only — it
never touches your shell's exported `OPENROUTER_API_KEY`, the goose `.env`, or `~/.config/goose/config.yaml`.

## Resolution precedence (first hit wins)
1. An explicit per-run flag — exactly ONE of `--key-file PATH`, `--key-name NAME`, `--key-env VARNAME`.
2. A saved **default** model-execution key, from the chosen store.
3. The registered `OPENROUTER_API_KEY` env var (unchanged fallback).

## Key stores — `--key-store auto|keychain|file|env`
`auto` (default) = **macOS Keychain** on a Mac, else a **file**. Portable alternates are always available.

| Store | Where | Save |
|---|---|---|
| `keychain` | macOS Keychain, service `researchteam-openrouter`, account = key name | `set-default-key` — **interactive prompt** (reads the terminal, off-argv) |
| `file` | `$RESEARCHTEAM_KEY_FILE` (default `~/.config/researchteam/openrouter-run-key`), `chmod 600`; single key, or `name=key` lines | `set-default-key` (secret via STDIN) |
| `env` | whatever `--key-env VARNAME` names | (n/a — it's just an env var) |

`security` has no working piped-stdin password mode and a key on its argv would leak via `ps`, so the
**Keychain save is interactive**: it prompts for the key on your terminal (hidden). For scripted/CI saves,
use the **file** store, which reads the secret from STDIN.

## Usage

```bash
# Save a default model-execution key to the Keychain (macOS) — prompts for the key, nothing on argv:
scripts/run_battery.sh set-default-key                         # type/paste the key at the prompt

# Scripted / portable: save to the file store (secret read from STDIN — never on the command line):
printf '%s' "$MY_RUN_KEY" | scripts/run_battery.sh set-default-key --key-store file

# Save a NAMED key you can pick per run (file store):
printf '%s' "$KEY_A" | scripts/run_battery.sh set-default-key --key-store file --key-name projectA

# Run using the saved default (Keychain/file), no key on argv:
scripts/run_battery.sh run --runner inloop --seams dga --seeds 5 --cap 10

# Run with an explicit key source:
scripts/run_battery.sh run --key-file ~/.secrets/or.key --runner inloop --stub
scripts/run_battery.sh run --key-name projectA --runner shadow --samples 50
OPENROUTER_ALT=sk-or-... scripts/run_battery.sh run --key-env OPENROUTER_ALT --seams schelling

# See which source WOULD be used (never prints the secret):
scripts/run_battery.sh show-key-source --key-store file
```

`--runner inloop` → `run_inloop.py` (in-loop simulations); `--runner shadow` → `run_battery.py` (shadow
tier). All other flags pass straight through to the Python runner (`--seams`, `--models`, `--seeds`,
`--cap`, `--stub`, `--out`, …). The runners also accept `--key-file PATH` directly if you skip the wrapper.

## Security guarantees (enforced by `tests/test_run_key.py`)
- The key is **never** on argv (`ps`/proctable-safe) — not to the runner (injected via `export`, not an
  `env VAR=val` prefix), not to `curl` (the `Authorization` header is fed via a config on stdin), and not
  to `security` (Keychain save is the interactive terminal prompt; the file store reads STDIN).
- A **group/other-readable** key file is **refused** (fail-closed; `chmod 600`).
- The run **does not displace** the registered `OPENROUTER_API_KEY`; the child receives the selected key.
- The key never lands in run metadata (`config.json`) or logs.
- Key stores are **gitignored** (`*.run-key`, `openrouter-run-key`, `.researchteam-key*`); never commit one.
