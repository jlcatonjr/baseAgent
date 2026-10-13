"""T3-2: Experiment 1's 0.2 driver on an installed baseAgent 0.2 (baseagent/production/identity.py, "0.2 installed").

Fast checks (no build, no install):
  * where the installed commit comes from: direct_url.json's vcs_info.commit_id, or the commit stamp that `git archive`
    fills in; the two must agree; an editable install is refused; a placeholder stamp names no commit;
  * the installed head: every framework file must match its RECORD hash, the science files must be unmodified in a
    checkout, and a different declared commit raises;
  * the closure limited to a RECORD refuses a framework module that is not in it;
  * the manifest and the policy pin keep their repository keys when read from the wheel's copies;
  * the 0.2 driver imports packaged names only (no models.* or experiments.* alias), so it runs on an installed wheel;
  * the commit stamp is a placeholder in the repository and `git archive` fills it in.
The round trip (build a wheel from `git archive HEAD`, install it with --require-hashes into a scratch venv, compare
with the checkout at HEAD) is experiments/harness/t32_installed_identity.py; `test_installed_round_trip` runs it only
when opted in with BASEAGENT_WHEEL_PYTHON (an interpreter with setuptools>=64). It checks the COMMITTED HEAD, not the
working tree. Its evidence is in experiments/harness/evidence/.
"""
import ast
import base64
import hashlib
import importlib.util
import os
import pathlib
import shutil
import subprocess
import sys
import tarfile

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DRIVER = ROOT / "Projects/AgenticCapital/experiment1/sim/ac_sim02.py"
SHA = "0123456789abcdef0123456789abcdef01234567"


@pytest.fixture(scope="module", autouse=True)
def _drop_production_modules():
    """Production modules first imported here (conformance, by v02_data_files) are dropped again afterwards, from
    sys.modules and as package attributes, as tests/test_ac_sim02.py does, so that other test modules that import them
    fresh (with a stand-in simulation bound) never meet these copies."""
    import baseagent.production as PKG
    before = set(sys.modules)
    yield
    prefix = PKG.__name__ + "."
    for name in [n for n in set(sys.modules) - before if n.startswith(prefix)]:
        m = sys.modules.pop(name)
        short = name[len(prefix):]
        if "." not in short and getattr(PKG, short, None) is m:
            delattr(PKG, short)


@pytest.fixture(scope="module")
def ID():
    from baseagent.production import identity
    return identity


def _rec(path):
    return base64.urlsafe_b64encode(hashlib.sha256(pathlib.Path(path).read_bytes()).digest()).rstrip(b"=").decode()


# ------------------------------------------------------------------------------------------------ the commit
def test_installed_commit_sources(ID):
    vcs = {"url": "https://example.invalid/x.git", "vcs_info": {"vcs": "git", "commit_id": SHA}}
    archive = {"url": "file:///w.whl", "archive_info": {"hashes": {"sha256": "0" * 64}}}
    assert ID.installed_commit(vcs, None) == SHA
    assert ID.installed_commit(vcs, "$Format:%H$\n") == SHA                  # a VCS build keeps the placeholder
    assert ID.installed_commit(archive, SHA + "\n") == SHA                   # the wheel from `git archive`
    assert ID.installed_commit(None, SHA) == SHA
    assert ID.installed_commit(archive, "$Format:%H$\n") is None             # built from a working tree: no commit
    assert ID.installed_commit({"vcs_info": {"vcs": "hg", "commit_id": SHA}}, None) is None
    assert ID.installed_commit({"vcs_info": {"vcs": "git", "commit_id": "v0.2.0"}}, None) is None   # a tag: not a SHA
    with pytest.raises(RuntimeError, match="stamp names"):
        ID.installed_commit(vcs, "f" * 40)
    with pytest.raises(RuntimeError, match="editable install"):
        ID.installed_commit({"url": "file:///src", "dir_info": {"editable": True}}, SHA)


def test_a_checkout_is_not_an_installed_framework(ID):
    """In this test process baseagent is loaded from the checkout, so v02_installed refuses (or names an editable
    install, if one of this checkout is on the path)."""
    with pytest.raises(RuntimeError, match="not loaded from an installed|editable install"):
        ID.v02_installed()


# ------------------------------------------------------------------------------------------------ the installed head
def _git_repo(tmp_path, files):
    git = ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run(git[:3] + ["init", "-q"], check=True)
    for name, text in files.items():
        (tmp_path / name).write_text(text)
    subprocess.run(git + ["add", *files], check=True)
    subprocess.run(git + ["commit", "-q", "-m", "t"], check=True)


def test_the_installed_head(ID, tmp_path):
    site = tmp_path / "site"; (site / "baseagent").mkdir(parents=True)
    f = site / "baseagent" / "m.py"; f.write_text("x = 1\n")
    exp = tmp_path / "exp"; exp.mkdir()
    _git_repo(exp, {"driver.py": "d = 1\n"})
    drv = exp / "driver.py"
    inst = ID.V02Installed(os.path.realpath(site), {"baseagent/m.py": _rec(f)}, None, SHA)
    assert ID.v02_installed_head(inst, [str(f)], [str(drv)]) == SHA
    assert ID.v02_installed_head(inst, [str(f)], [str(drv)], declared_commit=SHA) == SHA
    with pytest.raises(RuntimeError, match="not the declared commit"):
        ID.v02_installed_head(inst, [str(f)], [str(drv)], declared_commit="f" * 40)
    assert ID.v02_installed_head(ID.V02Installed(inst.root, inst.record, None, None), [str(f)], [str(drv)]) is None
    drv.write_text("d = 2\n")                                               # a modified driver: never verified
    assert ID.v02_installed_head(inst, [str(f)], [str(drv)]) is None
    subprocess.run(["git", "-C", str(exp), "checkout", "-q", "--", "driver.py"], check=True)
    f.write_text("x = 2\n")                                                 # an installed file no longer matches RECORD
    assert ID.v02_installed_head(inst, [str(f)], [str(drv)]) is None
    g = site / "baseagent" / "g.py"; g.write_text("")                      # a file RECORD does not list
    assert ID.v02_installed_head(ID.V02Installed(inst.root, {"baseagent/m.py": _rec(f)}, None, SHA), [str(g)]) is None


def test_compose_v02_refuses_another_root_for_an_installed_framework(ID, tmp_path):
    inst = ID.V02Installed(os.path.realpath(tmp_path), {}, None, SHA)
    with pytest.raises(RuntimeError, match="not the installed distribution"):
        ID.compose_v02({"driver": "d"}, str(ROOT), installed=inst)


def test_a_framework_module_outside_record_is_refused(ID):
    allowed = {"baseagent/__init__.py"}                     # baseagent's own modules: missing from this "RECORD"
    with pytest.raises(RuntimeError, match="not a file of the installed baseagent distribution"):
        ID.v02_closure(str(ROOT), roots=("baseagent.agent",), allowed=allowed)


# ------------------------------------------------------------------------------------------------ the data files
def test_the_harness_data_keep_their_repository_keys(ID, tmp_path, monkeypatch):
    from baseagent.production import conformance as CF
    keys = [k for k, _ in ID.v02_data_files(str(ROOT))]
    assert keys[:2] == list(ID.V02_HARNESS_DATA)
    root = tmp_path / "site"; d = root / "baseagent" / "production" / "_harness"; d.mkdir(parents=True)
    for k in ID.V02_HARNESS_DATA:
        shutil.copy(ROOT / k, d / k.rpartition("/")[2])
    monkeypatch.setattr(CF, "MANIFEST", str(d / "llm_uniformity.json"))
    monkeypatch.setattr(CF, "POLICY_PIN", str(d / "uniformity_policy_pin.py"))
    got = ID.v02_data_files(str(root))
    assert [k for k, _ in got[:2]] == list(ID.V02_HARNESS_DATA)
    assert [os.path.realpath(p) for _, p in got[:2]] == [os.path.realpath(d / "llm_uniformity.json"),
                                                         os.path.realpath(d / "uniformity_policy_pin.py")]
    monkeypatch.setattr(CF, "MANIFEST", str(tmp_path / "llm_uniformity.json"))      # anywhere else: refused
    with pytest.raises(RuntimeError, match="neither the checkout"):
        ID.v02_data_files(str(root))


# ------------------------------------------------------------------------------------------------ the driver
def test_the_02_driver_imports_packaged_names_only():
    tree = ast.parse(DRIVER.read_text())
    names = [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
    names += [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module]
    assert not [n for n in names if n.split(".")[0] in ("models", "experiments")], names
    assert "baseagent.production" in names and "baseagent.markets.cda.model" in names


def test_the_framework_source_is_explicit(tmp_path):
    """EXP1_FRAMEWORK accepts only 'checkout' or 'installed'."""
    r = subprocess.run([sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(DRIVER.parent)!r}); "
                        "import ac_sim02"], capture_output=True, text=True, cwd=str(tmp_path), timeout=120,
                       env={"PATH": os.environ.get("PATH", ""), "EXP1_FRAMEWORK": "nested-clone"})
    assert r.returncode != 0 and "EXP1_FRAMEWORK must be" in r.stderr


# ------------------------------------------------------------------------------------------------ the stamp
def test_the_commit_stamp_is_filled_in_by_git_archive(tmp_path):
    assert (ROOT / "baseagent/_commit_stamp.txt").read_text() == "$Format:%H$\n"
    if shutil.which("git") is None:
        pytest.skip("git is not available")
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True)
    if head.returncode != 0:
        pytest.skip("not a git checkout")
    probe = subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", "HEAD:baseagent/_commit_stamp.txt"])
    if probe.returncode != 0:
        pytest.skip("HEAD predates the commit stamp")
    tar = tmp_path / "a.tar"
    subprocess.run(["git", "-C", str(ROOT), "archive", "-o", str(tar), "HEAD", "--", ".gitattributes",
                    "baseagent/_commit_stamp.txt"], check=True)
    with tarfile.open(tar) as t:
        stamp = t.extractfile("baseagent/_commit_stamp.txt").read().decode().strip()
    assert stamp == head.stdout.strip()


# ------------------------------------------------------------------------------------------------ the round trip
def test_installed_round_trip(tmp_path):
    """Opt-in: set BASEAGENT_WHEEL_PYTHON to an interpreter with setuptools>=64 (it builds the wheel offline)."""
    builder = os.environ.get("BASEAGENT_WHEEL_PYTHON")
    if not builder:
        pytest.skip("opt-in: set BASEAGENT_WHEEL_PYTHON to an interpreter with setuptools to run the round trip")
    if subprocess.run([builder, "-c", "import setuptools"], capture_output=True).returncode != 0:
        pytest.fail(f"BASEAGENT_WHEEL_PYTHON={builder} cannot import setuptools")
    if shutil.which("git") is None:
        pytest.skip("no git")
    if subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", "HEAD:setup.py"]).returncode != 0:
        pytest.skip("HEAD predates T3-2")
    spec = importlib.util.spec_from_file_location("t32_installed_identity",
                                                  ROOT / "experiments/harness/t32_installed_identity.py")
    T = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(T)
    result, _, created = T.round_trip(workdir=str(tmp_path / "w"), builder=builder, runtime=sys.executable,
                                      editable=False)
    assert result["identities_equal"], result["differing_keys"]
    assert result["installed"]["harness_head"] == result["commit"] == result["checkout"]["harness_head"]
    assert result["accepted"], result
    assert created is False                                                 # a given workdir is never deleted
    with pytest.raises(SystemExit, match="not an empty directory"):        # nor reused when it holds anything
        T.scratch_dir(str(tmp_path / "w"))


def test_the_build_hook_ships_exactly_the_identitys_harness_data(ID):
    """setup.py's HARNESS_DATA (read with ast; setup() is never run) is identity.V02_HARNESS_DATA, and its target is
    identity.V02_PACKAGED_DATA."""
    tree = ast.parse((ROOT / "setup.py").read_text())
    consts = {t.id: ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
              for t in n.targets if isinstance(t, ast.Name) and t.id in ("HARNESS_DATA", "TARGET")}
    assert tuple(consts["HARNESS_DATA"]) == tuple(ID.V02_HARNESS_DATA)
    assert "/".join(consts["TARGET"]) == ID.V02_PACKAGED_DATA


def test_the_wheel_hash_check_for_t5_1(ID):
    """@security condition 1 (for T5-1): the installed wheel's SHA-256 (direct_url.json) must equal the declared one."""
    h = "ab" * 32
    archive = {"url": "file:///w.whl", "archive_info": {"hash": f"sha256={h}", "hashes": {"sha256": h}}}
    assert ID.check_wheel_hash(archive, h) == h
    for du, declared in ((archive, "cd" * 32), (archive, None), ({"vcs_info": {"vcs": "git", "commit_id": SHA}}, h),
                         (None, h)):
        with pytest.raises(RuntimeError, match="not the declared one"):
            ID.check_wheel_hash(du, declared)
