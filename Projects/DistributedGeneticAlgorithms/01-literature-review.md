# Literature Review — The Market as a Distributed Genetic Algorithm

**Project:** DistributedGeneticAlgorithms (baseAgent / ResearchTeam)
**Date:** 2026-09-02 · **Author:** Claude (Opus 4.8)
**Citation style:** Chicago author-date. Records in `references/bibliography.bib`.
**Verification ceiling (binding).** Every load-bearing claim below is grounded in a source that
demonstrably exists in the project corpus (extraction + sha256) or in a verified sibling-project
bibliography entry. A resolving identifier proves a source *exists and says roughly what its title
claims* — never that it supports the specific claim attached to it; page-anchored quotations are given
where a claim rests on content beyond metadata. Two entries carry caveats that the prose does **not**
lean on: Nelson and Winter's 1982 *book* is **not held** (cited only at second hand through their 2002
retrospective), and the anchor working paper's **year and venue are unconfirmed**. The 2-fold
citation/claim audit (`docs/citation-claim-audit-protocol.md`) must pass before this review backs a
compiled deliverable.

---

## 1. Introduction and scope

The claim under review — that a competitive market *is* a distributed genetic algorithm (Johnson et
al., working paper) — sits at the intersection of four literatures: (i) the genetic-algorithm /
evolutionary-computation tradition that defines the operators; (ii) the evolutionary-economics
tradition that argues markets select over strategies without assuming maximization; (iii) the
Hayekian view of the market as a distributed information processor; and (iv) agent-based
computational economics (ACE), the method that makes the claim executable. This review organizes the
sources around the project's four research questions — **fidelity** of the GA mapping, the
**rationality gap** between heuristic and optimizing agents, the **search-versus-convergence**
dynamics of mutation and herding, and the **macro/fitness interpretation** of capital growth — and
closes by locating the baseAgent implementation (Stages C1 and C2 both built) within the gaps the
literature leaves open.

## 2. The genetic algorithm and its operators

A genetic algorithm is a population-based stochastic search in which reproduction, variation, and
selection jointly drive a population up a fitness gradient. Holland's foundational statement already
contains the architecture without the later vocabulary: adaptation proceeds by "differential
selection of supervisory programs," where the more successful a program the more it comes to
"predominate (in numbers) in a population," and programs "must be capable of self-duplication in
order to provide successive generations as grist for the selection principle," duplicating "with some
probability of variation or mutation" (Holland 1962, 300, 309). Recombination is present but secondary
(Holland 1962, 311).

The mature operator vocabulary — **schemas** and **building blocks** — belongs to the later synthesis,
not the 1962 paper. Booker, Goldberg, and Holland make crossover central ("chief among the genetic
operators is cross-over, which simply exchanges a randomly selected segment") and argue that a GA's
power lies in manipulating "a special class of building blocks called schemas," so that a GA works
"much more subtly than 'random search with preservation of the best,' contrary to a common misreading
of genetics as a process primarily driven by mutation" (Booker, Goldberg, and Holland 1989, 257). This
distinction is directly load-bearing for the project: it warns that a model in which **only mutation
and reproduction** operate (baseAgent Stage C1) realizes a genetic algorithm only in the weak,
"random search with preservation of the best" sense; the building-block claim requires **crossover**,
which in the anchor paper is supplied by *herding* (Stage C2). Fogel situates all of this in the wider
family — "genetic algorithms, evolution strategies, and evolutionary programming" — and frames
evolution as "a population-based optimization process" that "can often outperform classical methods,"
climbing Wright's "adaptive topography" as "selection culls inappropriate phenotypic variants" (Fogel
1994, 1–2).

## 3. Selection without maximization: the evolutionary tradition in economics

The economic half of the mapping is older than the computational half and is what licenses replacing
the optimizing agent with a selected heuristic one. Alchian's argument is the hinge. Under genuine
uncertainty "there is no meaningful criterion for selecting the decision that will 'maximize
profits'"; what the market rewards is survival — "realized positive profits, not maximum profits, are
the mark of success and viability" — selected "by an impersonal market system" (Alchian 1950,
212–213). Crucially for this project, Alchian states the genotype↔market analogy almost verbatim: "the
economic counterparts of genetic heredity, mutations, and natural selection are imitation,
innovation, and positive profits" (Alchian 1950, 220). That single sentence is the explicit basis
for reading a market as a genetic algorithm, and it already assigns crossover-like copying to
*imitation* (the anchor's herding) rather than to reproduction.

Nelson and Winter give the mechanism organizational content: firm behavior is carried by routines,
the "routines as genes" of market competition (Nelson and Winter 2002, 30), and selection operates
through "profit-induced growth, that is, successful firms earn profits and expand," subject to four
conditions they discuss in turn — variety, behavioral continuity, profit-induced growth, and limited
path dependence — under which selection tends toward neoclassical outcomes (Nelson and Winter 2002,
26–27). (Their 1982 book is the canonical
statement; it is not held for this project, so the argument is taken from the authors' own 2002
retrospective and no page of the 1982 volume is cited here.) Dopfer, Foster, and Potts push the unit
of selection below the firm: "an economic system is a population of rules, a structure of rules, and a
process of rules," located in a "meso" layer, so that "macro is not a behavioural aggregation of
micro" (Dopfer, Foster, and Potts 2004, 263, 267). This matters for fidelity (RQ1): if the replicating
unit is a *rule* rather than a firm, then a distributed GA over agent strategies is a more faithful
formalization of market evolution than a GA over agents as indivisible individuals — precisely the
anchor paper's move in making θ, γ, δ, and the mutation rate the heritable material.

## 4. The market as a distributed information processor

"Distributed" is the load-bearing qualifier, and it is Hayekian. The economic problem is that the
relevant knowledge "never exists in concentrated or integrated form, but solely as the dispersed bits
of incomplete and frequently contradictory knowledge which all the separate individuals possess," and
is "never … given to a single mind" (Hayek 1945, 519). Prices are the coordinating channel — "a
system of telecommunications" by which dispersed actors "move in the right direction" without any one
of them grasping the whole (Hayek 1945, 526–527). Competition is what drives the search: it is "a
discovery procedure" (Hayek 2002 [1968]), the phrase the anchor paper adopts for the market's search
of a strategy space.

Bowles, Kirman, and Sethi make the "market algorithm" framing explicit — Hayek's market is "an
information processing system characterized by spontaneous order … coordinated by prices that arise
from decentralized processes of competition" (Bowles, Kirman, and Sethi 2017, 215) — while entering
two cautions the project must carry. First, the information-extraction that makes the algorithm work
also produces "a form of herding" and "considerable nonfundamental volatility," so the same mechanism
that coordinates can destabilize (Bowles, Kirman, and Sethi 2017, 222). Second, and directly
motivating this line of work, "there does not yet exist a canonical agent-based framework within which
fundamental questions at the core of the discipline can be systematically explored" (Bowles, Kirman,
and Sethi 2017, 225). The distributed-GA model is a candidate answer to that gap.

Two ACE results establish that decentralized interaction *computes* equilibrium-like outcomes. Gode
and Sunder show that "zero-intelligence" traders under a budget constraint reach allocative efficiency
"close to 100 percent," because efficiency "derives largely from [the market's] structure, independent
of traders' motivation, intelligence, or learning" — the market institution as "a partial substitute
for individual rationality" that can "generate aggregate rationality not only from individual
rationality but also from individual irrationality" (Gode and Sunder 1993, 119). Axtell sharpens
the computational reading: Walrasian general equilibrium is "an implausible conception" on complexity
grounds, whereas decentralized bilateral exchange "always converges," "at a geometric rate," with the
number of interactions "linear in the population size," producing "a kind of social computer which
endogenously decentralises economic computations" (Axtell 2005, F193, F198, F206). Together these
justify two commitments the anchor paper inherits: that a *willingness-to-pay / willingness-to-accept*
heuristic suffices for approximate efficiency (RQ2), and that *interactions/computation*, not "natural
time," is the meaningful clock (RQ4).

## 5. Fitness landscapes and the limits of the landscape metaphor

The project frames search with the evolutionary-landscape metaphor, and the literature here supplies
both the tool and its critique. Kauffman and Levin model "adaptive evolution" as "a complex
combinatorial optimization process" of uphill "adaptive walks" on a rugged landscape, and derive the
result the anchor paper leans on: because "the expected number of the more fit neighbors is halved …
on each improvement step," walk lengths grow "as the logarithm base 2 of the number of neighbors," and
"each successively fitter variant … the waiting time to find the next fitter variant doubles"
(Kauffman and Levin 1987, 22–23, 28). This is the "fitness improves linearly in log-time" prediction
the model tests. The **NK** formalism with **K as a tunable ruggedness parameter** is properly
Kauffman and Johnsen, not Kauffman and Levin: "the fitness contribution of each of N genes … depends
epistatically on K other genes," and as K rises the landscape moves "from single peaked and highly
correlated to fully random and uncorrelated" (Kauffman and Johnsen 1991, 467–471). Kauffman and Johnsen
also give the *coevolutionary* structure the anchor paper needs: coevolution is "a coupling of
landscapes such that adaptive moves by one player deform the landscapes of its … partners," which can
poise a system at "the edge of chaos" with avalanches "on all length scales in a power law
distribution" (Kauffman and Johnsen 1991, 467). A market of mutually adapting strategies is exactly
such a coupled system — which is why the anchor paper insists its landscape is emergent and its K not
prestated.

Felin, Kauffman, Koppl, and Longo raise the fundamental caution (RQ1). They argue that "the focus on
bounded rationality and search is highly problematic … and does not allow us to explain the origins of
economic novelty," because the strategy space is "unprestatable": "we cannot prestate all the
possibilities … and therefore can make no probability statement," and this is "the frame problem,"
which "is not solvable algorithmically" and is distinct from mere NP-hard "informational complexity"
(Felin et al. 2014, 269, 274). This is the binding fidelity limit on the thesis: if genuine economic
novelty is unprestatable, then "the market is a genetic algorithm" holds for the *selection and
refinement* of an existing strategy repertoire but cannot, on its own, account for the *creation* of
new strategy dimensions. The anchor paper partly accommodates this by letting parameters vary
continuously "usually without strict bounds" and by refusing to prestate K, but the review should
record the tension rather than dissolve it.

## 6. Agent-based macroeconomics as the vehicle

The claim is macroeconomic in payoff, and ACE is how it is measured. Dosi and Roventini argue that
"macroeconomics cannot be shrink to representative-agent micro"; "agents' complex interactions lead to
emergence of new phenomena … at the macro level" such as "business cycles and self-sustained growth,"
and ACE builds "macroeconomic models from the bottom up with sound microfoundations based on realistic
assumptions" rather than the representative-agent fiction (Dosi and Roventini 2019, 1, 9, 19). (Their
critique of God-like information assumptions carries the anchor paper's "heroic assumptions" theme,
though that exact phrase is Johnson et al.'s, not Dosi and Roventini's.) Lengnick supplies the
minimal-model discipline the anchor paper emulates: "a baseline ACE macroeconomic model … [whose] only
economic agents … are households and firms," which "does not depend on equilibrium assumptions or
fictitious auctioneers" and yet yields "an endogenous business cycle" — but in which "production
technology is … fixed" via a productivity parameter (Lengnick 2013, 102, 105). The anchor paper's
contribution is precisely to *endogenize* that productivity term: productive efficiency (its TFP
analogue A = Y/K) becomes an emergent outcome rather than a fixed parameter (RQ4).

The Sugarscape lineage grounds the specific model. Epstein and Axtell's *Growing Artificial
Societies* is the platform (Epstein and Axtell 1996), and the alignment/"docking" methodology of
Axtell, Axelrod, Epstein, and Cohen — establishing when "two models can produce the same results"
through "numerical identity, distributional equivalence [or] relational equivalence" (Axtell et al.
1996, 123, 131) — is the standard against which the baseAgent *port* of the anchor model should
ultimately be validated. Axtell's firm-size work, in which "the power law character of empirical firm
size distributions is reproduced" from local increasing returns and self-organization (Axtell 1999,
2), is the companion demonstration that agent economies reproduce non-trivial macro regularities — a
benchmark for what the distributed-GA model should eventually be asked to match.

## 7. Synthesis against the four research questions

**RQ1 — Fidelity.** The mapping is precise for three operators: *selection* = market exit (Alchian
1950; Nelson and Winter 2002), *mutation* = trait deviation in reproduction (Holland 1962), and
*crossover* = imitation/herding (Alchian 1950, 220; Booker, Goldberg, and Holland 1989). It is a
*metaphor with a known boundary* for the fourth element — the landscape: NK/coevolutionary dynamics
apply (Kauffman and Johnsen 1991), but unprestatable novelty (Felin et al. 2014) means the GA reading
covers refinement of an existing repertoire, not the genesis of new dimensions. The building-block
theorem's guarantees require crossover (Booker, Goldberg, and Holland 1989), so a mutation-plus-
selection model (baseAgent C1) is a genetic algorithm only in the weak sense; C2's herding is what
earns the full reading.

**RQ2 — Rationality gap.** The literature predicts the anchor paper's headline result — heuristic
agents only modestly less productive than optimizers — because market *structure* substitutes for
individual rationality (Gode and Sunder 1993) and because selection, not calculation, does the
optimizing work (Alchian 1950). The right clock for the comparison is interactions/computation, not
periods (Axtell 2005).

**RQ3 — Search vs convergence.** Kauffman and Levin's halving/doubling result (1987, 12–18) predicts
diminishing returns to search over time, which rationalizes a mutation rate that is high early and
falls as strategies converge — the anchor paper's self-regulating, heritable r. Herding (crossover)
is the exploitation counterpart to mutation's exploration, and Bowles, Kirman, and Sethi (2017, 222)
warn it can overshoot into instability.

**RQ4 — Macro interpretation.** Treating capital as K, output as Y = A·K, and TFP as A = Y/K
endogenizes the productivity term that Lengnick (2013) holds fixed and that the textbook Solow model
takes as exogenous; sustained capital growth then signals emergent knowledge improvement (Hayek 1945;
Dosi and Roventini 2019). Kauffman and Levin's log-time law (1987) is the empirical signature to look
for.

## 8. Gap and contribution

Bowles, Kirman, and Sethi (2017, 225) name the gap the project addresses: no canonical agent-based
framework for market process. The distributed-GA model is a candidate — POLA-clean and deterministic
in the baseAgent port — that (a) unifies the three GA operators with named market mechanisms, (b)
makes the heuristic-vs-optimizer comparison executable, and (c) endogenizes productivity as emergent
fitness. Its principal open fidelity limit is Felin et al.'s (2014) unprestatability. Stage C2 (the
Basic breed and herding/crossover) — the crossover operator without which only the weak GA reading is
realized — is now implemented, so all three GA operators are present in the port. Validation against
the docking standard (Axtell et al. 1996) and the
authors' own reference implementation remains future work.

---

### References
See `references/bibliography.bib`. Load-bearing sources: Alchian (1950); Axtell (1999; 2005); Axtell,
Axelrod, Epstein, and Cohen (1996); Booker, Goldberg, and Holland (1989); Bowles, Kirman, and Sethi
(2017); Dopfer, Foster, and Potts (2004); Dosi and Roventini (2019); Epstein and Axtell (1996); Felin,
Kauffman, Koppl, and Longo (2014); Fogel (1994); Gode and Sunder (1993); Hayek (1945; 2002 [1968]);
Holland (1962); Johnson, Caton, Miljkovic, and Rayamajhee (working paper); Kauffman and Johnsen (1991);
Kauffman and Levin (1987); Lengnick (2013); Nelson and Winter (2002).
