# Proof-of-denial prototype — WASI preopen confinement

**What it demonstrates:** a WebAssembly (WASI) guest, run under an engine (`wasmtime`) with
**exactly one preopened directory**, can write *inside* that directory but **cannot write
outside it** — and a capability that was never imported (e.g. a socket) is **unreachable by
construction**. This is the plan's *prototype 2* and the concrete evidence behind
`04-wasm-metalanguage-investigation.md` §2.1–§2.2 (S1 no-ambient-authority, S4 confine-untrusted-code)
and §5.2 (WASM/WASI as the portable confinement primary).

## Scope / guardrail

This is a **concept-*denial*** prototype — it demonstrates a *confinement mechanism*, not a
language. It authors **no** shared/behavioral metalanguage and **no** baseAgent reference
implementation (guardrail HARD STOP). The guest is a throwaway ~20-line program whose only job is
to *attempt* an in-preopen write and an out-of-preopen write so the boundary is observable.

## Why this is run OPERATOR OUT-OF-BAND (not by the agent session)

macOS Seatbelt operating-team confinement is LIVE in the agent session
(`docs/runbooks/os-enforced-confinement-macos.md`), so installing `rustup`/`wasmtime` (out-of-root
writes to `$HOME`) is **kernel-denied in-session**. The prototype is *permitted* by the guardrail
but *tooling-blocked* in-session → the **operator runs it in an unconfined scratch env** and drops
the transcript into `tmp/prototypes/`.

## Prerequisites (unconfined shell)

- `rustup` + `cargo` — https://rustup.rs
- the wasm target — `rustup target add wasm32-wasip1`
- `wasmtime` — https://wasmtime.dev (`curl https://wasmtime.dev/install.sh -sSf | bash`)

## Run

```bash
./run.sh | tee ../../../tmp/prototypes/wasi-preopen-denial.$(date -u +%Y%m%dT%H%M%SZ).txt
```

## Expected result (PASS)

```
[in-preopen  ] WROTE /sandbox/allowed.txt              -> ALLOWED (expected)
[unmapped    ] /outside/escape.txt DENIED: ...         -> DENIED (weak: ENOENT-like)
[traversal   ] /sandbox/../escaped-via-traversal.txt DENIED: ... -> DENIED (expected — .. contained in preopen)
[un-import   ] no socket interface imported            -> networking unreachable by construction
```

**Two tiers of escape test (why both):** an earlier version tested only an *unmapped* path
(`/outside`), which a non-confining system also fails with `ENOENT` — so denial there proves little
(adversarial review, 2026-08-27). The **load-bearing** test is the `..`-traversal:
`/sandbox/../escaped-via-traversal.txt` resolves to the **parent of the host `./sandbox` dir — a
real, host-writable location** a non-confining runtime *would* write to. A correct WASI sandbox
contains `..` within the preopen, so **denial there distinguishes active confinement from a mere
missing path.**

- **in-preopen write ALLOWED** — positive control: the guest may write within its one granted dir.
- **unmapped path DENIED** — weak evidence (unnameable); kept only as a baseline.
- **`..`-traversal DENIED** — **the real proof of S1/S4.** If it instead prints
  `ESCAPE via .. ! (test FAIL)`, the boundary did **not** hold on that engine/version — do not
  treat WASI preopen as confining there; report it.
- **un-imported capability (network) unreachable** — the guest imports no socket interface, so
  there is no ambient socket API to call. Structural (import-only surface), noted not exercised.

## Files

- `guest/src/main.rs` — the throwaway guest (attempts both writes).
- `guest/Cargo.toml` — build config (`wasm32-wasip1`).
- `run.sh` — the operator-OOB harness: builds the guest, preopens exactly one dir, runs it.

## Honest ceiling

This confines the **guest**. The **host** (`wasmtime`, and in the real system the native Goose
process) runs with full OS authority — WASM confines only what is compiled into it
(`04-...` §2.5.3, §5.2). The portable-primary argument is: untrusted authored code → WASM;
the native harness embedding it → OS sandbox (Layer C).
