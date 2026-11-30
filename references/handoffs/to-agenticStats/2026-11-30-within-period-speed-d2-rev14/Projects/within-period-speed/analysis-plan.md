# Analysis plan: within-period speed of convergence (first application: Agentic Capital, Experiment 1)

1. **Question and estimand.** Descriptive. The thresholds (50%, 80%, 90%, 95%), the error levels ($\beta = 0.05$ for each
   one-sided bound, $\gamma = 0.05$ for the band), the turn range for $A$ (all $T$ turns) and the treatment of markets
   where losses are possible (reported and flagged) are as the method note (D2, §2 and §3.4) proposes, and
   stay provisional until the authors' review of D2. The share of periods with $F_p \le 0$ is always reported. The question is how fast each trader type realizes a period's gains, for
   each language model and each benchmark, in each market setting. The estimands per setting are:
   - the mean time-weighted efficiency $A$ and delay loss $D$;
   - the distribution of turns to threshold of 50%, 80%, 90% and 95% of final gains ($\tau$);
   - the distribution of turns to threshold of 50%, 80%, 90% and 95% of maximum gains ($\kappa$), with "never" as
     its own outcome, and each period's attainable share $E^{*}$ (D2, §2), so that a "never" forced by the menus is
     flagged unattainable;
   - the mean level path $\bar E(t)$, with simultaneous sup-t bands from the run-level bootstrap at error level $\gamma$
     (nominal simultaneous coverage $1 - \gamma$; D1b records the source's bootstrap band as asymptotically equivalent to its sup-t band when the bootstrap is valid and the bootstrap standard errors are consistent), built as D1b records (`04-literature-search.md`; the source read in its working-paper version), with pointwise
     intervals reported beside it, labelled pointwise (D2, §1, R5); for a comparison, the difference path, with the difference band (D2, §3.3);
   - the trade-arrival hazard by turn bin (D2, §3.1), per trader at risk, with buyers and sellers modelled separately;
   - the decision-opportunity clock (turns to threshold counted in opportunities, and the acceptance probability by
     role) is not an estimand: the method note (D2, §3.5) does not build it. If the project computes it, it is
     labelled descriptive and used for turns to threshold only where losses are impossible.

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
   - The bounded-mean bound (ast:0009) is reported only for run-level means, within runs of equal $P$ (D2, §2). Where losses are possible, it is reported
     after rescaling to the worst-case range derived from the menus and the value and cost schedule ($L$, with $T$
     for delay loss), and the setting is flagged with its share of non-monotone paths (D2, §3.4; the research
     plan's section 4 also allows leaving such settings out of the bound).
   - Before any statistic, every $A_p$ and $D_p$ is checked against its range (D2, §5, the $L$ row; ends included, exact in
     rational arithmetic, else a stated tolerance), and a value outside stops the analysis. Before R5, the analysis
     checks that each setting's analysed runs share one $P$, and otherwise does not report that setting's own R5 and
     refers it to the authors (provisional); comparisons at a shared $P$ go ahead (D2, §2).
   - Each model is compared with each benchmark separately, and models are never pooled.
   - Every comparison is made at a value of $P$ both settings have, one for each shared value, each read on its own;
     runs at a value of $P$ the other setting lacks are left out and counted, and a comparison with no shared $P$ is not
     reported (D2, §2). A run that ended with fewer periods than its design is analysed at its realised $P$ and
     counted; no primary $P$ is named (D2, §2, recorded 29 November 2026, 23:00 local; 04:00Z on 30 November). Where the other setting has only the designed
     $P$, the comparison is complete-case at that $P$, and the truncated runs are counted beside it; where any run is
     truncated, the application decides, before any statistic of that run's setting or of any setting compared with it, whether
     it reports either remedy of D2, §2, records the decision here, and fixes $P'$ by a rule. It establishes from its
     execution records, named by commit or hash, whether any executed run was not published, counts such runs or
     reports "not established", and lists any replaced run with the reason (D2, §2). Any change, including one made
     after the authors' review or after data are read, is a dated deviation (item 6).
   - Everything is descriptive: the analysis claims no confirmatory verdict. Each bound is one-sided at error level $\beta$,
     reported on its own and not read as a family unless that is recorded in advance (D2, §4, item 2). If bounds or intervals are read together, the split is equal unless weights are recorded with $m$; $m$ counts
     every one recorded, reported or not, and is recorded here in a commit, with the outcome knowledge held then (the files or commits read), before
     their results are seen; a joint claim not so recorded takes $m$ = every interval, bound and band in its table as
     fixed here before results, or carries no level. The
     resample minimum is met at the split level, $B' \ge 2m/\beta - 1$; $\gamma$ is divided the same way for bands
     read together, with $B \ge \max(m/\gamma - 1,\ 2m/\beta - 1)$ where one $m$ covers both (research plan, section 4; D2, §4, item 2 and §5).
5. **Validation.** Before use, the research plan's section 5 checks, with the checks the method note adds (D2, §3.6): synthetic recovery, cross-implementation,
   coverage, and the edge cases (periods with $F_p \le 0$, non-monotone paths, capped periods, a stop partway through a turn, early
   stopping, and periods that stop at turn 1, under either $T$ or $T_p$, which are kept), and the simultaneous coverage of the band for
   $\bar E(t)$ and of the difference band. The source gives no result for the difference band (D2, §3.6, item 6). The decision-opportunity clock is descriptive only
   (turns to threshold counted in opportunities, and the acceptance probability). It is not a robustness check on
   the turn-clock results. Where losses are impossible the two clocks agree, and opportunity counts are in different units. Where losses are possible,
   it is not used for $\tau$ or $\kappa$ (research plan, section 3). The method
   note (D2, §3.5) does not build them, so they never meet the item 3 rule and carry no catalogue status.
6. **Deviations.** Any departure from this plan is recorded with its reason, its date and the outcome knowledge held
   when it was made.
