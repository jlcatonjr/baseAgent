"""The code identity of Experiment 1 and the verified-harness check (moved from `ac_sim.py` v11, K9 step 3; K-b).

The identity is composed of three parts, each recomputed by the same check:
  * science (from the simulation's `science_identity()`): the hashes of `ac_sim.py`, the prompts, the configuration
    and the science modules beside them (`sim_modules`);
  * production: the hash of every file of this package (`production_files`), which lives in the pinned harness;
  * harness: the declared commit, the verified checkout head, and the hashes of the harness files the simulation
    imports and of the frozen endpoint snapshots the backends check profiles against.
The parts are merged into one flat dictionary (their keys are disjoint), which is `ac_sim.CODE_ID`: the same object is
written into every run's start event, compared by replay and resumption, hashed into `code_sha` (screens, plans,
execution identities, cohorts) and rechecked, part by part, by `require_verified_harness()` before paid work. A change
to any part therefore changes the identity and is caught by the same checks and cohort rules as before the move.

The harness checkout must be the declared commit with the imported files, the snapshots and this package unmodified; a
git failure (not a checkout, git missing, a non-zero exit) is recorded as unknown, never as verified.
"""
import hashlib
import os
import subprocess

HARNESS_FILES = ('models/zi_traders.py', 'augment/llm_choice.py', 'augment/manager.py', 'augment/caveat.py',
                 'augment/harness.py', 'baseagent/agent.py', 'baseagent/capability.py', 'baseagent/model.py',
                 'baseagent/scheduler.py', 'augment/backends/__init__.py', 'augment/backends/openrouter.py',
                 'augment/backends/reply.py')
HARNESS_DIRS = ('augment/backends/snapshots',)   # the frozen endpoint snapshots the backends check profiles against
PRODUCTION_DIR = 'experiments/agenticcapital_production'   # this package, inside the pinned harness checkout
PARTS = {'science': ('ac_sim', 'prompts', 'config', 'sim_modules'),
         'production': ('production_files',),
         'harness': ('harness_commit', 'harness_head', 'harness_files')}

BA = None            # the pinned harness checkout (experiment1/baseAgent), set by compose()
COMMIT = None        # the declared harness commit (the configuration's harness.commit)
CODE_ID = None       # the composed identity (the object ac_sim.CODE_ID refers to)
_SCIENCE_ID = None   # the simulation's science_identity()


def _sha_file(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def _dir_files(ba, dirs):
    out = []
    for d in dirs:
        p = os.path.join(ba, d)
        if os.path.isdir(p):
            out += sorted(os.path.join(d, f) for f in os.listdir(p) if os.path.isfile(os.path.join(p, f)))
    return out


def harness_head(ba, commit):
    """The checkout head if it is the declared commit with the imported files, the snapshots and this package
    unmodified; None when git cannot tell; raises when the head or the files differ."""
    try:
        h = subprocess.run(['git', '-C', ba, 'rev-parse', 'HEAD'], capture_output=True, text=True, timeout=20)
        d = subprocess.run(['git', '-C', ba, 'status', '--porcelain', '--'] + list(HARNESS_FILES) + list(HARNESS_DIRS)
                           + [PRODUCTION_DIR], capture_output=True, text=True, timeout=20)
    except Exception:                                   # noqa: BLE001  (not a git checkout: recorded as unknown)
        return None
    if h.returncode != 0 or d.returncode != 0:
        return None
    head = h.stdout.strip() or None; dirty = d.stdout.strip()
    if head and not head.startswith(commit):
        raise RuntimeError(f'harness checkout {head[:12]} is not the declared commit {commit}')
    if dirty:
        raise RuntimeError('harness files imported by the simulation have local modifications:\n' + dirty)
    return head


def harness_file_hashes(ba):
    return {f: _sha_file(os.path.join(ba, f)) for f in list(HARNESS_FILES) + _dir_files(ba, HARNESS_DIRS)}


def production_identity(ba):
    """The production part: every file of this package in the pinned checkout."""
    return {'production_files': {f: _sha_file(os.path.join(ba, f)) for f in _dir_files(ba, (PRODUCTION_DIR,))}}


def _check_location(ba):
    here = os.path.realpath(os.path.dirname(os.path.abspath(__file__)))
    want = os.path.realpath(os.path.join(ba, PRODUCTION_DIR))
    if here != want:
        raise RuntimeError(f'the production layer was loaded from {here}, not from the pinned harness checkout ({want})')


def compose(ba, commit, science_identity):
    """Compose the code identity (K-b) from the simulation's science part, this package's production part and the
    harness part, once per process, and return it (the dictionary is kept here for require_verified_harness)."""
    global BA, COMMIT, CODE_ID, _SCIENCE_ID
    _check_location(ba)
    sci, prod = science_identity(), production_identity(ba)
    harness = {'harness_commit': commit, 'harness_head': harness_head(ba, commit),
               'harness_files': harness_file_hashes(ba)}
    if set(sci) != set(PARTS['science']) or set(prod) != set(PARTS['production']):
        raise RuntimeError(f'the identity parts are not the declared ones: science {sorted(sci)}, '
                           f'production {sorted(prod)}')
    if CODE_ID is not None:
        raise RuntimeError('the code identity is composed once per process')
    BA, COMMIT, _SCIENCE_ID = ba, commit, science_identity
    CODE_ID = dict(sci, **prod, **harness)
    return CODE_ID


def require_verified_harness():
    """Paid runs and the final comparator block need the harness checkout verified as the declared commit with the
    imported files unmodified. The identity records None when git is unavailable or fails (usable only for explicitly
    labelled fixture runs); here that is refused. Every part of the identity is recomputed now (round 6), not read
    from the import-time cache: the science files, this package, the harness files and the snapshots."""
    if not CODE_ID['harness_head']:
        raise RuntimeError('the harness checkout could not be verified as the declared commit '
                           f'{COMMIT}; paid runs and the final comparator block refuse to start')
    head = harness_head(BA, COMMIT)
    if head != CODE_ID['harness_head']:
        raise RuntimeError('the harness checkout changed since the simulation was loaded')
    now = dict(_SCIENCE_ID(), **production_identity(BA), harness_files=harness_file_hashes(BA))
    changed = sorted(k for k, v in now.items() if v != CODE_ID[k])
    if changed:
        raise RuntimeError(f'files of the execution identity changed since the simulation was loaded: {changed}')
