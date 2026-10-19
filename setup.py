"""Build hook for baseAgent's wheel (plan item T3-2). Everything else is in pyproject.toml.

Experiment 1's production layer reads the uniformity manifest and its policy pin
(`baseagent/production/conformance.py`), which live in `experiments/harness/` (not packaged). A wheel carries
byte-identical copies of exactly those two files in `baseagent/production/_harness/`, so an installed 0.2 has the same
inputs, and the same code identity, as a checkout at the same commit (`identity.v02_data_files` keys the copies by
their repository paths). A missing source file fails the build. Editable builds copy nothing (the identity refuses
editable installs).

Since 0.2.3 the wheel also carries every evidence file the manifest's `reasoning_reporting` rows name
(`reasoning_reporting[*].evidence.path`, relative to the repository root), byte-identically, at that same relative path
under `baseagent/production/_harness/` (for example `_harness/experiments/harness/evidence/<file>`). `check_manifest`
reads them (conformance.EVIDENCE_ROOT), so without them an installed gate fails closed. The list is read from the
manifest being packaged, so it cannot drift from it. A missing evidence file, a path that is not a plain relative path,
or a file whose SHA-256 is not the manifest's fails the build.

Build the wheel directly from the exported tree (`pip wheel --no-build-isolation`, docs/operator/install-0.2.md).
`python -m build` (sdist first, then a wheel from the sdist) is not supported: the sdist does not carry
`experiments/harness/`, so the wheel build from it fails here (closed), by design.
"""
import hashlib
import json
import os
import shutil

from setuptools import setup
from setuptools.command.build_py import build_py

HARNESS_DATA = ('experiments/harness/llm_uniformity.json', 'experiments/harness/uniformity_policy_pin.py')
TARGET = ('baseagent', 'production', '_harness')


def harness_evidence(here):
    """((repository path, sha256), ...) of the evidence files the manifest's reasoning_reporting rows name, sorted and
    unique. Raises when a path is not a plain relative path or two rows give one path different hashes."""
    with open(os.path.join(here, *HARNESS_DATA[0].split('/'))) as f:
        manifest = json.load(f)
    out = {}
    for row in manifest.get('reasoning_reporting') or ():
        ev = row.get('evidence') if isinstance(row, dict) else None
        path, sha = (ev or {}).get('path'), (ev or {}).get('sha256')
        if not isinstance(path, str) or not isinstance(sha, str):
            raise RuntimeError(f'reasoning_reporting evidence without a path and a sha256: {ev!r}')
        parts = path.split('/')
        if path.startswith('/') or '\\' in path or any(p in ('', '.', '..') for p in parts):
            raise RuntimeError(f'reasoning_reporting evidence path is not a plain relative path: {path!r}')
        if out.setdefault(path, sha) != sha:
            raise RuntimeError(f'reasoning_reporting evidence {path!r} is given two different sha256 values')
    return tuple(sorted(out.items()))


class BuildPyWithHarnessData(build_py):
    def run(self):
        super().run()
        if getattr(self, 'editable_mode', False):
            return
        here = os.path.dirname(os.path.abspath(__file__))
        dest = os.path.join(self.build_lib, *TARGET)
        os.makedirs(dest, exist_ok=True)
        for rel in HARNESS_DATA:
            shutil.copyfile(os.path.join(here, *rel.split('/')), os.path.join(dest, rel.rpartition('/')[2]))
        for rel, sha in harness_evidence(here):
            src = os.path.join(here, *rel.split('/'))
            with open(src, 'rb') as f:
                got = hashlib.sha256(f.read()).hexdigest()
            if got != sha:
                raise RuntimeError(f'{rel} hashes to {got}, not the manifest\'s {sha}')
            out = os.path.join(dest, *rel.split('/'))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            shutil.copyfile(src, out)


setup(cmdclass={'build_py': BuildPyWithHarnessData})
