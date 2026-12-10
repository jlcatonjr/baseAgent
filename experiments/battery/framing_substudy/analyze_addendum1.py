"""The pre-registered analysis of addendum 1 (PREREGISTRATION-ADDENDUM-1.md). Frozen before any paid call; description.

  1. per arm (RU-J, RP-J): usable rate with a 95% Clopper-Pearson interval and the class shares;
  2. the provider contrast RU-J - RP-J (exact McNemar, paired on Panel J);
  3. SECONDARY (Panel N's own verdict stays primary): the battery-weighted reproduction
     R = (5/11) rate(RU, Panel N) + (6/11) rate(RU-J, Panel J), and the same for RP, against the original band 0.18-0.38
     ("consistent" or "not reproduced"), with an approximate 95% delta-method interval; Panel N's rates come from the
     sealed analysis.json;
  4. the JavaScript model against the native hosts: RU-J against RU on Panel N, unpaired (rates and intervals only).

Usage: python3 analyze_addendum1.py <dir> <panel-N analysis.json>     (both required)
       dry run: dryrun/addendum1 dryrun/analysis.json; sealed run: sealed/addendum1 sealed/analysis.json (a sealed run
       refuses a dry-run Panel N file)
"""
import importlib.util
import json
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('af', HERE / 'analyze_framing.py')
af = importlib.util.module_from_spec(spec)
spec.loader.exec_module(af)
W_NATIVE, W_JS = 5 / 11, 6 / 11


def main(d, panel_n_analysis):
    if d.startswith('sealed') != panel_n_analysis.startswith('sealed'):
        raise SystemExit('a sealed run must read the sealed Panel N analysis (and a dry run the dry one)')
    by, infra = af.load(d)
    infra = {a: sum(1 for s in {r['state'] for r in map(json.loads, (HERE / d / 'classified.jsonl').open())
                                if r['arm'] == a and r['cls'] == 'infrastructure'} if s not in by.get(a, {}))
             for a in infra}                                  # only states that never got a reply
    out = dict(arms={a: af.arm_summary(rs) for a, rs in sorted(by.items())}, infrastructure_excluded=dict(infra))
    out['provider_contrast_RUJ_minus_RPJ'] = af.paired(by['RU-J'], by['RP-J'])
    n = json.loads((HERE / panel_n_analysis).read_text())['arms']
    out['weighted_reproduction'] = {}
    for arm_n, arm_j in (('RU', 'RU-J'), ('RP', 'RP-J')):
        rn, rj = n[arm_n]['rate'], out['arms'][arm_j]['rate']
        nn, nj = n[arm_n]['n'], out['arms'][arm_j]['n']
        r = W_NATIVE * rn + W_JS * rj
        se = math.sqrt(W_NATIVE ** 2 * rn * (1 - rn) / nn + W_JS ** 2 * rj * (1 - rj) / nj)
        out['weighted_reproduction'][arm_n] = dict(panel_N=rn, panel_J=rj, weights=[W_NATIVE, W_JS], R=r,
                                                   ci95_delta=[r - 1.96 * se, r + 1.96 * se], band=list(af.BAND),
                                                   role='secondary; Panel N verdict is primary',
                                                   verdict='consistent' if af.BAND[0] <= r <= af.BAND[1] else 'not reproduced')
    out['js_world_vs_native_unpaired'] = dict(RU_panel_N=dict(rate=n['RU']['rate'], ci95=n['RU']['ci95']),
                                              RU_J_panel_J=dict(rate=out['arms']['RU-J']['rate'], ci95=out['arms']['RU-J']['ci95']))
    (HERE / d / 'analysis.json').write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    for a, s in out['arms'].items():
        print(f"{a:6} n={s['n']} usable={s['rate']:.3f} [{s['ci95'][0]:.3f},{s['ci95'][1]:.3f}]")
    for k, v in out['weighted_reproduction'].items():
        print(f"weighted {k}: R={v['R']:.3f} ({v['verdict']})")
    return out


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2])
