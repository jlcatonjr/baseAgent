"""Probe: determinism, common random numbers and the LLM switch in Experiment 1's driver (offline, no LLM).

1. Same seed twice in one process, and in two processes with different PYTHONHASHSEED values: trace hashes equal?
2. Does the LLM arm perturb the control RNG path? Same seed, ZI-C vs TAKE vs GD vs LLM-B with a scripted stand-in
   model (the repository's own test backends, no network): compare the scheduler orders turn by turn, and check
   whether the LLM arm consumes any draw from the traders' private RNG streams.
3. Stopping under unusable replies: a stand-in that never answers usably, and the repository's ScriptBackend (about
   30% unusable replies): stop causes and ticks per period, against ZI-C on the same seed.
Run from the repository root: python3 Projects/ABMBestPracticesAudit/probes/exp1_rng_llm.py
"""
import json
import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import exp1_common as C  # noqa: E402

DET = r'''
import json, sys
import ac_sim as S
out = []
for world in ('symmetric', 'steep', 'lopsided'):
    for arm in S.CFG['control_arms']:
        for Q in (None, 5):
            r = S.run_one(world, arm, Q, 100007)
            out.append([world, arm, Q, r['trace_sha']])
json.dump(out, sys.stdout)
'''

MAIN = r'''
import json, sys, random
import ac_sim as S
import test_ac_sim as T
res = {}
# 1. same seed twice in one process
a = S.run_one('symmetric', 'GD', None, 4242)['trace_sha']; b = S.run_one('symmetric', 'GD', None, 4242)['trace_sha']
res['same_process_repeat_equal'] = (a == b)

def orders(out):
    return [(e['p'], e['t'], e['order']) for e in out['events'] if e['k'] == 'turn']

def rng_states(run):
    return {a.aid: a.cap('rng')._rng.getstate() for a in run.model.agents}

seed = 400999   # an arbitrary seed outside every declared block
runs = {}
for label in ('ZI-C', 'TAKE', 'GD'):
    r = S.Run('symmetric', label, None, seed, record=True); out = r.run(); runs[label] = (r, out)
class Uniform:
    def __init__(self): self.rng = random.Random(7)
    def answer(self, prompt):
        n = T.n_options(prompt); return str(self.rng.randrange(n))
class Refuser:
    def answer(self, prompt): return "I won't choose."
for name, be in (('LLM-B_uniform', Uniform()), ('LLM-B_middle', T.MiddleBackend()), ('LLM-B_script', T.ScriptBackend()),
                 ('LLM-B_refuser', Refuser())):
    r = S.Run('symmetric', T.arm('LLM-B'), None, seed, record=True, client=T.client(be)); out = r.run()
    runs[name] = (r, out)
fresh = S.Run('symmetric', 'ZI-C', None, seed)
fresh_states = rng_states(fresh)
base = orders(runs['ZI-C'][1])
cmp = {}
for k, (r, out) in runs.items():
    o = orders(out)
    n = min(len(o), len(base))
    first_diff = next((i for i in range(n) if o[i] != base[i]), None)
    consumed = sum(1 for aid, s in rng_states(r).items() if s != fresh_states[aid])
    cmp[k] = dict(turns=len(o), identical_prefix_turns=(n if first_diff is None else first_diff),
                  all_turn_orders_identical=(o == base), traders_whose_rng_advanced=consumed,
                  stops=[p['stop'] for p in out['periods']], ticks=[p['ticks'] for p in out['periods']],
                  opportunities=out['opportunities'], no_quote=out['no_quote'], usable=out['usable'],
                  eff=S.run_measures(out)['eff'], violations=sum(out['violations'].values()))
res['seed'] = seed
res['by_arm'] = cmp
json.dump(res, sys.stdout)
'''


def main():
    root, dst = C.build_scratch()
    try:
        det = {}
        for hs in ('0', '12345'):
            p = C.run_in_scratch(dst, DET, env_extra={'PYTHONHASHSEED': hs})
            if p.returncode != 0:
                raise SystemExit(p.stderr[-4000:])
            det[hs] = json.loads(p.stdout)
        p = C.run_in_scratch(dst, MAIN)
        if p.returncode != 0:
            raise SystemExit(p.stderr[-4000:])
        res = json.loads(p.stdout)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    res['pythonhashseed_runs'] = len(det['0'])
    res['pythonhashseed_identical'] = det['0'] == det['12345']
    res['probe'] = 'exp1_rng_llm'
    (C.AUDIT / 'data/probes/exp1_rng_llm.json').write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1)[:6000])


if __name__ == '__main__':
    main()
