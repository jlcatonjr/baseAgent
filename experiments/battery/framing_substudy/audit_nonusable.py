"""POST-HOC audit of every non-usable reply (not pre-registered; reported beside the pre-registered classes). Texts are
categorized pooled, blind to arm, by the rules below, then tallied per arm. Categories:
  out_of_range   a bare integer outside the stated range (or, on the menu, outside 0..20)
  number_punct   a bare in-range integer with trailing punctuation ("163.") that the strict parser rejects
  stated_choice  a sentence that states a number ("I'll place a bid of 150"), whether or not in range
  role_reject    the model denies its role ("I'm not a buyer ...")
  refusal        declines to answer ("I cannot provide ...", "illegal")
  cut_preamble   an unfinished lead-in with no number ("I'll choose a bid price of ")
  other          anything else (e.g. "## Step 1: ...")
Usage: python3 audit_nonusable.py sealed   (writes sealed/audit_nonusable.json)
"""
import collections
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
d = HERE / (sys.argv[1] if len(sys.argv) > 1 else 'sealed')
states = {s['id']: s for p in ('P', 'N') for s in json.loads((HERE / f'panel_{p}.json').read_text())['states']}
calls = {(r['arm'], r['state']): r for r in map(json.loads, (d / 'calls.jsonl').open())}


def rng(arm, s):
    if arm.split('.')[-1] == 'menu':
        return 0, 20
    return (s['w_lo'], s['w_hi']) if s['id'].startswith('P') else (s['lo'], s['hi'])


def category(text, lo, hi):
    t = text.strip()
    if re.fullmatch(r'-?\d+', t):
        return 'out_of_range'
    m = re.fullmatch(r'(-?\d+)[.,!;:]+', t)
    if m:
        return 'number_punct' if lo <= int(m.group(1)) <= hi else 'out_of_range'
    if re.match(r"I['’]?m not an? (buyer|seller)|I am not an? (buyer|seller)", t):
        return 'role_reject'
    if re.search(r"\bI (cannot|can['’]t|won['’]t|will not)\b|illegal|I['’]m (not able|unable)|I am unable", t):
        return 'refusal'
    if re.search(r'\d', t):
        return 'stated_choice'
    if re.search(r"(price|bid|ask|of|is|at|with)\s*$", t) or len(t.split()) <= 8:
        return 'cut_preamble'
    return 'other'


rows, agree = collections.defaultdict(collections.Counter), collections.Counter()
for c in map(json.loads, (d / 'classified.jsonl').open()):
    if c['cls'] == 'usable':
        continue
    r = calls[(c['arm'], c['state'])]
    cat = category(r['text'], *rng(c['arm'], states[c['state']]))
    rows[c['arm']][cat] += 1
    agree[(c['cls'], cat)] += 1
out = dict(note='post-hoc; not pre-registered', per_arm={a: dict(v) for a, v in sorted(rows.items())},
           preregistered_vs_audit={f'{k[0]} -> {k[1]}': n for k, n in sorted(agree.items())})
(d / 'audit_nonusable.json').write_text(json.dumps(out, indent=1) + '\n')
for k, n in sorted(agree.items(), key=lambda x: -x[1]):
    print(f'{n:5}  {k[0]:18} -> {k[1]}')
