# Probe for the GPU compute estimates (12 Oct 2026). E1_SIM: a copy of experiment1/sim whose ../baseAgent is a
# checkout at harness-a12-v5 (281a8de). No network, no model calls. Run: E1_SIM=... python3 time_controls.py 5
import sys, time, json, os, statistics as st
if not os.environ.get('E1_SIM'):
    sys.exit('usage: E1_SIM=<copy of experiment1/sim whose ../baseAgent is at harness-a12-v5> python3 ' + sys.argv[0] + ' <seeds>')
sys.path.insert(0, os.environ['E1_SIM'])
import run_controls as R, ac_sim as S
seeds = range(100001, 100001 + int(sys.argv[1] if len(sys.argv) > 1 else 5))
out = {}
for a in R.ARMS:
    for w in R.WORLDS:
        for Q in (None, S.CFG['capacity_Q']):
            ts = []; opps = []
            for s in seeds:
                t = time.perf_counter(); res = S.run_one(w, a, Q, s, grid_step=5); ts.append(time.perf_counter() - t)
                opps.append(res['opportunities'])
            out[f'{w}|{a}|Q{Q or "none"}'] = dict(mean_s=st.mean(ts), opps=st.mean(opps))
for (a, w, Q, g) in [(c['arm'], c['world'], c['Q'], c['grid_step']) for c in S.CFG['finer_grid_cells']]:
    ts=[]
    for s in seeds:
        t = time.perf_counter(); S.run_one(w, a, Q, s, grid_step=g); ts.append(time.perf_counter() - t)
    out[f'{w}|{a}|Q{Q or "none"}|g{g}'] = dict(mean_s=st.mean(ts))
json.dump(out, open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'control_run_timing_m3max.json'), 'w'), indent=1)
allm = [v['mean_s'] for v in out.values()]
print('cells', len(out), 'mean per-run s', st.mean(allm), 'max', max(allm), 'min', min(allm))
for k, v in out.items(): print(k, round(v['mean_s'], 4), v.get('opps'))
