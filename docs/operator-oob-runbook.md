# Operator out-of-band (OOB) validation runbook

Everything baseAgent has that could **not** be validated inside the live Claude Code sandbox — the
toolchains it blocks (network installs, `$HOME` writes, `xcrun`, a browser, a WASM/SES runtime) —
collected here as turnkey commands the operator runs in a normal shell. Each step turns an
**authored** artifact into a **validated** one.

Run from the repo root unless noted. Legend: ✅ = already validated in-session (listed for
completeness); ⚙ = OOB, this runbook is how you validate it.

---

## 0. Baseline (✅ already green in-session — re-run to confirm your environment)

```bash
python3 -m pytest -q tests/          # 38 passed: core + 3 models + augment (Track C) + caveat (Track D)
python3 viz/make_samples.py          # regenerates viz/samples/python-*.trace.json
```

---

## 1. ⚙ Language-port builds (Track E — Rust / C++ / Julia)

C and Endo.js are validated in-session; these three are authored, build-OOB. Each prints its
emergent summary and writes a `baseagent-trace/v1` trace the D3 template renders (§3).

### Rust  (`ports/rust/`, std-only, zero deps)
```bash
cd ports/rust
cargo build --release
cargo run --release --bin schelling      # -> schelling.trace.json
cargo run --release --bin sugarscape     # -> sugarscape.trace.json
cargo run --release --bin zi_traders     # -> zi_traders.trace.json
cargo fmt --check && cargo clippy --all-targets -- -D warnings
```
Expect: Schelling segregation ~0.5→~0.85 (unhappy→0); Sugarscape die-off to a stable plateau, Gini≫0;
ZI efficiency ~0.97–1.0, mean price → CE 105.

### C++  (`ports/cpp/`, C++17, header-only core)
```bash
clang++ -std=c++17 -O2 -Wall -Wextra -I ports/cpp/include ports/cpp/src/schelling.cpp   -o /tmp/schelling
clang++ -std=c++17 -O2 -Wall -Wextra -I ports/cpp/include ports/cpp/src/sugarscape.cpp  -o /tmp/sugarscape
clang++ -std=c++17 -O2 -Wall -Wextra -I ports/cpp/include ports/cpp/src/zi_traders.cpp  -o /tmp/zi
/tmp/schelling schelling.trace.json && /tmp/sugarscape sugarscape.trace.json && /tmp/zi zi.trace.json
# or: cmake -S ports/cpp -B ports/cpp/build && cmake --build ports/cpp/build
```
(In-session, `-fsyntax-only -Wall -Wextra` already passed clean on all three — parse/semantics only.)

### Julia  (`ports/julia/`, stdlib-only)
```bash
cd ports/julia
julia --project models/schelling.jl      # -> out/schelling.trace.json
julia --project models/sugarscape.jl     # -> out/sugarscape.trace.json
julia --project models/zi_traders.jl     # -> out/zi_traders.trace.json
```
Note (doc 09): Julia is Route-C-only — no native wasm-component path; the first `julia --project` run
is also the real syntax/type check (it was never compiled in-session).

**To visualize any port's output:** copy its `*.trace.json` into `viz/samples/` (or load it with the
in-page file picker in §3).

---

## 2. ⚙ SES hardening (Track E Endo.js anchor / Track C Layer A)

The plain-node logic is validated in-session; the SES `lockdown()` boundary is OOB (`npm i ses` is
blocked in-sandbox — `$HOME/.npm` write denied).

```bash
npm install --prefix /abs/path/to/vetted ses@<pinned-version>   # the step the sandbox blocks
BASEAGENT_SES=/abs/path/to/vetted/node_modules/ses node ports/endojs/harden.mjs   # runs the three models under lockdown()/harden()
```
`harden.mjs` loads SES only from the absolute `BASEAGENT_SES` path and refuses to run without it; it never does a bare
`import 'ses'`.
Expect: same emergent metrics as `node run.mjs`, now with frozen intrinsics + no ambient authority.
Known-unverified (doc 05 §F3): SES-on-StarlingMonkey for the wasm-component packaging path.

---

## 3. ⚙ D3 template — visual render (browser blocked in-session)

The data path + JS/D3 parse are validated in-session; the pixels are not (no browser in-sandbox).

```bash
cd viz && python3 -m http.server 8000
# open http://localhost:8000/  — pick any sample from the dropdown (grouped by language)
```
Confirm the **interactivity**: hover a grid cell (coords + label/value tooltip), hover a legend entry
(spotlights that kind), hover a line chart (crosshair + value at tick), hover a ZI trade dot (price +
CE deviation). Press play to animate; drag the scrubber.

Optional screenshot capture (if you have Playwright/Chromium):
```bash
npx playwright screenshot --wait-for-timeout 1500 http://localhost:8000/ viz/render.png
```

---

## 4. ⚙ Track G — the four confinement gates (feed Tracks C-Layers-B/C and D)

Track G is the empirical evidence the confinement/policy layers gate on. Status of each of the four
concept prototypes (metaplan §5):

| Gate / prototype | What it must show | Status |
|---|---|---|
| **capability-manager-attenuation** | mediation + attenuation + call-time revocation enforce at the site | ✅ **logic tier in-repo** — `pytest tests/test_augment.py tests/test_caveat.py` (17 tests). The *unforgeability* boundary below (WASM/OS) is what remains OOB. |
| **wasi-preopen-denial** | a WASM guest with no preopened dir cannot open a path outside its grant | ⚙ needs a WASI runtime (`wasmtime`) + a componentized guest; toolchain OOB |
| **ses-lockdown-component** | under `lockdown()` a guest cannot reach ambient authority / mutate intrinsics | ⚙ run §2, then the deny-probe in `ports/endojs/harden.mjs`'s notes |
| **caveat-policy-composition** | a **real Biscuit token**'s appended caveats attenuate + revoke across a language boundary, over the pinned decidable Datalog fragment, **with G2 termination discharged** | ⚙ needs `biscuit-auth` (OOB) + the G2 proof — the genuinely open Track-D obligation (doc 13 §6.1) |

Record each run's transcript path in `Projects/CapabilityArchitecture/development/G-validation-evidence.md`
(per gated claim: which prototype, transcript path, which gate it discharges), as the metaplan's
Track-G producer contract requires.

---

## 5. ⚙ Push the repo (no git remote configured in this environment)

```bash
gh auth login -h github.com
gh repo create baseAgent --private --source=. --remote=origin --push
```
(The in-session `gh` token is invalid and the sandbox proxy fails TLS to api.github.com, so this must
run in a normal interactive shell.)

---

## What this runbook does NOT let you skip

The honest ceilings stay ceilings. Running §1–§4 validates that the **authored source compiles, runs,
and reproduces the emergent results**, and that the **logic tiers enforce their policy** — it does
**not** by itself prove the *unforgeability* of the augmented tier. That proof is the composition of
Layer A (SES) + Layer B (WASM) + Layer C (OS sandbox) with a discharged G2, i.e. gates
`wasi-preopen-denial`, `ses-lockdown-component`, and `caveat-policy-composition` all passing on the
exact runtime in use. Until then, plain agents are trusted (native/fast) and the augmented-tier
boundary is validated in *logic* but not in *runtime unforgeability*.
