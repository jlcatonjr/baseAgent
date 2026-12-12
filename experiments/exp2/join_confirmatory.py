#!/usr/bin/env python3
"""Join the Experiment 2 confirmatory journals of two plans into one block-status table (Deviation 5, the PI's ruling
of 12 December 2026). STATUSES ONLY (D9): it reads no outcome.

Why: the battery stopped under plan `504a97a2...` (blocks 1-175) and resumes as a separate plan `d71aa900...` (blocks
54-212), so that the code enforces the remaining cap. Each invocation's `summary.json` counts only its own blocks, and
the first two stops wrote no summary, so neither summary says which blocks of the registered design are closed.

What it reads, per block folder `block-<n>` of each plan's journal folder:
  * `schedule.json`: only its `order` (the run labels that block runs) and `block`;
  * each LLM arm's `<arm>.jsonl` (labels `LC-*`, `LU-*`; only LLM arms are journaled): only the `k` field of its
    last line, compared with `end`;
  * `summaries.jsonl`: only each invocation's `plan_sha256` and per-block `status`, as a cross-check.
It never reads a reply, an order, a price, a trade, a wealth or a ledger amount. (The last line of a journal is parsed
as JSON to get its `k`, so the `end` record's other fields are decoded in memory; none is read, kept or printed.)
The plan id given on the command line must be the plan_sha256's first 12 characters (the journal folder's name).

A block is `closed` when every LLM arm in its schedule has a journal whose last record is `end`. The plain arms write
no journal, so they are not checked here; where an invocation wrote a summary, its recorded status must agree, and a
disagreement is an error. A block is `abandoned` when its
folder exists but it is not closed (X19: an abandoned block counts for no family and is not rerun); `missing` when
the plan lists it but no folder exists. Per-family completeness (X17) stays with the registered analysis, which runs
`complete_blocks` on the closed blocks this table lists.

Checks (each failure exits 1): no block has a folder under both plans (a plan's unopened blocks, such as 54-175 of
the stopped plan, are superseded, not overlapping); a summary's status agrees with the journals; every block folder belongs to its plan's
range; each `schedule.json` names its own block; with `--expect-abandoned`, the abandoned blocks of the first plan are
exactly that list (Deviations 2-4: 13-24,29-53).

Usage:
  python experiments/exp2/join_confirmatory.py \\
      --plan 504a97a22721=1-175=<journals>/504a97a22721 \\
      --plan d71aa9000e13=54-212=<journals>/d71aa9000e13 \\
      --expect-abandoned 504a97a22721=13-24,29-53 [--json out.json]
"""
import argparse
import json
import pathlib
import sys


def parse_ranges(text):
    """'1-12,25-28' -> sorted list of ints."""
    out = set()
    for part in text.split(','):
        part = part.strip()
        if not part:
            continue
        a, _, b = part.partition('-')
        lo, hi = int(a), int(b or a)
        if lo > hi:
            raise ValueError(f'bad range {part!r}')
        out.update(range(lo, hi + 1))
    return sorted(out)


def compress(blocks):
    """[1,2,3,5] -> '1-3,5'."""
    blocks = sorted(blocks)
    runs, start, prev = [], None, None
    for b in blocks:
        if start is None:
            start = prev = b
        elif b == prev + 1:
            prev = b
        else:
            runs.append((start, prev))
            start = prev = b
    if start is not None:
        runs.append((start, prev))
    return ','.join(f'{a}-{b}' if a != b else f'{a}' for a, b in runs)


def last_kind(path):
    """The `k` field of a journal's last non-empty line, or None. Reads nothing else."""
    last = None
    with open(path, 'rb') as f:
        for ln in f:
            if ln.strip():
                last = ln
    if last is None:
        return None
    try:
        rec = json.loads(last)
    except ValueError:
        return None
    return rec.get('k') if isinstance(rec, dict) else None


def block_status(folder):
    """'closed' | 'abandoned' for an existing block folder."""
    sched = json.loads((folder / 'schedule.json').read_text())
    arms = sched.get('order')
    if not isinstance(arms, list) or not arms:
        raise ValueError(f'{folder}/schedule.json has no arm order')
    llm = [a for a in arms if isinstance(a, str) and a[:3] in ('LC-', 'LU-')]
    if not llm:
        raise ValueError(f'{folder}/schedule.json lists no LLM arm')
    for arm in llm:
        j = folder / f'{arm}.jsonl'
        if not j.is_file() or last_kind(j) != 'end':
            return 'abandoned', sched.get('block')
    return 'closed', sched.get('block')


def scan(plan_id, blocks, jd):
    jd = pathlib.Path(jd)
    if not jd.is_dir():
        raise SystemExit(f'{plan_id}: no journal folder {jd}')
    errors, status = [], {}
    wanted = set(blocks)
    for d in sorted(jd.glob('block-*')):
        try:
            b = int(d.name.split('-', 1)[1])
        except ValueError:
            errors.append(f'{plan_id}: unexpected folder {d.name}')
            continue
        if b not in wanted:
            errors.append(f'{plan_id}: block {b} is outside the plan\'s blocks')
            continue
        st, named = block_status(d)
        if named != b:
            errors.append(f'{plan_id}: block-{b}/schedule.json names block {named}')
        status[b] = st
    recorded = {}
    sp = jd / 'summaries.jsonl'
    if sp.is_file():
        for ln in sp.read_text().splitlines():
            try:
                rec = json.loads(ln)
            except ValueError:
                continue
            if not (isinstance(rec, dict) and str(rec.get('plan_sha256', '')).startswith(plan_id)):
                continue                                  # another plan's summary: not this plan's statuses
            for k, v in (rec.get('status') or {}).items():
                recorded[int(k)] = v
    for b, v in sorted(recorded.items()):
        if status.get(b) not in (None, v):
            errors.append(f'{plan_id}: block {b} is {status[b]} in the journals but {v} in summaries.jsonl')
    for b in blocks:
        status.setdefault(b, 'missing')
    return status, errors


def join(plans, expect_abandoned=None):
    """plans: [(plan_id, blocks, journal_dir)]. Returns (table, errors)."""
    errors, table, ran = [], {}, {}
    for pid, blocks, jd in plans:
        st, errs = scan(pid, blocks, jd)
        errors += errs
        ran[pid] = {b for b, s in st.items() if s != 'missing'}
        table[pid] = {
            'blocks': compress(blocks),
            'closed': compress([b for b, s in st.items() if s == 'closed']),
            'abandoned': compress([b for b, s in st.items() if s == 'abandoned']),
            'missing': compress([b for b, s in st.items() if s == 'missing']),
            'n_closed': sum(s == 'closed' for s in st.values()),
            '_closed': sorted(b for b, s in st.items() if s == 'closed'),
            '_abandoned': sorted(b for b, s in st.items() if s == 'abandoned'),
        }
    ids = list(ran)
    for i, pa in enumerate(ids):
        for pb in ids[i + 1:]:
            both = ran[pa] & ran[pb]
            if both:
                errors.append(f'{pa} and {pb} both ran blocks {compress(both)}')
    for pid, want in (expect_abandoned or {}).items():
        got = table.get(pid, {}).get('_abandoned')
        if got is None:
            errors.append(f'--expect-abandoned names an unknown plan {pid}')
        elif got != want:
            errors.append(f'{pid}: abandoned {compress(got)}, expected {compress(want)}')
    closed = sorted(b for t in table.values() for b in t['_closed'])
    out = {'plans': {k: {kk: vv for kk, vv in v.items() if not kk.startswith('_')} for k, v in table.items()},
           'joined_closed': compress(closed), 'joined_n_closed': len(closed)}
    return out, errors


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--plan', action='append', required=True, help='<id>=<blocks>=<journal folder>')
    ap.add_argument('--expect-abandoned', action='append', default=[], help='<id>=<blocks>')
    ap.add_argument('--json', help='write the table here as well')
    a = ap.parse_args(argv)
    plans = []
    for spec in a.plan:
        pid, blocks, jd = spec.split('=', 2)
        plans.append((pid, parse_ranges(blocks), jd))
    expect = {}
    for spec in a.expect_abandoned:
        pid, blocks = spec.split('=', 1)
        expect[pid] = parse_ranges(blocks)
    out, errors = join(plans, expect)
    text = json.dumps(dict(out, errors=errors), indent=1)
    print(text)
    if a.json:
        pathlib.Path(a.json).write_text(text + '\n')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
