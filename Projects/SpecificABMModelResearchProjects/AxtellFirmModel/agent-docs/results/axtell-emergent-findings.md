# Axtell baseline — emergent findings (baseAgent Python oracle)

**Source:** `models/axtell_firms.py` (faithful port of Schuler's continuous-effort baseline,
snapshot commit in `../schuler-source/SOURCE_COMMIT.txt`). **Runner:** 8 seeds × 1000 agents ×
50 reporting periods (1000 asynchronous activations/period). Generated 2026-09-06. These are the
results the forthcoming article will report; they are produced by the in-session **Python oracle**
that the ENDO.js / C / Rust ports are validated against (Plan B M7).

> Honesty note (audit A5/A-SHOULD): these are stochastic finite-population results. They are **not**
> the objects Schuler's Lean proofs constrain — those bind the *continuous, deterministic
> best-response* structure (see `../lean-informalization-axtell.md`). Nothing here is machine-checked.

## 1. Firms emerge and coalesce from singletons

Every run starts as 1000 singleton firms. After 50 periods, a mean of **~378 firms** remain
(≈ 3.9 mean members) with a **largest firm of ~32 members** (max ~39 *within this 8-seed × 50-period
sweep*; single runs at other seeds/horizons vary — see `cross-port-equivalence.md`). Firm identities churn
perpetually — firms are founded (startups) and dissolved (emptied) throughout — while the aggregate
statistics stabilize. This is Axtell's core qualitative result: *stationary aggregate structure over
perpetual micro-level turnover.*

## 2. The firm-size distribution is heavy right-skewed (the headline result)

Pooled firm-size counts over 8 seeds (begin at many singletons, taper into a long tail):

| size | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | … | max |
|------|---|---|---|---|---|---|---|---|---|----|---|-----|
| firms | 1550 | 592 | 281 | 178 | 121 | 76 | 57 | 27 | 27 | 22 | … | 39 |

- **Singletons are 51%** of all firms; firms of size ≥ 10 are only **3.8%** — a strongly
  right-skewed, heavy-tailed distribution, consistent with Axtell's power-law / Zipfian size finding
  (`axtell1999emergence`, `axtell2001zipf`) and the broader firm-size literature
  (`simon1955skew`, `ijiri1977skew`, `sutton1997gibrat`).
- The counts fall by roughly a constant *ratio* per size step over the body of the distribution
  (1550 → 592 → 281 → 178 → 121), the fingerprint of an approximately scale-free / exponentially-
  tapered tail rather than a thin-tailed (e.g. Poisson) one.

## 3. Free-riding is the mechanism (effort collapses in large firms)

Mean effort settles at **~0.31** (of a maximum 1.0) and the **free-rider share** (agents supplying
effort ≤ 0.05) is **~0.51**. Under equal profit sharing, a member of a large firm captures only
`1/N` of the marginal product of its own effort, so its private optimum collapses toward zero
(verified analytically in `optimal_effort`: best-response effort falls as firm size rises). Free
riders proliferate in large firms, their output-per-member decays, and agents migrate away — the
large firm declines. This is precisely Axtell's destabilizing mechanism and matches the model's
"unstable Nash equilibria" framing.

## 4. Growth-rate dispersion vs. firm size — an HONEST negative result

Empirically (`stanley1996scaling`, `amaral1997scaling1`, `bottazzi2006explaining`), the standard
deviation of firm log-growth **decreases** with size (σ ∝ size^(−β), β ≈ 0.15–0.2). Measuring
firm-output log-growth for same-identity firms across adjacent periods, the bare baseline gives:

| begin size | 1 | 2 | 3 | 4 | 5 | 6 | 8 | 10 |
|------------|---|---|---|---|---|---|---|----|
| sd(log-growth) | 0.77 | 1.07 | 1.19 | 1.25 | 1.22 | 1.22 | 1.24 | 1.19 |

Dispersion **rises** from singletons then **flattens** — it does **not** reproduce the empirical
size–variance scaling law over this range. Two honest reasons: (a) persistent singletons sit near a
fixed best response, deflating their measured growth variance; (b) at this identity-tracking
resolution, membership churn (join/leave) dominates output changes for small firms. **This is a
genuine gap**, and a central research question for the article: *what minimal addition to the
continuous baseline (larger populations, alternative compensation, a different growth measure) is
needed to recover the Stanley/Amaral size–variance scaling?* We report it rather than suppress it.

## 5. Exact-pathwise recovery (the agentic-extension invariant)

With any configuration of Schuler's nine feature flags, the trajectory is **identical** to the
baseline trajectory (`test_exact_pathwise_recovery_all_flags_on`), because every extension operator
is an inert identity upstream (`Extensions.jl`) and here. "Including the agentic extension" therefore
means the flag scaffolding + operator-dispatch chain + extension state fields + this invariant — not
invented economics. The ON-path economics are **unspecified upstream**; any future ON behavior would
be author extrapolation, flagged as such.

## Reproduce

```bash
python3 models/axtell_firms.py                 # headline single run + trace
python3 -m pytest tests/test_axtell_firms.py   # 13 tests incl. recovery + emergent signature
```
Trace sample: `viz/samples/python-axtell.trace.json` (renders in `viz/index.html`, series panel).
