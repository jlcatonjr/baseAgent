#!/usr/bin/env python3
"""freeze_analysis.py: record the analysis freeze (spec Part B, B1 item 4): plan/ANALYSIS_FROZEN.json holds the
hash of the analysis code (analyze.analysis_files(): analysis.py, analyze.py, config/analysis_v6.json, the experiment
configuration and service.py, followed to the harness's production layer, K-e, as analyze.analysis_code_hash) and
each file's own hash. The final comparator block (run_controls.py --final) and every model's plan require it. It is
published atomically and never overwritten. Run only after Kevin's decisions and Jim's approval of Parts A to D;
John's approval gates the pilot instead (moved from before the screens by Kevin on 2 October; Part B, B1)."""
import os, sys, json, time, hashlib, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import analyze as Z

if __name__ == '__main__':
    path = os.path.join(ROOT, 'plan', 'ANALYSIS_FROZEN.json')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    files = list(Z.analysis_files())
    rec = dict(analysis_code=Z.analysis_code_hash(), frozen=time.time(),
               files={os.path.relpath(p, ROOT): hashlib.sha256(open(p, 'rb').read()).hexdigest() for p in files})
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix='.tmp-', suffix='.json')
    with os.fdopen(fd, 'w') as f:
        json.dump(rec, f, indent=1); f.flush(); os.fsync(f.fileno())
    try:
        os.link(tmp, path)                                      # appears complete or not at all; never replaced
    finally:
        os.remove(tmp)
    print(json.dumps(rec, indent=1))
