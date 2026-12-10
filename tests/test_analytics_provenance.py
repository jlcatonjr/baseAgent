"""P7 provenance: `code.files` and `code.identity` in run records and manifests (baseagent/analytics/record.py)."""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
import sys
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from baseagent.analytics import OutputDir  # noqa: E402
from baseagent.analytics import record  # noqa: E402
from baseagent.analytics.batch import run_batch  # noqa: E402
from baseagent.checks import _schema  # noqa: E402
from models.analytics_specs import SCHELLING  # noqa: E402

FILES = ("models/analytics_specs.py", "baseagent/analytics/record.py")
TINY = {"steps": 2, "levels": ["model"], "seeds": {"list": [1]}, "params": {"base": {"width": 6, "height": 6}}}


def _identity_in_subprocess(files) -> dict:
    code = ("import json, sys; sys.path.insert(0, %r); from baseagent.analytics.record import code_identity; "
            "print(json.dumps(code_identity(files=%r)))") % (str(ROOT), tuple(files))
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True,
                         env={**os.environ, "BASEAGENT_FIXED_TIME": "2026-10-30T00:00:00Z"})
    return json.loads(out.stdout)


def test_identity_is_the_sha256_of_the_canonical_sorted_map():
    c = record.code_identity(files=reversed(FILES))
    want = {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in sorted(FILES)}
    assert c["files"] == want and list(c["files"]) == sorted(FILES)
    canon = json.dumps(want, sort_keys=True, separators=(",", ":")).encode()
    assert c["identity"] == hashlib.sha256(canon).hexdigest()
    assert c["dirty"] is None                                   # still unknown, never false


def test_identity_is_stable_across_processes():
    a, b = _identity_in_subprocess(FILES), _identity_in_subprocess(FILES)
    assert a == b and a["identity"] == record.code_identity(files=FILES)["identity"]


def test_identity_changes_when_a_listed_file_changes(tmp_path):
    (tmp_path / "pkg").mkdir()
    f = tmp_path / "pkg" / "model.py"
    f.write_text("x = 1\n")
    one = record.code_identity(repo=tmp_path, files=["pkg/model.py"])
    f.write_text("x = 2\n")
    two = record.code_identity(repo=tmp_path, files=["pkg/model.py"])
    assert one["identity"] != two["identity"] and one["files"] != two["files"]
    f.write_text("x = 1\n")
    assert record.code_identity(repo=tmp_path, files=["pkg/model.py"]) == one


def test_without_a_list_the_record_is_unchanged():
    c = record.code_identity()
    assert "files" not in c and "identity" not in c
    assert set(c) == {"package", "version", "commit", "ref", "dirty"}


@pytest.mark.parametrize("bad", ["/etc/hosts", "../x.py", "models/../models/schelling.py", ".git/HEAD", "missing.py",
                                 "models", "a//b.py", ""])
def test_a_path_outside_plain_checkout_files_is_refused(bad):
    with pytest.raises(ValueError):
        record.code_identity(files=[bad])


def test_a_string_instead_of_a_list_is_refused():
    with pytest.raises(ValueError, match="list of paths"):
        record.code_identity(files="models/schelling.py")


def test_a_symbolic_link_is_refused(tmp_path):
    (tmp_path / "real.py").write_text("x = 1\n")
    (tmp_path / "link.py").symlink_to(tmp_path / "real.py")
    with pytest.raises(ValueError, match="symbolic link"):
        record.code_identity(repo=tmp_path, files=["link.py"])


def test_fixed_time_mode_is_deterministic_and_keeps_the_hashes(tmp_path, monkeypatch):
    monkeypatch.setenv("BASEAGENT_FIXED_TIME", "2026-10-30T00:00:00Z")
    spec = SimpleNamespace(factory=SCHELLING.factory, declaration=SCHELLING.declaration, code_files=FILES)
    m1 = run_batch(spec, TINY, OutputDir(tmp_path / "a"))
    m2 = run_batch(spec, TINY, OutputDir(tmp_path / "b"))
    assert m1["code"]["commit"] is None and m1["code"]["identity"] == record.code_identity(files=FILES)["identity"]
    for name in ("manifest.json", "runs/r1/run.json"):
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()
    assert all(r["code"] == m1["code"] for r in m1["runs"])
    assert not list(_schema.iter_errors(m1, _schema.load_schema("manifest")))
    assert not list(_schema.iter_errors(m1["runs"][0], _schema.load_schema("run")))


def test_run_one_takes_code_files_or_code_not_both():
    rec = record.run_one(SCHELLING.factory, SCHELLING.declaration, params={"width": 6, "height": 6}, seed=1, steps=1,
                         code_files=FILES)
    assert rec["code"]["files"] == record.hash_code_files(FILES)
    with pytest.raises(ValueError, match="not both"):
        record.run_one(SCHELLING.factory, SCHELLING.declaration, params={}, seed=1, steps=1, code={"x": 1},
                       code_files=FILES)


def test_a_spec_without_code_files_records_as_before(tmp_path):
    m = run_batch(SCHELLING, TINY, OutputDir(tmp_path / "a"))
    assert "identity" not in m["code"] and "files" not in m["code"]
