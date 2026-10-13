#!/usr/bin/env python3
# Lifecycle: OPERATOR (T5-1). Created: 2026-10-13. Retire with T5-1's execution, once the final runs are recorded.
"""t51_preflight.py (T5-1, read-only): checks the operator machine against Experiment 1's configuration pin before the
identity is confirmed (amendment step 4), before the approval artifact is written (step 6) and before any paid run
(step 7). Run it from the repository root with the experiment's interpreter, isolated:

    .venv-exp1/bin/python -I experiments/harness/t51_preflight.py [--require-approval]
        [--expect-simulation-code SHA] [--expect-config-sha256 SHA] [--json]

It prints, and checks against the configuration (EXP1_CONFIG, default experiment1_v16.json):
  * the interpreter: platform.python_version() equals harness.python;
  * the framework source: the 0.2 driver (sim/ac_sim02.py) imports baseAgent from an installed, non-editable
    distribution (EXP1_FRAMEWORK, default 'installed');
  * harness_head: the identity's installed commit equals harness.commit;
  * the wheel: direct_url.json archive_info.hashes.sha256 (the hash pip checked under --require-hashes) equals
    harness.wheel.sha256;
  * the framework version equals harness.framework_version;
  * simulation_code (the SHA-256 of the canonical JSON of the 0.2 identity) and config_sha256 (the configuration file's
    SHA-256), printed, and compared with --expect-* values and with the approval artifact when it exists;
  * whether the approval artifact (harness.approval.path, plan/T5-1-APPROVED.json) exists, and if it does, whether its
    item, commit, wheel hash, configuration hash, simulation_code and approvers match. Its absence fails only with
    --require-approval.
The exit status is 1 on any mismatch, else 0.

What it does not do: it makes no network or model call, reads no key and no .env, writes nothing, and reads nothing under
results/. It does not check the approval artifact's provenance (committed, on origin/main or signed by Jim's key): that
is identity.require_paid_v02, which every paid entry point runs. A pass here is necessary for the paid gate, not
sufficient.
"""
import argparse
import hashlib
import json
import os
import platform
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXP = os.path.join(REPO, 'Projects', 'AgenticCapital', 'experiment1')
SIM = os.path.join(EXP, 'sim')
DEFAULT_CONFIG = 'experiment1_v16.json'
APPROVAL_KEYS = ('item', 'config_sha256', 'framework_commit', 'wheel_sha256', 'simulation_code')



def redact(text):
    """Every printed detail with the home directory shown as `~` (Rule S-8): paths, error messages, anything."""
    home = os.path.expanduser('~').rstrip(os.sep)
    t = str(text)
    if not home or home == '/':
        return t
    return t.replace(home + os.sep, '~' + os.sep).replace(home + "'", "~'").replace(home + '"', '~"') if home in t else t


def shown(path):
    """A path as printed: the home directory as `~`, so a preflight report can be committed (Rule S-8)."""
    home = os.path.expanduser('~')
    p = str(path)
    return '~' + p[len(home):] if home and home != '/' and (p == home or p.startswith(home + os.sep)) else p

def sha256_file(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def installed_direct_url(name='baseagent'):
    """direct_url.json of the installed distribution `name` (PEP 610), {} when it has none, None when not installed."""
    import importlib.metadata as md
    try:
        dist = md.distribution(name)
    except md.PackageNotFoundError:
        return None
    text = dist.read_text('direct_url.json')
    return json.loads(text) if text else {}


def import_driver():
    """The 0.2 driver, imported as amendment step 4 does (sim/ on sys.path; EXP1_CONFIG and EXP1_FRAMEWORK from the
    environment). Importing it composes the identity: on an installed framework it refuses an editable install, a mixed
    load and another commit than the declared one."""
    if SIM not in sys.path:
        sys.path.insert(0, SIM)
    import ac_sim02
    return ac_sim02


ANALYSIS_LOCK = os.path.join(EXP, 'requirements-exp1-analysis.txt')


def locked_versions(path=ANALYSIS_LOCK):
    """{name: version} from the hash-locked analysis requirements (amendment item 11)."""
    out = {}
    with open(path) as f:
        for line in f:
            m = re.match(r'^([A-Za-z0-9_.-]+)==([^\s\\]+)', line)
            if m:
                out[m.group(1).lower()] = m.group(2)
    return out


def installed_versions(names):
    import importlib.metadata as md
    out = {}
    for n in names:
        try:
            out[n] = md.version(n)
        except md.PackageNotFoundError:
            out[n] = None
    return out


def gather(config_name):
    """The facts of this machine (no check is made here)."""
    cfg_path = os.path.join(EXP, 'config', config_name)
    with open(cfg_path) as f:
        cfg = json.load(f)
    facts = dict(python=platform.python_version(), executable=shown(sys.executable), isolated=bool(sys.flags.isolated),
                 config_name=config_name, config_path=cfg_path, config_sha256=sha256_file(cfg_path),
                 direct_url=installed_direct_url(), driver_error=None)
    facts['analysis_lock'] = locked_versions()
    facts['analysis_deps'] = installed_versions(sorted(facts['analysis_lock']))
    try:
        S = import_driver()
        import baseagent
        facts.update(framework_source=S.FRAMEWORK_SOURCE, driver_config_path=S.CONFIG_PATH,
                     harness_head=S.CODE_ID.get('harness_head'), framework_version=baseagent.__version__,
                     baseagent_file=shown(baseagent.__file__),
                     simulation_code=hashlib.sha256(S.canon(S.CODE_ID).encode()).hexdigest())
    except Exception as e:                                   # noqa: BLE001  (reported as a failed check)
        facts['driver_error'] = f'{type(e).__name__}: {e}'
    rel = ((cfg.get('harness') or {}).get('approval') or {}).get('path')
    facts['approval_path'] = os.path.join(EXP, rel) if rel else None
    facts['approval'] = None
    if facts['approval_path'] and os.path.realpath(facts['approval_path']).startswith(os.path.realpath(EXP) + os.sep) \
            and os.path.isfile(facts['approval_path']):
        try:
            with open(facts['approval_path']) as f:
                facts['approval'] = json.load(f)
        except ValueError as e:
            facts['approval'] = f'unreadable: {e}'
    return cfg, facts


def checks(cfg, facts, expect_simulation_code=None, expect_config_sha256=None, require_approval=False):
    """[(status, name, detail)], status PASS, FAIL, WARN or INFO; any FAIL is a mismatch."""
    out = []

    def check(name, ok, detail):
        out.append(('PASS' if ok else 'FAIL', name, detail))

    h = cfg.get('harness') or {}
    wheel = h.get('wheel') if isinstance(h.get('wheel'), dict) else {}
    commit, wheel_sha, want_py = h.get('commit'), wheel.get('sha256'), h.get('python')
    check('configuration declares the pin', bool(commit and wheel_sha and want_py and h.get('approval')),
          f"{facts['config_name']}: commit {commit}, wheel sha256 {wheel_sha}, python {want_py}")
    check('interpreter', bool(want_py) and facts['python'] == want_py,
          f"{facts['python']} ({facts['executable']}); declared harness.python {want_py}")
    for name, want in sorted((facts.get('analysis_lock') or {}).items()):      # amendment item 11
        got = (facts.get('analysis_deps') or {}).get(name)
        check(f'{name} == the analysis lock', got == want, f'installed {got}; locked {want}')
    if not facts['isolated']:
        out.append(('WARN', 'isolated mode', 'not run with python -I: the current directory or a user site could '
                                             'supply a second baseagent'))
    if facts['driver_error']:
        check('driver import (sim/ac_sim02.py)', False, facts['driver_error'])
    else:
        check('driver reads this configuration',
              os.path.realpath(facts['driver_config_path']) == os.path.realpath(facts['config_path']),
              facts['driver_config_path'])
        check('framework source installed', facts['framework_source'] == 'installed',
              f"{facts['framework_source']} (baseagent from {facts['baseagent_file']})")
        check('harness_head == declared commit', bool(commit) and facts['harness_head'] == commit,
              f"{facts['harness_head']} vs {commit}")
        check('framework version', facts['framework_version'] == h.get('framework_version'),
              f"{facts['framework_version']} vs {h.get('framework_version')}")
    du = facts['direct_url']
    if du is None:
        check('wheel hash (direct_url.json)', False, 'no installed baseagent distribution')
    elif (du.get('dir_info') or {}).get('editable'):
        check('wheel hash (direct_url.json)', False, 'baseagent is an editable install: refused')
    else:
        got = ((du.get('archive_info') or {}).get('hashes') or {}).get('sha256')
        check('wheel hash (direct_url.json)', bool(wheel_sha) and got == wheel_sha, f'{got} vs {wheel_sha}')
    sim_code = facts.get('simulation_code')
    out.append(('INFO', 'simulation_code', str(sim_code)))
    out.append(('INFO', 'config_sha256', facts['config_sha256']))
    if expect_simulation_code:
        check('simulation_code == expected', sim_code == expect_simulation_code, f'expected {expect_simulation_code}')
    if expect_config_sha256:
        check('config_sha256 == expected', facts['config_sha256'] == expect_config_sha256,
              f'expected {expect_config_sha256}')
    rec, ap = facts['approval'], facts['approval_path']
    if ap is None:
        check('approval artifact', False, 'the configuration declares no harness.approval.path')
    elif not os.path.realpath(ap).startswith(os.path.realpath(EXP) + os.sep):
        check('approval artifact', False, f'{ap} is outside the experiment folder')
    elif rec is None:
        out.append(('FAIL' if require_approval else 'INFO', 'approval artifact',
                    f'absent: {os.path.relpath(ap, REPO)}' + ('' if require_approval else
                                                              ' (expected before amendment step 6)')))
    elif not isinstance(rec, dict):
        check('approval artifact', False, str(rec))
    else:
        appr = h.get('approval') or {}
        want = dict(item=appr.get('item'), config_sha256=facts['config_sha256'], framework_commit=commit,
                    wheel_sha256=wheel_sha, simulation_code=sim_code)
        for k in APPROVAL_KEYS:
            check(f'approval {k}', want[k] is not None and rec.get(k) == want[k], f'{rec.get(k)} vs {want[k]}')
        names = {a.get('name') for a in rec.get('approvers') or () if isinstance(a, dict)}
        missing = [n for n in appr.get('required_approvers') or () if n not in names]
        check('approval approvers', not missing and bool(appr.get('required_approvers')),
              'all required approvers named' if not missing else f'missing {missing}')
        out.append(('INFO', 'approval provenance', 'not checked here: identity.require_paid_v02 checks it'))
    return [(st, name, redact(detail)) for st, name, detail in out]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--require-approval', action='store_true', help='fail when the approval artifact is absent')
    ap.add_argument('--expect-simulation-code', help='the simulation_code the approvers confirmed')
    ap.add_argument('--expect-config-sha256', help='the configuration SHA-256 the approvers confirmed')
    ap.add_argument('--json', action='store_true', help='print the checks as JSON')
    a = ap.parse_args(argv)
    os.environ.setdefault('EXP1_CONFIG', DEFAULT_CONFIG)
    os.environ.setdefault('EXP1_FRAMEWORK', 'installed')
    cfg, facts = gather(os.environ['EXP1_CONFIG'])
    res = checks(cfg, facts, a.expect_simulation_code, a.expect_config_sha256, a.require_approval)
    failed = [r for r in res if r[0] == 'FAIL']
    if a.json:
        print(json.dumps(dict(checks=[dict(status=s, check=n, detail=d) for s, n, d in res],
                              passed=not failed), indent=1))
    else:
        for s, n, d in res:
            print(f'{s:4}  {n}: {d}')
        print(f"{'PREFLIGHT PASSED' if not failed else f'PREFLIGHT FAILED ({len(failed)} mismatch(es))'}")
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
