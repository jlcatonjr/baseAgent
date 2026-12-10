"""The pre-registered analysis of the recommendation-4 sub-study (report #16 §8; plan
tmp/by-week/2026-W40/battery-rec4-framing-substudy). Frozen before any paid call (ANALYSIS_FROZEN.json records the hash
of this file, arms.mjs, classify.mjs and the panels). Description, not a confirmatory family.

  * per arm: usable rate with a 95% Clopper-Pearson interval; the shares of echo, refusal, cut_structure,
    cut_before_number, prose and empty; the lenient-parse rate; the confusion flags; mean prompt tokens; served
    providers and models. Infrastructure failures (no reply) are left out of every denominator and counted;
  * paired effects on Panel P (exact McNemar on the discordant pairs), Holm within each family:
      framing family (per model and temperature): cda vs none and cda vs market, at each answer type (6 tests);
      answer family: free vs grid and grid vs menu, at each framing (6 tests), on the strict usable count and again
      on the echo-tolerant count (usable or a reply that repeats a listed line);
    an effect is ATTRIBUTED only if |paired difference| >= 0.10 and the Holm-adjusted p < 0.05; otherwise "not
    separated";
  * the 3x3 usable table (framing x answer) for llama T=0, llama T=1 and mistral-nemo T=0;
  * the action line: A0.cda.free (no action line) vs L0.cda.free (paired);
  * the cap: the class breakdown of every cap-8 failure, and cap 64 vs cap 8 on the two arms run at both (strict and
    lenient). A failure is attributed to the cap only on the cap-64 lenient evidence;
  * the reproduction: RU's usable rate against the band 0.28 +/- 0.10 ("consistent" or "not reproduced"); the provider
    contrast RU vs RP (paired, Panel N; RP is RU's request plus the provider pin, nothing else); the panel bridge RP vs
    A0.cda.free and vs L0.cda.free (unpaired, rates only);
  * temperature: L1 vs L0 per arm (paired; Holm over the 9).

Usage: python3 analyze_framing.py <dir>   (dir relative to this file: dryrun or sealed; reads classified.jsonl, writes
analysis.json and prints a summary)
"""
import collections
import json
import pathlib
import sys

from scipy.stats import beta, binomtest

FRAMINGS, ANSWERS = ('cda', 'market', 'none'), ('free', 'grid', 'menu')
BAND = (0.18, 0.38)                       # 0.28 +/- 0.10
ATTRIBUTE_PP, ALPHA = 0.10, 0.05
CLASSES = ('usable', 'echo', 'refusal', 'cut_structure', 'cut_before_number', 'prose', 'empty')
HERE = pathlib.Path(__file__).resolve().parent
USABLE = lambda r: r['cls'] == 'usable'                                    # noqa: E731
TOLERANT = lambda r: r['cls'] in ('usable', 'echo')                       # noqa: E731


def cp(k, n, a=0.05):
    if n == 0:
        return (None, None)
    return (0.0 if k == 0 else float(beta.ppf(a / 2, k, n - k + 1)),
            1.0 if k == n else float(beta.ppf(1 - a / 2, k + 1, n - k)))


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run = [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - rank) * ps[i]))
        adj[i] = run
    return adj


def load(d):
    rows = [json.loads(l) for l in (HERE / d / 'classified.jsonl').read_text().splitlines() if l.strip()]
    by, infra = collections.defaultdict(dict), collections.Counter()
    for r in rows:
        if r['cls'] == 'infrastructure':
            infra[r['arm']] += 1
            continue
        by[r['arm']][r['state']] = r
    return by, infra


def arm_summary(rs):
    rs = list(rs.values())
    n = len(rs)
    k = sum(r['cls'] == 'usable' for r in rs)
    lo, hi = cp(k, n)
    pt = [r['prompt_tokens'] for r in rs if r['prompt_tokens'] is not None]
    return dict(n=n, usable=k, rate=k / n if n else None, ci95=[lo, hi],
                shares={c: sum(r['cls'] == c for r in rs) / n for c in CLASSES},
                lenient_rate=sum(r['lenient'] is not None for r in rs) / n,
                flags=dict(collections.Counter(f for r in rs for f in r['flags'])),
                mean_prompt_tokens=sum(pt) / len(pt) if pt else None,
                providers=dict(collections.Counter(str(r['provider']) for r in rs)),
                models=dict(collections.Counter(str(r['model']) for r in rs)),
                cost=sum(r['cost'] or 0 for r in rs))


def paired(a, b, key=USABLE):
    """a minus b on their common states: the difference in rates, the discordant counts and the exact McNemar p."""
    common = sorted(set(a) & set(b))
    ya = [key(a[s]) for s in common]
    yb = [key(b[s]) for s in common]
    b_only = sum(x and not y for x, y in zip(ya, yb))
    c_only = sum(y and not x for x, y in zip(ya, yb))
    p = float(binomtest(b_only, b_only + c_only, 0.5).pvalue) if b_only + c_only else 1.0
    return dict(n=len(common), diff=(sum(ya) - sum(yb)) / len(common), a_only=b_only, b_only=c_only, p=p)


def family(tests):
    adj = holm([t['p'] for t in tests])
    for t, q in zip(tests, adj):
        t['p_holm'] = q
        t['attributed'] = bool(abs(t['diff']) >= ATTRIBUTE_PP and q < ALPHA)
    return tests


def families(by, prefix):
    fr = [dict(contrast=f'{prefix}.{x}.{a} - {prefix}.{y}.{a}', **paired(by[f'{prefix}.{x}.{a}'], by[f'{prefix}.{y}.{a}']))
          for a in ANSWERS for x, y in (('cda', 'none'), ('cda', 'market'))]

    def answer(key):
        return family([dict(contrast=f'{prefix}.{f}.{x} - {prefix}.{f}.{y}',
                            **paired(by[f'{prefix}.{f}.{x}'], by[f'{prefix}.{f}.{y}'], key=key))
                       for f in FRAMINGS for x, y in (('free', 'grid'), ('grid', 'menu'))])
    table = {f: {a: arm_summary(by[f'{prefix}.{f}.{a}'])['rate'] for a in ANSWERS} for f in FRAMINGS}
    return dict(framing=family(fr), answer=answer(USABLE), answer_echo_tolerant=answer(TOLERANT), table=table)


def main(d):
    by, infra = load(d)
    out = dict(arms={a: arm_summary(rs) for a, rs in sorted(by.items())}, infrastructure_excluded=dict(infra))
    if 'A0.cda.free' in by and 'L0.cda.free' in by:
        out['action_line_A0_minus_L0'] = paired(by['A0.cda.free'], by['L0.cda.free'])
    for prefix in ('L0', 'L1', 'M0'):
        if all(f'{prefix}.{f}.{a}' in by for f in FRAMINGS for a in ANSWERS):
            out[prefix] = families(by, prefix)
    fails = [r for f in FRAMINGS for a in ANSWERS for r in by.get(f'L0.{f}.{a}', {}).values() if r['cls'] != 'usable']
    out['cap'] = dict(cap8_failures=len(fails), classes=dict(collections.Counter(r['cls'] for r in fails)),
                      by_finish_reason=dict(collections.Counter(str(r['finish_reason']) for r in fails)))
    for c64, c8 in (('C64.cda.free', 'L0.cda.free'), ('C64.market.menu', 'L0.market.menu')):
        if c64 in by and c8 in by:
            out['cap'][c64] = dict(strict=paired(by[c64], by[c8]),
                                   lenient=paired(by[c64], by[c8], key=lambda r: r['lenient'] is not None))
    if 'RU' in by:
        ru = arm_summary(by['RU'])
        out['reproduction'] = dict(RU=ru, band=list(BAND),
                                   verdict='consistent' if BAND[0] <= ru['rate'] <= BAND[1] else 'not reproduced')
        if 'RP' in by:
            out['reproduction']['provider_contrast_RU_minus_RP'] = paired(by['RU'], by['RP'])
            out['reproduction']['bridge'] = {a: arm_summary(by[a])['rate'] for a in ('RP', 'A0.cda.free', 'L0.cda.free')
                                             if a in by}
    if 'L1.cda.free' in by and 'L0.cda.free' in by:
        out['temperature'] = family([dict(contrast=f'L1.{f}.{a} - L0.{f}.{a}', **paired(by[f'L1.{f}.{a}'], by[f'L0.{f}.{a}']))
                                     for f in FRAMINGS for a in ANSWERS])
    (HERE / d / 'analysis.json').write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    for a, s in out['arms'].items():
        print(f"{a:18} n={s['n']:3} usable={s['rate']:.3f} [{s['ci95'][0]:.3f},{s['ci95'][1]:.3f}] "
              + ' '.join(f"{c[:9]}={s['shares'][c]:.2f}" for c in CLASSES[1:]) + f" lenient={s['lenient_rate']:.2f}")
    return out


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'dryrun')
