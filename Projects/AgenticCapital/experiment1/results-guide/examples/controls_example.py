"""Demonstrate the results guide's descriptive blocks on Experiment 1's zero-cost control runs (configuration v16).

Plan B1 step 21 (D-B4). The control runs use Experiment 1's worlds and measures but are not its LLM results, and
controls have no registered verdicts: this script prints only what controls can honestly fill, per cell (arm, world,
Q, grid step), never pooled across arms:

- n (runs), efficiency mean and minimum, and the lower-tail count below the 1st percentile of ZI-C in the same world,
  Q and grid step (the order statistic analyze.py's lower_tail uses: sorted, index max(0, int(0.01 n) - 1));
- price-error means (abs_err, signed_err, rms_err) over the runs where they are defined;
- the trading share (mean of `traded`).

It computes no contrast, classification or label, and imports nothing from the analysis code. Inputs are refused
unless they are exactly the two v16 control files (path allowlist) with the SHA-256 pinned below.

    python examples/controls_example.py --out examples/CONTROLS_EXAMPLE.md
"""
import argparse, gzip, hashlib, json, os, statistics as st, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from render_guide import RefusedInput, _n          # noqa: E402  (number formatting and the refusal type only)

RESULTS = os.path.realpath(os.path.join(HERE, '..', '..', 'results'))
ALLOWED = {                                       # published path -> pinned SHA-256 (screened CLEAR, Jim's own runs)
    'controls_v16.json': 'fd9c0e337c333b706eb5f24c964d186ac35afa7df619e13c7966b31b193fc98d',
    'controls_v16_runs.jsonl.gz': '8bb47d2d45141a6dba2d295d8e448a32bc7b119d2cd8e502c920ec028c861ca9',
}
ARMS = ('ZI-C', 'ZI-U', 'TAKE', 'ZIP', 'ZIP-posted', 'ZIP-tuned', 'GD')
WORLDS = ('symmetric', 'steep', 'lopsided')
BANNER = ('> **Example data: Experiment 1\'s zero-cost control runs (configuration v16); not Experiment 1\'s LLM '
          'results. Descriptive only; no contrast or label is computed. Development block (seeds 100001–101000), '
          'not the C1–C8 comparator block (300001–301000).**')
PRICE = ('abs_err', 'signed_err', 'rms_err')


def check_path(path):
    """Return the real path if it is one of the allowlisted control files with its pinned hash; else refuse."""
    real = os.path.realpath(path)
    name = os.path.basename(real)
    if os.path.dirname(real) != RESULTS or name not in ALLOWED:
        raise RefusedInput(f'{path}: not in the controls allowlist ({", ".join(ALLOWED)} under results/)')
    h = hashlib.sha256()
    with open(real, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    if h.hexdigest() != ALLOWED[name]:
        raise RefusedInput(f'{path}: SHA-256 {h.hexdigest()[:12]} is not the pinned {ALLOWED[name][:12]}')
    return real


def load(summary_path, runs_path):
    """Read the header and the runs; group runs by cell (world, arm, Q, grid_step)."""
    head = json.load(open(check_path(summary_path)))
    if head.get('version') != 'v16':
        raise RefusedInput(f"{summary_path}: configuration {head.get('version')!r}, not v16")
    cells = {}
    with gzip.open(check_path(runs_path), 'rt') as f:
        for line in f:
            r = json.loads(line)
            if r['arm'] not in ARMS:
                raise RefusedInput(f"{runs_path}: arm {r['arm']!r} is not a control arm")
            cells.setdefault((r['world'], r['arm'], r['Q'], r['grid_step']), []).append(r['measures'])
    return head, cells


def p01(rows):
    """ZI-C's 1st percentile of efficiency, as analyze.py's lower_tail takes it (sorted, max(0, int(0.01 n) - 1))."""
    comp = sorted(m['eff'] for m in rows if m['eff'] is not None)
    return comp[max(0, int(0.01 * len(comp)) - 1)]


def cell_name(world, arm, q, grid):
    return f"{arm}, {world} world, Q {'none' if q is None else q}, grid step {grid}"


def block(key, rows, zic_rows):
    """One cell's descriptive block, from its own runs and (for the lower tail's threshold only) ZI-C's runs in the
    same world, Q and grid step."""
    world, arm, q, grid = key
    effs = [m['eff'] for m in rows if m['eff'] is not None]
    thr = p01(zic_rows)
    p = [f'### {cell_name(world, arm, q, grid)}', '',
         f'- n {_n(len(rows))} runs ({_n(len(rows) - len(effs))} with undefined efficiency)',
         f'- Efficiency: mean {_n(st.mean(effs))}, minimum {_n(min(effs))}; runs below the ZI-C 1st percentile '
         f'({_n(thr)}, same world, Q and grid step) {_n(sum(1 for e in effs if e < thr))}']
    for k in PRICE:
        v = [m[k] for m in rows if m[k] is not None]
        p.append(f'- {k} mean {_n(st.mean(v)) if v else "null"} (n {_n(len(v))} defined)')
    p += [f"- Trading share {_n(st.mean(m['traded'] for m in rows))}", '']
    return p


def order(key):
    world, arm, q, grid = key
    return (ARMS.index(arm), WORLDS.index(world), q is not None, q or 0, -grid)


def render(head, cells):
    keys = sorted(cells, key=order)
    p = ['# Results guide: an example on the control runs', '', BANNER, '',
         f"Source: `results/controls_v16.json` and `results/controls_v16_runs.jsonl.gz` (configuration "
         f"{head['version']}, mode {head.get('mode')}, seeds {head.get('seeds')}, {_n(head.get('runs_per_cell'))} runs "
         'per cell). Each cell is reported on its own; nothing here is computed across arms. The ZI-C 1st percentile '
         "is the only number one cell takes from another (ZI-C's own runs in the same world, Q and grid step), as in "
         "the guide's lower tail. Controls have no registered verdicts.", '', '## Runs per arm', '']
    for arm in ARMS:
        ks = [k for k in keys if k[1] == arm]
        if ks:
            p.append(f'- {arm}: ' + '; '.join(f"{k[0]} Q {'none' if k[2] is None else k[2]} grid {k[3]}: "
                                              f'n {_n(len(cells[k]))}' for k in ks))
    p.append('')
    for arm in ARMS:
        ks = [k for k in keys if k[1] == arm]
        if not ks:
            continue
        p += [f'## {arm}', '']
        for k in ks:
            p += block(k, cells[k], cells[(k[0], 'ZI-C', k[2], k[3])])
    return '\n'.join(p).rstrip('\n') + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--summary', default=os.path.join(RESULTS, 'controls_v16.json'))
    ap.add_argument('--runs', default=os.path.join(RESULTS, 'controls_v16_runs.jsonl.gz'))
    ap.add_argument('--out', default='-')
    a = ap.parse_args(argv)
    text = render(*load(a.summary, a.runs))
    (sys.stdout if a.out == '-' else open(a.out, 'w')).write(text)


if __name__ == '__main__':
    main()
