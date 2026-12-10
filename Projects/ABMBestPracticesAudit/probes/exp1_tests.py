"""Probe: run Experiment 1's own offline test suites against the pinned harness (harness-a12-v5, extracted with git
archive into a scratch directory outside any repository; fixture mode, no network, scripted backends only).

Copies sim/, config/, analysis/, plan/ and the control results (no pilot, screen or pricing file is copied). Records each suite's exit
status and its last lines. Run from the repository root: python3 Projects/ABMBestPracticesAudit/probes/exp1_tests.py
"""
import json
import pathlib
import shutil
import subprocess
import sys
import os

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import exp1_common as C  # noqa: E402

SUITES = (('sim', 'test_ac_sim.py'), ('sim', 'test_pipeline.py'), ('analysis', 'test_analysis.py'))


def main():
    root, dst = C.build_scratch(extra_dirs=('analysis', 'plan'))
    # control-run results only (non-LLM; not exposure-restricted): pilot_* and screens_* are never copied
    shutil.copytree(C.EXP1 / 'results', dst / 'results',
                    ignore=shutil.ignore_patterns('pilot_*', 'screens_*', 'pricing', '__pycache__'))
    out = dict(probe='exp1_tests', harness_commit=C.PIN, suites=[])
    try:
        for d, f in SUITES:
            env = dict(os.environ); env.pop('PYTHONPATH', None)
            try:
                p = subprocess.run([sys.executable, f], cwd=str(dst / d), capture_output=True, text=True, env=env,
                                   timeout=3000)
                rc, so, se = p.returncode, p.stdout, p.stderr
            except subprocess.TimeoutExpired:
                rc, so, se = 'timeout', '', ''
            out['suites'].append(dict(suite=f'{d}/{f}', returncode=rc, stdout_tail=so.splitlines()[-2:],
                                      failures=[l for l in so.splitlines() if l.startswith('FAIL')],
                                      stderr_tail=se.splitlines()[-15:]))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    (C.AUDIT / 'data/probes/exp1_tests.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
