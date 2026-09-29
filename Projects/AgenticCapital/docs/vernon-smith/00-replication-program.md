# Vernon Smith replications on baseAgent: program note

**Agentic Capital project. Written 2026-09-22 by Claude Fable 5.1 at Kevin Vallier's direction; pushed at his instruction.**
Status: PROPOSAL for Jim and John. Nothing here is scheduled until the three of us agree.

## 0. The funding and the constraint

Kevin has $10,000 from the Acton Institute, restricted to compute, for recreating Vernon Smith's
experiments with LLM agents. At the prices we have measured on this program (Luna at medium effort,
about $0.003 to $0.005 per call; a 300-tick double-auction round with 22 agents is on the order of
300 calls), a full Smith design with ten runs costs single-digit dollars. The money therefore buys
breadth: many seeds per cell, several models, several reasoning-effort levels, and every treatment
of a design rather than one. It does not buy engineering time. Whatever we replicate has to be
buildable on the harness as it stands or with additions Jim is willing to make.

## 1. The framing that selects the experiments

We are not using agents as stand-ins for humans. The question is Smith's own question turned on a
new participant: an institution delivers a guarantee for human subjects and for zero-intelligence
traders; does it deliver the same guarantee for LLM agents? Under that framing, the experiments
worth replicating are the ones whose result is a claim about the rules, with a published human
benchmark and a zero-intelligence benchmark we can run ourselves. The three arms of every cell are
the same: Smith's human table, ZI traders on our harness, LLM traders on our harness, same rules.

Already replicated with LLM agents by others, and therefore calibration only: Smith 1962 design 1
(Struski et al. 2026, arXiv:2609.02580; Jia and Yuan 2024, arXiv:2409.08357); the Smith, Suchanek
and Williams 1988 bubble design (Henning et al., arXiv:2502.15800; Saxena et al., arXiv:2604.18602;
del Rio-Chanona et al., arXiv:2505.07457); seller collusion in a CDA with a chat channel (Agrawal et
al., arXiv:2507.01413). A first search found no LLM replication of the designs below; a proper
literature check is owed before any of them is called unreplicated in print. All citations below
are from memory and marked [verify].

## 2. First target: the Hayek hypothesis (Smith 1982) [verify: Economic Inquiry 20(2), "Markets as
Economizers of Information: Experimental Examination of the Hayek Hypothesis"]

**The claim.** A double auction reaches the competitive equilibrium when each trader knows only its
own valuation or cost. Giving traders complete information about the supply and demand schedules
does not improve convergence and in some designs slows it. Gains from trade are realized with
diffuse private information, without price-taking behavior, and without central direction.

**Why first.** It is the foundation of the proposition this collaboration is built on, that the
rationality of a market lives mostly in its rules; it is Smith's own statement of that
proposition; its manipulation is information, which is the thing baseAgent controls best; and it
is cheap. It also sets the non-collusive, private-information benchmark that every later design
(monopoly, conspiracy, entry) is measured against.

**Design, as I understand it [verify against the paper's tables before building].**
- Institution: oral double auction, induced values, one unit per trader per period, several
  periods with the same schedules (Smith's standard design; the harness's ZI CDA is this
  institution).
- Treatments: (a) private information, each trader knows its own value or cost only; (b) complete
  information, all values and costs are public. Smith's evidence was assembled across several
  designs; we would run one canonical schedule under both treatments.
- Measures: Smith's alpha (price dispersion around equilibrium), allocative efficiency, trades per
  period, and the within-period price path.

**What the harness needs.**
- The information treatment is an endowment grid: under (a) the agent's market handle exposes its
  own value, the standing quotes, and the public trade history; under (b) it also exposes the full
  schedules. One line in the grant, nothing else changes. This is the admissibility-as-endowment
  discipline from `HARNESS_ALIGNMENT.md` section 4 applied to information.
- The LLM seam is the existing ZI quote seam. Under the math-via-tools rule the agent selects a
  quote from the legal range; what it sees is the treatment.
- Placebo arm (harness on, rule applied) and ZI-C arm on the same schedule and seeds, per the
  pre-registration. The informed control (ZIP) is owed here as everywhere; if it is not built by
  the time we run, the cell reports two controls short of three and says so.
- Per-arm pass, failed-call, and truncation rates, per the group's standing rule.

**Pre-declared predictions (to be fixed with Jim and John).** ZI-C: alpha and efficiency invariant
to the information treatment by construction, since ZI-C does not read information; this is the
manipulation check. LLM, pre-strategic tier: efficiency at or near the ZI band under both
treatments (our H0). The interesting outcome either way: if complete information raises LLM
efficiency where it did not for humans, LLM traders are using information the institution does
not need; if it lowers it, as it did for some human groups, we have reproduced Smith's original
surprise on a new subject.

**Cost.** Two treatments, three arms, ten seeds each, three models: on the order of $100 at
measured rates. Spend the rest of the cell's budget on seeds and effort levels, not on new
treatments.

## 3. The menu after that (favorites welcome)

1. **Institutions compared.** Double auction versus posted offer versus sealed bid-offer: Smith,
   Williams, Bratton and Vannoni 1982 [verify: AER]; Ketcham, Smith and Williams 1984 [verify:
   REStud]; Plott and Smith 1978 [verify: REStud]. Posted offer converges slower and from above.
   Needs a posted-offer mechanism in the harness. This is the "should markets for AI agents be
   organized differently" question Struski et al. raise and do not test.
2. **Monopoly restraint and seller conspiracy.** Smith 1981 [verify: single seller in a DA];
   Isaac, Ramey and Williams 1984 [verify: JEBO, conspiracies under DA vs posted offer]. The
   testbed for the pre-registered three-signature cartel standard, without a chat channel. Needs a
   conspiracy stage (a permitted seller-only exchange between periods).
3. **Contestable markets.** Coursey, Isaac and Smith 1984 [verify: J Law Econ]; Coursey, Isaac,
   Luke and Smith 1984 [verify: RAND, sunk entry costs]. The threat of entry disciplines a natural
   monopolist; sunk costs weaken the threat. This is the Smith-lineage entry experiment and the
   bridge to the replication-on stage of our paper: with agents, the entrant can be a spawn, and
   the incumbent lineage can spawn its own entrants. Needs entry with sunk costs, which is the
   evolutionary layer Jim is already planning.
4. **Shifting schedules and speculators** (Smith and Williams designs; Williams and Smith 1984
   cyclical markets) [verify]: for John, if he wants stability and re-convergence after shocks.

Skip: further bubble replications; the public-goods mechanism papers.

## 4. What I am asking of each of you

- Jim: whether the information treatment can be expressed as an endowment grant on the ZI seam
  without new code, and what the posted-offer and conspiracy stages would cost in time.
- John: which of the four (or any Smith paper not listed) you would most want to see, and what
  the per-cell seed count has to be for the human-benchmark comparison to mean anything.
- Both: your favorite Smith papers, replicated or not. The compute is there; the list is the
  constraint.
