# augment/sandbox — provider-agnostic OS confinement (provenance)

baseAgent confines its **augmented** (LLM/Goose) tier with a single, provider-agnostic **mechanism**,
not a forked per-provider profile:

- **The wrapper:** `serve/deploy/confine-run.sh` OS-dispatches — **Linux** → bwrap read-only-root +
  netns + NoNewPrivs (enforcement-verified: `serve/deploy/layerc-escape-tests.sh` gates [5][6]);
  **macOS** → `sandbox-exec` with a Seatbelt profile it **generates at launch** (enforcement AND
  profile-syntax **UNVERIFIED** until an on-macOS deny test passes); **else** → fail-closed.
- **It wraps any argv** — `goose run`, a `claude`/`codex`/`copilot` CLI, a python agent — so the
  *isolation mechanism* is provider-agnostic.

## Why there is no `.sb` file checked in here

We deliberately do **not** ship a static Seatbelt profile. agentteams already emits a path-agnostic
Goose Seatbelt profile in `agentteams/frameworks/_goose_sandbox_emit.py` (`_build_seatbelt_profile`);
a second hand-maintained copy here would drift from it. Instead `confine-run.sh` generates an
equivalent profile at launch. **Reference / provenance:** agentteams `_goose_sandbox_emit.py`
(macOS Seatbelt, P1-1) and `_sandbox_emit.py` (Claude settings.json). Keep the generated profile in
step with those; do not fork them.

## One mechanism, per-provider *profiles*

The wrapper is agnostic; each provider still needs its own small **profile** — writable state dirs,
credential locations, and the sanctioned egress endpoint. Goose's profile (redirect `XDG_STATE_HOME`/
`XDG_DATA_HOME`/`XDG_CACHE_HOME` into the writable scratch) lives in
`augment/backends/goose_adapter.py::_confined_cmd`. A non-Goose provider supplies its own state/cred/
egress map via the wrapper's `--writable`, `--exclude`, `--setenv`, and `--egress`/`--proxy` flags.

T6 (exfil via the sanctioned endpoint) and host-as-TCB stay bounded, never closed.
