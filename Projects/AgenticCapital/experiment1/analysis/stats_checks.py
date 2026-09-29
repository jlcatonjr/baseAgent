#!/usr/bin/env python3
"""Independent recomputation of the statistical claims in the two round-2 reviews, and a check of the repaired
sizing design (planning-only pilot, fresh fixed-size confirmatory runs). Writes results/stats_checks_v5.json."""
import json, math, os
import numpy as np
from scipy import stats
N = stats.norm
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = {}
c_unadj = (N.ppf(.95) + N.ppf(.90)) ** 2
c_holm1 = (N.ppf(.99) + N.ppf(.90)) ** 2
out['coefficients'] = dict(unadjusted=c_unadj, first_holm_step_alpha_001=c_holm1)
d = 0.02
out['n_examples'] = {str(s): dict(spec_rule_8_56=max(20, math.ceil(8.56 * s * s / d * 1 / d)),
                                  exact_coefficient=max(20, math.ceil(c_unadj * s * s / d / d)),
                                  alpha_001=max(20, math.ceil(c_holm1 * s * s / d / d)),
                                  alpha_001_two_llm_cells=max(20, math.ceil(2 * c_holm1 * s * s / d / d)))
                     for s in (0.02, 0.04, 0.10)}
se = 0.04 / math.sqrt(35)
out['power_n35_s004'] = dict(nominal=2 * N.cdf(d / se - N.ppf(.95)) - 1, alpha_001=2 * N.cdf(d / se - N.ppf(.99)) - 1)
out['zero_event_bounds'] = dict(one_run_clustered_20_runs_ucb=1 - 0.05 ** (1 / 20), prob_all_zero_mu_010_n20=0.9 ** 20)
out['interaction_examples'] = dict(reviewer1=(0.50 - 0.05) - (0.952 - 30 / 408), reviewer2=(0 - 0) - (0.952 - 30 / 408))
out['delta_units'] = dict(symmetric=0.02 * 408, steep=0.02 * 220, share_of_zic_symmetric_shortfall=0.02 / (1 - 0.952))
out['price_cancellation'] = dict(mean_of_10_and_55=(10 + 55) / 2, rms_from_32_5=math.sqrt(((10 - 32.5) ** 2 + (55 - 32.5) ** 2) / 2))


def sim(retain_pilot, sigma, reps, rng, alpha=0.05, margin=0.02, pilot_n=10, lo=20, hi=1000):
    """One-sample equivalence against a known control, true difference exactly at the margin (the null boundary).
    The pilot sets n = clip(ceil(8.56 s^2 / margin^2)); the final ordinary t-TOST either pools the pilot runs
    (the v2.0 reading) or uses only fresh runs (the v2.1 design)."""
    pilot = rng.normal(margin, sigma, (reps, pilot_n))
    pv = pilot.var(1, ddof=1)
    n = np.minimum(hi, np.maximum(lo, np.ceil(8.56 * pv / margin ** 2))).astype(int)
    if retain_pilot:
        m2 = n - pilot_n
        mean2 = rng.normal(margin, sigma / np.sqrt(m2))
        ss2 = sigma ** 2 * rng.chisquare(m2 - 1)
        pm = pilot.mean(1)
        mean = (pilot_n * pm + m2 * mean2) / n
        ss = (pilot_n - 1) * pv + ss2 + pilot_n * (pm - mean) ** 2 + m2 * (mean2 - mean) ** 2
    else:
        mean = rng.normal(margin, sigma / np.sqrt(n))
        ss = sigma ** 2 * rng.chisquare(n - 1)
    s_e = np.sqrt(ss / (n - 1) / n)
    crit = stats.t.ppf(1 - alpha, n - 1)
    eq = (mean - crit * s_e > -margin) & (mean + crit * s_e < margin)
    r = float(eq.mean())
    return dict(false_equivalence=r, mc_se=math.sqrt(r * (1 - r) / reps), mean_n=float(n.mean()))


rng = np.random.default_rng(29)
out['internal_pilot'] = {}
for sigma in (0.03, 0.04, 0.06, 0.10):
    out['internal_pilot'][str(sigma)] = dict(pilot_retained=sim(True, sigma, 400000, rng),
                                             fresh_confirmatory=sim(False, sigma, 400000, rng))
json.dump(out, open(os.path.join(ROOT, 'results', 'stats_checks_v5.json'), 'w'), indent=1)
print(json.dumps(out, indent=1))
