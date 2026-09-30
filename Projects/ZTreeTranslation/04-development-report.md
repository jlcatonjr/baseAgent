# 04 — Development report: z-Tree agent documentation and translation expertise

> **Target reader:** the repository operator and the agent team, deciding whether this work can be
> relied on and what remains to do. Dated 2026-09-29. Plan: `tmp/by-week/2026-W40/ztree-expert-agent.plan.md`
> (steps CSV alongside, all rows done).

## 1. Request and outcome

**Request.** Review the z-Tree 4.1 manual and prepare agent documentation for working with z-Tree and
for translating z-Tree models into the repository's languages (C, C++, Rust, Python, Julia, JS,
Endo.js/SES). Audit and revise each document, then report.

**Outcome.**

- **A new bespoke agent, `@ztree-expert`.** It follows the same pattern as `@wasm-wat-expert`: a Claude
  persona, a copilot persona, an authoritative contract, and a registration in `.claude/CLAUDE.md`. It
  stands on three reference documents and a set of runnable examples.
- **Audit and revision.** Every document went through three independent audits (technical accuracy,
  quality, adversarial) and a close-out consistency audit. Every HIGH and MEDIUM finding was either
  fixed or rejected with evidence.
- **Examples.** The examples run and agree across the five targets that could be built on Linux.
  On the operator's arm64 Mac (2026-09-29) the two remaining targets were also completed: **Julia**
  (1.12.7) and the **SES-hardened Endo** run (`pg-ses.mjs`, `ses=true`) — all seven targets are now
  byte-identical on Replay (§5.1, §7 checklist).

## 2. What was built

| Artifact | Role |
|---|---|
| `01-ztree-platform-reference.md` | The manual distilled for translators. Every behavioural claim is pinned `[ZT §x.y]`. It includes an **`[UNSPECIFIED]` register (U1–U12)** of what the manual leaves open. |
| `02-translation-guide.md` | Translation modes R/I and two equivalence obligations; the concept map; subjects as POLA-endowed agents; the preservation contract; randomness and floating-point identity; the POLA mapping of z-Tree's authorities; idioms for all 7 targets; the validation ladder; the procedure and translation record. |
| `03-worked-translations.md` + `examples/` | A semantics kernel (7 manual-documented tests); the public-goods game in 6 source files covering 7 targets; the contracts-table double auction in Python; and `run_all.sh`. |
| `agent-docs/ztree-expert-agent.md`, `.claude/agents/ztree-expert.md`, `.github/agents/ztree-expert.agent.md` | The agent contract and personas. The invariant core is shared verbatim, and the persona bodies are identical. |
| `05-mac-handoff-plan.md` | Audited plan (P0–P6) for finishing the open items on the operator's Mac |
| `references/bibliography.bib` | 3 verified keys: Fischbacher 2007 (CrossRef), the manual (primary source), and Gode and Sunder 1993 (reused). |
| `.claude/CLAUDE.md` registration | Added only to the USER-EDITABLE Project-Specific Rules. `brief.json` and the AGENTTEAMS fences are untouched. |

## 3. Method

1. **Source review.** The manual PDF (230 pages) was downloaded, converted to text, and **read in
   full**: tutorial chapters 1–6 and reference chapters 7–12. Where the manual is silent or
   inconsistent, the docs say so. Examples: the RNG, `mod` sign, `&`/`|` precedence, the export
   grammar, and two conflicting `gettime()` origins.
2. **Repository grounding.** A survey of every port's Agent, Model, RNG, capability, and trace APIs,
   plus the ZI and CDA markets. Identifiers cited in the guide were then spot-checked directly,
   because the survey's Python line numbers turned out to be unreliable.
3. **Retrieval and provenance.** The toolchain was verified in the active interpreter (researchteam
   0.2.0, agentteams 1.0.0rc7). The memory index was queried first and showed no prior z-Tree work.
   Citations were verified against CrossRef and entered through `@reference-manager`.
4. **Executable grounding.** Every idiom the guide prescribes was implemented and run wherever a
   toolchain existed. This turned claims into observations.

## 4. Audit and revision record

| Audit | Findings | Verdict / effect |
|---|---|---|
| `@technical-validator` | 23 (3 HIGH, 12 MED, 8 LOW); ~80 manual pins checked, ~71 confirmed | fixed: button-program scope chain (§9.2.2), auction-stage button default, "auction stages" wording, the rounding tie rule being *inferred*, `pow` behaviour per language, `request_value`'s integer-only guarantee, `ObservedMarket` inheritance, provenance of quoted numbers |
| `@quality-auditor` | 34 (3 HIGH, 15 MED, 16 LOW) | fixed: a missing file listed in the README, helper claims ahead of the code, U10 stated as fact, broken cross-references, count inconsistencies, a missing `@wasm-wat-expert` handoff, persona/contract drift |
| `@adversarial` | 13 challenged presuppositions; **CONDITIONAL** clearance (items 1–5, 7 required) | all six required items met; see §4.1 |
| mechanical citation audit | first run: 1 NEEDS-REVIEW (in-text citations not recognised); after conversion to Chicago author-date with reference lists: **DEFECT 0, NEEDS-REVIEW 0** | — |
| `@conflict-auditor` (Rule 8) | **CLEAN-WITH-MINOR**: 2 MED, 10 LOW/INFO | all 12 resolved (see §4.2) |

### 4.1 Substantive changes driven by the audits

- **The equivalence obligation was split into two necessary checks.** Computational replay must drive
  the scheduler (entry and event order, timeouts) for any non-barrier stage. Information-set
  equivalence is audited separately, because a Replay policy ignores its views. Neither check is
  claimed to be sufficient.
- **The information set is no longer simply "the screen".** The screens now *bound* it, with values
  exposed as displayed. Recall, common-knowledge instructions, and timing channels are recorded
  decisions.
- **Rules for LLM-augmented subjects:**
  - designations (whom to punish, which partner to choose) are view-minted refs;
  - other subjects' text is untrusted content in prompts;
  - the prompt provider is named as a data recipient;
  - the fail-closed fallback rate is a required study output.
- **POLA claims are scoped per port.** Rust enforces by construction, Endo only under SES, and Python,
  C, and Julia by discipline, where a handle can still reach the model.
- **Floating-point identity is now scoped *and tested*.** Every port prints the exact IEEE-754 bit
  pattern of its checksum (`checksum_bits`). The conditions are stated: binary64 on SSE2, no FMA
  contraction, no fast-math, the same operation order.
- **The code was brought up to the docs, not the reverse.** Every port now defines and self-tests
  `zt_rounddown` and `zt_mod`. C and C++ build under `-Werror`. Julia's checksum sums in explicit order.
- **The double auction's departures are listed explicitly.** These are the stop rules (quiescence and
  the AuctionStop trigger are translation choices), one-sided views, no withdraw button, and the
  policy-coupled stop rule. Its equivalence is declared undischarged. (The former raw-index-refs
  departure was closed in P5, 2026-09-29: `da.py` now mints per-view opaque refs and re-checks
  membership on `accept`; see `03` §3.2 (departure removed) and §3.4 (view-minted refs).)

### 4.2 Findings rejected with evidence

| Finding | Why it was rejected |
|---|---|
| TV-22: "`marginalcosts` is not in the §3.6.12 text" | The manual's §3.6.12 code contains `marginalcosts.new { … }` (manual text, "How can sellers offer different units…"). The name was kept, and the sentence now says "a cost table like the manual's `marginalcosts` example". |
| TV-14: "`same(Period)` is not in §3.2.8" | The statement is the page footnote attached to §3.2.8 ("If you want to restrict the program to the current period, you have to add the condition same(Period)"). The pin is now worded "footnote to [ZT §3.2.8]". |

The conflict auditor asked for an entry in `.github/agents/references/conflict-log.csv`. That file has
never existed in git, and the directory holds generated agent infrastructure, so it was **not**
hand-created. This section is the record instead.

## 5. Verification evidence (observed 2026-09-29)

`bash Projects/ZTreeTranslation/examples/run_all.sh` exits 0. The run shows:

- **Semantics kernel: 7/7** of the manual's documented behaviours reproduced. These include the scope
  table, the record-by-record trap, the guessing-game trap, the array clamp, `find` first-from-top, the
  `for` end value, and the rounding examples.
- **Public-goods Replay.** Python, C, C++, Rust, and JS produce identical 11-line output, with an
  identical `checksum_bits=0x40a06c6666666666`. The values also match an independent closed-form
  computation of the manual's profit formula.
- **Double auction (seed 42, 25 periods).** Mean efficiency 0.9756, and conservation invariants hold in
  every period.

Toolchains (original Linux x86-64 authoring session): Python 3.11.7, gcc/g++ 15.2.0, rustc 1.98.0,
Node 22.22.1. Not available in that session: Julia, clang, and SES — all three completed later on
arm64 macOS (§5.1; Julia 1.12.7 and the SES-hardened Endo run both `IDENTICAL`).

### 5.1 arm64 macOS parity (P1a/P1b, observed 2026-09-29)

On the operator's Apple-Silicon Mac (Apple clang 17.0.0, rustc 1.98.0, Node 23.7.0, Julia 1.12.7,
CPython 3.12.7 in `.venv`), the public-goods Replay is **NOT IDENTICAL against the Python reference**:
the Python reference prints `checksum_bits=0x40a06c6666666667`, while C, C++, Rust, JS (`ses=false`),
and Julia all print `0x40a06c6666666666` (the five agree with each other and with the Linux value
above). Per-cell IEEE-754 bit dumps (throwaway harnesses; committed `pg.*` unchanged) localize the
divergence exactly:

- **All eight per-subject `TotalProfit` values, and every left-fold intermediate, are bit-identical
  across ports.** The per-period arithmetic — `(20 − C) + (1.6·SumC)/N` and `TotalProfit += Profit` —
  has no divergence. FMA, rounding mode, x87, libm, and codegen are all ruled out by the bits.
- **The sole diverging operation is the final 8-element checksum reduction, and the cause is
  algorithmic, not floating-point-environmental.** CPython 3.12's built-in `sum()` uses Neumaier
  compensated summation (introduced in CPython 3.12; confirmed by the probe
  `sum([1.0,1e100,1.0,-1e100]) == 2.0`), returning the correctly-rounded total `…67`
  (= `math.fsum`); every other port does a plain sequential left-fold, returning `…66` (one ULP low).
  The exact real sum of the eight binary64 values is `2102.2000000000003` → correctly-rounded
  `0x40a06c6666666667`.
- **The change is Python-version-driven, not architecture-driven.** The Linux reference ran Python
  3.11.7 (plain-fold `sum()` → `…66`, matching the ports). It reproduces on any CPython ≥ 3.12 and
  would not appear on arm64 under CPython ≤ 3.11.
- **P1b contraction check** (arm64, Apple clang): `a*b+c` for `a=b=1+2⁻²⁷`, `c=−(1+2⁻²⁶)` gives
  `0x3c90000000000000` under `-ffp-contract=on` and `0x0` under `-ffp-contract=off`; `-###` confirms
  the flag reaches the frontend. The flag works; the checksum divergence is unrelated to it.

The `run_all.sh` comparison was **not** loosened. Full bit patterns and commands: `03` §2.3.
**Resolved on this branch (2026-09-29):** `pg.py`'s two reductions were rewritten as explicit
sequential left-folds (`checksum += TotalProfit`; `mean += TotalProfit / N_SUBJECTS`, matching
`pg.c`), per guide §5's "same operation and summation order in every port". Re-running `run_all.sh`
then reports `IDENTICAL` for all five compiled/JIT ports at `0x40a06c6666666666`, restoring six-way
identity with the Linux baseline. No numeric convention changed, so §1's re-run rule is not triggered.

## 6. Limits and open items

These are stated plainly so that no one over-reads the results.

- **Nothing has been checked against a running z-Tree.** The kernel checks the manual's *documented*
  outcomes. The public-goods inputs are synthetic. The replay oracle (rung 3 of the ladder) needs an
  operator-supplied z-Tree session `.xls`, and it has **not been run**.
- **Julia is built (RESOLVED — 2026-09-29).** `pg.jl` ran under Julia 1.12.7 (arm64 macOS) on first
  execution with no fixes and reports `IDENTICAL` to the Python reference, `checksum_bits` included.
- **Endo hardened run is DONE (RESOLVED — 2026-09-29).** The launcher `examples/public_goods/pg-ses.mjs`
  imports `ses`, calls `lockdown()`, then dynamic-imports `pg.mjs`. With `ses` 1.15.0 installed
  (`npm ci --ignore-scripts`; `@security`-reviewed lockfile, PASS logged), `node pg-ses.mjs replay`
  prints `ses=true` and is byte-identical to the Python reference. Caveat: `harden` freezes the
  handles but does not confine agent *code* (that needs a Compartment; guide §6.2).
- **The double auction is Python only,** and its computational and information-set equivalence are
  undischarged.
- **Python reference's `sum()` broke six-way bit identity under CPython ≥ 3.12 (RESOLVED — 2026-09-29; §5.1).**
  The reference port summed the replay checksum and mean with the built-in `sum()`, a Neumaier
  compensated reduction on CPython 3.12+, while every other port does a plain left-fold — making the
  reference the `…67` outlier against five `…66` ports on the Mac (Python 3.12.7). Fixed by replacing
  the two `sum(…)` reductions in `pg.py` with explicit left-folds (guide §5); six-way `…66` identity
  restored and verified via `run_all.sh`.
- **Core gaps reported, not patched (by design):**
  - no agent-level, directory-confined file-write capability exists (it would need `@security`);
  - there is no sequential scheduler outside Rust;
  - the in-repo ZI market is not a z-Tree contracts log.
- **Rule 2:** `@code-hygiene` audited the examples before merge and returned PASS-WITH-FIXES. Its fixes
  (no side effects inside `assert`, explicit self-tests, a `trap`-based temp cleanup) were applied.

## 7. Operator steps

These steps are sequenced, gated, and audited in `05-mac-handoff-plan.md`, which supersedes this list
for execution.

1. **Codex TOML:** regenerate `.codex/agents` from `.github/agents` via agentteams, which yields
   `ztree-expert.toml`. It was deliberately not hand-written.
2. **Orchestrator roster:** fold the agent into the generated `@orchestrator` roster
   (`agentteams --adopt-orphans --overwrite`), subject to the same security-intel gate as the sibling
   bespoke agents. Until then, routing relies on the CLAUDE.md registration.
3. **Julia:** install it (`ports/julia/install-julia.sh`), run `pg.jl replay`, and diff against the
   11-line block in `03` §2.3.
4. **SES:** install SES, add the launcher, and confirm `ses=true`.
5. **Validation:** supply a z-Tree session file for a first replay-oracle validation.
6. **Merge:** done after this report. `@code-hygiene` returned PASS-WITH-FIXES, all its fixes were
   applied, and the work was merged into `main` (branch `agent-ztree-expert-2026-W40`).

## References

Fischbacher, Urs. 2007. "z-Tree: Zurich Toolbox for Ready-made Economic Experiments." *Experimental Economics* 10 (2): 171–178. https://doi.org/10.1007/s10683-006-9159-4.

Fischbacher, Urs, Katharine Bendrick, and Stefan Schmid. 2019. *z-Tree 4.1 Tutorial and Reference Manual*. University of Zurich, Department of Economics; Thurgau Institute of Economics at the University of Konstanz. https://www.ztree.uzh.ch/static/doc/manual_v4.pdf.
