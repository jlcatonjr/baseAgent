# Article Outline: A Multi-Language, Capability-Secured, Formally-Grounded, Agent-Harness Implementation of the Axtell Firm-Formation Model

**Status.** Planning deliverable. Section skeleton with explicit placement of the model results
(`agent-docs/results/axtell-emergent-findings.md`) and the Lean semantic-contract map
(`agent-docs/lean-informalization-axtell.md`, cited as Schuler 2026). Citations Chicago author-date;
only keys verified in `references/bibliography.bib` are used.

---

## Thesis statement

*Axtell's model of endogenous firm formation (Axtell 1999) is a durable benchmark for generative,
non-equilibrium economics, yet its reference implementations have been single-language, informally
specified, and without a machine-checked core. We present the first implementation that is
simultaneously (i) multi-language — a Python oracle cross-validated pathwise against ENDO.js, C, and
Rust ports; (ii) object-capability-secured under the principle of least authority (POLA); (iii)
formally grounded — a Lean 4 development that machine-checks the continuous best-response and
fixed-group-Nash layer and proves exact semantic recovery of the baseline; and (iv)
agent-harness-oriented — a capability-flag scaffold in which the original Axtell dynamics are
recovered exactly when all extensions are off. The implementation reproduces Axtell's headline
right-skewed firm-size distribution and free-riding decline of large firms, and we report honestly
that the bare continuous baseline does not reproduce the Stanley/Amaral size–variance growth-scaling
law (Stanley et al. 1996; Amaral et al. 1997), which we frame as the model's next open problem. The
contribution is a discipline for reproducible, verifiable agent-based economics, not merely another
simulation.*

## Positioning as a contribution

The article is framed as a *methodological and infrastructural* contribution to agent-based
computational economics (Tesfatsion 2006; Arthur 1999), in the same conversation as recent
ABM-methodology work that benchmarks on the Axtell firm model (Quera-Bofarull et al. 2025) but
distinct in kind: the novelty is an implementation discipline (multi-language cross-validation +
capability security + machine-checked foundations + provable baseline recovery), not a new estimation
technique. Each empirical and formal claim is stated with its honesty caveat, and the growth-rate
negative result is presented as a forward-referenced research frontier rather than a defect.

---

## Section-by-section skeleton

### 1. Introduction
- The generative program and why the Axtell firm model is a canonical instance (Epstein and Axtell
  1996; Axtell 1999).
- The reproducibility/verifiability problem in ABM: single-language implementations, informal specs,
  unaudited capability surface.
- Thesis and the four properties (multi-language, POLA-secured, formally grounded, harness-oriented).
- Explicit provenance note: Axtell (1999) is a Santa Fe Institute / Brookings CSED working paper; no
  peer-reviewed journal publication is verified — stated up front, not glossed.

### 2. The Axtell firm model
- Primitives from the SPEC files (`agent-docs/schuler-source/SPEC.md`, `SPEC_ADDENDUM_AXTELL.md`):
  heterogeneous `θ_i ∼ U[0,1]`, continuous effort `e_i ∈ [0,1]`, production `O(E) = aE + bE^β`
  (base `a = b = 1`, `β = 2`), equal sharing `O(E)/N`, Cobb-Douglas utility, local candidate set
  (current firm ∪ `ν = 2` neighbors' firms ∪ singleton startup), asynchronous random activation.
- The core tension: local increasing returns vs. equal sharing → free-riding → decline of large firms.
- Axtell's stated results: heavy-tailed size distribution, unstable Nash effort equilibria, stationary
  aggregates over perpetual churn (Axtell 1999); empirical Zipf anchor (Axtell 2001).

### 3. Related work and positioning
- Condensed from `01-literature-review.md`. Firm-size/growth distributions (Simon 1955; Ijiri and
  Simon 1977; Sutton 1997; Stanley et al. 1996; Amaral et al. 1997; Buldyrev et al. 1997; Bottazzi and
  Secchi 2006; Gabaix 1999, 2009, 2011; Eeckhout 2004). Successors and benchmark use (Delli Gatti et
  al. 2005, 2006; Dosi, Fagiolo, and Roventini 2010; Quera-Bofarull et al. 2025; Jaraiz 2025 with
  caveat). Ends by stating the gap.

### 4. Implementation architecture
- **4.1 Multi-language design.** Python oracle as reference semantics; ENDO.js, C, Rust ports
  validated pathwise against it (Plan B M7 in the results doc).
- **4.2 Object-capability security (POLA).** How least-authority is enforced across the agent harness;
  each capability is an explicit, revocable authority rather than ambient access.
- **4.3 The capability-flag harness.** The ten-flag configuration; baseline sets all nine extension
  flags off; extension operators are inert identities upstream, so the extended transition equals the
  baseline transition.

### 5. Formal foundations (Lean) — the semantic-contract map
> **Placement of the Lean semantic-contract map.** This section is sourced from
> `agent-docs/lean-informalization-axtell.md` (Schuler 2026). It presents a table mapping each prose
> guarantee to its named, kernel-checked Lean declaration (`[Lean: name]`), and states the binding
> scope caveat once: the proofs constrain the *continuous, deterministic best-response* layer only;
> the stochastic simulation is not machine-checked.

| Guarantee (prose) | Lean declaration | Foundation / honesty caveat |
|---|---|---|
| Best response exists on `[0,1]` | `exists_best_response` | Extreme-value theorem; existence only, no formula |
| Linear closed-form best response is global & unique | `linearBestResponseCandidate_isBestResponse`, `_unique` | `b = 0`, `a > 0`; weighted AM–GM |
| Linear fixed-group Nash exists/converges/unique | `exists_linearFixedGroupNash_of_contraction`, `tendsto_…`, `existsUnique_…` | Banach; **conditional on contraction bound `K·(N−1) < 1`** |
| Symmetric closed-form profile is a Nash | `symmetricLinearProfile_is_nash` | Direct fixed-point; no contraction hypothesis |
| Nonlinear (`β = 2`) best response exists & unique | `existsUnique_bestResponse_beta_two_*` | First-order-score analysis |
| Nonlinear fixed-group Nash exists | `exists_nonlinearFixedGroupNash_of_cubeFixedPointPrinciple` | **Conditional on an assumed Brouwer principle** (`FeasibleCubeFixedPointPrinciple`), not discharged from Mathlib |
| Large-group equilibrium is unstable (free-riding) | `homogeneousLinearResponse_unstable`, `heterogeneous…_of_threshold` | Eigenvalues of a **synchronous** best-response Jacobian; not the sequential stochastic ABM |
| One simulation step preserves validity | `transition_preserves_validity` | Only proved dynamical guarantee; no limit/ergodicity theorem |
| Baseline recovered exactly when extensions off | `semantic_baseline_recovery`, `semantic_pathwise_recovery` | Config argument ignored by `transition`; matches simulation exact-pathwise recovery |

- Narrative reading of the table with the §5-of-the-review caveats: Brouwer is *assumed* for nonlinear
  existence; the linear results are unconditional up to the contraction bound (Banach is invoked); the
  instability results are about synchronous updating, not the ABM's sequential dynamics; nothing
  stochastic is formalized (Schuler 2026).

### 6. Emergent results
> **Placement of the model results.** This section reports
> `agent-docs/results/axtell-emergent-findings.md` (8 seeds × 1,000 agents × 50 periods, Python
> oracle). It carries the doc's honesty note: these are stochastic finite-population results, **not**
> the objects the Lean proofs constrain; nothing here is machine-checked.
- **6.1 Emergence and stationary structure.** From 1,000 singletons to ~378 firms; perpetual identity
  churn with stable aggregates (Axtell 1999).
- **6.2 The right-skewed size distribution (headline).** Singletons ~51%; size ≥ 10 only ~3.8%;
  approximately constant per-step ratio → heavy tail (consistent with Axtell 2001; Gabaix 2009; Simon
  1955; Ijiri and Simon 1977; Sutton 1997).
- **6.3 Free-riding as mechanism.** Mean effort ~0.31; free-rider share ~0.51; `1/N` capture drives
  the private optimum toward zero in large firms — the empirical face of the §5 instability results.
- **6.4 The honest negative result — growth-rate dispersion vs. size.** Dispersion **rises** then
  **flattens** (0.77 → ~1.2), it does **not** reproduce `σ ∝ size^{−β}` (Stanley et al. 1996; Amaral
  et al. 1997; Bottazzi and Secchi 2006). Two honest reasons (singletons near a fixed best response;
  churn dominating small-firm output changes). Framed as the model's next open problem.
- **6.5 Exact-pathwise recovery.** With any configuration of the nine feature flags the trajectory is
  identical to baseline — the simulation counterpart of the Lean semantic-recovery theorems (§5).

### 7. Discussion
- What the four properties buy: reproducibility (multi-language cross-validation), a auditable trust
  boundary (POLA), a verified analytical core (Lean), and provable baseline fidelity of the harness.
- Relation to ABM-methodology benchmarking on the Axtell model (Quera-Bofarull et al. 2025) and to
  granular-fluctuations stakes (Gabaix 2011).
- **Forward reference to the empirical frontier (§6.4):** which minimal extension — larger
  populations, alternative compensation, or a different growth measure — recovers the Stanley
  size–variance scaling; posed as future work, not claimed.

### 8. Conclusion
- Restatement of the gap and the contribution: the first Axtell implementation that is at once
  multi-language, POLA-secured, formally grounded, and harness-oriented; honest about what is proved
  (continuous baseline) and what is not (stochastic dynamics; nonlinear existence conditional on
  assumed Brouwer).

### Appendices (optional)
- A. Full Lean declaration inventory and `#print axioms` verification status (route to
  `@technical-validator`).
- B. Reproduction commands and seed metadata from the results doc.
- C. Cross-language test-vector fixtures (SPEC §16).

---

## Notes on integrity for drafting
- Never describe Axtell (1999) as a journal article; keep the "publication not verified" caveat.
- Keep the Lean scope caveat (continuous baseline only; conditional Brouwer; synchronous-vs-sequential)
  attached wherever §5's map is invoked.
- Present §6.4 as a reported result, not a fixed defect; forward-reference §3.2's empirical literature.
