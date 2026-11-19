# Cross-Port Reproduction of Experiment 1's v15 Continuous Double Auction: A Technical Companion Report

**Status:** DRAFT, 2026-10-13, for John Schuler and Kevin Vallier. Integration plan item T5-3 (decision D12). Not
yet reviewed. Every number below is quoted from a committed evidence file, a specification or a port README, and the
source is named where the number appears. The section on the LLM arms (Section 8) is a placeholder by design.

## Abstract

Experiment 1 of the AgenticCapital study runs a continuous double auction, configuration v15, on the baseAgent
framework (Caton 2026a). Its control record holds 44,000 runs: 44 parameterizations of 1,000 seeds each, using
rule-based trader arms only. This report describes a written specification of that market and of its random-number
generator, and a batch protocol through which any implementation can be checked against the record. It then reports
the results for seven implementations: a Python reference and native ports in C, C++, Rust, Julia and JavaScript
(Endo.js), plus the Rust port compiled to WebAssembly (`wasm32-wasip1`) and run under wasmtime. Each implementation
reproduced the event-stream hash of all 44,000 recorded control runs from their seeds alone, with 0 mismatches. Each
also reproduced the canonical hashes of the 132 saved full event streams, and passed the generator's test vectors.
The scope of these results is narrow, and the report states it plainly. They cover control arms and scripted fixtures
only (decision D23). They were made on one machine at one commit, and they compare event streams, not the run-level
measures computed from them. The LLM arms join after the results are released (Section 8).

## 1. Purpose and scope

The paper states that every run "is reproducible two ways: by deterministic rerun from its seed and code, and by
replaying every recorded decision against the stored record" (`Projects/AgenticCapital/paper/manuscript.Rmd`,
Section 3.8). Its Software section reports that rerunning the 44,000 control runs on baseAgent `v0.1.0` (commit
`281a8de`) reproduces every recorded event stream by its hash (Section 3.11). This report extends that claim from one
implementation to seven. It does so under three decisions of the integration plan
(`Projects/AgenticCapital/integration/baseagent-integration-plan-2026-10-12/data/decisions.json`):

- **D5:** ports are built both as one Wasm component and as native implementations. The build reported here departs
  from D5: it is a core Wasm module, not a Component-Model component (Section 4).
- **D10:** the native ports are C, C++, Rust, Julia and Endo.js.
- **D12:** a companion technical report, which the paper cites, documents the work.

What this draft covers:

- **Control runs.** The 44,000 control runs of configuration v15 and the 132 saved full event streams
  (`docs/specs/cda-v15-vectors/vectors.json`).
- **Scripted fixtures.** Scripted (non-model) LLM runs, checked only on the Python driver (Section 5.2).

What it does not cover:

- **LLM-arm records.** Decision D9 keeps conformance to control runs and scripted fixtures "until John and Kevin
  release the results". Decision D23 accepts that, at the final runs (T5-1), "cross-port integration covers control
  runs and scripted fixtures only", and that "this is stated plainly in the plan and the paper". LLM-arm records join
  the checks after release, under plan item T5-2. Section 8 is reserved for them.

**Terms.** This report uses the paper's terms (`manuscript.Rmd`, Section 3.1):

- a *parameterization* is one fixed combination of world, arm, capacity and grid step (the specification's *cell*);
- a *run* is one five-period market history from one seed;
- an *arm* is a trader type;
- a *decision opportunity* is one point at which one trader may act.

A *port* is an implementation of the market other than Experiment 1's own driver.

## 2. The specification

### 2.1 The market

The market is specified in `docs/specs/cda-v15.spec.md` (draft v1, 2026-10-12; plan item T1-6, decision D4). Its
normative source is Experiment 1's v15 driver `Projects/AgenticCapital/experiment1/sim/ac_sim.py` on baseAgent
`v0.1.0`. Where the prose and that code disagree, "the code and the recorded runs decide" (spec, header). In brief:

- **Parameters** (spec §2):
  - 5 periods per run, 20 quote turns per period, a quiescence limit of 8 turns;
  - a price grid starting at 10, with step 5, or step 1 where a run sets it;
  - capacity `Q`: none, or 5;
  - initial wealth 100.
- **Worlds and arms** (spec §2):
  - three worlds (symmetric, steep, lopsided), each with 15 buyer values and 15 seller costs;
  - seven rule-based arms, ZI-C, ZI-U, TAKE, ZIP, ZIP-posted, ZIP-tuned and GD (the ZI arms follow Gode and Sunder
    1993, GD follows Gjerstad and Dickhaut 1998, and ZIP follows Cliff and Bruten 1997, the HP Labs
    technical report that introduces ZIP traders; whether Experiment 1's ZIP parameters match it is open, see
    Section 7);
  - three LLM arms, LLM-A, LLM-B and LLM-B-U, which are outside this report.
- **Order book** (spec §4): at most one standing bid and one standing ask. A crossing quote trades at the standing
  quote's price.
- **Turn structure** (spec §5): at each turn, the activation order is a `shuffle` of the trader list drawn from the
  model's random stream.
- **Settlement:** a trader whose standing quote was crossed books its fill at its next turn, or at the end of the
  period.

### 2.2 The generator

Every random draw follows `docs/specs/rng-cpython-mt19937.spec.md` (plan item T1-7, decision D6). The generator is
MT19937 (Matsumoto and Nishimura 1998) with CPython's seeding and operations. The spec names CPython's
`Modules/_randommodule.c` and `Lib/random.py` as the normative source for those. This report cites them at the
CPython tag `v3.11.15` (Python Software Foundation 2026), the interpreter that decision D33 pins for the final runs.

- **Two kinds of stream** (spec §2):
  - the model stream `Random(seed)`, used only for the activation order;
  - one substream per trader, seeded with the string `f"{seed}\x00{aid!r}"`, used for that trader's draws.
- **String seeds** go through CPython's version-2 seeding, which appends a SHA-512 digest (spec §4).
- **Integer draws** use rejection sampling (`_randbelow`), so the number of 32-bit words a draw consumes varies.
  The spec requires every port to reproduce it and forbids a modulo (spec §5).
- **Test vectors:** `docs/specs/rng/rng-vectors.json` has two parts (spec §7):
  - 14 cases with 448 operations in total;
  - 3 Experiment 1 patterns with 102 steps in total (18 substream initializations, 12 model-stream shuffles and 72
    substream `randint` draws).

  These totals were counted from the vector file for this report.
- **Interpreter independence:** the vector file regenerates byte-identically on CPython 3.9.6, 3.12.7, 3.13.12 and
  3.14.6 (spec §8).

### 2.3 The canonical event stream and its two hashes

Each run emits a stream of JSON events (spec §8): `start`, `pstart`, `turn`, `opp` (one per decision opportunity),
`book`, `pend` and `end`.

**Encoding.** The stream is encoded exactly as Python's `json` module would encode it, with:

- sorted keys;
- separators `,` and `:`, and no whitespace;
- `ensure_ascii`;
- floats written as Python's `repr`.

The trace hash is the SHA-256 digest of that text.

**The two hashes.** The `start` event carries the code identity of the implementation that made the run, so raw
hashes always differ between implementations. Two derived hashes make streams comparable:

- **Recorded-identity hash.** `start.code` is set to the identity recorded with the controls (`vectors.json`,
  `recorded_code_identity`). For a conforming run this equals the recorded `trace_sha`.
- **Canonical hash.** `start.code` is set to `null`. `vectors.json` gives the canonical hash for each of the 132
  saved streams.

### 2.4 Arithmetic

ZIP's updates are binary64 floating-point computations. Draw-level identity therefore needs:

- IEEE-754 binary64 arithmetic, in the order the reference writes it;
- no fused multiply-add and no fast-math;
- ZIP's two draws `r₁` and `r₂` taken as two separate statements, `r₁` first. This is normative in spec §6.3,
  because C and C++ do not fix the order in which operands within an expression are evaluated. The public working
  drafts state this rule: C working draft N3220, §6.5.1 ¶3, and C++ working draft N4950, [intro.execution] ¶10
  (WG14 2024; WG21 2023). These are committee drafts, not the published ISO standards.

## 3. Conformance levels and the batch protocol

### 3.1 Levels (spec §10)

1. **Replay.** Serve each recorded decision, regenerate every other event, and produce the same canonical hash. The
   test is the 132 saved streams.
2. **Draw level.** From `(world, arm, Q, seed, grid_step)` alone, produce a stream whose recorded-identity hash
   equals the recorded `trace_sha`. The test is all 44,000 control runs.
3. **Statistical.** Distributions of run measures, not identity. This level is for LLM arms that make new model
   calls, and it is not yet specified. The spec defers it to plan item T4-9.

For a control arm, the rule makes every decision, so there is no recorded decision to serve. Draw-level identity
therefore implies replay identity for control arms. The C++ and Rust READMEs state this
(`ports/cpp/cda_v15/README.md`, `ports/rust/cda_v15/README.md`).

### 3.2 The batch protocol

Each implementation provides one batch program, registered in `conformance/ports.json`, that speaks
`conformance/PROTOCOL.md`:

- **Input:** the first line is the recorded code identity as canonical JSON. Each further line is one run:
  `world arm Q seed grid_step`.
- **Output:** one line per run, `<canonical_sha> <recorded_sha> <n_events>`.
- **Generator check:** each registry entry also declares an `rng_check` command, which must exit 0 when every vector
  passes.

The checker `experiments/harness/cda_v15_port_conformance.py` does four things:

1. It refuses to run unless the control record's SHA-256 matches `vectors.json`. The recorded value is
   `1d63283900b41a4c0bb472c32ad86f3c49513590ca13ad67e38a3d053cc91577`.
2. For every run, it compares the port's `recorded_sha` and `n_events` with the record (draw level).
3. It runs the 132 saved streams' parameters through the port and compares each canonical hash with `vectors.json`
   (the "replay" check).
4. It reports PASS, MISMATCH or ERROR.

**Note on the port "replay" check.** For the ports, this check regenerates each saved stream from its seed. It does
not serve recorded decisions. For control arms the two procedures give the same result (Section 3.1), but no port
yet implements decision serving (Section 7).

### 3.3 Continuous integration

`.github/workflows/conformance.yml` (plan item T4-8, decision D11) runs the checker for every port in a matrix on
`ubuntu-latest`:

- on pull requests, a fast subset: `--per-cell 1` (44 runs), the 132 saved streams and the generator vectors;
- nightly, the full record.

Its toolchains are pinned:

| Toolchain | Version |
|---|---|
| Python | 3.12 |
| Rust | 1.98.0 |
| wasmtime | 36.0.16 (sha256-checked release tarball) |
| Julia | 1.12.7 (sha256-checked release tarball) |
| Node | 24.21.0 |

A guard step fails the job if `conformance/` holds a pilot, LLM-arm or final-results path (D9).

## 4. The implementations

| Port | Location | Language and build | Toolchain recorded by the port's README | Dependencies |
|---|---|---|---|---|
| `python-ref` | `experiments/harness/cda_v15_batch_ref.py` over `baseagent.markets.cda.v15` | Python | harness Python 3.14.6 (evidence files) | baseAgent |
| `c` | `ports/c/cda_v15/` | C11, `clang -std=c11 -O2 -ffp-contract=off -fno-fast-math` | Apple clang 17.0.0, macOS arm64 | none; SHA-1, SHA-256, SHA-512 and float `repr` written in the port |
| `cpp` | `ports/cpp/cda_v15/` | C++17, `clang++ -std=c++17 -O2 -ffp-contract=off -fno-fast-math` | Apple clang 17, arm64 macOS | standard library only |
| `rust` | `ports/rust/cda_v15/` | `cargo build --release --offline` | not recorded locally; CI pins 1.98.0 | std only, no crates |
| `wasm` | the same crate, `--target wasm32-wasip1` | WASI preview-1 command module, run by `wasmtime run` | wasmtime 36 | as `rust` |
| `julia` | `ports/julia/cda_v15/` | plain scripts (`include`), no package | Julia 1.12 | stdlib `SHA` only |
| `endojs` | `ports/endojs/cda_v15/` | ES modules; `--no-ses` (registered), or `--ses` with an explicit `BASEAGENT_SES` | node v23.7.0; `ses` 1.15.0 for the `--ses` run | Node built-ins only |

**The Wasm build** is a core module, not a Component-Model component. Its only authority is stdin, stdout and
stderr; it is given no filesystem for the protocol (`ports/rust/cda_v15/README.md`). WASI's design grants a module
only what the host passes to it (WebAssembly WASI, n.d.).

**The Endo.js port** can run under SES `lockdown()` (Agoric/endojs, n.d.). That mode is loaded only from an explicit,
absolute `BASEAGENT_SES` path, never by package search (`ports/endojs/cda_v15/README.md`).

**Departures from the reference.** All five native ports keep one shared GD message history where the Python
reference keeps one identical copy per trader. Spec §6.4 permits this. For the order of effects within a trade, the
ports follow spec §5.1 (both fills recorded before the ZIP feed), which differs from the order in Experiment 1's
driver; §5.1 records that the two orders give identical draws.

## 5. Results

### 5.1 Ports against the control record

All seven evidence files share these properties:

- **Commit:** `bc26e44d8704e8ec7c5e2cb4c03fa0526b42e096`.
- **Harness:** Python `3.14.6`.
- **Record:** SHA-256 `1d63283900b41a4c0bb472c32ad86f3c49513590ca13ad67e38a3d053cc91577`.
- **Errors:** an empty `errors` list.
- **Time:** dated between `2026-10-13T01:57:57Z` and `2026-10-13T02:02:04Z`.

`bc26e44` is an ancestor of the `v0.2.1` tag (`c420114`). Between `bc26e44` and `v0.2.1`, the conformance-relevant
paths (`ports/`, `conformance/`, the checker, the Python batch reference, `docs/specs/cda-v15*` and `docs/specs/rng/`)
differ in only three files:

- `ports/endojs/cda_v15/README.md`, which is documentation;
- `ports/endojs/README.md`, which is documentation;
- `ports/endojs/harden.mjs`, which `cda_v15` does not import (its modules import `../core/harden.mjs`).

Between `v0.2.1` and `main` at `d5e3254` they do not differ. This was checked with `git diff --stat` for this report.

| Port | Draw level: runs, mismatches | Replay: streams, mismatches | RNG check (`summary` as recorded) | Verdict | Evidence file (`experiments/harness/evidence/`) | Platform (source) |
|---|---|---|---|---|---|---|
| `python-ref` | 44,000, 0 | 132, 0 | "rng-vectors.json: regenerates byte-identically" | PASS | `cda_v15_port_python-ref_2026-10-13.json` | not recorded |
| `c` | 44,000, 0 | 132, 0 | "PASS" (exit 0); README: cases 14/14, ops 586/586, patterns 3/3 | PASS | `cda_v15_port_c_2026-10-13.json` | macOS arm64, Apple clang 17.0.0 (README) |
| `cpp` | 44,000, 0 | 132, 0 | "rng-vectors: cases 14/14, ops 448/448, patterns 3/3 (pattern steps 102/102; 724 checks, 0 mismatches): PASS" | PASS | `cda_v15_port_cpp_2026-10-13.json` | arm64 macOS, Apple clang 17 (README) |
| `rust` | 44,000, 0 | 132, 0 | "rng-vectors: cases 14/14, ops 448/448, patterns 3/3, steps 102/102: PASS" | PASS | `cda_v15_port_rust_2026-10-13.json` | not recorded |
| `wasm` | 44,000, 0 | 132, 0 | "rng-vectors: cases 14/14, ops 448/448, patterns 3/3, steps 102/102: PASS" | PASS | `cda_v15_port_wasm_2026-10-13.json` | wasmtime 36 (README); host not recorded |
| `julia` | 44,000, 0 | 132, 0 | "cases 14/14, ops 550/550, patterns 3/3" | PASS | `cda_v15_port_julia_2026-10-13.json` | Julia 1.12, "this machine" (README) |
| `endojs` (`--no-ses`) | 44,000, 0 | 132, 0 | "PASS: cases 14/14, ops 448/448, patterns 3/3 (724 checks)" | PASS | `cda_v15_port_endojs_2026-10-13.json` | node v23.7.0 (README) |
| `endojs` (`--ses`) | 44,000, 0 (README) | 132, 0 (README) | not recorded | not in an evidence file | none; `ports/endojs/cda_v15/README.md`, "SES status" | `ses` 1.15.0 (README) |

**Reading the table.** For each port, all 44,000 control runs gave the recorded `trace_sha` and event count from
`(world, arm, Q, seed, grid_step)` alone, and all 132 saved streams gave their canonical hash. By spec §10, each port
therefore meets **level 2 (draw level) for control arms**, which implies level 1 for them. No port claims either level
for the LLM arms. The C++ port refuses an LLM arm with `ERROR unknown or non-control arm`, and the other READMEs state
that the LLM seam is not implemented.

**Fast CI runs.** The `@security` log records that all seven ports passed "the full record and rng vectors on this
branch and on ubuntu CI (run 38335400466 and the conformance run)" (`references/security-decisions.log.csv`, row
dated `2026-10-13T02:15:29Z`). It also records that #113 was merged at head `9660c8c`, a "log-only change since the head where
all 7 ports passed conformance on ubuntu" (row dated `2026-10-13T03:01:04Z`): the ports passed on the preceding head,
and `9660c8c` changed only the log. The log does not say which workflow run 38335400466
belongs to. On a pull request, the workflow runs the fast subset (Section 3.3), so this report claims only the fast
subset for the Linux runs. No nightly full-record run on Linux is cited here, because none is recorded in a committed
evidence file.

### 5.2 The Python framework and driver against the same record

These are the checks behind the ports' reference: Experiment 1's own code, and baseAgent's packaged market.

| Candidate | Draw level | Replay | Verdict | Evidence |
|---|---|---|---|---|
| `v0.1.0` (`281a8de`) with Experiment 1's v15 science files (the replay oracle, T0-3) | 44,000 runs, 0 mismatches | 132 streams, 0 mismatches | PASS | `exp1_replay_oracle_2026-10-12.json` |
| `baseagent.markets.cda` v15 (`models.cda.v15`, institution `kevin_cda`; T2-1 to T2-3) | 44,000, 0 | 132, 0 | PASS | `cda_v15_conformance_2026-10-12.json` |
| Experiment 1's 0.2 driver `sim/ac_sim02.py` through the oracle (T3-1) | 44,000, 0 | 132, 0 | PASS | `t31_driver_acceptance_2026-10-12.json` (`oracle`) |

The same T3-1 file's `scripted` section compares journals from scripted backends (no model is called). It covers
15 journals, across three LLM arm labels and five scenarios. The journals were made by `ac_sim.py` at `v0.1.0` and by
`ac_sim02`, and were compared after removing `wall`, `latency_ms` and the `start` event's code identity. Result:
every journal identical, `prompts.byte_identical: true` over 1,756 distinct prompt texts, and verdict PASS. These are
fixtures that exercise the decision seam and the journal format. They contain no model output and no LLM-arm result.
They have not been run through any port.

### 5.3 Mutation checks

Single deliberate changes were made to the Python candidates. Each was caught.

- **The replay oracle** (`exp1_replay_oracle_2026-10-12.json`, `--per-cell 3 --replay`):
  - activation order reversed: draw level 132/132, replay 132/132 mismatched;
  - ZIP's upward adjustment scaled by 0.999: 54/132 and 54/132;
  - the menu choice mirrored: draw level 78/132, replay 0/132. Replay serves recorded decisions, so a change to a
    decision draw shows at draw level only.
  - A change off Experiment 1's path (`models/zi_traders.py:209`) gave 0/132. It was expected to, as an equivalent
    mutant.
- **The packaged market** (`cda_v15_conformance_2026-10-12.json`):
  - GD tie margin changed: draw 21/132, replay 21/132;
  - the quiet stop without its empty-book condition: draw 75/132, replay 77/132;
  - ZIP `down()` with `cr` and `ca` swapped: draw 18/132, replay 18/132.

The rng spec records five further mutations of the reference generator, each caught (spec §8). The port evidence
files record no mutation check of the port checker itself (Section 7).

## 6. Known differences

**1. Generator-check operation counts differ between ports.** The ports report 448, 550 and 586 "ops" against the
same vector file. These are counting conventions, not different results. The arithmetic below is reconstructed for
this report from `docs/specs/rng/rng-vectors.json` and the two checkers; the README files do not state it.

- **448:** the 14 cases' operations.
- **550:** Julia's `rng_check.jl` adds the 102 pattern steps to the 448 case operations: 448 + 102.
- **586:** C's `check_rng_vectors.py` counts each of the 18 substream steps as three float checks, one for each of its
  three `random()` draws: 448 + 102 + 18 × 2.

All three conventions pass every case and every pattern. In addition, the C and Endo.js READMEs report fuzz checks
of their float `repr` against CPython:

- C: 199,976 doubles, 0 mismatches;
- Endo.js: matched on 199,996 doubles.

Neither fuzz check is in an evidence file.

**2. The Python interpreter changes three run-level measures in the last bits.** This finding comes from Experiment
1's draft amendment (`Projects/AgenticCapital/experiment1/spec/AMENDMENT-T5-1-0.2.0-draft.md`, §3.2), on evaluation
seeds 100001 to 100010:

- Three run-level float measures (`take_null`, `rms_err`, `rmsd_band`) differ under Python 3.12 or later "in the last
  bits: at most 4.0e-16 relative".
- The events, decisions, trades and trace hashes are the same under every interpreter tested.
- Under 3.12.7, 123 of 440 run rows differ in a float measure, and 8 of 44 cell summaries are equal. Under 3.11.15,
  440 of 440 rows and 44 of 44 summaries are equal.
- The 0.1 record's measures are reproduced bit for bit by 3.9.6 and 3.11.15, and not by 3.12.7, 3.13.12 or 3.14.6.

The amendment attributes the difference to built-in `sum()` over floats becoming compensated (Neumaier) summation in
Python 3.12. The 3.12 release notes record that change: "`sum()` now uses Neumaier summation to improve
accuracy and commutativity when summing floats or mixed ints and floats" (Python Software Foundation 2023,
gh-100425). Decision D33 pins the final
runs to "exactly Python 3.11.15", checked by the paid gate.

This difference does not touch the port results in Section 5. Those results compare event streams, which are
interpreter-independent: the port harness ran under Python 3.14.6, and the record's hashes still matched. But the
ports do not compute the run-level measures, so nothing here shows that a port would reproduce them (Section 7).

**3. Float text.** No port relies on its language's default float printing. Each re-lays out the shortest
round-trip digits in Python's `repr` notation:

- C: correctly rounded `%.*e` at increasing precision until the value round-trips;
- C++: `std::to_chars`;
- Rust: `{:e}`;
- Julia: its shortest digits;
- Endo.js: `toExponential()`.

The C port relies on the C library's correctly rounded conversions (`ports/c/cda_v15/README.md`).

**4. SES and plain Node.** The Endo.js README states that outputs are byte-identical with and without SES, and gives
a full in-session `--ses` run: "All 44,000 runs and 132 streams passed, with 0 mismatches". That run has no committed
evidence file, and CI runs `--no-ses` only.

## 7. Threats to validity, and what the checks do not show

- **One machine, one commit, and platform not recorded in the evidence.** The seven full-record evidence files come
  from one session at one commit. The evidence schema records the harness Python version but no operating system,
  CPU or compiler. Platform details above come from the port READMEs, and the Rust toolchain used locally is not
  recorded. On Linux, only fast-subset runs are documented (Section 5.1). A full-record nightly run with a committed
  report would close this gap.
- **The ports are not independent replications.** They were written against the specification and checked, during
  development, against the Python reference (the C, C++, Rust and Julia ports keep stream-dump or stream-diff tools for that). Their agreement shows that
  the specification and the reference determine the event stream exactly. It is not the independent re-implementation
  from published descriptions that the replication literature recommends (Edmonds and Hales 2003; Wilensky and Rand
  2007). The specification itself is draft v1. Its normative source is the driver's code, and Kevin's review of its
  open points (spec §12: GD ties, settlement, parameter provenance) is pending (D26).
- **Agreement with the record is not agreement with the literature.** Several points are unsettled:
  - The configuration marks ZIP's published parameters and GD's source "[verify]" (spec §12, item 3).
  - `Projects/AgenticCapital/references/bibliography.bib` holds the ZIP technical report as unverified. For this
    report its number, title, authors and date were checked against HP Labs' own report page (archived), which
    also says the report introduces ZIP traders (`references.bib` in this folder). The report's body was not
    read, so ZIP's published parameters are still unchecked against it.
  - That bibliography's GD entry declares a deviation from the source: beliefs are evaluated on grid points, not on a
    cubic spline.

  Conformance shows that every port reproduces Experiment 1's strategies. It does not show that those strategies
  reproduce the published ones.
- **Coverage is the record's coverage.** The checks cover:
  - the 44 recorded parameterizations, which are three worlds by seven arms with `Q` none or 5 at grid step 5
    (42 parameterizations), plus grid step 1 for two lopsided, uncapped parameterizations (GD and ZI-C);
  - seeds 100001 to 101000.

  Other parameter values are covered by the ports' code but not by a check.
- **Hashes compare streams, not measures.** The run-level measures (efficiency, prices, dispersion and the rest) are
  computed by Experiment 1's Python analysis from the stream or the run, and the ports do not compute them. The
  interpreter finding in Section 6 shows that bitwise agreement of measures depends on the interpreter, even when the
  streams agree.
- **The "replay" level is shown only for control arms.** No port implements the LLM decision seam (spec §9), decision
  serving from a recorded `llm` field, or a client for the shared LLM gateway (plan item T4-9; the gateway itself is
  Python, `serve/llm_gateway.py`). The scripted-fixture equivalence (Section 5.2) is shown for the Python driver only.
  The statistical level (spec §10, level 3) is not yet specified.
- **The port checker is not mutation-checked.** The Python candidates were mutation-checked (Section 5.3), and the
  rng reference was too. No committed evidence shows that `cda_v15_port_conformance.py` reports MISMATCH for a
  deliberately broken port.
- **Confinement is not shown here.** The Wasm module's authority and the Endo.js port's SES mode are described by
  their READMEs. This report makes no confinement claim: a matching event stream says nothing about what a module
  could reach.
- **Exposure.** Under D9, the inputs here are limited to the control record
  (`results/controls_v15_runs.jsonl.gz`) and the saved control streams (`results/events_v15/`). No pilot, screen,
  final-run or LLM-arm record was read for this report.

## 8. The LLM arms

*Placeholder.* The LLM-arm conformance results are added after John Schuler and Kevin Vallier release the results
(plan item T5-2, decision D9).

This section will report, for each released LLM-arm run, whether each port replays it (spec §10, level 1), once the
ports implement decision serving. It will also report the statistical level, once that level is specified. Until
then, this report contains no LLM-arm result of any kind.

## 9. How to reproduce

Run everything from the repository root, offline. The control record
`Projects/AgenticCapital/experiment1/results/controls_v15_runs.jsonl.gz` and the saved streams under `results/events_v15/`
must be present; the checker verifies the record's SHA-256 against `vectors.json` before it runs.

```bash
# The pinned inputs regenerate (no simulation is run)
python3 docs/specs/cda-v15-vectors/make_vectors.py --check
python3 docs/specs/rng/make_rng_vectors.py --check

# One port: build, generator vectors, all 44,000 runs and 132 streams
python3 experiments/harness/cda_v15_port_conformance.py --port <python-ref|c|cpp|rust|wasm|julia|endojs> \
    --build --rng [--report <scratch>/report.json]
# A fast subset (as on pull requests): --per-cell 1 --shards 2

# Individual generator checks (the rng_check entries of conformance/ports.json)
python3 ports/c/cda_v15/check_rng_vectors.py
julia --startup-file=no ports/julia/cda_v15/rng_check.jl
node ports/endojs/cda_v15/check_rng_vectors.mjs

# Endo.js under SES (needs a pinned ses package at an absolute path)
BASEAGENT_SES=/abs/path/to/node_modules/ses node ports/endojs/cda_v15/batch.mjs --ses

# The Python market and the 0.1 replay oracle
python3 experiments/harness/cda_v15_conformance.py --report <scratch>/report.json
python3 experiments/harness/exp1_replay_oracle.py --workdir <scratch> --all --replay --report <scratch>/report.json
```

Toolchains:

- **Port builds:** see Section 4.
- **CI pins:** Python 3.12, Rust 1.98.0, wasmtime 36.0.20 (36.0.16 when this report's results were made; moved
  2026-11-19), Julia 1.12.7 and Node 24.21.0
  (`.github/workflows/conformance.yml`).
- **Run-level measures:** to reproduce the record's measures bit for bit, rather than its streams, use Python 3.11.15
  (D33).

The tag for the released framework is `v0.2.1` (commit `c420114`, decision D32; Caton 2026b).

## Repository sources

- Specification: `docs/specs/cda-v15.spec.md`; vectors `docs/specs/cda-v15-vectors/vectors.json`.
- Generator: `docs/specs/rng-cpython-mt19937.spec.md`; vectors `docs/specs/rng/rng-vectors.json`.
- Protocol and registry: `conformance/PROTOCOL.md`, `conformance/ports.json`; CI `.github/workflows/conformance.yml`.
- Checkers: `experiments/harness/cda_v15_port_conformance.py`, `experiments/harness/cda_v15_conformance.py`.
- Evidence (`experiments/harness/evidence/`):
  - the seven port files: `cda_v15_port_{python-ref,c,cpp,rust,wasm,julia,endojs}_2026-10-13.json`;
  - `cda_v15_conformance_2026-10-12.json`;
  - `exp1_replay_oracle_2026-10-12.json`;
  - `t31_driver_acceptance_2026-10-12.json`.
- Port READMEs: `ports/{c,cpp,rust,julia,endojs}/cda_v15/README.md`.
- Decisions: `Projects/AgenticCapital/integration/baseagent-integration-plan-2026-10-12/data/decisions.json` (D5, D6,
  D9 to D12, D21 to D23, D32, D33).
- Interpreter finding: `Projects/AgenticCapital/experiment1/spec/AMENDMENT-T5-1-0.2.0-draft.md`, §3.2.
- Release notes: `CHANGELOG.md`, [0.2.0] and [0.2.1].
- Security log: `references/security-decisions.log.csv`.

## References

The citation keys and their bibliographies are given in brackets.

Agoric/endojs. n.d. "SES Guide: lockdown, harden, Compartment (Hardened JavaScript)." endojs/endo. https://github.com/endojs/endo/blob/master/packages/ses/docs/guide.md. [`EndoSESGuide`, `Projects/CapabilityArchitecture/references/bibliography.bib`]

Caton, James. 2026a. *baseAgent*. Software, private repository. https://github.com/jlcatonjr/baseAgent. Version 0.1.0, commit `281a8de`. [`Caton2026baseAgent`, `Projects/AgenticCapital/references/bibliography.bib`]

Caton, James. 2026b. *baseAgent*. Version 0.2.1. Software, private repository (no public URL). Tag `v0.2.1`, commit `c420114626a2a96b83f2cbfa86d0888399293243`. [`Caton2026baseAgentV021`, `references.bib` in this folder]

Cliff, Dave, and Janet Bruten. 1997. "Minimal-Intelligence Agents for Bargaining Behaviors in Market-Based Environments." Technical Report HPL-97-91. Hewlett-Packard Laboratories, 11 August 1997. https://www.hpl.hp.com/techreports/97/HPL-97-91.html (read from the Internet Archive's captures; accessed 2026-10-13). [`CliffBruten1997HPL9791`, `references.bib` in this folder]

Edmonds, Bruce, and David Hales. 2003. "Replication, Replication and Replication: Some Hard Lessons from Model Alignment." *Journal of Artificial Societies and Social Simulation* 6 (4): 11. https://www.jasss.org/6/4/11.html. [`EdmondsHales2003`, `Projects/ABMBestPracticesAudit/references/bibliography.bib`]

Gjerstad, Steven, and John Dickhaut. 1998. "Price Formation in Double Auctions." *Games and Economic Behavior* 22 (1): 1–29. https://doi.org/10.1006/game.1997.0576. [`GjerstadDickhaut1998`, `Projects/AgenticCapital/references/bibliography.bib`]

Gode, Dhananjay K., and Shyam Sunder. 1993. "Allocative Efficiency of Markets with Zero-Intelligence Traders: Market as a Partial Substitute for Individual Rationality." *Journal of Political Economy* 101 (1): 119–137. https://doi.org/10.1086/261868. [`GodeSunder1993`, `Projects/AgenticCapital/references/bibliography.bib`]

Matsumoto, Makoto, and Takuji Nishimura. 1998. "Mersenne Twister: A 623-Dimensionally Equidistributed Uniform Pseudo-Random Number Generator." *ACM Transactions on Modeling and Computer Simulation* 8 (1): 3–30. https://doi.org/10.1145/272991.272995. [`MatsumotoNishimura1998`, `Projects/ABMBestPracticesAudit/references/bibliography.bib`]

Python Software Foundation. 2023. "What's New In Python 3.12: Other Language Changes." Python 3 documentation. https://docs.python.org/3/whatsnew/3.12.html (accessed 2026-10-13). See also CPython issue gh-100425, https://github.com/python/cpython/issues/100425. [`Python312WhatsNewSum`, `references.bib` in this folder]

Python Software Foundation. 2026. *CPython* 3.11.15: `Modules/_randommodule.c` and `Lib/random.py`. Tag `v3.11.15`, commit `2340a037f7450e70fccfe411e6531afb4d57a312`. https://github.com/python/cpython/tree/v3.11.15 (accessed 2026-10-13). [`CPython311Random`, `references.bib` in this folder]

WebAssembly WASI. n.d. "WASI Design Principles and Capabilities." GitHub. https://github.com/WebAssembly/WASI/blob/main/docs/DesignPrinciples.md. [`WASIDesignPrinciples`, `Projects/CapabilityArchitecture/references/bibliography.bib`]

WG14 (ISO/IEC JTC1/SC22/WG14). 2024. *N3220: Working Draft, ISO/IEC 9899 (C2y)*. Edited by JeanHeyd Meneide and Freek Wiedijk. Working draft, not the published standard. https://www.open-std.org/jtc1/sc22/wg14/www/docs/n3220.pdf (accessed 2026-10-13). [`WG14N3220`, `references.bib` in this folder]

WG21 (ISO/IEC JTC1/SC22/WG21). 2023. *N4950: Working Draft, Standard for Programming Language C++*. Edited by Thomas Köppe. Working draft, not the published standard. https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2023/n4950.pdf (accessed 2026-10-13). [`WG21N4950`, `references.bib` in this folder]

Wilensky, Uri, and William Rand. 2007. "Making Models Match: Replicating an Agent-Based Model." *Journal of Artificial Societies and Social Simulation* 10 (4): 2. https://www.jasss.org/10/4/2.html. [`WilenskyRand2007Match`, `Projects/ABMBestPracticesAudit/references/bibliography.bib`]
