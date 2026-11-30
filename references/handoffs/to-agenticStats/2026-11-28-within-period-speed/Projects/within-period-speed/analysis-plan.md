# Analysis plan: within-period speed of convergence (first application: Agentic Capital, Experiment 1)

1. **Question and estimand.** Descriptive. The thresholds (50%, 80%, 90%), the error levels ($\beta = 0.05$ for each
   one-sided bound, $\gamma = 0.05$ for the band), the turn range for $A$ ($T$ or $T_p$) and the treatment of markets
   where losses are possible are provisional, pending the research plan's open questions 1 to 3 and the method note
   (D2). The share of periods with $F_p \le 0$ is always reported. The question is how fast each trader type realizes a period's gains, for
   each language model and each benchmark, in each market setting. The estimands per setting are:
   - the mean time-weighted efficiency $A$ and delay loss $D$;
   - the distribution of turns to threshold of 50%, 80% and 90% of final gains ($\tau$);
   - the distribution of turns to threshold of 50%, 80% and 90% of maximum gains ($\kappa$), with "never" as
     its own outcome;
   - the mean level path $\bar E(t)$, with simultaneous sup-t bands from the run-level bootstrap at error level $\gamma$
     (simultaneous coverage $1 - \gamma$), once D1b records a source for the construction;
   - the trade-arrival hazard by turn, per trader at risk, with buyers and sellers modelled separately;
   - separately and descriptively, on the decision-opportunity clock, once the method note (D2) decides to build them:
     turns to threshold counted in opportunities (only where losses are impossible), and the acceptance probability
     by role.

   The plan makes no causal claim (`practice/causal-language.md`).
2. **Data.** These stay in the project's repository and are never copied here (agenticStats `CLAUDE.md`, rule 1;
   `GUIDE.md`). Their provenance is recorded there under `practice/data-provenance.md`:
   - per-turn trades of every run, rebuilt from the run journals for the language-model arms;
   - for the benchmarks, a re-execution of the final comparator block's seeds with an event recorder. Each run is
     checked identical to the record by its stored trace hash.
3. **Methods.** As chosen in the method note (D2). Each method is used only once its agenticStats entry is at least
   `unit-tested`. Where the research plan's section 5 checks it against two independent implementations (the
   hazard's logit fit (coefficients and model-based standard errors), its GEE fit (coefficients and sandwich standard
   errors), and Kaplan–Meier for truly censored data), the entry must be at
   least `cross-implemented`. The cluster bootstrap has one independent implementation in section 5 and is held to
   `unit-tested`. `unit-tested` alone does not certify the
   section 5 checks. The conventions listed in each entry are reported (`practice/estimation-reporting.md`).
4. **Inference.**
   - The run is the resampling unit (cluster bootstrap).
   - The bounded-mean bound (ast:0009) is reported only for run-level means. Where losses are possible, it is reported
     either after rescaling to the worst-case range derived from the menus and the value and cost schedule ($L$, with
     $T$ for delay loss; under $T_p$ every period is rescaled on that common range, which contains each period's
     own), or not at all, with the
     bootstrap interval alone (research plan, section 4).
   - Each model is compared with each benchmark separately, and models are never pooled.
   - Everything is descriptive: the analysis claims no confirmatory verdict. Each bound is one-sided at error level $\beta$,
     reported on its own and not read as a family. If bounds are read together, the split is stated (research plan,
     section 4).
5. **Validation.** Before use, the research plan's section 5 checks: synthetic recovery, cross-implementation,
   coverage, and the edge cases (periods with $F_p \le 0$, non-monotone paths, capped periods, a stop partway through a turn, early
   stopping, and periods that stop at turn 1, under either $T$ or $T_p$, which are kept), and, once D1b records a source and the band is built, the simultaneous coverage of the band for
   $\bar E(t)$. The decision-opportunity clock is descriptive only
   (turns to threshold counted in opportunities, and the acceptance probability). It is not a robustness check on
   the turn-clock results. Where losses are impossible the two clocks agree, and opportunity counts are in different units. Where losses are possible,
   it is not used for $\tau$ or $\kappa$ (research plan, section 3). These
   quantities are used only once the method note (D2) has decided to build them and they meet the item 3 rule.
6. **Deviations.** Any departure from this plan is recorded with its reason and date.
