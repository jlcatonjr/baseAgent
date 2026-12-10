#!/usr/bin/env python3
"""compare_runs.py: list the D5 coverage flags that a later run clears, and those it newly raises (D5-PLAN section 8,
30 November 2026: "each run-2 flag that run 3 clears is listed beside it, with the method change that cleared it, in a
companion file to the run-3 report").

Reads two runs' JSON (by default run 3's d5-coverage.run3-13a63b9f.json and the latest d5-coverage.json), matches
cells by design, statistic, run count and, for by-turn statistics, turn, and writes the comparison next to this file
(by default d5-coverage.run3-vs-run4.md). The committed d5-coverage.run2-vs-run3.md was made by this script's
version at commit 7cec351a (PR #570); --pair 2-3 regenerates its tables, with this version's wording. Statistic names are
mapped between runs (run 2's "R1 bootstrap" and "R2 bootstrap" are run 3's "R1 interval" and
"R2 interval"). It reads the two result files only, computes no statistic, and edits neither report.

Lifecycle: RETAINED FOR PROVENANCE. Created 2026-11-30.

Usage (from the repository root): python3 -I <this file> [--pair 2-3|3-4] [--earlier PATH] [--later PATH] [--out PATH]
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RENAME = {"R1 bootstrap": "R1 interval", "R2 bootstrap": "R2 interval"}
PAIRS = {   # earlier run, later run: (earlier file, later file, output file, method change)
    "2-3": ("d5-coverage.run2-22be66b0.json", "d5-coverage.run3-13a63b9f.json", "d5-coverage.run2-vs-run3.md",
            "the exact-set rule (agenticStats 13a63b9f): where fewer than 10 runs differ from the median, the exact "
            "interval is reported, with the bootstrap beside it"),
    "3-4": ("d5-coverage.run3-13a63b9f.json", "d5-coverage.json", "d5-coverage.run3-vs-run4.md",
            "the betting confidence interval (agenticStats 0a251523; Waudby-Smith and Ramdas 2024), added as rows of "
            "its own beside the bootstrap; the bootstrap code is unchanged, so the bootstrap rows should not move"),
}


def flagged(x, nominal):
    return bool(x["n_scored"]) and x["coverage_misses_counted"] + 2 * x["mc_se"] < nominal


def _exact_share(x, difference=False):
    """For a by-turn cell of the later run: the share of its replicates in which the turn was constant or exact (the
    exact interval was reported). None where the run recorded no regimes."""
    g = x.get("by_regime")
    if not g:
        return None
    n = sum(v["n_scored"] for v in g.values())
    if not n:
        return None
    share = lambda ks: sum(g[k]["n_scored"] for k in ks if k in g) / n
    return (share(("constant", "exact")), share(("one exact",)) if difference else None)


def cells(results, rename=None):
    """{(design, statistic, runs, turn or None): (coverage, flagged, exact share)} for every scored cell. The exact
    share is, for path cells, the pair (share of replicates with the turn constant or exact, share with one setting
    exact in a difference); for R1, R2 and differences, the "exact_share" field; otherwise None."""
    out = {}
    for r in results:
        stat = (rename or {}).get(r["statistic"], r["statistic"])
        runs = json.dumps(r["runs"])
        if "by_turn" in r:
            for t, x in enumerate(r["by_turn"], 1):
                if x["n_scored"]:
                    out[(r["design"], stat, runs, t)] = (x["coverage_misses_counted"], flagged(x, r["nominal"]),
                                                         _exact_share(x, "minus" in r["design"]))
        elif r["n_scored"]:
            out[(r["design"], stat, runs, None)] = (r["coverage_misses_counted"], flagged(r, r["nominal"]),
                                                    None if r.get("exact_share") is None else (r["exact_share"], None))
    return out


def _group(k):
    s = "R6 hazard" if k[1].startswith("R6") else k[1]
    return ("mixture" if k[0].startswith("MIX") else "run-1 designs", s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pair", default="3-4", choices=sorted(PAIRS))
    ap.add_argument("--earlier")
    ap.add_argument("--later")
    ap.add_argument("--out")
    a = ap.parse_args()
    pe, pl, po, CHANGE = PAIRS[a.pair]
    a.earlier = a.earlier or str(HERE / pe)
    a.later = a.later or str(HERE / pl)
    a.out = a.out or str(HERE / po)
    ne, nl = a.pair.split("-")
    E, Lt = json.loads(Path(a.earlier).read_text()), json.loads(Path(a.later).read_text())
    ce, cl = cells(E["results"], RENAME), cells(Lt["results"])
    common = sorted(set(ce) & set(cl), key=str)
    if a.pair == "3-4":   # the bootstrap code is unchanged, so every common (bootstrap) cell must reproduce exactly
        moved = [k for k in common if ce[k][0] != cl[k][0] or ce[k][1] != cl[k][1]]
        if moved:
            raise SystemExit(f"compare_runs: {len(moved)} run-3 cells differ in run 4, e.g. {moved[0]}; stopping")
        gone = sorted(set(ce) - set(cl), key=str)
        extra = [k for k in set(cl) - set(ce) if "betting" not in k[1]]
        if gone or extra:
            raise SystemExit(f"compare_runs: run 4 lacks {len(gone)} run-3 cells and adds {len(extra)} cells that are "
                             "not betting rows; stopping")
    cleared = [k for k in common if ce[k][1] and not cl[k][1]]
    raised = [k for k in common if cl[k][1] and not ce[k][1]]
    kept = [k for k in common if ce[k][1] and cl[k][1]]
    only_e = sorted(set(ce) - set(cl), key=str)
    only_l = sorted(set(cl) - set(ce), key=str)
    sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    L = [f"# D5 coverage: run {ne} flags that run {nl} clears, and run {nl}'s new flags", "",
         "Generated by `compare_runs.py` (this folder) from the two runs' result files. It computes no statistic.",
         f"Earlier: `{Path(a.earlier).name}` (agenticStats {E['meta']['agenticstats'][:8]}; sha256 {sha(a.earlier)[:16]}).",
         f"Later: `{Path(a.later).name}` (agenticStats {Lt['meta']['agenticstats'][:8]}; sha256 {sha(a.later)[:16]}).",
         "", f"Method change between them: {CHANGE}.", "",
         f"**The earlier run flagged {sum(v[1] for k, v in ce.items() if 'betting' not in k[1])} non-betting-row cells (bootstrap rows, the bounded-mean bound and the hazard); "
         f"the later run flags {sum(v[1] for k, v in cl.items() if 'betting' not in k[1])} non-betting-row cells and "
         f"{sum(v[1] for k, v in cl.items() if 'betting' in k[1])} betting-row cells (reported separately, never "
         f"pooled).** Of the {len(common)} cells in both runs, {len(cleared)} are cleared by "
         f"the later run, {len(raised)} are newly flagged, and {len(kept)} stay flagged. Cells only in the earlier "
         f"run: {len(only_e)}; only in the later run: {len(only_l)}." + (" The later run clears nothing; the sections on "
         "cleared cells below are empty by construction." if not cleared and not raised else ""), "",
         "**Read the residual flags first.** The table below gives flags by statistic in both runs. Where a statistic's",
         "flags do not fall, the method change does not fix it on this grid.", "",
         "Both runs use the same replicate draws and seeds, so every difference here comes from the code change, not",
         "from Monte Carlo noise. The later run is therefore not an independent check. The method change was chosen",
         "partly from the earlier runs' results on this same grid, so the later run's coverage here may be optimistic",
         "(D5-PLAN section 8). Each cleared cell is listed with its exact share in the later run: the share of its replicates",
         "in which the exact interval was reported (the turn or values constant, or exact) and, for a difference path,",
         "the share in which one setting was",
         "exact (a hybrid interval), which together show whether the rule acted there. A cell whose exact columns are",
         "blank or exactly zero was cleared by some other part of the code change; both are listed at the end, with",
         "the cells where the rule acted in fewer than 5% of replicates. A cell is flagged when its coverage plus two",
         "Monte Carlo SEs is below nominal: about 0.935 for a 95% interval at 1,000 replicates. Many clearances are",
         "small moves across that line.", "",
         "## Flags by statistic", "", "| designs | statistic | cells | flagged, earlier | flagged, later |",
         "|---|---|---|---|---|"]
    by = {}
    for k in common:
        g = by.setdefault(_group(k), [0, 0, 0])
        g[0] += 1; g[1] += ce[k][1]; g[2] += cl[k][1]
    for g, (n, fe, fl) in sorted(by.items()):
        L.append(f"| {g[0]} | {g[1]} | {n} | {fe} | {fl} |")
    L.append("")
    if only_l:
        new = {}
        for k in only_l:
            g = new.setdefault(_group(k), [0, 0, 1.0])
            g[0] += 1; g[1] += cl[k][1]; g[2] = min(g[2], cl[k][0])
        L += ["## Cells only in the later run, by statistic", ""]
        if a.pair == "3-4":
            L += ["Every cell common to both runs reproduces exactly (checked; the comparison stops otherwise), so the",
                  "bootstrap rows of run 4 are run 3's. Run 4's new cells are the betting rows, below. The sections on",
                  "cleared cells and exact shares further down apply to the common cells, of which none changed.", ""]
        L += ["The flag rule detects only undercoverage, so a conservative interval shows 0 flags; minimum coverage is",
              "given beside it. Widths, and their ratios to the bootstrap's, are in d5-coverage.md; how to read them is in",
              "d5-coverage.run4-notes.md.",
              "", "| designs | statistic | cells | flagged | minimum coverage |", "|---|---|---|---|---|"]
        for g, (n, fl, mn) in sorted(new.items()):
            L.append(f"| {g[0]} | {g[1]} | {n} | {fl} | {mn:.3f} |")
        L.append("")
    for title, keys in (("Cleared by the later run", cleared), ("Newly flagged by the later run", raised)):
        L += [f"## {title}", "",
              "| design | statistic | runs | turn | earlier coverage | later coverage | later exact share | "
              "later one-exact share |", "|---|---|---|---|---|---|---|---|"]
        for k in sorted(keys, key=lambda k: (k[0], k[1], json.loads(k[2]), k[3] or 0)):
            e = cl[k][2]
            ex = "" if e is None else f"{e[0]:.3f}"
            oe = "" if e is None or e[1] is None else f"{e[1]:.3f}"
            L.append(f"| {k[0]} | {k[1]} | {k[2]} | {k[3] or ''} | {ce[k][0]:.3f} | {cl[k][0]:.3f} | {ex} | {oe} |")
        L.append("")
    acted = lambda e: 0.0 if e is None else e[0] + (e[1] or 0.0)
    plain = [k for k in cleared if cl[k][2] is None or acted(cl[k][2]) == 0]
    weak = [k for k in cleared if cl[k][2] is not None and 0 < acted(cl[k][2]) < 0.05]
    line = lambda k: (f"- {k[0]}, {k[1]}, runs {k[2]}{', turn ' + str(k[3]) if k[3] else ''}: "
                      f"{ce[k][0]:.3f} to {cl[k][0]:.3f}")
    L += ["## Cleared cells with no exact share recorded, or exactly zero", "",
          f"{len(plain)} of the {len(cleared)} cleared cells. Band rows carry no per-row share (their mean exact",
          "turns are in d5-coverage.md's band table). A by-turn cell with shares of exactly zero changed for a reason",
          "other than the exact interval at that turn: some other part of the code change.", ""]
    L += [line(k) for k in plain] + [""]
    L += ["## Cleared cells where the rule acted in fewer than 5% of replicates", "",
          f"{len(weak)} of the {len(cleared)} cleared cells. Their clearance owes little to the exact interval at that",
          "turn.", ""]
    L += [line(k) for k in sorted(weak, key=lambda k: (k[0], k[1], json.loads(k[2]), k[3] or 0))] + [""]
    Path(a.out).write_text("\n".join(L))
    print(json.dumps({"common": len(common), "cleared": len(cleared), "raised": len(raised), "kept": len(kept),
                      "only_earlier": len(only_e), "only_later": len(only_l)}))


if __name__ == "__main__":
    main()
