"""Probe: does Experiment 1's period driver inherit the two models/zi_traders.py defects?

(1) quiescence never fires -> record each period's stop cause and ticks;
(2) a passive counterparty is settled only on its own next activation -> for every trade, find the passive side's
    booking ('book' event, when='turn' or 'end') in the same period; count trades whose passive side was settled only
    by the driver's end-of-period settlement, and the surplus that settlement carries (what the harness's own
    run_period would leave unbooked); reconcile every trader's final wealth with the transaction log; vary the turn
    cap (quote_turns_per_period) as the lead auditor varied max_ticks.

Control (non-LLM) arms only. Also compares each run's measures with the recorded controls_v15 run record for the same
(world, arm, Q, grid_step, seed). Run from the repository root:
    python3 Projects/ABMBestPracticesAudit/probes/exp1_settlement.py
"""
import gzip
import json
import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import exp1_common as C  # noqa: E402

INNER = r'''
import json, sys
import ac_sim as S
SEEDS = list(range(100001, 100011))
WORLDS = ['symmetric', 'steep', 'lopsided']
ARMS = S.CFG['control_arms']

def audit(out):
    ev = out['events']; per_stats = []
    w0 = S.CFG['initial_wealth']; prof = {}
    unsettled = 0; passive_turn = 0; passive_end = 0; end_surplus = 0; final_tick_trades = 0; final_tick_end = 0
    trades_total = 0
    for p, per in enumerate(out['periods']):
        pe = [e for e in ev if e.get('p') == p]
        trades = [e for e in pe if e['k'] == 'opp' and e.get('o') == 'trade']
        books = [e for e in pe if e['k'] == 'book']
        booked = {}
        for b in books:
            booked.setdefault(b['a'], []).append(b)
        last_t = per['ticks'] - 1
        for tr in trades:
            trades_total += 1
            t = tr['tr']; passive = t['seller'] if t['booked_now'] == t['buyer'] else t['buyer']
            assert t['booked_now'] == tr['a']
            for aid, gain in ((t['buyer'], None), (t['seller'], None)):
                pass
            r = S.CFG['worlds'][out['world']]
            nb = len(r['values'])
            val = lambda aid: r['values'][aid] if aid < nb else r['costs'][aid - nb]
            bsur = val(t['buyer']) - t['price']; ssur = t['price'] - val(t['seller'])
            prof[t['buyer']] = prof.get(t['buyer'], 0) + bsur
            prof[t['seller']] = prof.get(t['seller'], 0) + ssur
            bk = booked.get(passive, [])
            if not bk or bk[0]['price'] != t['price']:
                unsettled += 1
            elif bk[0]['when'] == 'end':
                passive_end += 1
                end_surplus += (bsur if passive == t['buyer'] else ssur)
            else:
                passive_turn += 1
            if tr['t'] == last_t:
                final_tick_trades += 1
                if bk and bk[0]['when'] == 'end':
                    final_tick_end += 1
    wealth = out['wealth']
    mism = sum(1 for aid, x in enumerate(wealth) if x != w0 + prof.get(aid, 0))
    stops = {}
    for per in out['periods']:
        stops[per['stop']] = stops.get(per['stop'], 0) + 1
    return dict(trades=trades_total, unsettled=unsettled, passive_turn=passive_turn, passive_end=passive_end,
                end_surplus=end_surplus, final_tick_trades=final_tick_trades, final_tick_passive_end=final_tick_end,
                wealth_mismatch=mism, violations=sum(out['violations'].values()), stops=stops,
                ticks=[p['ticks'] for p in out['periods']], late_bookings=out['late_bookings'])

rows = []
for world in WORLDS:
    for arm in ARMS:
        for Q in (None, 5):
            for seed in SEEDS:
                out = S.Run(world, arm, Q, seed, record=True).run()
                a = audit(out); m = S.run_measures(out)
                rows.append(dict(world=world, arm=arm, Q=Q, grid_step=out['grid_step'], seed=seed, audit=a,
                                 measures={k: m[k] for k in ('eff', 'trades', 'late_bookings', 'stop_quiet',
                                                             'stop_turn_limit', 'stop_capacity', 'ticks')},
                                 wealth=out['wealth']))
# turn-cap sweep (the lead auditor's max_ticks sweep, applied to this driver)
sweep = []
for turns in (1, 2, 5, 10, 20, 40):
    S.CFG['quote_turns_per_period'] = turns
    for arm in ('ZI-C', 'ZIP', 'GD'):
        agg = dict(turns=turns, arm=arm, world='symmetric', Q=None, runs=0, trades=0, unsettled=0, passive_end=0,
                   end_surplus=0, wealth_mismatch=0, violations=0, eff_sum=0.0, stop_quiet=0, periods=0)
        for seed in SEEDS:
            out = S.Run('symmetric', arm, None, seed, record=True).run()
            a = audit(out); m = S.run_measures(out)
            agg['runs'] += 1; agg['eff_sum'] += m['eff']; agg['periods'] += len(out['periods'])
            for k in ('trades', 'unsettled', 'passive_end', 'end_surplus', 'wealth_mismatch', 'violations'):
                agg[k] += a[k]
            agg['stop_quiet'] += a['stops'].get('quiet', 0)
        agg['eff_mean'] = agg.pop('eff_sum') / agg['runs']
        sweep.append(agg)
S.CFG['quote_turns_per_period'] = 20
json.dump(dict(code_id_harness_head=S.CODE_ID['harness_head'], harness_commit=S.CODE_ID['harness_commit'],
               rows=rows, sweep=sweep), sys.stdout)
'''


def main():
    root, dst = C.build_scratch()
    try:
        p = C.run_in_scratch(dst, INNER)
        if p.returncode != 0:
            raise SystemExit(p.stderr[-4000:])
        res = json.loads(p.stdout)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    # compare with the recorded control runs (non-LLM; not exposure-restricted)
    want = {(r['world'], r['arm'], r['Q'], r['grid_step'], r['seed']): r for r in res['rows']}
    matched = 0; diffs = []
    with gzip.open(C.EXP1 / 'results/controls_v15_runs.jsonl.gz', 'rt') as f:
        for line in f:
            rec = json.loads(line)
            k = (rec['world'], rec['arm'], rec['Q'], rec['grid_step'], rec['seed'])
            if k in want:
                matched += 1
                ours = want[k]
                for fld in ('eff', 'trades', 'late_bookings', 'ticks'):
                    if rec['measures'][fld] != ours['measures'][fld]:
                        diffs.append(dict(key=k, field=fld, recorded=rec['measures'][fld], probe=ours['measures'][fld]))
                if rec['wealth'] != ours['wealth']:
                    diffs.append(dict(key=k, field='wealth'))
    tot = {}
    for r in res['rows']:
        for k in ('trades', 'unsettled', 'passive_turn', 'passive_end', 'end_surplus', 'final_tick_trades',
                  'final_tick_passive_end', 'wealth_mismatch', 'violations'):
            tot[k] = tot.get(k, 0) + r['audit'][k]
        for s, n in r['audit']['stops'].items():
            tot['stop_' + s] = tot.get('stop_' + s, 0) + n
    by_cell = {}
    for r in res['rows']:
        key = f"{r['world']}|{r['arm']}|Q{r['Q']}"
        c = by_cell.setdefault(key, dict(trades=0, passive_end=0, end_surplus=0, unsettled=0, stops={}))
        for k in ('trades', 'passive_end', 'end_surplus', 'unsettled'):
            c[k] += r['audit'][k]
        for s, n in r['audit']['stops'].items():
            c['stops'][s] = c['stops'].get(s, 0) + n
    out = dict(probe='exp1_settlement', harness_commit=res['harness_commit'],
               harness_head_recorded=res['code_id_harness_head'],
               runs=len(res['rows']), seeds='100001-100010', totals=tot, by_cell=by_cell,
               recorded_controls_v15_matched=matched, recorded_mismatches=diffs[:50], n_recorded_mismatches=len(diffs),
               turn_cap_sweep=res['sweep'])
    path = C.AUDIT / 'data/probes/exp1_settlement.json'
    path.write_text(json.dumps(out, indent=1))
    print(json.dumps(dict(totals=tot, matched=matched, mismatches=len(diffs), sweep=res['sweep']), indent=1))


if __name__ == '__main__':
    main()
