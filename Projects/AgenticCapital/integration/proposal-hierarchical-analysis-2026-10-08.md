**Subject:** FYI: I'm going to run a hierarchical analysis on the side, not a request to change A10

*Draft for John to send. Strip this paragraph before sending.*
- *Raised by John while reviewing the Statistical analysis plan section of the manuscript draft
  (`Projects/AgenticCapital/paper/manuscript.Rmd` §3.9). Written by Claude with John.*
- *This is a heads-up, not a decision request. John's call: keep A10 as registered for the actual
  confirmatory data collection, don't delay the first model's screen/pilot/plan/runs on this. John will
  run the hierarchical analysis himself, on the side, and report back with what it shows before anyone
  proposes changing anything that's approved.*
- *Nothing here edits `experiment1/spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md` A10, which stays the
  registered, Jim-approved, Kevin-decided analysis contract (v3.4).*
- *Every claim about what A10 currently says is cited to its line in the spec, checked by grep, not
  from memory.*

Hi Kevin and Jim,

**What A10 registers now.** For each model, eight confirmatory contrasts (C1-C8), each decided at a
fixed level of α/8 = 0.625% (`EXPERIMENT_1_SPEC_PART_A_CONTENT.md:1071-1072`), with studentized-bootstrap
intervals computed independently per contrast at the run level. Models are never pooled
(`EXPERIMENT_1_SPEC_PART_A_CONTENT.md:1068`). The spec names the choice explicitly: "Bonferroni is used
because it is transparent: a fixed level per contrast. (Holm's procedure would also be valid for a
properly specified family of hypotheses; it is not needed here.)" (line 1072). Two weaknesses are
already declared, not hidden: the bootstrap intervals' coverage is approximate, so the 0.625%/5% targets
are "a design target checked by simulation, not a finite-sample guarantee" (line 1075), and the
**rare-failure limitation** (line 1237) means the procedure cannot see a failure mode absent from the
realized sample, which is why every claim it could reverse carries a **collapse-sensitivity** qualifier
bolted on afterward (line 1252), not built into the estimate itself.

**Is this too crude? Probably fine for now, but worth checking.** The Bonferroni split and the
per-contrast bootstrap are both honest about their own limits (that's the point of the two declared
weaknesses above), and nothing below is a claim that A10 is broken or that the first model's runs
should wait on this. It's the simplest tool available, not a considered statistical design, and a
hierarchical (multilevel) model would address the same problems from inside the model rather than by
post-hoc correction, which is worth knowing even if the answer turns out to be "doesn't change much":

1. **Partial pooling instead of isolation.** Right now each of the eight contrasts, and each model, is
   analyzed on its own 60+ run sample, with no sharing of information across worlds or across the five
   informed controls. A model with run-level outcomes (efficiency, price error) nested in parameterization,
   nested in world, nested in LLM model, lets a sparse cell borrow strength from the others instead of
   standing entirely alone.
2. **Multiple comparisons as shrinkage, not division.** Gelman, Hill, and Yajima (2012, "Why We (Usually)
   Don't Have to Worry About Multiple Comparisons") make the case directly: a multilevel model's partial
   pooling already shrinks noisy per-contrast estimates toward a common distribution, which does
   Bonferroni's job adaptively, from the data, instead of by a fixed 1/8 split decided in advance.
3. **The rare-failure problem, modeled rather than appended.** A latent collapse-probability parameter per
   model/world (itself partially pooled across models) turns the current collapse-sensitivity statement
   from a descriptive add-on into an actual estimated quantity with a posterior, which is a more honest
   way to say what we currently only gesture at.
4. **A posterior instead of three bins.** The current equivalent / materially-higher / materially-lower
   trichotomy forces a hard call at a margin. A posterior over the effect size gives the margin-crossing
   probability directly; the registered margins (δ = 0.02 efficiency, 2 price units, etc.) become decision
   thresholds applied to that posterior, not interval-containment rules.

**What would not change.** The execution-validity layer (replay, the Lean-checked market-mechanics
correspondence, service-identity checks) is orthogonal to which statistical model sits on top of the
measures, and nothing here touches it.

**A rough sketch**, for concreteness, not as a finished spec: for a continuous measure (efficiency, price
error) on run i in parameterization j, world k, model m:

```
y_ijkm ~ Normal(mu_jkm, sigma_m)
mu_jkm = alpha_m + beta_world[k] + beta_arm[j] + beta_world_arm[k,j]
alpha_m, beta_* ~ partially pooled (hierarchical priors, shared across models/worlds/arms)
```

with a second, mixture component added for the collapse problem: each run's efficiency is drawn either
from the model above or, with probability pi_m (a per-model latent collapse rate, itself pooled across
models via a weak prior), from a near-zero-efficiency failure distribution. pi_m's posterior is then the
model-estimated version of what the rare-failure limitation currently only bounds descriptively.

**What adopting this would cost**, to be clear-eyed about it:
- A re-specification of A10's "analysis contract," which is Kevin's call, and a new Jim review, since it
  changes the registered, code-implemented decision procedure (`analysis/analysis.py`,
  `analysis/analyze.py`).
- A new calibration pass analogous to the current one (`analysis/calibration.py`,
  `results/calibration_v7.json`), now checking posterior calibration (e.g. simulation-based calibration)
  instead of bootstrap false-claim rates.
- Priors to defend, and a software dependency (Stan, brms, or similar) the current pipeline does not
  have.
- Losing some of what Bonferroni was chosen for: a result a reader can check by hand, with no model to
  trust beyond the bootstrap itself.

**What I'm actually doing.** Nothing here blocks or changes A10. The eight contrasts stay the registered
confirmatory analysis, exactly as approved, for the first model's screen, pilot, plan, and confirmatory
runs. On my own time, separately, I'm going to fit the hierarchical sketch above against the control
data we already have (44,000 runs, `results/controls_v15.json` and
`results/controls_v15_runs.jsonl.gz`, run-level, no new collection needed) and see what it actually
shows: whether the partial pooling changes any cell's estimate materially, and whether the
mixture component's posterior collapse rate lines up with what the rare-failure calculation already
bounds descriptively. That's a cheap, reversible check, since it only touches data already collected
and doesn't need a software or process change to run it once as an exploration.

I'll report back with what I find. If it turns out to matter, say the posterior collapse rate tells us
something the sensitivity qualifier doesn't, or the pooled estimates move a cell's call, I'll bring a
concrete, data-backed case for adding it as a registered secondary analysis, run alongside the frozen
C1-C8 family and never replacing it. If it doesn't move anything, we've lost nothing but a side
exploration, and confirmed that the current approach, crude as it is, is fine for this study. Either way,
nothing about the current plan or timeline changes in the meantime.

John
