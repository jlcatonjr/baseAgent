# B2 · 01 · Sources, by design question (2026-10-28)

A short literature section, organised by the design questions the prototypes had to answer. Every source is in
`references/bibliography.bib` (19 entries, verified against Crossref or, for Kornhauser et al., the JASSS page). The
claims below are kept to each source's central argument; they motivate design choices and are not evidence about
Experiment 1. Citations are Chicago author-date.

## Graphical perception and encoding

Cleveland and McGill (1984) ranked elementary perceptual tasks by how accurately people decode them and found that
judging position along a common scale is more accurate than judging length, angle or area. Heer and Bostock (2010)
reproduced the core of these rankings with crowdsourced participants. The prototypes' charted numbers follow this:
the contrast panel draws each estimate and its intervals as positions on one axis against the margin band, and the
unusable-replies view draws each cell's rate as a dot on a common rate axis within its facet, not as bars or areas.
The tiered view also shows numbers, mostly as text: among them, in its descriptive band, the institution interaction's
estimate and 95% interval, which are registered but outside the confirmatory family.

## Uncertainty display

Surveys of uncertainty-visualisation evaluation show that the way uncertainty is drawn changes what readers infer, and
that evaluations differ widely in what they measure (Hullman et al. 2019). Correll and Gleicher (2014) showed that
conventional error bars invite systematic misreadings of mean-and-error data, for example reading values inside the
bar as more likely than they are, and they favoured encodings such as gradient and violin plots. The contrast panel
still draws its intervals as bars; the encodings Correll and Gleicher favour are untested here. Padilla et al. (2018) argue that a visualisation shapes the decision a reader makes
with it, so a display should be designed around the decision it informs.

For Experiment 1 the decision is the registered three-way rule, which uses two intervals. A single interval would
present the wrong decision rule, so the contrast panel draws both levels, labels each with the verdict it decides, and
shows the rule's text on focus. The unusable-replies view labels its intervals "calls treated as independent, so too
narrow", because the reader's inference depends on knowing how the interval was built.

Hypothetical outcome plots, which animate draws from the sampling or posterior distribution, helped readers judge
reliability of ordering and trends better than static error bars in controlled studies (Hullman, Resnick and Adar 2015;
Kale et al. 2019). They are a possible extension for the Bayesian secondary analysis (needs row 2), not a replacement
for the registered intervals.

## Coordinated views and brushing

Linking several views so that a selection in one highlights the same records in others is a long-standing technique for
exploratory analysis (Buja, Cook and Swayne 1996; Roberts 2007), and filtering and selection on demand are core
interactions in visual analysis (Shneiderman 1996; Heer and Shneiderman 2012). Here the linking is deliberately
confined: in the unusable-replies view a timeline brush filters only its own model's facet. A brush that crossed facets
would place several models' runs in one selection and invite exactly the pooled comparison the registered plan rules
out. Linking would be allowed within a model's facet and between the contrast panel and the tiered view for the same
model; the second is proposed (04), not built: the two prototypes are separate pages today.

## Multiverse and explorable analyses, and pre-registration

Multiverse analysis reports results across the set of defensible analytic choices to show how much a conclusion depends
on them (Steegen et al. 2016); explorable multiverse papers let readers move through those choices interactively
(Dragicevic et al. 2019), and tools such as Boba support authoring and visualising them (Liu et al. 2021).
Pre-registration is complementary, with a different emphasis: it separates confirmatory analyses fixed in advance from
exploratory ones, and holds that the two must be distinguishable when results are reported (Nosek et al. 2018).

Experiment 1 is pre-registered, so the tiered view keeps the registered result apart and does not present robustness
checks and diagnostics as equal alternatives to it. The confirmatory band is fixed in place, can't be
hidden or reordered, and holds nothing else; the temperature-zero, diagnostic, side-run and descriptive bands qualify or
describe it. The multiverse literature informs the lower bands (show what else was run, and how it came out) without
granting them confirmatory standing.

## Graphical inference

Wickham et al. (2010) propose testing whether a pattern seen in a plot is real by hiding the true plot among "null"
plots generated under a null model: if viewers cannot pick it out, the pattern may be noise. The point bears on the
unusable-replies view, where many cells per model invite reading structure into variation. That page states that its
rates are descriptive, produced before any outcome, and not a test, and shows n beside every rate. A line-up check is a
possible addition if collaborators want to probe an apparent pattern.

## ABM output analysis

Lee et al. (2015) review the difficulties of analysing ABM output, including the need for enough replications, for
attention to variation across runs rather than single trajectories, and for clear reporting. Kornhauser, Wilensky and
Rand (2009) give design guidelines for ABM visualisation, for example simplifying the display and using colour and shape
deliberately so the model's behaviour is legible; they inform how any future trace view is drawn. The decision not to
build a CDA trace replay rests instead on the catalogue's E-OUT-03 (one replayed run reads as an anecdote) and on Lee
et al.'s point about variation across runs, which is also why the `viz/` reuse path requires a several-seed strip.

## Design validation

Munzner (2009) describes visualisation design as nested levels (domain problem, data and task abstraction, encoding and
interaction, algorithm), each with its own threats and validation methods. The B2 method follows that nesting: the
needs matrix characterises the domain problem; the honesty constraints fix the abstraction; the prototypes instantiate
candidate encodings, and no reader has yet tested them; and the Playwright, mutation and UX checks validate the
implementation. Munzner places encoding validation in studies with users. Scoring by the intended readers (03) is a
first, informal step toward that, and it is still to come.

Reference metadata verified 2026-10-28 against Crossref and JASSS; the entries are in `references/bibliography.bib`.

## References

- Buja, Andreas, Dianne Cook, and Deborah F. Swayne. 1996. "Interactive High-Dimensional Data Visualization." *Journal of Computational and Graphical Statistics* 5 (1): 78–99. https://doi.org/10.1080/10618600.1996.10474696.
- Cleveland, William S. and Robert McGill. 1984. "Graphical Perception: Theory, Experimentation, and Application to the Development of Graphical Methods." *Journal of the American Statistical Association* 79 (387): 531–554. https://doi.org/10.1080/01621459.1984.10478080.
- Correll, Michael and Michael Gleicher. 2014. "Error Bars Considered Harmful: Exploring Alternate Encodings for Mean and Error." *IEEE Transactions on Visualization and Computer Graphics* 20 (12): 2142–2151. https://doi.org/10.1109/TVCG.2014.2346298.
- Dragicevic, Pierre, Yvonne Jansen, Abhraneel Sarma, Matthew Kay, and Fanny Chevalier. 2019. "Increasing the Transparency of Research Papers with Explorable Multiverse Analyses." In *Proceedings of the 2019 CHI Conference on Human Factors in Computing Systems*, 1–15. ACM. https://doi.org/10.1145/3290605.3300295.
- Heer, Jeffrey and Ben Shneiderman. 2012. "Interactive Dynamics for Visual Analysis." *Communications of the ACM* 55 (4): 45–54. https://doi.org/10.1145/2133806.2133821.
- Heer, Jeffrey and Michael Bostock. 2010. "Crowdsourcing Graphical Perception: Using Mechanical Turk to Assess Visualization Design." In *Proceedings of the SIGCHI Conference on Human Factors in Computing Systems*, 203–212. ACM. https://doi.org/10.1145/1753326.1753357.
- Hullman, Jessica, Paul Resnick, and Eytan Adar. 2015. "Hypothetical Outcome Plots Outperform Error Bars and Violin Plots for Inferences about Reliability of Variable Ordering." *PLOS ONE* 10 (11): e0142444. https://doi.org/10.1371/journal.pone.0142444.
- Hullman, Jessica, Xiaoli Qiao, Michael Correll, Alex Kale, and Matthew Kay. 2019. "In Pursuit of Error: A Survey of Uncertainty Visualization Evaluation." *IEEE Transactions on Visualization and Computer Graphics* 25 (1): 903–913. https://doi.org/10.1109/TVCG.2018.2864889.
- Kale, Alex, Francis Nguyen, Matthew Kay, and Jessica Hullman. 2019. "Hypothetical Outcome Plots Help Untrained Observers Judge Trends in Ambiguous Data." *IEEE Transactions on Visualization and Computer Graphics* 25 (1): 892–902. https://doi.org/10.1109/TVCG.2018.2864909.
- Kornhauser, Douglas, Uri Wilensky, and William Rand. 2009. "Design Guidelines for Agent Based Model Visualization." *Journal of Artificial Societies and Social Simulation* 12 (2): 1. https://www.jasss.org/12/2/1.html.
- Lee, Ju-Sung, Tatiana Filatova, Arika Ligmann-Zielinska, Behrooz Hassani-Mahmooei, Forrest Stonedahl, Iris Lorscheid, Alexey Voinov, J. Gary Polhill, Zhanli Sun, and Dawn C. Parker. 2015. "The Complexities of Agent-Based Modeling Output Analysis." *Journal of Artificial Societies and Social Simulation* 18 (4): 4. https://doi.org/10.18564/jasss.2897.
- Liu, Yang, Alex Kale, Tim Althoff, and Jeffrey Heer. 2021. "Boba: Authoring and Visualizing Multiverse Analyses." *IEEE Transactions on Visualization and Computer Graphics* 27 (2): 1753–1763. https://doi.org/10.1109/TVCG.2020.3028985.
- Munzner, Tamara. 2009. "A Nested Model for Visualization Design and Validation." *IEEE Transactions on Visualization and Computer Graphics* 15 (6): 921–928. https://doi.org/10.1109/TVCG.2009.111.
- Nosek, Brian A., Charles R. Ebersole, Alexander C. DeHaven, and David T. Mellor. 2018. "The Preregistration Revolution." *Proceedings of the National Academy of Sciences* 115 (11): 2600–2606. https://doi.org/10.1073/pnas.1708274114.
- Padilla, Lace M., Sarah H. Creem-Regehr, Mary Hegarty, and Jeanine K. Stefanucci. 2018. "Decision Making with Visualizations: A Cognitive Framework across Disciplines." *Cognitive Research: Principles and Implications* 3 (1): 29. https://doi.org/10.1186/s41235-018-0120-9.
- Roberts, Jonathan C.. 2007. "State of the Art: Coordinated & Multiple Views in Exploratory Visualization." In *Fifth International Conference on Coordinated and Multiple Views in Exploratory Visualization (CMV 2007)*, 61–71. IEEE. https://doi.org/10.1109/CMV.2007.20.
- Shneiderman, Ben. 1996. "The Eyes Have It: A Task by Data Type Taxonomy for Information Visualizations." In *Proceedings 1996 IEEE Symposium on Visual Languages*, 336–343. IEEE. https://doi.org/10.1109/VL.1996.545307.
- Steegen, Sara, Francis Tuerlinckx, Andrew Gelman, and Wolf Vanpaemel. 2016. "Increasing Transparency Through a Multiverse Analysis." *Perspectives on Psychological Science* 11 (5): 702–712. https://doi.org/10.1177/1745691616658637.
- Wickham, Hadley, Dianne Cook, Heike Hofmann, and Andreas Buja. 2010. "Graphical Inference for Infovis." *IEEE Transactions on Visualization and Computer Graphics* 16 (6): 973–979. https://doi.org/10.1109/TVCG.2010.161.
