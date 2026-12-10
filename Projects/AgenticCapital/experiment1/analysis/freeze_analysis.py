#!/usr/bin/env python3
"""freeze_analysis.py: record the analysis freeze (spec Part B, B1 item 4): plan/ANALYSIS_FROZEN.json holds the
hash of the analysis code (analyze.analysis_files(): analysis.py, analyze.py, config/analysis_v6.json, the experiment
configuration and service.py, followed to the 0.2 production layer, baseagent/production/service.py, K-e, as
analyze.analysis_code_hash), each file's own hash and, beside the identity, John's secondary analysis (D34). The final
comparator block and every model's plan require it. It is published atomically and never overwritten. Run only after
Kevin's decisions and Jim's approval of Parts A to D; John's approval gates the pilot instead (Part B, B1)."""
import os, sys, json, time, hashlib, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import analyze as Z

def freeze(path=None, secondary=None, supersedes=None, departures=None):
    """T5-1 departure of 24 Oct 2026: a later version's freeze (analyze.DEPARTURE_FREEZE) also records the freeze it
    supersedes ({marker, analysis_code}) and the plans it accepts under a recorded departure (plan_sha, record,
    record_sha256, argmax_reporting_unit, label); see analyze.departure_for."""
    path = path or os.path.join(ROOT, 'plan', 'ANALYSIS_FROZEN.json')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    files = list(Z.analysis_files())
    rec = dict(analysis_code=Z.analysis_code_hash(), frozen=time.time(),
               files={os.path.relpath(p, ROOT): hashlib.sha256(open(p, 'rb').read()).hexdigest() for p in files},
               secondary_analysis=secondary_analysis(secondary))
    if supersedes is not None:
        rec.update(supersedes=supersedes, departures=list(departures or []))
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix='.tmp-', suffix='.json')
    with os.fdopen(fd, 'w') as f:
        json.dump(rec, f, indent=1); f.flush(); os.fsync(f.fileno())
    try:
        os.link(tmp, path)                                      # appears complete or not at all; never replaced
    finally:
        os.remove(tmp)
    return rec


# John's secondary (Bayesian) analysis (D34; amendment T5-1, Section 5, item 8): bound at the re-freeze by SHA-256,
# recorded BESIDE the analysis identity and never inside it. analysis_files() and analysis_code_hash() do not read these
# files, so the secondary analysis can never block or change the primary one (Kevin, 18 October; John to confirm).
SECONDARY_ANALYSIS = (os.path.join(ROOT, 'plan', 'bayesian_analysis_plan_v1.md'),
                      os.path.join(os.path.dirname(ROOT), 'Statistics', 'bayesian_analysis.R'))


def secondary_analysis(files=None):
    """{path relative to the experiment folder: SHA-256} for the secondary analysis files; a missing file fails."""
    return {os.path.relpath(p, ROOT): hashlib.sha256(open(p, 'rb').read()).hexdigest()
            for p in (files if files is not None else SECONDARY_ANALYSIS)}


if __name__ == '__main__':
    print(json.dumps(freeze(), indent=1))
