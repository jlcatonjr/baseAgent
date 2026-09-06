# Lean ↔ port semantic-contract map (Plan C L5)

Links each key result in Schuler's Lean 4 development (`[Lean: name]`, informalized in
`lean-informalization-axtell.md`) to the port behavior it constrains and the oracle test that checks
that behavior — **and states, for each, the gap between what the kernel proves and what the ports do.**

> **Master honesty caveat (audit A5).** The Lean proofs constrain the **continuous, deterministic
> best-response structure** over ℝ. The ENDO.js / C / Rust ports and the Python oracle are
> **stochastic, finite-population** simulators; they *instantiate* the same choice rule but are **not
> verified** against the proofs. A row's "port behavior" is what the code does; the "verified?" column
> says whether the kernel result actually bears on the port (almost always: *only the shared choice
> rule, not the stochastic dynamics*). Exact on-disk declaration names/signatures are verified by the
> technical-validator pass (L4) against `schuler-source/lean/`.

| `[Lean: name]` (per informalization) | What the kernel proves (continuous) | Port behavior it corresponds to | Oracle test | Verified w.r.t. proof? |
|---|---|---|---|---|
| `exists_best_response` | A utility-maximizing effort **exists** on `[0,1]` (continuity + compactness) | `optimal_effort` always returns a value in `[0,1]` | `test_optimal_effort_corner_and_interior` | Port’s *return-in-range* aligns; existence itself is a continuous-analysis fact the finite search approximates |
| linear unique best response `max 0 (θ − (1−θ)·othersEffort)` | Closed-form **unique** global BR in the linear case `b=0` | with `b=0`, `optimal_effort` matches the closed form | (not in default suite — `b=1` base case) | Structural only; base case uses `b=1` (nonlinear) |
| linear `(1−θ)`-Lipschitz + Banach contraction (`K(n−1)<1`) | Fixed-group Nash **exists, is unique, converges** | best-response iteration converges within a fixed firm | implicit in period-to-period effort stabilization | NOT verified for the stochastic port (membership changes each event) |
| symmetric-equilibrium-is-Nash | A closed-form symmetric profile **is** a Nash equilibrium (unconditional) | interior best responses of identical-θ members coincide | — | Structural reference only |
| linear instability (`(1−θ)(n−1)>1`) | Synchronous BR map is **linearly unstable** above a threshold | large firms destabilize → effort collapse / migration | `test_free_riding_emerges`; results §3 (free-rider share ~0.51) | Qualitative match (synchronous≠asynchronous; port is asynchronous) |
| nonlinear/quadratic FOC; **unique** global BR (`β=2`) | For coworker effort `>0` and `=0`, a **unique** maximizer; zero below a participation threshold | `optimal_effort` (β=2 base case) returns the unique optimum incl. corners | `test_free_riding_incentive`; `test_optimal_effort_corner_and_interior` | The port’s per-agent choice **is** this BR (deterministic given inputs); the *dynamics* over it are unverified |
| nonlinear fixed-group Nash existence | Nash **exists** — **CONDITIONAL on an assumed Brouwer principle** (`FeasibleCubeFixedPointPrinciple` is a hypothesis, not derived) | a firm’s members settle to a mutual best response | — | ⚠ Conditional even in Lean; nothing about the port |
| `transition` / `ChoiceRule` preserve `Valid` | Each step **preserves the validity invariant** (finite-state well-formedness) | `baseline_transition`’s validity guard; `FirmRegistry` stays consistent | `test_agent_has_only_endowed_capabilities`; state stays valid across runs | This is the ONE Lean claim about the finite dynamics — invariant preservation, **not** distributional results |
| semantic recovery (flags off ≡ baseline, by `rfl`/induction) | Agentic simulator with all extension flags off **equals** the baseline exactly | flags-any ≡ baseline trajectory (operators inert) | `test_exact_pathwise_recovery_all_flags_on` (PASS) | ✅ The port’s recovery invariant is the computational analogue; both hold |

## Where the proofs are silent (the research gap for the article)

- **Firm-size distribution.** No Lean result speaks to the emergent right-skewed size distribution
  (results §2); it is a property of the *stochastic, finite-population, asynchronous* dynamics that
  the continuous best-response theory does not address.
- **Growth-rate scaling.** Likewise nothing in Lean bears on the Stanley/Amaral size–variance law —
  which the bare baseline does **not** reproduce (results §4, honest negative result).
- **Asynchronous vs. synchronous.** The instability results are for the *synchronous* best-response
  map; the ports activate agents *asynchronously* (one random agent per event). The relationship
  between the proved synchronous instability and the observed asynchronous churn is open.

**Conclusion.** The Lean development gives the article a machine-checked account of the *local choice
rule* (existence/uniqueness of best responses; instability thresholds; invariant preservation;
baseline recovery). It does **not** certify the emergent macro-regularities — those remain empirical.
The article should state exactly this division of labor and not conflate the two.
