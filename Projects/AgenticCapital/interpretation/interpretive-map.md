# Interpretive Map: Simon’s *The Architecture of Complexity* and AgenticCapital

**Status:** Provisional internal scaffold for author and research review; not a compiled manuscript section. The literature inventory is incomplete. This map uses Simon as the organizing lens while retaining the market literature as the study’s empirical context and benchmark tradition.

## Organizing question and provisional thesis

**Question:** How does a continuous double auction mediate between trader decision rules and market-level outcomes, and how do those outcomes vary across the configurations tested here?

Herbert A. Simon’s “The Architecture of Complexity” supplies the paper’s primary interpretive frame. Simon describes complex systems as many parts interacting in ways that make whole-system properties nontrivial to infer from the parts and interaction rules alone (Simon 1962). The paper can use this as a question about the relation between trader policies, the institution organizing their interaction, and the market outcomes that result. This is an interpretive application to the experiment, not a claim Simon anticipated this design or that the experiment tests his full theory.

The experiment compares stateless LLM trader policies with coded controls inside one continuous-double-auction design and across specified conditions. Its contribution can be framed around both **differences** and **variability**: observed contrasts are not uniform across models and conditions, and unresolved contrasts remain uncertain rather than establishing equality. The empirical finding is about these policies and this institution under the tested configurations, not LLM cognition in general.

## How the primary frame maps to the experiment

| System element | Experiment feature | What the paper can ask or report | Boundary |
|---|---|---|---|
| Components | Stateless LLM traders and coded controls (including ZI-C and ZI-U) | How do distinct decision policies relate to observed market outcomes? | Similar outcomes do not show that an LLM uses the control’s internal decision mechanism. |
| Organization of interaction | Continuous double auction: standing bid/ask, quote replacement, immediate matching, and period rules | How do the institution’s trading rules mediate the consequences of trader policies? | The auction is the common institution; the study does not establish that it has Simon’s technical hierarchical structure. |
| Operating conditions | Symmetric, steep, and lopsided value/cost worlds; no-loss rule; trade limits; information and prompt conditions | Do measured differences or variability depend on the tested configuration? | Describe only conditions and comparisons actually present in the registered design and saved results. |
| Information interface | Tier A supplies own value/cost and legal menu; Tier B also exposes the current order book and computed consequences for menu choices | How does additional public market context relate to the outcomes of the LLM policies? | Order-book visibility differs by prompt tier; do not describe all traders as receiving the same information. |
| System-level behavior | Allocative efficiency, price error, loss measures, trading and quoting outcomes | What aggregate outcomes result from these policies operating through this institution, and where are they stable or variable? | The experiment does not establish “emergence” in Simon’s technical sense; use “aggregate outcome” or “market-level outcome.” |

The mapping motivates analysis at more than the individual-trader level without treating the institution as a neutral container. It does not make the experiment a test of every aspect of system architecture. In particular, this design does not demonstrate hierarchy, near-decomposability, evolutionary development, learning, or adaptation.

## Traditions and their roles

- **Simon (1962): organizing frame.** Direct attention to how component processes and the structure of their interaction relate to whole-system behavior. The transfer of this question to the present market is the paper’s framing choice.
- **Gode and Sunder (1993): principal zero-intelligence benchmark.** Their ZI-C and ZI-U strategies ground the experiment’s coded comparison. The Simon frame broadens the organizing question beyond benchmark matching; it does not refute or caricature the zero-intelligence result.
- **Vernon Smith (1982): market-coordination context.** His work is part of the empirical conversation about markets and information. The project’s verification note says the bibliographic record is checked but parts of the article’s full-text content, including the exact complete-information treatment, remain unverified. Keep claims about those details qualified.

No influence or lineage relationship among Simon, Smith, and Gode–Sunder is asserted here. “Chicago-style work” is not characterized as a school or intellectual position in this map. A broader survey-based account of the relevant traditions has not been completed; the inventory is therefore explicitly incomplete and makes no claim to exhaustiveness.

## Historical setting

| Source | Date | Place | Occasion / audience | Text version | Basis |
|---|---|---|---|---|---|
| Simon, “The Architecture of Complexity” | 1962 | unresolved | The title page states “Read April 26, 1962”; specific occasion and audience unresolved. | Original article in *Proceedings of the American Philosophical Society* 106 (6): 467–482. Primary-text scan: Carnegie Mellon University archive, https://iiif.library.cmu.edu/file/Simon_box00064_fld04924_bdl0001_doc0001/Simon_box00064_fld04924_bdl0001_doc0001.pdf. JSTOR stable record: https://www.jstor.org/stable/985254. | (per Simon 1962, title page and pp. 467–482) |
| Gode and Sunder, “Allocative Efficiency of Markets with Zero-Intelligence Traders” | 1993 | unresolved | unresolved | *Journal of Political Economy* 101 (1): 119–137; the exact text copy used in the experiment is not identified in the project record. | (per Gode and Sunder 1993, pp. 119–137) |
| Smith, “Markets as Economizers of Information” | 1982 | unresolved | unresolved | *Economic Inquiry* 20 (2): 165–179; the project notes that the full-text treatment details remain partly unverified. | (per Smith 1982, pp. 165–179) |

## Claim and source evidence ledger

| Claim or interpretive move | Evidence and citation | Status / use condition |
|---|---|---|
| Simon defines complex systems by numerous parts interacting non-simply and notes that whole-system properties are not trivial to infer from component properties and interaction rules. | Simon’s primary essay, especially its opening discussion (Simon 1962); see the CMU scan linked above. | **Source-grounded paraphrase.** Recheck the final prose against the essay; do not turn it into a stronger claim that the parts are irrelevant or unknowable. |
| The experiment contains agent policies, a continuous double-auction institution, varied information/constraint conditions, and market-level measures. | Manuscript §§3.2–3.9 and §4; registered experiment specification and saved result tables. | **Design/result claim.** Keep exact condition names and observed patterns tied to those records. |
| The paper can ask how the institution mediates between trader decision rules and market-level outcomes. | Simon’s framing question applied to the experiment design described in the manuscript. | **Editorial inference**, not a quotation, historical claim, causal result, or finding attributed to Simon. Phrase as the paper’s question or interpretive lens. |
| Differences and variability are both part of the result profile; an unresolved or nonsignificant contrast is not evidence of equality. | Registered contrast decisions and model-specific results in manuscript §4; secondary Bayesian summaries and sensitivity appendices where explicitly identified. | **Result interpretation.** Preserve the analysis family, margins, model/cohort identity, and uncertainty qualifications; do not require every contrast to be significant. |
| Gode–Sunder supplies the experiment’s ZI-C/ZI-U comparison. | Project bibliography note for GodeSunder1993 and the experiment implementation/specification. | **Verified project use.** Do not imply that the study refutes the source. |
| Smith’s paper establishes a specific information treatment used here. | Project note `P3-smith1982-verification.md` says the exact content of the complete-information treatment remains unverified. | **Not established.** Avoid this claim unless the primary text is verified; describe Smith as context only. |

The new Simon library record remains marked **UNVERIFIED**. It is a relevance/navigation aid, not evidence for the claims above; the primary essay and project artifacts are the evidence anchors.

## Scope limits and questions for the manuscript authors

1. Keep the thesis at the level of the tested stateless policies, one market institution, and finite configurations. The experiment does not test multi-turn memory, learning across periods, negotiation, adaptation, or broad claims about LLM cognition.
2. Do not claim that the auction is hierarchic or nearly decomposable, or that the results establish emergence in Simon’s technical sense. These would require separate operational definitions and evidence.
3. Present stable differences, variable effects, and unresolved comparisons together. A nonsignificant result does not establish equality; a varying result is not noise to be hidden.
4. Keep Bayesian C6 separate and pending: its joint model and priors have not been fitted or approved. Do not make the paper’s main framing depend on a C6 decision.
5. Before finalizing the literature review, decide whether the authors want a broader survey of a named intellectual tradition. Until then, do not label or criticize an unspecified “Chicago” position and do not claim that this provisional map is a complete history of the field.

**Citation form:** Simon (1962) / (Simon 1962), keyed to `Simon1962` in `Projects/AgenticCapital/references/bibliography.bib`. The bibliography record’s verification establishes source identity and metadata; the map’s substantive interpretation remains subject to author and research review.
