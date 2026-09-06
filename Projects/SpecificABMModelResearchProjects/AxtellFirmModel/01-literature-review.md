# Positioning Literature Review: The Axtell Firm-Formation Model and the Case for a Multi-Language, Capability-Secured, Formally-Grounded Implementation

**Status.** Primary deliverable. Selective, gap-arguing positioning review — not an exhaustive
survey. Every prose claim traces to a verified key in `references/bibliography.bib`, to the model
results in `agent-docs/results/axtell-emergent-findings.md`, or to the informalization of the Lean
development in `agent-docs/lean-informalization-axtell.md` (cited as Schuler 2026,
`schuler2026agenticaxtell`). Citations are Chicago author-date.

---

## 1. Introduction and organizing claim

Agent-based computational economics rests on a recurring demonstration: that stable macro-level
statistical regularities can emerge from perpetual, boundedly-rational micro-level adaptation without
any assumption of aggregate equilibrium (Epstein and Axtell 1996; Tesfatsion 2006; Arthur 1999).
Axtell's model of endogenous firm formation (Axtell 1999) is among the sharpest instances of that
program: heterogeneous agents choosing effort and firm membership under equal output sharing and
local increasing returns generate a right-skewed, heavy-tailed firm-size distribution and continual
firm birth and death, even though no individual firm ever settles into a stable equilibrium.

This review positions a forthcoming article that reimplements the model with four properties no prior
implementation combines: it is multi-language (a Python oracle validated against ENDO.js, C, and Rust
ports), object-capability-secured under the principle of least authority (POLA), formally grounded in
a Lean 4 development that machine-checks the continuous best-response layer, and agent-harness-oriented
via a capability-flag scaffold that recovers the original dynamics exactly when all extensions are
off. The review is organized in four strata that mirror the project bibliography: (§2) the model and
its working-paper lineage; (§3) the empirical firm-size and growth-rate distribution literature the
model is measured against; (§4) successors and ABM methodology that use the Axtell firm model as a
benchmark; and (§5) the formal foundations supplied by the Lean development. Section 6 states the gap
the article fills.

## 2. The model and its working-paper lineage

### 2.1 A verifiable-provenance note (honored throughout)

Axtell's foundational statement of the model, "The Emergence of Firms in a Population of Agents"
(Axtell 1999), is a **Santa Fe Institute / Brookings CSED working paper** (SFI working paper
99-03-019), not a peer-reviewed journal article. This review does not describe it as a journal
publication. It is widely cited, and the mechanism has been restated by the author in later venues,
but **no peer-reviewed journal publication of the working paper itself could be verified**; any
assertion that it "was later published" is therefore left explicitly unconfirmed. This provenance
caution is deliberate and is maintained wherever the paper is cited.

### 2.2 The mechanism

The SPEC and its Axtell addendum (`agent-docs/schuler-source/SPEC.md`,
`SPEC_ADDENDUM_AXTELL.md`) pin the baseline primitives, which are reproduced here because the
mechanism is what later literature engages with. A fixed, finite population of agents (base case
1,000) each carries a heterogeneous Cobb-Douglas preference weight `θ_i ∈ [0,1]`, drawn i.i.d.
uniform, a continuous effort level `e_i ∈ [0,1]`, and a firm membership `f_i`. A firm's output is
governed by a technology with a constant-returns term and a cooperative increasing-returns term,
`O(E) = aE + bE^β` (base case `a = b = 1`, `β = 2`), evaluated at the firm's **total** effort
`E = Σ e_i`. Output is split **equally** among current members, so each receives `O(E)/N`. Utility is
Cobb-Douglas in per-capita firm income and own leisure,
`U_i = (O(e_i + E_{-i})/N)^{θ_i} · (1 − e_i)^{1 − θ_i}`.

The decisive tension is between local increasing returns and equal sharing. Because a member of a
firm of size `N` captures only `1/N` of the marginal product of its own effort, the private optimum
falls as the firm grows: large firms invite **free-riding**, output-per-member decays, and members
migrate away, so the large firm declines. On activation an agent is deliberately **local and myopic**:
it evaluates only its current firm, the firms of its `ν = 2` fixed network neighbors, and the option
of founding a new singleton startup, choosing utility-maximizing effort for each candidate and then
the welfare-maximizing candidate. Activation is asynchronous and random (one activation per event; a
reporting period aggregates 1,000 activations). Firm startup changes the partition of a fixed
population — it is not the creation of a new agent — and a firm dies when its last member leaves. This
combination of local increasing returns, unstable effort equilibria, and heavy-tailed size
distributions is the working paper's stated contribution (Axtell 1999).

### 2.3 What the model produces (the results this review anchors to)

The project's Python oracle (`agent-docs/results/axtell-emergent-findings.md`), run over 8 seeds ×
1,000 agents × 50 reporting periods, reproduces Axtell's core qualitative results. From 1,000
singleton firms, a mean of roughly 378 firms remain after 50 periods (about 3.9 members each, largest
firm about 32 members), while firm identities churn perpetually — the signature of **stationary
aggregate structure over perpetual micro-level turnover**. The pooled firm-size distribution is
strongly right-skewed: singletons are about 51% of firms and firms of size ≥ 10 are only about 3.8%,
with counts falling by an approximately constant ratio per size step — the fingerprint of a
scale-free / exponentially-tapered tail rather than a thin-tailed one. Free-riding is confirmed as the
mechanism: mean effort settles near 0.31 (of a maximum 1.0) and about 51% of agents supply
effort ≤ 0.05. These outputs are consistent with Axtell's Zipfian / power-law size finding
(Axtell 1999, 2001) and with the broader skew-distribution tradition (Simon 1955; Ijiri and
Simon 1977; Sutton 1997).

### 2.4 The author's own lineage

The working paper sits within a coherent authorial program. Axtell (2001), published in *Science*,
documents that U.S. firm sizes are Zipf-distributed — the empirical regularity the model aims to
generate endogenously. The survey working paper "Firm Sizes: Facts, Formulae, Fables and Fantasies"
(Axtell 2007) collates the stylized facts of the firm-size distribution. Guerrero and Axtell (2013)
extend the agent-based approach empirically to employment growth through labor-flow networks. Axtell
(2016) scales the firm-formation model to roughly 120 million agents self-organizing into about 6
million firms, a model of the entire U.S. private sector, demonstrating that the mechanism survives at
national scale. The intellectual root is *Growing Artificial Societies* (Epstein and Axtell 1996),
which established the generative, bottom-up methodology on which the firm model — and this review's
subject implementation — depend.

## 3. Empirical firm-size and growth-rate distributions

The Axtell model is a generative claim about distributions, so it is read against the empirical
distribution literature. Two families matter: the **size** distribution and the **growth-rate**
distribution.

### 3.1 Size distributions and their generative accounts

Simon (1955) introduced the class of skew distribution functions — including the Yule and
log-series forms — that arise from proportional-growth-with-entry processes, and Ijiri and Simon
(1977) developed this into a sustained account of the sizes of business firms. Sutton (1997) reassessed
Gibrat's law (the proposition that proportional growth is independent of size) and the conditions
under which it yields the observed size distributions, framing the modern debate. On the tail
specifically, Gabaix (1999) explained Zipf's law for cities via a proportional-growth argument with a
lower barrier, and Gabaix (2009) generalized the machinery into a broad account of power laws in
economics and finance; Eeckhout (2004) supplied an influential counterpoint, arguing that the *entire*
city-size distribution is lognormal rather than Pareto, a caution about reading a power law from the
tail alone. Gabaix (2011) drew the macroeconomic consequence: when the firm-size distribution is
heavy-tailed, idiosyncratic firm-level shocks do not wash out but become "granular" origins of
aggregate fluctuations — which is precisely why an endogenous generator of the heavy tail, such as the
Axtell model, is economically consequential. The model's right-skewed output (§2.3) is consistent with
this size-distribution tradition (Simon 1955; Ijiri and Simon 1977; Sutton 1997; Gabaix 1999, 2009;
Axtell 2001).

### 3.2 Growth-rate distributions and the size–variance scaling law — an honest negative result

The growth-rate literature supplies a sharper, more demanding test. Stanley et al. (1996), followed by
the two-part modeling program of Amaral et al. (1997) and Buldyrev et al. (1997), established two
robust regularities for company growth: log-growth rates are approximately Laplace
(tent-shaped/double-exponential) rather than Gaussian, and — decisively — the **standard deviation of
log-growth decreases with firm size** as a power law, `σ ∝ size^{−β}` with `β ≈ 0.15–0.2`. Bottazzi
and Secchi (2006) later gave a behavioral account of the Laplace shape as arising from competition for
a finite number of growth opportunities. The size–variance scaling law is one of the most durable
stylized facts in the empirical firm literature.

Here the project reports a **genuine negative result**, and this review states it honestly rather than
suppressing it (`agent-docs/results/axtell-emergent-findings.md`, §4). Measuring same-identity firm
log-growth across adjacent periods, the bare baseline yields a growth dispersion that **rises** from
singletons (about 0.77) and then **flattens** (about 1.2 across sizes 3–10) — it does **not** reproduce
the empirical `σ ∝ size^{−β}` decline over this range. The results document offers two honest reasons:
persistent singletons sit near a fixed best response, deflating their measured variance; and at this
identity-tracking resolution, membership churn dominates output changes for small firms. That the
model captures the size distribution (Axtell 2001; Gabaix 2009) but not, in its bare form, the Stanley
size–variance scaling (Stanley et al. 1996; Amaral et al. 1997; Bottazzi and Secchi 2006) is itself a
central research question the forthcoming article carries forward: what minimal addition to the
continuous baseline — larger populations, an alternative compensation rule, or a different growth
measure — recovers the scaling law. Reporting this gap, rather than overclaiming empirical fidelity,
is part of the article's contribution.

## 4. Successors and ABM methodology using Axtell as a benchmark

### 4.1 Heterogeneous-agent and complexity macroeconomics

The Axtell firm model is a landmark within the broader heterogeneous-interacting-agent macro program.
Delli Gatti et al. (2005) built a business-fluctuations model from heterogeneous interacting agents
that reproduces scaling laws and financial fragility from the bottom up, and Delli Gatti et al. (2006)
extended this to a credit-network economy in which firm-level heterogeneity propagates through
inter-firm lending. Dosi, Fagiolo, and Roventini (2010) developed the "Schumpeter meeting Keynes"
model, coupling endogenous innovation-driven growth to Keynesian demand dynamics — a policy-oriented
agent-based macro model in the same lineage. These successors share the Axtell commitment to
generative, non-equilibrium explanation (Tesfatsion 2006; Arthur 1999) and to reproducing empirical
scaling regularities as emergent outputs rather than assumed inputs.

### 4.2 The Axtell firm model as a computational benchmark

Most directly relevant to the forthcoming article, Quera-Bofarull et al. (2025) develop automatic
differentiation of agent-based models and **explicitly benchmark their method on Axtell's model of
firms**, alongside Sugarscape and an SIR epidemic model. This matters for positioning in two ways.
First, it confirms that the Axtell firm model remains a live reference implementation against which new
ABM computational methodology is tested. Second, it locates the forthcoming article in the same
methodological conversation — the difference being that the article's contribution is not a new
gradient-estimation technique but a new *implementation discipline*: multi-language cross-validation,
object-capability security, and machine-checked formal foundations.

**Relevance caveat (honored).** Jaraiz (2025) proposes a Darwinian, evolutionary approach to
agent-based economic forecasting. It is retained in the corpus only under an explicit reference-list
check: it does **not** itself cite Axtell's firm model, so it is cited here solely as adjacent
methodological context — an example of the evolutionary-selection framing sometimes applied to
agent-based economic models — and no claim is made that it engages the Axtell mechanism directly
(Jaraiz 2025).

## 5. Formal foundations (Lean)

A defining feature of the forthcoming implementation is a Lean 4 development that machine-checks a
substantial part of the model's analytical structure. This subsection embeds the key results as
informalized in `agent-docs/lean-informalization-axtell.md` (Schuler 2026), each carried with the
honesty caveats the informalization insists on. The overriding scope caveat, stated once and binding
throughout: **every theorem here constrains the continuous, deterministic best-response structure of
the model — single-agent effort optimization over `[0,1]` and fixed-membership ("fixed-group") Nash
equilibria in effort. No theorem characterizes the long-run behavior of the finite, stochastic
agent-based model: nothing about the emergent firm-size distribution, convergence of the actual
simulation, or stationarity of firm formation is machine-checked** (Schuler 2026). The simulation
results of §2.3 and §3.2 are therefore explicitly **not** the objects these proofs constrain.

### 5.1 Foundational envelope

The development is built on the reals with real powers (`Real.rpow`), uses classical (nonconstructive)
choice pervasively, and draws its existence results from the extreme-value theorem (compactness of
`[0,1]`), from the Banach fixed-point theorem for the linear fixed-group results, and — critically —
from an **assumed** Brouwer principle for the nonlinear case (see §5.4). The informalization reports no
`sorry`, `axiom`, or `native_decide` in the source, but flags this as asserted from text inspection
rather than confirmed by a build, routing verification to `@technical-validator` via `#print axioms`
(Schuler 2026).

### 5.2 Single-agent best response — existence on the reals

Utility is proved continuous in own effort for `0 ≤ θ ≤ 1` under valid parameters
(`utility_continuous_in_effort`), and a best response is proved to **exist** on `[0,1]`
(`exists_best_response`) via continuity plus compactness. This is the general, possibly nonlinear case;
it asserts existence, not uniqueness or a closed form (Schuler 2026).

### 5.3 Linear production (`b = 0`) — closed form and small-group Nash

For the constant-returns-to-cooperation case, the best response has the closed form
`max(0, θ − (1 − θ)·E_{−i})` and is proved to be the **global** best response, unique when `a > 0`, and
regular (feasible, continuous, antitone in coworker effort, Lipschitz). At the fixed-group level, the
simultaneous best-response map is `(θ, N)`-dependent and **contracting** when
`K·(N − 1) < 1`; under that contraction bound a linear fixed-group Nash **exists**, best-response
iteration **converges** to it, and (with `a > 0`) it is **unique** — all via Banach, which the files
genuinely invoke from Mathlib. A closed-form symmetric equilibrium
`θ / (1 + (1 − θ)(N − 1))` is verified to be a fixed-group Nash directly, with no contraction
hypothesis. **Honesty caveat:** the existence/uniqueness/convergence theorems are conditional on the
contraction bound — i.e. small groups and/or high preference weights — and do not assert equilibrium
for arbitrary group size (Schuler 2026).

### 5.4 Nonlinear production and the conditional-Brouwer step

For Axtell's quadratic base case (`β = 2`) the first-order structure is fully worked out via a
scale-free "first-order score," yielding a unique interior best response under stated sign conditions,
a characterized participation threshold, and existence-plus-uniqueness of the global best response
proved three ways with increasingly primitive hypotheses. The simultaneous nonlinear response on the
compact effort cube is proved **continuous**. **The central honesty point:** the nonlinear
fixed-group **existence** theorem (`exists_nonlinearFixedGroupNash_of_cubeFixedPointPrinciple`) takes
"every continuous self-map of the effort cube has a fixed point" — i.e. **Brouwer's theorem for the
cube — as an explicit hypothesis** (`FeasibleCubeFixedPointPrinciple`). The kernel-checked content is
therefore *continuity ⟹ (Brouwer ⟹ Nash)*, **not** an unconditional nonlinear existence theorem:
Brouwer is assumed, not discharged from Mathlib. This contrasts with the linear case, whose existence
is unconditional up to the contraction bound because it uses Banach, which the files do invoke
(Schuler 2026).

### 5.5 Linear (in)stability — the free-riding mechanism, formalized

The Jacobian of the interior simultaneous linear response has zero diagonal and nonpositive
off-diagonal entries. In the homogeneous (symmetric) case the equilibrium is proved **linearly
unstable** when `1 < (1 − θ)(N − 1)`, with the all-ones eigenvector; a secular-equation analysis
extends instability to the heterogeneous case above an explicit threshold. This is the formal
counterpart of the free-riding decline of large firms observed in the simulation (§2.3). **Honesty
caveat:** these are statements about the eigenvalues of a discrete-time *synchronous* best-response
map's Jacobian. They establish instability of the symmetric fixed-group equilibrium under synchronous
updating when groups are large or preference weights low; they are **not** claims about the sequential,
single-agent-activation stochastic dynamics of the actual ABM, and they do not by themselves prove
anything about firm-size distributions (Schuler 2026).

### 5.6 The finite transition and the semantic-recovery theorems

The finite simulation transition is defined (draw-indexed and canonical choice rules, each proved to
return a feasible effort, a local candidate firm, and a jointly optimal `(firm, effort)`), and the one
load-bearing dynamical guarantee is **invariant preservation**: a single step preserves the validity
predicate (`transition_preserves_validity`). This is the *only* thing proved about the finite ABM
dynamics — there is no theorem about the trajectory's limit, the emergent firm-size distribution,
ergodicity, or convergence to any Nash equilibrium; and the draw/tie-break mechanism is a
**deterministic** tie-break, not a probability model, so nothing stochastic is formalized. Finally, the
"agentic" layer is a configuration of ten Boolean capability flags whose baseline sets all nine
extension flags off; the agentic transition **ignores its config argument** and calls the baseline
transition, so **semantic-recovery** theorems establish that whole extended runs equal baseline runs
exactly when all extensions are off (`semantic_baseline_recovery`, `semantic_pathwise_recovery`). This
is the formal expression of the harness's core invariant, and it matches the simulation's
exact-pathwise-recovery result across all nine feature flags
(`agent-docs/results/axtell-emergent-findings.md`, §5). Because the extension flags are never consumed
by the transition in this snapshot, the theorems say nothing about behavior when any flag is on — those
branches are unimplemented, so nothing is claimed (Schuler 2026).

## 6. The gap the forthcoming article fills

The four strata jointly locate a precise, unfilled space.

- **The model is influential but its foundational statement is a working paper** (Axtell 1999), and
  its reference implementations have historically been single-language and informally specified.
- **The empirical literature supplies demanding, partially-unmet tests** — the size distribution is
  reproduced (Axtell 2001; Gabaix 2009), but the Stanley size–variance growth scaling is not, in the
  bare baseline (Stanley et al. 1996; Amaral et al. 1997; Bottazzi and Secchi 2006;
  `agent-docs/results/axtell-emergent-findings.md`, §4).
- **The model remains a live computational benchmark** (Quera-Bofarull et al. 2025) within an active
  heterogeneous-agent macro and ABM-methodology tradition (Delli Gatti et al. 2005, 2006; Dosi,
  Fagiolo, and Roventini 2010; Tesfatsion 2006; Arthur 1999).
- **A formal treatment now exists** but, stated honestly, it constrains only the continuous
  best-response layer, makes nonlinear fixed-group existence conditional on an assumed Brouwer
  principle, and leaves the stochastic simulation unproved (Schuler 2026).

Against this backdrop, **no prior implementation of the Axtell firm model is simultaneously
multi-language, object-capability-secured under the principle of least authority (POLA), formally
grounded, and agent-harness-oriented.** Existing implementations are typically single-language,
carry no capability-security discipline, are not accompanied by a machine-checked formal core, and are
not structured as a capability-flag harness that provably recovers the baseline when extensions are
off. The forthcoming article closes exactly this gap: a Python oracle cross-validated against ENDO.js,
C, and Rust ports (multi-language); an object-capability architecture enforcing least authority
(POLA); a Lean 4 development that machine-checks the continuous best-response and fixed-group-Nash
layer and proves exact semantic recovery of the baseline (formally grounded); and a
ten-flag capability scaffold in which the original Axtell dynamics are recovered exactly when all
extensions are off (agent-harness-oriented). The article advances this as a contribution to
*reproducible, verifiable* agent-based economics — one that reports its honest negative result on
growth-rate scaling rather than suppressing it — and forward-references the empirical growth-rate
literature (§3.2) as the frontier for the model's next extension.

---

## References

Amaral, Luís A. N., Sergey V. Buldyrev, Shlomo Havlin, Heiko Leschhorn, Philipp Maass, Michael A.
Salinger, H. Eugene Stanley, and Michael H. R. Stanley. 1997. "Scaling Behavior in Economics: I.
Empirical Results for Company Growth." *Journal de Physique I* 7 (4): 621–33.
https://doi.org/10.1051/jp1:1997180.

Arthur, W. Brian. 1999. "Complexity and the Economy." *Science* 284 (5411): 107–9.
https://doi.org/10.1126/science.284.5411.107.

Axtell, Robert L. 1999. *The Emergence of Firms in a Population of Agents*. Santa Fe Institute Working
Paper 99-03-019. Santa Fe, NM: Santa Fe Institute. [Working paper; no verified peer-reviewed journal
publication.]

Axtell, Robert L. 2001. "Zipf Distribution of U.S. Firm Sizes." *Science* 293 (5536): 1818–20.
https://doi.org/10.1126/science.1062081.

Axtell, Robert L. 2007. *Firm Sizes: Facts, Formulae, Fables and Fantasies*. Working Paper. Social
Science Research Network (also Brookings CSED Working Paper No. 44). https://doi.org/10.2139/ssrn.1024813.

Axtell, Robert L. 2016. "120 Million Agents Self-Organize into 6 Million Firms: A Model of the U.S.
Private Sector." In *Proceedings of the 2016 International Conference on Autonomous Agents &
Multiagent Systems (AAMAS '16)*, 806–16.

Bottazzi, Giulio, and Angelo Secchi. 2006. "Explaining the Distribution of Firm Growth Rates." *RAND
Journal of Economics* 37 (2): 235–56. https://doi.org/10.1111/j.1756-2171.2006.tb00014.x.

Buldyrev, Sergey V., Luís A. N. Amaral, Shlomo Havlin, Heiko Leschhorn, Philipp Maass, Michael A.
Salinger, H. Eugene Stanley, and Michael H. R. Stanley. 1997. "Scaling Behavior in Economics: II.
Modeling of Company Growth." *Journal de Physique I* 7 (4): 635–50.
https://doi.org/10.1051/jp1:1997181.

Delli Gatti, Domenico, Corrado Di Guilmi, Edoardo Gaffeo, Gianfranco Giulioni, Mauro Gallegati, and
Antonio Palestrini. 2005. "A New Approach to Business Fluctuations: Heterogeneous Interacting Agents,
Scaling Laws and Financial Fragility." *Journal of Economic Behavior & Organization* 56 (4): 489–512.
https://doi.org/10.1016/j.jebo.2003.10.012.

Delli Gatti, Domenico, Mauro Gallegati, Bruce Greenwald, Alberto Russo, and Joseph E. Stiglitz. 2006.
"Business Fluctuations in a Credit-Network Economy." *Physica A: Statistical Mechanics and Its
Applications* 370 (1): 68–74. https://doi.org/10.1016/j.physa.2006.04.115.

Dosi, Giovanni, Giorgio Fagiolo, and Andrea Roventini. 2010. "Schumpeter Meeting Keynes: A
Policy-Friendly Model of Endogenous Growth and Business Cycles." *Journal of Economic Dynamics and
Control* 34 (9): 1748–67. https://doi.org/10.1016/j.jedc.2010.06.018.

Eeckhout, Jan. 2004. "Gibrat's Law for (All) Cities." *American Economic Review* 94 (5): 1429–51.
https://doi.org/10.1257/0002828043052303.

Epstein, Joshua M., and Robert L. Axtell. 1996. *Growing Artificial Societies: Social Science from the
Bottom Up*. Washington, DC, and Cambridge, MA: Brookings Institution Press and MIT Press.

Gabaix, Xavier. 1999. "Zipf's Law for Cities: An Explanation." *Quarterly Journal of Economics*.
https://doi.org/10.1162/003355399556133.

Gabaix, Xavier. 2009. "Power Laws in Economics and Finance." *Annual Review of Economics* 1: 255–94.
https://doi.org/10.1146/annurev.economics.050708.142940.

Gabaix, Xavier. 2011. "The Granular Origins of Aggregate Fluctuations." *Econometrica* 79 (3): 733–72.
https://doi.org/10.3982/ECTA8769.

Guerrero, Omar A., and Robert L. Axtell. 2013. "Employment Growth through Labor Flow Networks." *PLoS
ONE* 8 (5): e60808. https://doi.org/10.1371/journal.pone.0060808.

Ijiri, Yuji, and Herbert A. Simon. 1977. *Skew Distributions and the Sizes of Business Firms*.
Amsterdam: North-Holland.

Jaraiz, Martin. 2025. *Efficiency through Evolution: A Darwinian Approach to Agent-Based Economic
Forecast Modeling*. arXiv:2507.04074 [econ.GN]. [Cited as adjacent methodological context only; does
not itself cite Axtell's firm model.]

Quera-Bofarull, Arnau, Nicholas Bishop, Joel Dyer, Daniel Jarne Ornia, Anisoara Calinescu, Doyne
Farmer, and Michael Wooldridge. 2025. *Automatic Differentiation of Agent-Based Models*.
arXiv:2509.03303 [cs.MA].

Schuler, John S. 2026. *AgenticAxtell / firmsAgents: A Julia Reference and Lean 4 Formalization of the
Axtell Firm Model*. GitHub repository. https://github.com/jsschuler/firmsAgents. [Cited via the
statement-level informalization in `agent-docs/lean-informalization-axtell.md`.]

Simon, Herbert A. 1955. "On a Class of Skew Distribution Functions." *Biometrika* 42 (3–4): 425–40.
https://doi.org/10.1093/biomet/42.3-4.425.

Stanley, Michael H. R., Luís A. N. Amaral, Sergey V. Buldyrev, Shlomo Havlin, Heiko Leschhorn, Philipp
Maass, Michael A. Salinger, and H. Eugene Stanley. 1996. "Scaling Behaviour in the Growth of
Companies." *Nature* 379 (6568): 804–6. https://doi.org/10.1038/379804a0.

Sutton, John. 1997. "Gibrat's Legacy." *Journal of Economic Literature* 35 (1): 40–59.

Tesfatsion, Leigh. 2006. "Agent-Based Computational Economics: A Constructive Approach to Economic
Theory." In *Handbook of Computational Economics*, vol. 2, edited by Leigh Tesfatsion and Kenneth L.
Judd, 831–80. Amsterdam: Elsevier/North-Holland. https://doi.org/10.1016/S1574-0021(05)02016-2.
