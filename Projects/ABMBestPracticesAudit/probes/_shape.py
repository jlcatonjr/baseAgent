"""Shared across-run shape screen for the E-OUT-11 probes (specified by @abm-methodology-expert, 2026-10-12).

A screen, not a test: quantiles, Sarle's bimodality coefficient, the largest gap between sorted runs, boundary mass,
and how near the mean any run lies. A flag sends the histogram to a human reader; no flag is not proof of
unimodality at small n. (Sarle's coefficient is a method choice here; it is not cited in the report.)"""
import math


def shape(xs, lo=None, hi=None, bins=10):
    xs = sorted(float(x) for x in xs if x is not None and x == x)
    n = len(xs)
    if n == 0:
        return {"n": 0, "flag_multimodal": False, "flag_mean_in_gap": False}
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1)) if n > 1 else 0.0
    q = lambda p: xs[min(n - 1, int(round(p * (n - 1))))]  # noqa: E731
    out = {"n": n, "mean": m, "sd": sd, "min": xs[0], "q10": q(0.1), "median": q(0.5), "q90": q(0.9), "max": xs[-1]}
    lo_n = sum(1 for x in xs if x <= lo) if lo is not None else 0
    hi_n = sum(1 for x in xs if x >= hi) if hi is not None else 0
    out.update(at_or_below_lower=lo_n if lo is not None else None, at_or_above_upper=hi_n if hi is not None else None)
    span = xs[-1] - xs[0]
    if n < 4 or sd == 0 or span == 0:
        out.update(flag_multimodal=False, flag_mean_in_gap=False)
        return out
    m2 = sum((x - m) ** 2 for x in xs) / n
    g = sum((x - m) ** 3 for x in xs) / n / m2 ** 1.5
    k = sum((x - m) ** 4 for x in xs) / n / m2 ** 2 - 3
    bc = (g * g + 1) / (k + 3 * (n - 1) ** 2 / ((n - 2) * (n - 3)))
    gaps = [b - a for a, b in zip(xs, xs[1:])]
    i = max(range(len(gaps)), key=gaps.__getitem__)
    nearest = min(abs(x - m) for x in xs)
    hist = [0] * bins
    for x in xs:
        hist[min(bins - 1, int((x - xs[0]) / span * bins))] += 1
    minority = min(i + 1, n - i - 1)
    split = gaps[i] / span >= 0.3 and minority >= max(2, math.ceil(0.05 * n))
    both_bounds = lo is not None and hi is not None and lo_n >= 2 and hi_n >= 2
    in_gap = xs[i] < m < xs[i + 1]
    out.update(skew=g, excess_kurtosis=k, bimodality_coefficient=bc,
               largest_gap={"from": xs[i], "to": xs[i + 1], "share_of_range": gaps[i] / span,
                            "runs_below": i + 1, "runs_above": n - i - 1},
               nearest_run_to_mean_in_sd=nearest / sd, histogram={"lo": xs[0], "hi": xs[-1], "counts": hist},
               flag_multimodal=bool(split and (bc > 0.555 or in_gap)) or both_bounds,
               flag_mean_in_gap=bool(in_gap and nearest / sd > 0.5))
    return out
