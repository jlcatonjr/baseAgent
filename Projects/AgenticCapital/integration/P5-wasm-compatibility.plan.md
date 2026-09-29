# P5 — WebAssembly compatibility for Kevin's models (minimal, cheap)

- **Parent:** `00-metaplan.md` · **Branch:** `ac-p5-wasm` · **Status:** MERGED to `main` 2026-09-29 (plan REVISED v3 (second `@conflict-auditor` pass applied)) (after `@adversarial`,
  `@conflict-auditor` and a `@security` HALT on the toolchain installer, 2026-09-29)
- **Depends on:** P4 merged (semantics to mirror; not P3 — the information treatment is deferred here), P2
  merged (Node backend receipts, for the live step).

## Why it stays cheap

WASM guests are generic actuators: all randomness and state live in the JS host (`wasm/rust/src/lib.rs:55–58`,
`wasm/endojs/guest.mjs`). So ZIP margins, the call auction's batch clearing and all accounting live host-side,
and neither guest code nor the WIT contract changes.

## Scope (minimal set)

- A new **`cda`** host world (not a variant of `zi()`, which has no unit or efficiency accounting): ZI-C, ZI-U,
  TAKE and ZIP (ZIP proves stateful host-side agents) on the symmetric schedule, mirroring P4's `harness`
  institution: units, done-for-period rule, periods and efficiency.
- A new **`call`** host world mirroring P4's call auction (proves batch clearing).
- **Integer price ticks:** the actuator protocol carries non-negative integers only (`\d+`, Rust `u32`); the host
  scales prices (1 tick = one price unit of the P4 schedule).
- **Deferred:** GD, posted offer, steep/lopsided schedules, the information treatment, viewer entries.
- **Not ported (declared):** the call market's `price_pair="cleared"` option. The JS `clearCall` prices only on the
  default breakeven pair (Lean `pstar`, the untruncated marginal pair); `tests/test_wasm_clear_call_parity.py` checks
  it against Python `clear_call`.
- **LLM seam restricted to ZI-C:** `--seam cda` refuses every other strategy (P4's `LLMTrader` falls back to a lazy
  ZI-C draw and has no ZIP feed, so other strategies would be a hybrid with no Python counterpart). Declared
  difference that remains: the JS host draws the ZI-C rule quote before the ask, `LLMTrader` only on a failed answer.
- **Follow-up (hygiene):** move the `cda`/`call` worlds out of `wasm/demo/model-hosts.mjs` into their own module
  (needs `makeImports`/`mulberry32`/`shuffle` exported; deferred as not low-risk for this round).

## Steps

1. **Patch the installer, then re-review.** `wasm/scripts/00-install-toolchain.sh` was HALTed by `@security`
   (2026-09-29; recorded). Patch: remove every `sudo`, default `WASI_SDK=$HOME/.local/wasi-sdk` and the adapter
   under `$HOME/.local/share/wasm/`; replace the `curl | sh` rustup branch with a hard stop (rustup is already
   installed); guard the empty-`src` copy; `curl -fsSL` with hard-coded sha256 checks for the wasi-sdk tarball
   and adapter, and `wasm-tools validate` on the adapter; pin npm packages to exact versions at least 14 days
   old (`--before=2026-09-15`), user-owned npm prefix, `npm audit`; pin `cargo-component` to an exact older
   version and audit it with `wasm-tools` and `wit-bindgen-cli`. Bring `build-endojs.sh` into scope: commit a
   lockfile for `wasm/endojs`. `@security` re-review; install only on a pass.
2. **Rebuild components** (C, C++, Rust, Endo.js) and confirm the existing Level-2 conformance
   (`harness/run-component.mjs`, 4/4 per artifact) and the existing worlds' documented dynamics. Endo.js
   componentization is a known frontier (`build-endojs.sh:34–38`): record its verdict; do not block on it.
3. **Host worlds** `cda` and `call` in `model-hosts.mjs` (additive), driver flags, and a `cda` seam in
   `experiments/battery/paid_cell.mjs`. Needs P4 merged, not the toolchain, so it runs in parallel with 1–2.
4. **Level-1:** run the new worlds with the real Endo.js actuator in node (`wasm/endojs/guest.mjs::makeGuest`, as
   `baseline-battery.mjs` does). The JS mock guest does not act on host actions and would check nothing.
5. **Actuator-fidelity identity:** add the worlds to `wasm/experiments/baseline-battery.mjs` and run
   `--compare` across the rebuilt components. Identity holds by construction (guests draw nothing and ask once
   per step); it shows faithful actuation, not language behavior, and does not apply to live-LLM runs.
6. **Python↔JS comparison:** load one shared schedule fixture in both; report ZI-C and ZIP efficiency and mean
   price side by side over 30 seeds with 95% intervals. Reported, not asserted: the JS and Python random
   generators and activation orders differ. **Done, and superseded as the primary claim** by draw-level parity:
   with the JS mulberry32 streams and Fisher–Yates shuffle injected into `models/cda` through a test-only subclass,
   ZI-C, ZIP and the four-strategy mix match the JS `cda` world transaction for transaction
   (`experiments/harness/wasm_cda_draw_parity.py`, `tests/test_wasm_cda_draw_parity.py`); the interval view stays
   as the secondary, in-distribution evidence.
7. **LLM seam, live, cheap:** after P2 merges, `paid_cell.mjs --seam cda --substrate <rebuilt component> --model <cheap slug> --cap 0.15 --percell 40 --ticks 1`
   with one cheap non-reasoning model through a real component; key loaded from `.env` into that process only;
   receipts record the served provider and model (P2); `@security` reviews the Node key path first. Fail-closed is proven offline with a stub backend
   (pattern: `experiments/battery/test_failclosed.mjs`), and live only via per-cell cap exhaustion.
8. `@code-hygiene`; merge.

## Honesty bounds

The live step validates the backend, the prompt and the parse through a real component; the backend is closed
over in the host, so it is **not** confinement evidence. Confinement evidence is `run-component.mjs` 4/4 per
rebuilt artifact. WASM here shows compatibility, not performance. Browser rendering stays an operator step.
