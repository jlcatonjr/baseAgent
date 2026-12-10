# Cross-port equivalence report (Plan B M7)

Verifies that the baseAgent implementations of the Axtell baseline realize **one model** — the
same economics and the same emergent signature — and records the exact-pathwise-recovery invariant.
All runs: seed 0, n = 1000 agents, 40 reporting periods (1000 activations/period).

## 1. Emergent signature across ports (in-session)

| Port | file | build/run (in-session) | firms (end) | largest firm | mean effort | free-rider share |
|---|---|---|---|---|---|---|
| **Python** (oracle) | `models/axtell_firms.py` | ✅ pytest 13/13 | 339 | 42 | 0.296 | 0.524 |
| **Endo.js** | `ports/endojs/models/axtell_firms.mjs` | ✅ node | 429 | 19 | 0.319 | 0.462 |
| **C** | `ports/c/axtell_firms.c` | ✅ clang -Wall, runs | 394 | 57 | 0.311 | 0.508 |
| **Rust** | `ports/rust/src/bin/axtell_firms.rs` | ✅ rustc 1.98, runs | 414 | 43 | 0.306 | 0.504 |
| **C++** *(added 2026-09-06)* | `ports/cpp/src/axtell_firms.cpp` | ✅ clang++ -Wall, runs | 394 | 26 | 0.299 | 0.512 |
| **Julia** *(added 2026-09-06)* | `ports/julia/models/axtell_firms.jl` | ✅ julia 1.10.5, runs | 374 | 43 | 0.293 | 0.525 |

> **Two run configurations, by design.** These per-port rows are **single seed-0, 40-period runs**
> whose purpose is to demonstrate *cross-port equivalence*. The **reported empirical result** for the
> article is the larger sweep in `axtell-emergent-findings.md` (**8 seeds × 50 periods**), which is
> the distributional finding. Because exact firm identities depend on the RNG stream and horizon,
> single-run extremes here (e.g. largest firm 42/57) can exceed the 8×50 sweep's per-seed maxima; only
> the *signature* is invariant, which is the point.

**Equivalence is at the STATISTICAL-SIGNATURE level, not bit-identical** — and this is by design, per
`ports/README.md`. Each language uses its own RNG algorithm (Python Mersenne Twister; Endo.js
xmur3/sfc32; C and Rust their core streams), so identical seeds produce *different draw sequences* and
therefore different exact firm identities. What must — and does — agree across all four:

- **1000 singleton firms coalesce** into a few hundred firms (339–429).
- **Right-skewed / heavy-tailed size distribution**: a modal firm of 19–57 members over a long tail
  of singletons (`test_right_skewed_size_distribution`; pooled distribution in
  `axtell-emergent-findings.md` §2).
- **Free-riding**: mean effort ~0.30 (≪ 1) and free-rider share ~0.46–0.52 across all ports.

Every port's in-source assertions pass:
`firms coalesce from singletons` / `right-skewed size distribution` / `free-riding suppresses effort`.

Update to `ports/README.md` status: **Rust is validated in-session for this model** (rustc 1.98 was
available), upgrading it from the OOB baseline recorded for the earlier three models.

## 2. Exact-pathwise-recovery invariant (the agentic-extension guarantee)

Checked on the Python oracle (`test_exact_pathwise_recovery_all_flags_on`): with **all nine feature
flags ON**, the trajectory — every snapshot and the final firm-size distribution — is **identical** to
the baseline (flags off). This holds because Schuler's extension operators are inert identities
(`Extensions.jl`) and are ported as such. Each port carries the same inert operator-dispatch chain, so
the invariant holds structurally in all four.

This is the computational analogue of Schuler's Lean **semantic-recovery** theorem (flags off ≡
baseline). See `../lean-port-semantic-contract-map.md`.

## 3. Reproduce

Paths below are **relative to the baseAgent repo root** (`models/`, `ports/`, `tests/`, `viz/` are
repo-level, not inside this project directory). Run from the repo root.

```bash
python3 models/axtell_firms.py                          # oracle headline + trace
python3 -m pytest tests/test_axtell_firms.py            # 13 tests
node   ports/endojs/models/axtell_firms.mjs viz/samples/endojs-axtell.trace.json 0 40 1000
clang -std=c11 -O2 -I ports/c ports/c/axtell_firms.c ports/c/core/ba_core.c ports/c/core/ba_trace.c -lm -o /tmp/axtell && /tmp/axtell 1000 40 viz/samples/c-axtell.trace.json
cargo run --release --manifest-path ports/rust/Cargo.toml --bin axtell_firms -- viz/samples/rust-axtell.trace.json 0 40 1000
```

All six write a `baseagent-trace/v1` document to `viz/samples/*-axtell.trace.json`, rendered
unchanged by `viz/index.html` (series panel; non-spatial, no grid).
