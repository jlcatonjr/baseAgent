"""conformance.py: the uniformity conformance gate's inputs (K12 (e)) and the session assertion (K12 (b)) for
Experiment 1's production layer. No simulation binding is needed.

The gate reads the harness's strict uniformity manifest (`experiments/harness/llm_uniformity.json`) and the policy pin
held outside it (`experiments/harness/uniformity_policy_pin.py`, `APPROVED_POLICY_SHA256`), both in the pinned harness
checkout this package is loaded from (identity.HARNESS_FILES hashes them and the dirty check covers them). The pin is
read as data (the one literal assignment), never imported, so no code of that file runs here.

  * `verdict()` is `uniformity.check_manifest(manifest, approved_policy_sha256=<the pin>)`: every entry's backend is
    rebuilt offline and must reproduce its digests, and the policy blocks (`allowed_exceptions` and
    `reasoning_reporting`, `uniformity_manifest.policy_sha256`) count only under the approved pin.
  * `entry(manifest, profile, condition)` is the manifest's entry whose profile is exactly this frozen profile for this
    condition ('core' or 't0'), or None.
  * `condition_profile(manifest, profile, condition)` is the profile the SAME model runs under in another condition, as
    the manifest declares it (for the temperature-zero condition of claude-haiku-4.5 that is the R20 carve-out: the
    temperature sent alone, top_p left at Bedrock's default), or None when the manifest declares no such entry.
  * `declared_outside(manifest, profile, condition)`: the decisions-only model (Jev) is declared outside the manifest
    (structured, `coverage.declared_outside`: slug, backend, conditions; no sampling parameters, so check_manifest and
    assert_session do not cover it). It is accepted for the core condition only (it has no temperature-zero variant),
    only while the manifest declares it so, this module's DECLARED_OUTSIDE agrees, and the manifest lists no entry for
    it. Its admission is therefore WEAKER than a manifest entry's: its session spec is its own backend's digests.
  * `assert_session(backend, spec, run_seed)`: uniformity.assert_session for one worker's sealed backend against the
    gate's session spec, with the run seed (the backend must be bound to it).
"""
import ast
import json
import os

from augment.backends import uniformity as U

HERE = os.path.dirname(os.path.abspath(__file__))
HARNESS_ROOT = os.path.dirname(os.path.dirname(HERE))       # the pinned checkout (identity._check_location verifies)
MANIFEST = os.path.join(HARNESS_ROOT, 'experiments', 'harness', 'llm_uniformity.json')
POLICY_PIN = os.path.join(HARNESS_ROOT, 'experiments', 'harness', 'uniformity_policy_pin.py')
# T3-2: an installed wheel carries byte-identical copies of both in `_harness/` beside this module (setup.py copies them
# at build time; a checkout has no such directory). Installed, those copies are the gate's inputs, and RECORD and the
# 0.2 identity (keyed by the repository paths above, identity.v02_data_files) cover them.
# The directory the manifest's `reasoning_reporting` evidence paths are relative to: the checkout's root, or (0.2.3,
# installed) `_harness/`, where setup.py ships each evidence file the manifest names byte-identically at its repository
# path. check_manifest still checks each one's SHA-256 against the manifest (fail-closed).
EVIDENCE_ROOT = HARNESS_ROOT
if os.path.isdir(os.path.join(HERE, '_harness')):
    MANIFEST = os.path.join(HERE, '_harness', 'llm_uniformity.json')
    POLICY_PIN = os.path.join(HERE, '_harness', 'uniformity_policy_pin.py')
    EVIDENCE_ROOT = os.path.join(HERE, '_harness')
CONDITIONS = ('core', 't0')
# The models the manifest declares outside itself, by slug, with the conditions they may run under (core only: Jev has
# no temperature-zero variant). Checked against the manifest's own declaration each time (`declared_outside`).
DECLARED_OUTSIDE = {'typesafe/jev-1.13': ('core',)}


class GateError(Exception):
    """The manifest, its policy pin or the profile does not pass the conformance gate (llm_runner raises it as
    NonConforming)."""


def _canon(x):
    return json.loads(json.dumps(x, sort_keys=True))


def policy_pin():
    """The approved policy pin, read as the one literal string assigned to APPROVED_POLICY_SHA256."""
    with open(POLICY_PIN) as f:
        tree = ast.parse(f.read())
    vals = [ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and len(n.targets) == 1
            and isinstance(n.targets[0], ast.Name) and n.targets[0].id == 'APPROVED_POLICY_SHA256']
    if len(vals) != 1 or not isinstance(vals[0], str) or len(vals[0]) != 64:
        raise GateError(f'{POLICY_PIN} does not hold exactly one approved policy pin')
    return vals[0]


def load():
    return U.load_manifest(MANIFEST)


def verdict():
    """check_manifest with the approved policy pin: {'ok', 'failures', 'entries'}."""
    return U.check_manifest(MANIFEST, approved_policy_sha256=policy_pin(), evidence_root=EVIDENCE_ROOT)


def evidence_files():
    """((repository path, absolute path), ...) of the evidence files the manifest's `reasoning_reporting` rows name,
    sorted and unique, resolved under EVIDENCE_ROOT (identity.v02_data_files keys them by the repository path). Only
    string paths are listed; check_manifest judges their form, existence and hash."""
    paths = {r['evidence']['path'] for r in (load().get('reasoning_reporting') or ())
             if isinstance(r, dict) and isinstance(r.get('evidence'), dict)
             and isinstance(r['evidence'].get('path'), str)}
    return tuple((p, os.path.join(EVIDENCE_ROOT, *p.split('/'))) for p in sorted(paths))


def _models(manifest):
    return [m for m in (manifest.get('models') or []) if isinstance(m, dict)]


def entry(manifest, profile, condition):
    hits = [m for m in _models(manifest) if m.get('condition') == condition and _canon(m.get('profile')) == _canon(profile)]
    return hits[0] if len(hits) == 1 else None


def condition_profile(manifest, profile, condition):
    """The profile the model whose manifest entry (in any condition) is exactly `profile` runs under in `condition`."""
    names = {m.get('model') for m in _models(manifest) if _canon(m.get('profile')) == _canon(profile)}
    if len(names) != 1:
        return None
    hits = [m for m in _models(manifest) if m.get('model') in names and m.get('condition') == condition]
    return _canon(hits[0]['profile']) if len(hits) == 1 else None


def declared_outside(manifest, profile, condition):
    slug = profile.get('slug') if isinstance(profile, dict) else None
    if slug not in DECLARED_OUTSIDE or condition not in DECLARED_OUTSIDE[slug] or 'jev_instruction' not in profile:
        return False
    if any(m.get('slug') == slug for m in _models(manifest)):
        return False                                     # the manifest now lists it: only its entry may admit it
    cov = manifest.get('coverage') if isinstance(manifest.get('coverage'), dict) else {}
    decl = [d for d in (cov.get('declared_outside') or []) if isinstance(d, dict) and d.get('slug') == slug]
    # the manifest's structured declaration (coverage.declared_outside) and this module's list must agree
    return len(decl) == 1 and decl[0].get('backend') == 'jev' and condition in (decl[0].get('conditions') or [])


def session_manifest(spec):
    """The manifest a worker's session is asserted against: the harness manifest for an entry of it, or the one-entry
    manifest of the gate's spec for a model declared outside it (the digests established at the gate)."""
    if spec['source'] == 'manifest':
        return load()
    return {'models': [{'model': spec['model'], 'condition': spec['condition'], 'params_digest': spec['params_digest'],
                        'context_digest': spec['context_digest']}]}


def assert_session(backend, spec, run_seed=None):
    """uniformity.assert_session for one sealed backend against the gate's session spec (raises UniformityError)."""
    return U.assert_session(backend, session_manifest(spec), spec['model'], spec['condition'], run_seed=run_seed)


# The names STABILITY.md documents as public (T2-8); appended at the end so no cited line moves.
__all__ = ['verdict', 'assert_session', 'GateError']
