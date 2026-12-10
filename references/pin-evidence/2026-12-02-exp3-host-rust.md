# S-10 evidence: the Experiment 3 Rust host's crates (2026-12-02)

**What is adopted.** The crates in `wasm/exp3/host-rust/Cargo.lock` (sha256
`8bb4901077c1ec8b75259ad82d075feeaad0fb24d2044afe28902056b9c19525`), for the host specified in
`wasm/exp3/host-rust/SPEC.md` (gate G1). Direct dependencies, exact pins:

| Crate | Version | Published | Note |
|---|---|---|---|
| `wasmtime` | 36.0.23 | 2026-11-19T19:38:33Z | features `cranelift`, `component-model`, `runtime`, `std`; sha256 `ac421e68f25e93eda1f5d977fab839f030da3d13bbb2e80392f487809e44e6e4` |
| `wasmtime-wasi` | 36.0.23 | 2026-11-19T19:38:45Z | no default features; sha256 `3ec6ba88d8f86ced66b6e3cf002c4c2a28d6ced362ba6115c6804c8646b3fccd` |
| `serde_json` | 1.0.154 | 2026-10-11 | past the cooldown |
| `anyhow` | 1.0.104 | 2026-07-18 | 1.0.105 (2026-11-23) is in the cooldown, so not taken |

**The exception.** Jim, in session on 2026-12-02: "Carve out an exception and approve immediately. We need to proceed as
quickly as possible. A 1-2 day exception is acceptable in light of our goal." Then, in the picker, "Approve both" for
the two items outside that window (below). `@security` CONDITIONAL PASS, row `2026-12-02T19:27:34Z`
(`s10-exception-exp3-rust-host-wasmtime-36.0.23`). The exception covers only this lock and expires 2026-12-16.

**Why 36, not 51.0.0 (the latest stable).** SPEC "Dependencies": the host stays on the operator CLI's release line, the
36 LTS line (`references/pin-evidence/2026-11-19-wasmtime-36.0.20.md`).

## The lock

Read on 2026-12-02 from the crates.io API and OSV.dev (`querybatch`, every locked crate and version). The full table,
with each crate's publication time, age, yanked flag, OSV ids and checksum, is
`2026-12-02-exp3-host-rust.lockcheck.json`.

- 209 registry crates; none yanked; none with an OSV entry.
- Under 14 days old: 36.
  - 33: the wasmtime 36.0.23 / cranelift 0.123.23 release family, published 2026-11-19 19:36–19:38Z (inside the
    1–2 day window).
  - `url` 2.5.9 and `form_urlencoded` 1.2.3 (2026-11-20T23:03Z; 2.2 days early). `url` 2.5.8 carries
    RUSTSEC-2026-0592 (stack overflow in `Url::origin()` on nested `blob:` URLs; fixed 2.5.9). Its only dependent is
    `wasmtime-wasi`. Approved by Jim in the picker.
  - `pin-project-lite` 0.2.19 (2026-12-02T16:29Z). Approved by Jim in the picker; see below.
- 14 other young third-party crates were pinned back to their newest semver-compatible release past the cooldown: `cc`
  1.11.2, `find-msvc-tools` 0.1.15, `crc32fast` 1.5.5, `hashbrown` 0.17.1, `ipnet` 2.12.2, `postcard` 1.1.3,
  `zerocopy` and `zerocopy-derive` 0.8.63, `allocator-api2` 0.2.21, `fs-set-times` 0.20.3, `system-interface` 0.27.3,
  `winx` 0.36.4 (which drops `windows-sys` and `windows-link` 0.101).
- `cargo-audit` is not installed (installing it would itself be an S-10 adoption). The OSV query over every locked
  crate stands in for it.

## pin-project-lite 0.2.19

The maintainer yanked every release from 0.2.7 to 0.2.18 and published 0.2.19 on 2026-12-02, fixing cases where the
macro accepted unsound input (`project_replace` with `PinnedDrop`, a cfg-disabled `PinnedDrop` with a handwritten
`Drop`, `PinnedDrop` for a different type, unsupported trait names in `#[project(!Unpin)]`). The only unyanked
alternative, 0.2.6, is below tokio's requirement. `@security` HALTs the yanked 0.2.18. Dependents here: `futures-util`
and `tokio`, through `wasmtime-wasi`.

Review of 0.2.18 → 0.2.19, from the two published `.crate` files:
- 0.2.19 `.crate` sha256 `f120c8d5021b34abd2f2ffd7ee96687cbcd6c54a3e68d86b6169f4a5cd480ffe`; `.cargo_vcs_info.json`
  sha1 `84b4841c36fc562b54b8c4be8f31d741cf20dc83`, equal to the commit of the GitHub tag `v0.2.19`.
- No `build.rs`, not a procedural macro (`macro_rules!` only), so nothing of it runs at build time.
- `Cargo.toml`: only the version and one dev-dependency change (`rustversion` → `build-context`). No runtime dependency
  added.
- `src/lib.rs`: 144 changed non-comment lines, all in the macro arms for the drop checks; the only `unsafe` added is
  the macro's own `PinnedDrop`/`GeneratedDrop` machinery. No file, network, process, `include!` or `env!` use.

## Departure: archives fetched before the review

While tracing dependents, `cargo tree` downloaded and unpacked 174 crate archives into `~/.cargo/registry`, including
the 36.0.23 family and `pin-project-lite` 0.2.19, before `@security` reviewed them. The SPEC said nothing would be
fetched first. Cargo checked each archive's checksum against the index; nothing was compiled and no build script or
macro ran. `@security`: recording it is enough; the cache is kept.

## Conditions (from the row)

1. Jim's picker answer: done.
2. Build only from this lock, with `--locked --offline`, re-hashing it first.
3. No build or test before the row is recorded: the row is in this branch's log.
4. Re-run OSV over the lock before merge; a new advisory or yank stops the merge.
5. This file.
6. Any change to the lock needs a new review.

## Pre-merge re-check (condition 4)

2026-12-02, after the build and tests: the lock's sha256 is still `8bb49010…`; OSV and crates.io over all 209 crates
again report none yanked and no OSV entry.
