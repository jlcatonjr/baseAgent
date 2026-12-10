#!/usr/bin/env python3
# Lifecycle: OPERATOR (Experiment 2, P02a). Created: 2026-11-17. Retire when Experiment 2 v1.0 is closed and no PR can
# touch Experiment 1's pinned code identity any more.
"""X-E1: Experiment 1's pinned code identities are unchanged (offline, zero spend, read-only on the repository).

Experiment 1 v1.0 is closed and reproduces only from its anchor tag `exp1-v1.0` and the 0.2 wheels, never from a later
`main` or `dev/main` (Projects/AgenticCapital/experiment1/REPRODUCING-v1.0.md). For each pinned configuration (v20 on
baseAgent 0.2.7, v22 on 0.2.9) this check composes Experiment 1's code identity exactly as the paid path did, and
asserts that its SHA-256 equals the `simulation_code` the configuration's approval file records:

  1. a scratch clone of this repository (`git clone --shared --no-checkout`: nothing in this checkout or its .git
     changes) is set to the anchor commit, and only the experiment's `sim/`, `config/` and `plan/` are checked out
     (no results file is materialized, D9);
  2. the configuration's `harness` block (tag, commit, wheel file and SHA-256, Python) must equal this script's pin,
     and its approval's `framework_commit` and `wheel_sha256` must equal the configuration's;
  3. the pinned wheel is found locally, its SHA-256 checked, and it is installed into a throwaway venv built with the
     exact interpreter `harness.python` names (`pip install --no-index --no-deps --require-hashes`, offline);
  4. with `EXP1_FRAMEWORK=installed` and `EXP1_CONFIG=<the configuration>`, under `env -i` and `python -I`, the anchor's
     `sim/ac_sim02.py` is imported, which composes `CODE_ID` with the installed wheel's own identity code (it refuses
     an editable or mixed load and a commit other than the declared one), and the wheel's own `check_wheel_hash`
     checks pip's recorded hash;
  5. sha256(canon(CODE_ID)) must equal the approval's `simulation_code`, and `CODE_ID['harness_head']` the pinned
     commit.

For information only, it also composes the identity of `ac_sim02` from this checkout (`EXP1_FRAMEWORK=checkout`) and
prints whether it differs. On `dev/main` it is expected to differ (the 0.2 closure there includes the script harness),
which the 6 November 2026 decision allows; it never fails the check.

Fail-closed. Any mismatch exits 1. A wheel or interpreter that cannot be found, or any step that cannot run, exits 2
("UNVERIFIED"): an unverified identity is never a pass. Exit 0 only when every pinned configuration matches.

It reads only configuration and approval files (not D9 records), makes no network or model call, reads no key or .env,
and writes only inside a temporary directory it deletes. It is run LOCALLY before each Experiment 2 PR, with its log
attached to the PR. It is not a CI job: it needs the pinned wheels.

Running it (from the repository root, any Python >= 3.11 for the script itself):

    python experiments/exp2/check_exp1_identity_unchanged.py [--wheels DIR] [--python PATH] [--json]

  --wheels DIR   where the wheels are: DIR/<wheel file> or DIR/release-<tag>/wheels/<wheel file>. Repeatable. By
                 default <this checkout>/build and, for a linked worktree, <main checkout>/build (where the release
                 procedure leaves them). To fetch them: `gh release download v0.2.7 -p 'baseagent-0.2.7-*.whl'` (and
                 v0.2.9) into one of those places; the SHA-256 is checked here either way.
  --python PATH  the interpreter for the venvs. It must report exactly `harness.python` (3.11.15). By default
                 `python3.11` on PATH.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
EXP_REL = 'Projects/AgenticCapital/experiment1'
CHECKOUT_PATHS = tuple(f'{EXP_REL}/{d}' for d in ('sim', 'config', 'plan'))   # never results/ (D9)

# The anchor: the signed annotated tag exp1-v1.0 and the commit it names (REPRODUCING-v1.0.md §1).
ANCHOR_TAG = 'exp1-v1.0'
ANCHOR_COMMIT = '661e02a1b7f9fd56a4e300c8d889ee2454f8873b'

# The pins this check guards (REPRODUCING-v1.0.md §2). Each must also be what the anchor's configuration declares.
PINS = (
    {'config': 'experiment1_v20.json', 'tag': 'v0.2.7', 'commit': 'c0ee55185b6a41c6d5fc7f9aaa8f1206b1bf27d8',
     'wheel': 'baseagent-0.2.7-py3-none-any.whl',
     'wheel_sha256': '0783e29c72c87b4c032146a26d2a9e6ff63cf5f4dd23f4bb34a14be0751effff', 'python': '3.11.15'},
    {'config': 'experiment1_v22.json', 'tag': 'v0.2.9', 'commit': '6fac2e35fdef92b7b06818020e6155790b7a9640',
     'wheel': 'baseagent-0.2.9-py3-none-any.whl',
     'wheel_sha256': '375ce763dbda7395d2da9a992f0af8826354d1a3c1a0f72a6f2d0703d4559cd0', 'python': '3.11.15'},
)

# Run inside the venv (cwd = the anchor clone): import the driver, which composes CODE_ID with the installed wheel's
# identity code, and print the facts as one JSON line.
COMPOSE_SNIPPET = r'''
import hashlib, json, platform, sys
sys.path.insert(0, sys.argv[1])
import ac_sim02 as S
import baseagent
from baseagent.production import identity as ID
inst = ID.v02_installed()
print(json.dumps({
    'simulation_code': hashlib.sha256(S.canon(S.CODE_ID).encode()).hexdigest(),
    'harness_head': S.CODE_ID.get('harness_head'),
    'framework_version': baseagent.__version__,
    'framework_source': S.FRAMEWORK_SOURCE,
    'config_path': S.CONFIG_PATH,
    'python': platform.python_version(),
    'installed_commit': inst.commit,
    'wheel_hash_checked': ID.check_wheel_hash(inst.direct_url, sys.argv[2]),
}))
'''


class Unverified(Exception):
    """A step could not run (no wheel, no interpreter, git or pip failed): the identity is unverified, never a pass."""


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def shown(path):
    """A path with the home directory as `~`, so the log can be attached to a PR (Rule S-8)."""
    home = os.path.expanduser('~')
    p = str(path)
    return '~' + p[len(home):] if home and home != '/' and (p == home or p.startswith(home + os.sep)) else p


def run(argv, **kw):
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=kw.pop('timeout', 600), **kw)
    except (OSError, subprocess.SubprocessError) as e:
        raise Unverified(f'{argv[0]} could not run: {e}') from e
    return r


def default_wheel_dirs(repo=REPO):
    """<repo>/build and, when `repo` is a linked worktree, <main checkout>/build."""
    dirs = [os.path.join(repo, 'build')]
    r = run(['git', '-C', repo, 'rev-parse', '--path-format=absolute', '--git-common-dir'])
    if r.returncode == 0 and r.stdout.strip():
        main = os.path.dirname(r.stdout.strip())
        if os.path.realpath(main) != os.path.realpath(repo):
            dirs.append(os.path.join(main, 'build'))
    return dirs


def locate_wheel(pin, dirs):
    """The local wheel file whose SHA-256 is the pinned one; Unverified when none is found (fail-closed)."""
    tried = []
    for d in dirs:
        for cand in (os.path.join(d, pin['wheel']), os.path.join(d, f'release-{pin["tag"]}', 'wheels', pin['wheel'])):
            if not os.path.isfile(cand):
                tried.append(f'{shown(cand)} (absent)')
                continue
            got = sha256_file(cand)
            if got == pin['wheel_sha256']:
                return cand
            tried.append(f'{shown(cand)} (sha256 {got}, not the pin)')
    raise Unverified(f'no local {pin["wheel"]} with sha256 {pin["wheel_sha256"]}; tried: ' + '; '.join(tried)
                     + f'. Download it from the {pin["tag"]} GitHub release (gh release download {pin["tag"]}) into '
                     'one of those places, or pass --wheels DIR')


def check_declarations(pin, cfg, approval):
    """[(ok, what, detail)]: the anchor's configuration declares this pin, and its approval binds the same framework."""
    h = cfg.get('harness') or {}
    wheel = h.get('wheel') if isinstance(h.get('wheel'), dict) else {}
    out = [
        (h.get('tag') == pin['tag'], 'harness.tag', f'{h.get("tag")} (pin {pin["tag"]})'),
        (h.get('commit') == pin['commit'], 'harness.commit', f'{h.get("commit")} (pin {pin["commit"]})'),
        (wheel.get('file') == pin['wheel'], 'harness.wheel.file', f'{wheel.get("file")} (pin {pin["wheel"]})'),
        (wheel.get('sha256') == pin['wheel_sha256'], 'harness.wheel.sha256',
         f'{wheel.get("sha256")} (pin {pin["wheel_sha256"]})'),
        (h.get('python') == pin['python'], 'harness.python', f'{h.get("python")} (pin {pin["python"]})'),
    ]
    a = approval if isinstance(approval, dict) else {}
    out += [
        (a.get('framework_commit') == pin['commit'], 'approval.framework_commit', str(a.get('framework_commit'))),
        (a.get('wheel_sha256') == pin['wheel_sha256'], 'approval.wheel_sha256', str(a.get('wheel_sha256'))),
        (isinstance(a.get('simulation_code'), str) and len(a['simulation_code']) == 64, 'approval.simulation_code',
         str(a.get('simulation_code'))),
    ]
    return out


def check_composed(pin, approval, facts):
    """[(ok, what, detail)]: the identity composed on the pinned wheel equals the approval's simulation_code."""
    want = (approval or {}).get('simulation_code')
    return [
        (facts.get('python') == pin['python'], 'venv python', str(facts.get('python'))),
        (facts.get('framework_source') == 'installed', 'framework source', str(facts.get('framework_source'))),
        (facts.get('framework_version') == pin['tag'].lstrip('v'), 'framework version',
         str(facts.get('framework_version'))),
        (facts.get('installed_commit') == pin['commit'], 'installed commit', str(facts.get('installed_commit'))),
        (facts.get('wheel_hash_checked') == pin['wheel_sha256'], 'pip-checked wheel sha256',
         str(facts.get('wheel_hash_checked'))),
        (facts.get('harness_head') == pin['commit'], 'CODE_ID harness_head', str(facts.get('harness_head'))),
        (bool(want) and facts.get('simulation_code') == want, 'simulation_code',
         f'{facts.get("simulation_code")} (approval {want})'),
    ]


def make_anchor(workdir, repo=REPO):
    """A scratch clone at the anchor commit with only sim/, config/ and plan/ checked out. Returns its path."""
    anchor = os.path.join(workdir, 'anchor')
    r = run(['git', '-C', repo, 'rev-parse', '--verify', '--quiet', f'refs/tags/{ANCHOR_TAG}^{{commit}}'])
    if r.returncode != 0 or r.stdout.strip() != ANCHOR_COMMIT:
        raise Unverified(f'tag {ANCHOR_TAG} is {r.stdout.strip() or "absent"} here, not {ANCHOR_COMMIT} '
                         f'(git fetch origin tag {ANCHOR_TAG})')
    for argv in (['git', 'clone', '-q', '--shared', '--no-checkout', repo, anchor],
                 ['git', '-C', anchor, 'update-ref', '--no-deref', 'HEAD', ANCHOR_COMMIT],
                 ['git', '-C', anchor, 'checkout', '-q', ANCHOR_COMMIT, '--', *CHECKOUT_PATHS]):
        r = run(argv)
        if r.returncode != 0:
            raise Unverified(f'{" ".join(argv[:4])} failed: {r.stderr.strip()}')
    return anchor


def read_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise Unverified(f'cannot read {shown(path)}: {e}') from e


def find_python(pin, explicit=None):
    exe = explicit or shutil.which('python' + '.'.join(pin['python'].split('.')[:2]))
    if not exe:
        raise Unverified(f'no interpreter for Python {pin["python"]} (pass --python PATH)')
    r = run([exe, '-I', '-c', 'import platform; print(platform.python_version())'])
    got = r.stdout.strip()
    if r.returncode != 0 or got != pin['python']:
        raise Unverified(f'{shown(exe)} is Python {got or "?"}, not harness.python {pin["python"]}')
    return exe


def compose_pinned(pin, anchor, wheel, python, workdir):
    """Install the wheel into a fresh venv (offline, hash-checked) and compose the identity there. Returns the facts."""
    venv = os.path.join(workdir, f'venv-{pin["tag"]}')
    r = run([python, '-I', '-m', 'venv', venv])
    if r.returncode != 0:
        raise Unverified(f'venv failed: {r.stderr.strip()}')
    vpy = os.path.join(venv, 'bin', 'python')
    req = os.path.join(workdir, f'requirements-{pin["tag"]}.txt')
    with open(req, 'w') as f:
        f.write(f'baseagent @ file://{wheel} --hash=sha256:{pin["wheel_sha256"]}\n')
    r = run([vpy, '-I', '-m', 'pip', 'install', '-q', '--no-index', '--no-deps', '--require-hashes',
             '--disable-pip-version-check', '-r', req])
    if r.returncode != 0:
        raise Unverified(f'pip install of {pin["wheel"]} failed: {r.stderr.strip()}')
    env = {'PATH': '/usr/bin:/bin', 'HOME': os.path.expanduser('~'), 'EXP1_FRAMEWORK': 'installed',
           'EXP1_CONFIG': pin['config']}
    r = run([vpy, '-I', '-c', COMPOSE_SNIPPET, os.path.join(anchor, EXP_REL, 'sim'), pin['wheel_sha256']],
            cwd=anchor, env=env)
    if r.returncode != 0:
        raise Unverified(f'composing the identity on {pin["wheel"]} failed: '
                         + (r.stderr.strip().splitlines() or ['?'])[-1])
    return json.loads(r.stdout.strip().splitlines()[-1])


def compose_checkout(pin, repo=REPO):
    """For information: this checkout's identity of ac_sim02 under the same configuration (EXP1_FRAMEWORK=checkout)."""
    snippet = ('import hashlib, sys; sys.path.insert(0, sys.argv[1]); import ac_sim02 as S; '
               'print(hashlib.sha256(S.canon(S.CODE_ID).encode()).hexdigest())')
    env = {'PATH': '/usr/bin:/bin', 'HOME': os.path.expanduser('~'), 'EXP1_FRAMEWORK': 'checkout',
           'EXP1_CONFIG': pin['config']}
    r = run([sys.executable, '-I', '-c', snippet, os.path.join(repo, EXP_REL, 'sim')], cwd=repo, env=env)
    if r.returncode != 0:
        return None, (r.stderr.strip().splitlines() or ['?'])[-1]
    return r.stdout.strip().splitlines()[-1], None


def check_pin(pin, anchor, wheel_dirs, python_arg, workdir, composer=compose_pinned, locator=locate_wheel,
              python_finder=find_python):
    """The result for one pin: {'config', 'status' (PASS|FAIL|UNVERIFIED), 'checks', 'error'}. Never raises."""
    res = {'config': pin['config'], 'tag': pin['tag'], 'checks': [], 'error': None}
    try:
        cfg = read_json(os.path.join(anchor, EXP_REL, 'config', pin['config']))
        rel = ((cfg.get('harness') or {}).get('approval') or {}).get('path')
        if not rel or os.path.isabs(rel) or '..' in rel.split('/'):
            raise Unverified(f'{pin["config"]} names no usable approval path ({rel!r})')
        approval = read_json(os.path.join(anchor, EXP_REL, rel))
        res['approval'] = rel
        res['checks'] += check_declarations(pin, cfg, approval)
        if all(ok for ok, _, _ in res['checks']):
            wheel = locator(pin, wheel_dirs)
            res['wheel'] = shown(wheel)
            facts = composer(pin, anchor, wheel, python_finder(pin, python_arg), workdir)
            res['facts'] = facts
            res['checks'] += check_composed(pin, approval, facts)
    except Unverified as e:
        res['error'] = str(e)
    except Exception as e:                                   # noqa: BLE001  (anything unexpected is unverified)
        res['error'] = f'{type(e).__name__}: {e}'
    if res['error']:
        res['status'] = 'UNVERIFIED'
    elif res['checks'] and all(ok for ok, _, _ in res['checks']) and 'facts' in res:
        res['status'] = 'PASS'
    else:
        res['status'] = 'FAIL'
    return res


def overall(results):
    """0 when every pin passes, 1 on any mismatch, 2 when any pin is unverified (and none mismatched)."""
    if any(r['status'] == 'FAIL' for r in results):
        return 1
    if not results or any(r['status'] != 'PASS' for r in results):
        return 2
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--wheels', action='append', default=None, help='directory holding the pinned wheels (repeatable)')
    ap.add_argument('--python', default=None, help='interpreter reporting exactly harness.python (default python3.11)')
    ap.add_argument('--json', action='store_true', help='print the results as JSON')
    ap.add_argument('--no-checkout-info', action='store_true', help="skip the informational checkout identity")
    a = ap.parse_args(argv)
    wheel_dirs = a.wheels or default_wheel_dirs()
    workdir = tempfile.mkdtemp(prefix='x-e1-')
    results = []
    try:
        try:
            anchor = make_anchor(workdir)
        except Unverified as e:
            results = [{'config': p['config'], 'tag': p['tag'], 'status': 'UNVERIFIED', 'checks': [],
                        'error': str(e)} for p in PINS]
        else:
            results = [check_pin(p, anchor, wheel_dirs, a.python, workdir) for p in PINS]
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    head = run(['git', '-C', REPO, 'rev-parse', 'HEAD']).stdout.strip()
    for r, p in zip(results, PINS):
        if not a.no_checkout_info:
            code, err = compose_checkout(p)
            want = ((r.get('facts') or {}).get('simulation_code') if r['status'] == 'PASS' else None)
            r['checkout_info'] = {'head': head, 'simulation_code': code, 'error': err,
                                  'differs_from_pinned': None if code is None or want is None else code != want}
    status = overall(results)
    if a.json:
        print(json.dumps({'anchor': {'tag': ANCHOR_TAG, 'commit': ANCHOR_COMMIT}, 'results': results,
                          'exit': status}, indent=1, default=str))
        return status
    print(f'X-E1: Experiment 1 pinned code identities (anchor {ANCHOR_TAG} = {ANCHOR_COMMIT}; this checkout {head})')
    for r in results:
        print(f'\n== {r["config"]} on {r["tag"]}: {r["status"]}')
        if r.get('wheel'):
            print(f'   wheel: {r["wheel"]}')
        for ok, what, detail in r['checks']:
            print(f'   [{"PASS" if ok else "FAIL"}] {what}: {detail}')
        if r.get('error'):
            print(f'   [UNVERIFIED] {r["error"]}')
        info = r.get('checkout_info')
        if info:
            if info['error']:
                print(f'   [INFO] this checkout\'s identity could not be composed: {info["error"]}')
            else:
                note = {True: 'differs from the pinned one (expected on dev/main; allowed by the 6 November decision)',
                        False: 'equals the pinned one', None: 'not compared (the pinned identity is unverified)'}
                print(f'   [INFO] this checkout\'s identity {info["simulation_code"]}: {note[info["differs_from_pinned"]]}')
    print('\nX-E1 ' + {0: 'PASSED: every pinned identity equals its approval\'s simulation_code',
                       1: 'FAILED: a pinned identity or declaration does not match',
                       2: 'UNVERIFIED (fail-closed): a pinned identity could not be composed'}[status])
    return status


if __name__ == '__main__':
    sys.exit(main())
