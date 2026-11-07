# Summary: *Organizing Intelligence*

**Authors:** Alex Imas, Andrew Koh, and Shane Legg (Google DeepMind)  
**Date:** October 29, 2026  
**Source:** User-provided manuscript, *Organizing Intelligence* (108-page PDF, including appendices).  
**Type:** Theoretical economics paper with numerical examples and a discussion of external empirical findings.

## Executive summary

The paper studies how advances in artificial intelligence might alter the equilibrium organization of production, including firm size, industrial concentration, human employment, and wages. It argues that **improvements in AI coordination may have more disruptive effects on economic organization than improvements in individual task competence**. Competence affects how much a given collection of agents produces at a given scale; coordination determines how productivity changes as firms grow.

Its distinctive mechanism is a potential **scale threshold**. If AI organizations develop sufficiently strong coordination capabilities, production can shift from many relatively small firms toward highly concentrated, AI-intensive production. Improvements in AI task skills alone need not produce such concentration. Human employment may decline continuously as mixed firms substitute AI for people, or discontinuously when AI-only firms displace human-only organizations. Wages reflect both the direct effect of improved AI and the endogenous reorganization of firms.

These are **conditional model results, not empirically established forecasts**.

## 1. Agents, capabilities, and organizations

Every human or AI agent has a multidimensional capability vector

\[
y=(y_1,\ldots,y_n,y_*),
\]

where \(y_1,\ldots,y_n\) denote productive task capabilities and \(y_*\) denotes coordination capability. Humans are heterogeneous and in fixed supply, while any number of copies of a single AI type can be rented at cost \(r\) per copy. Firms are endogenous combinations of human workers and machine copies.

Two economic differences drive the analysis:

1. **Scarcity versus reproducibility:** scarce human skills can command Ricardian rents, while an AI capability can be reproduced at compute cost.
2. **Organizational scaling:** AI might coordinate with other AI agents more effectively than humans can coordinate at large scale.

### Mosaic intelligence

Because skills are complementary, a heterogeneous human team can outperform a more uniformly capable agent when evaluated as an organization. In the illustrative two-task economy, a coder with skills \((9,1)\) and a writer with \((1,9)\) each have standalone competence \(1.8\) under a harmonic mean, whereas their balanced team achieves competence \(5\).

Thus the economically relevant comparison is not simply AI versus the average human; it is AI production arrangements versus feasible teams of complementary humans and machines. The authors describe this as **mosaic intelligence** (Section 2.2, Figure 1).

## 2. Production: competence versus scale

The general model represents a firm by a measure \(\nu\) of its agents and writes output as

\[
F(\nu)=L(\nu)S(\nu),
\]

where \(L\) is a scale-free measure of productive competence and \(S\) represents total output attributable to scale and coordination.

The illustrative CES specification (Sections 2 and 3) is

\[
L(\nu)=\left(\frac{\bar y_1^{\rho}+\bar y_2^{\rho}}{2}\right)^{1/\rho},\qquad \rho<1,
\]

and

\[
S(m,\bar y_*)=m(1+m)^{\bar y_*-1}\exp\left(\frac{\phi m}{1+m}\right),
\]

with firm size \(m\), average coordination \(\bar y_*\), and parameter \(\phi>0\).

Consequently, output per agent equals

\[
\frac{F}{m}=L(\nu)(1+m)^{\bar y_*-1}\exp\left(\frac{\phi m}{1+m}\right).
\]

For \(1-\phi<\bar y_*<1\), the preferred size is

\[
m^*(\bar y_*)=\frac{\phi}{1-\bar y_*}-1.
\]

Competence increases output at a fixed composition and size, while coordination changes the shape of the productivity–size relationship. As coordination approaches the illustrative threshold \(\bar y_*=1\), the preferred size diverges. For \(\bar y_*>1\), average productivity increases with scale in this specification. The authors call this **supercooperation**. The value 1 is a threshold of the chosen specification, not a universal measured threshold.

More generally, the production function has an asymptotic power-law form \(F(m\nu)\sim A(\nu)m^{\gamma(\nu)}\), distinguishing subcritical \(\gamma<1\) from supercritical \(\gamma>1\) scaling (Section 3).

## 3. Industry equilibrium and market structure

Firms sell into an industry with downward-sloping demand. A feasible industry is a distribution of firms with different compositions and sizes; atomistic firms are also permitted. The equilibrium concept combines price and wage support, zero profits for active firms, no profitable entry, market clearing, and a **replacement-stability** condition that rules out feasible alternative industry organizations capable of making participants weakly better off through a competitive continuation and transfers.

Theorem 1 relates equilibrium to efficient industry configurations and supporting prices/wages. The approach handles economies with both small firms and increasing-returns firms, although it is not an ordinary strategic oligopoly model (Section 4).

**Main market-structure result (Proposition 3, Section 5):** As market size tends to infinity, if AI-only production has subcritical scaling \(\gamma^M<1\), each positive-size firm becomes negligible relative to total output. If AI is supercooperative (\(\gamma^M>1\)), the authors' relaxed concentration index tends to one: nearly all production is associated with firm types of market-wide capacity. This is a limiting theorem under the model assumptions, not a claim that a literal single firm must arise in every finite market.

The paper also emphasizes that improvements in task competence can raise productivity **without directly enlarging firms**, whereas improvements in coordination alter preferred scale. Changes in the composition of human and AI inputs can amplify or offset these effects (Propositions 1–2).

## 4. AI development regimes

The illustrative economy distinguishes four regimes (Section 2.3; Figures 3–6):

| Regime | Defining feature | Illustrative implication |
| --- | --- | --- |
| Minimal AGI | Matches or exceeds average standalone human capabilities, but does not dominate every human skill or cross the scaling threshold | Replicable AI expands production and can depress human scarcity wages even if employment remains intact. |
| Supercompetent AI | Superior individual task competence, without supercooperation | AI becomes cheaper at productive tasks, but its efficient firm size remains bounded by coordination frictions. |
| Supercooperative AI | Coordination crosses the scale threshold, even without universal task superiority | Large markets may tip toward concentrated AI-intensive production. |
| Artificial superintelligence (ASI) | Task dominance and supercooperation | AI-intensive organizations can dominate large-market output, while some human employment may persist where comparative advantage and costs support it. |

The paper stresses that these examples are **scenarios**, not predictions of the actual date or trajectory of AI development. It does not analyze arbitrarily advanced ASI after the illustrative threshold (Section 2.3).

## 5. Human employment and wages

Human wages depend on the scarcity of skills and on how firms value those skills relative to reproducible AI. Under the first-moment formulation, an active firm's bid for a human capability vector \(y\) can be written

\[
b_f(y)=r+\beta_f\cdot(y-y^M),
\]

where \(y^M\) is the machine capability vector and \(\beta_f\) contains the firm's implicit prices for productive and coordination capabilities. Wage determination and endogenous sorting follow from these bids subject to equilibrium qualifications (Theorem 2, Section 6).

**Employment can adjust through two mechanisms (Proposition 5):**

- **Within-firm displacement:** mixed human–AI firms gradually change their workforce composition as AI capabilities improve. Under specified concavity and feasibility conditions, human employment varies continuously.
- **Between-firm displacement:** when the relevant production envelope is convex, human-only and AI-only firms may coexist until AI-only production becomes sufficiently competitive, triggering an abrupt move from full employment to unemployment for the affected human type under the proposition's conditions.

**Wages combine technology and reorganization effects (Proposition 6):** better AI changes the marginal value of humans within an existing organization, but it also changes firm size, AI share, and the mix of human skills. Reorganization may reinforce or reverse the direct technology effect. In the numerical examples, coordination-skilled humans can temporarily become more valuable as AI production grows, then lose those gains as organizations change further.

## 6. Numerical methods and empirical status

The paper includes many **numerical examples, parameter sweeps, equilibrium calculations, and computational checks** (especially Sections 2, 5–7 and Appendices D–E). The agents in these exercises are **synthetic capability vectors evaluated through assumed production functions**. The paper does **not** report running LLM agents in its own experimental harness, comparing actual LLMs to ABM/ZIT agents, or estimating the central production and coordination functions from a new dataset.

Section 7.2 reviews **external empirical studies**, including research on AI-task benchmarks, multi-agent coordination failures, AI-native startup employment, smaller developer teams, labor-market outcomes, and online freelancing. The authors interpret these findings as broadly consistent with parts of their framework. They cite estimates of sublinear scaling for current multi-agent AI systems, but these are **from other studies**, not measurements generated by this paper.

The conclusion (Section 8) calls for collecting data on output scaling with identical AI copies, agent-level coordination, workforce-plus-agent firm size, human-versus-AI expenditures, and matched employer–employee panels. Thus the central supercooperation-to-concentration mechanism is **not directly empirically validated** in the manuscript.

## 7. Scope and limitations

The paper is best interpreted as a formal analysis of **what follows if AI competence and coordination exhibit the specified economic properties**. Its principal limitations for empirical or organizational interpretation include:

- The illustrative firm production technology, including the scale threshold, is assumed rather than derived from observed agent interactions.
- Firm organization is represented by workforce composition and scale rather than explicit communication networks, hierarchies, institutional rules, or task-dependency architectures.
- Machines are reproducible at an exogenous per-copy resource cost, abstracting from several real-world capacity constraints.
- Replacement-stable, efficiency-supported industry configurations are not identical to outcomes of dynamic strategic competition among firms.
- The reported numerical exercises are not experiments with real LLMs and are not empirical estimates of causal effects.

These points concern **the scope of the analysis**, not a claim that its conditional mathematical results are invalid.

## Bottom line

The core contribution of *Organizing Intelligence* is to make AI-driven firm composition and industry structure endogenous in an economic model with **separate task competence and coordination capabilities**. It demonstrates how continuous improvements in AI could generate discontinuous changes in concentration, employment, and wages **if** they induce sufficiently strong organizational increasing returns. Its contribution is theoretical; whether real AI systems exhibit the requisite coordination technology, and how institutional or organizational architectures produce it, remains an empirical and modeling question.

---

*References to sections, propositions, and figures above refer to Imas, Koh, and Legg (2026), the user-provided manuscript. External studies cited by that manuscript are not independently verified here.*
