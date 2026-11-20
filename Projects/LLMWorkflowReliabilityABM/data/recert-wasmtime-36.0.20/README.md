# Re-certification on wasmtime 36.0.20 (2026-11-19)

**What this shows.** Moving the wasmtime CLI from 36.0.16 to 36.0.20 changes none of the command-route or in-guest
results. Both engines ran the same suite on the **same artifacts**, one after the other:
- tracked files at a clean `6f7a8016` (dev/main after #412/#413);
- the gitignored builds copied from the main checkout;
- stub backends only, with no model calls, no network and no key (D9: no Experiment 1 data).

The engine is the only thing that varies. Results are in `36.0.16/` and `36.0.20/`. The script is `recert.sh.txt`.

**Why A/B, not a straight re-run against the October reports.** The October re-certification (`../recert-artifacts.sha256`,
2026-10-06) froze its artifacts. Since then, the cmd modules were rebuilt from clean sources at `8a622438`
(2026-10-25), and the composed in-guest components at `cc39f209` (2026-10-26). 63 of the 203 relevant files
therefore differ from the October list. Running both engines over today's artifacts isolates the engine change. Any
build skew would show on both engines alike.

| Check | 36.0.16 | 36.0.20 | Same rows? |
|---|---|---|---|
| `test_deny_probe.mjs` W1–W6, N1–N3, P1 | all PASS | all PASS | yes (W1 21/21 denied; W6 44/44 refused, 4/4 accepted) |
| `test_inguest_deny_probe_wasmtime.mjs` (G2) | ALL PASS | ALL PASS | yes, line for line apart from timings |
| cmd-vs-native, c / cpp / rust (90 rows each) | 270/270 | 270/270 | yes, every row |
| in-guest compiled, c / cpp / rust | 270/270, parity 90/90 | 270/270, parity 90/90 | yes |
| in-guest python | 90/90, parity 30/30 | 90/90, parity 30/30 | yes |
| in-guest js / endojs | 180/180, parity 60/60 | 180/180, parity 60/60 | yes |
| Layer-4 traps (fuel, memory, timeout; 19 checks) | 19/19 trapped | 19/19 trapped | yes, same exits and engine messages |
| in-guest julia (added 2026-11-19, `julia*.json`) | 90/90, parity 30/30 | 90/90, parity 30/30 | yes |
| Layer-4 traps, julia (6 checks) | 6/6 trapped | 6/6 trapped | yes |

"Same rows" means the per-row records are equal once wall times are removed.

**Not covered.**
- **Julia, added later.** The first run had no Julia on its PATH, because agent shells don't read `~/.zshrc`. The Julia
  rows were then run with Julia 1.12.7 from `~/.local/bin` (the release tarball, sha256-checked) at a clean `d8f44263`
  (the #425 head), over the same artifacts, with the same result on both engines (`julia.json`, `julia-layer4.json`).
- **Linux.** The runs are darwin-arm64 only. Linux x86_64 is covered by the conformance workflow's `wasm` job on the
  pinned 36.0.20 tarball.
- **Component counts.** The component profile's instance, memory and table counts were shown sufficient on 36.0.20,
  but weren't re-bisected.

**Provenance.** Each JSON report's `provenance` records the commit, `dirty: false`, the runner's sha256 (`bb9e2ed6…`,
unchanged), and the engine's version and sha256. The engine path is home-relative (`~/.local/opt/…`).

Evidence for the move: `references/pin-evidence/2026-11-19-wasmtime-36.0.20.md`. Earlier results made on 36.0.16
stay valid for the conditions they were made under.
