# Probe for the GPU compute estimates (12 Oct 2026). E1_SIM: a copy of experiment1/sim whose ../baseAgent is a
# checkout at harness-a12-v5 (281a8de). No network, no model calls: a scripted model answers the middle option.
# Measures, for each of the five core cells (LS-B, LT-B, LL-B, LS-A, LS-U) on pilot seed 400001-400003:
#   - the simulation's CPU time per LLM decision (prompt rendering, parsing, market bookkeeping; no journal);
#   - prompt length in characters;
#   - prefix reuse: the share of each prompt's characters that match, from the start, the same trader's previous
#     prompt in the run (trader = the prompt's first line, which states role and value or cost);
# and the cost of one journal-sized write + fsync on the current disk. Writes ../data/llm_side_probes.json.
import sys, os, time, json, statistics as st
if not os.environ.get('E1_SIM'):
    sys.exit('usage: E1_SIM=<copy of experiment1/sim whose ../baseAgent is at harness-a12-v5> python3 ' + sys.argv[0])
sys.path.insert(0, os.environ['E1_SIM'])
import ac_sim as S
from experiments.agenticcapital_production import decider as DC
P = {'provider': 'scripted', 'slug': 'test-backend', 'temperature': 1.0, 'max_tokens': 8}
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'llm_side_probes.json')


def nopt(p): return sum(1 for l in p.splitlines() if l[:1].isdigit() and ': ' in l)


class Mid:
    def __init__(s): s.ps = []
    def answer(s, p): s.ps.append(p); return str(nopt(p) // 2)


def lcp(a, b):
    n = 0
    for x, y in zip(a, b):
        if x != y: break
        n += 1
    return n


res = {}
for cell, arm, world in [('LS-B', 'LLM-B', 'symmetric'), ('LT-B', 'LLM-B', 'steep'), ('LL-B', 'LLM-B', 'lopsided'),
                         ('LS-A', 'LLM-A', 'symmetric'), ('LS-U', 'LLM-B-U', 'symmetric')]:
    ms, chars, reuse, calls = [], [], [], []
    for seed in (400001, 400002, 400003):
        be = Mid(); t = time.perf_counter()
        S.run_one(world, S.llm_arm(arm, P), None, seed, client=DC.MediatedClient(be, P))
        dt = time.perf_counter() - t
        ms.append(1000 * dt / len(be.ps)); chars += [len(p) for p in be.ps]; calls.append(len(be.ps))
        last = {}
        for p in be.ps:
            k = p.split('\n', 1)[0]
            reuse.append(lcp(last[k], p) / len(p) if k in last else 0.0); last[k] = p
    res[cell] = dict(arm=arm, world=world, ms_per_decision=st.mean(ms), prompt_chars_mean=st.mean(chars),
                     prefix_reuse_same_trader=st.mean(reuse), scripted_calls_per_run=st.mean(calls))
line = json.dumps({'j': 'req', 'rid': 1, 'text': 'x' * 2200}) + '\n'
f = open(OUT + '.tmp', 'w'); n = 2000; t = time.perf_counter()
for _ in range(n):
    f.write(line); f.flush(); os.fsync(f.fileno())
fs_ms = 1000 * (time.perf_counter() - t) / n; f.close(); os.remove(OUT + '.tmp')
out = dict(what='see the header of scripts/llm_side_probes.py', cells=res, write_fsync_ms=fs_ms, platform=sys.platform,
           note='macOS os.fsync does not force a flush to stable storage (F_FULLFSYNC); Linux cloud volumes cost more.')
json.dump(out, open(OUT, 'w'), indent=1)
print(json.dumps(out, indent=1))
