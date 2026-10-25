#!/usr/bin/env python3
"""T5-1: a census of the decisions-only model's argmax condition (A10), for a model directory.

analysis/analyze.py's decisions_only_argmax stops at the first usable reply whose returned option has a lower recorded
probability than the highest. This tool applies the same logic to every published run of the directory (each journal
verified against the hash its result records) and counts instead of stopping: per (cohort, phase, cell), the usable
replies checked, the unverifiable ones, the replies below the argmax and the runs holding one; and, over the replies
below the argmax, the gap to the highest recorded probability and the rank of the returned option.

It prints counts, gaps and the first five cases (cell, seed, request id, returned option, its probability, the highest
probability, the menu size). It reads from each result only its identity and its journal's name and hash, and prints
no market measure. It writes nothing and makes no call. Lifecycle: T5-1 (the departure of 24 Oct 2026 for jev-1.13,
plan/T5-1-DEPARTURE-jev-argmax-0.01.md).

    python experiments/harness/t51_jev_argmax_census.py <model directory>
"""
import collections
import hashlib
import json
import os
import statistics as st
import sys


def main(d):
    per = collections.defaultdict(lambda: dict(checked=0, unverifiable=0, non_argmax=0, runs=0, runs_with_defect=0))
    gaps, ranks, nopt, decimals, ex = [], collections.Counter(), collections.Counter(), collections.Counter(), []
    for fn in sorted(os.listdir(d)):
        if not fn.endswith('.result.json'):
            continue
        r = json.load(open(os.path.join(d, fn)))
        key = (r.get('cohort'), r.get('phase'), r.get('cell'))
        jp = os.path.join(d, os.path.basename(r.get('journal') or ''))
        data = open(jp, 'rb').read()
        assert hashlib.sha256(data).hexdigest() == r.get('journal_sha'), fn
        per[key]['runs'] += 1
        bad_run = False
        for line in data.decode('utf-8').splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if not isinstance(rec, dict) or rec.get('j') != 'recv':
                continue
            meta = rec.get('meta') if isinstance(rec.get('meta'), dict) else {}
            if meta.get('reply_invalid') or not rec.get('reply'):
                continue
            dist, draw = meta.get('distribution'), meta.get('draw')
            if 'draw' not in meta or not isinstance(dist, dict) or not dist or draw not in dist:
                per[key]['unverifiable'] += 1
                continue
            per[key]['checked'] += 1
            mx = max(dist.values())
            for v in dist.values():
                s = repr(float(v))
                decimals[len(s.split('.')[-1]) if '.' in s else 0] += 1
            if dist[draw] < mx - 1e-12:
                per[key]['non_argmax'] += 1
                bad_run = True
                gaps.append(mx - dist[draw])
                order = sorted(dist.values(), reverse=True)
                ranks[order.index(dist[draw]) + 1] += 1
                nopt[len(dist)] += 1
                if len(ex) < 5:
                    ex.append(dict(cell=r.get('cell'), seed=r.get('seed'), rid=rec.get('rid'), draw=draw,
                                   p_draw=dist[draw], p_max=mx, n_options=len(dist)))
        if bad_run:
            per[key]['runs_with_defect'] += 1
    tot = collections.Counter()
    for k in sorted(per, key=str):
        v = per[k]
        tot.update(v)
        print(k, v)
    print('TOTAL', dict(tot))
    if gaps:
        print('gap (max prob minus returned prob): min %.6g, median %.6g, max %.6g; under 1e-6: %d, under 1e-3: %d, '
              'under 0.01: %d' % (min(gaps), st.median(gaps), max(gaps), sum(g < 1e-6 for g in gaps),
                                  sum(g < 1e-3 for g in gaps), sum(g < 0.01 for g in gaps)))
        print('rank of the returned option among the probabilities:', dict(sorted(ranks.items())))
        print('options in the menu at those replies:', dict(sorted(nopt.items())))
        print('first examples:', json.dumps(ex))
    print('decimal places seen in recorded probabilities (all checked replies):', dict(sorted(decimals.items())[:12]))


if __name__ == '__main__':
    main(sys.argv[1])
