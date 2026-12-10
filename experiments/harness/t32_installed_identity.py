#!/usr/bin/env python3
"""T3-2 (offline, zero spend): Experiment 1's 0.2 driver on an INSTALLED baseAgent 0.2 has the code identity of a
checkout at the same commit, and the installed package is verified (or refused) as the identity requires.

From one COMMITTED commit (default HEAD), in a scratch directory (nothing is fetched; no network; no key):

  1. checkout: a local sparse clone of this repository (`git clone --shared --no-checkout`, then `sparse-checkout`
     baseagent/, augment/, experiments/harness/ and Experiment 1's sim/ and config/, detached at the commit). The
     driver composes its identity there (EXP1_FRAMEWORK=checkout): the checkout identity at the commit.
  2. wheel: `git archive <commit>` of the build inputs (pyproject.toml, setup.py, .gitattributes, README.md, LICENSE,
     NOTICE, baseagent/, augment/, the uniformity manifest and its policy pin, and since 0.2.3 the reasoning_reporting
     evidence files the manifest names), extracted and built OFFLINE with the
     builder interpreter (`pip wheel --no-deps --no-build-isolation --no-index`). git itself writes the commit into
     `baseagent/_commit_stamp.txt` (export-subst). The wheel's SHA-256 is recorded.
  3. install: a fresh venv of the runtime interpreter; `pip install --no-index --no-deps --require-hashes -r req.txt`,
     where req.txt is the one line `baseagent @ file://<wheel> --hash=sha256:<recorded>` (the operator procedure,
     docs/operator/install-0.2.md).
  4. installed: the SAME driver file (the clone's) composes its identity with EXP1_FRAMEWORK=installed, under
     `python -I` (no current directory, no user site), so only the installed baseagent can be imported.
     pip itself refuses a wrong wheel hash, and refuses `baseagent @ git+…@<commit>` under --require-hashes (it cannot
     hash a VCS checkout): the reason the procedure installs a wheel.
  5. verification on the installed package: the paid path's check (ac_sim02.require_verified_harness, i.e.
     identity.require_paid_v02) refused on the v15 configuration, which declares no commit, wheel or approval (until
     T5-1); identity.require_verified_v02 accepted with the commit declared, and with the commit and the installed
     wheel's SHA-256 declared (T5-1, @security T3-2 condition 1: direct_url.json archive_info.hashes); refused with
     another declared wheel hash or commit; refused after an installed framework file is modified (RECORD mismatch).
  6. editable: an editable install (`pip install -e`, offline, in a second venv of the builder interpreter, which has
     setuptools) is refused by the driver in installed mode.

Accepted when the two identities are equal (every key, harness_head included, which is the commit in both) and the
five verification outcomes are as listed. `--evidence PATH` writes the result with relative paths only.

Usage:
  BASEAGENT_WHEEL_PYTHON=/path/to/python-with-setuptools \
  python experiments/harness/t32_installed_identity.py [--commit SHA] [--workdir DIR] [--keep] [--evidence PATH]
      [--builder PYTHON] [--runtime PYTHON]
--workdir must not exist or be empty, and is never deleted; without it a mkdtemp directory is used and deleted at the
end (unless --keep).
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tarfile
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[2]
KEVIN = "Projects/AgenticCapital/experiment1"
SPARSE = ("baseagent", "augment", "experiments/harness", f"{KEVIN}/sim", f"{KEVIN}/config")
BUILD_INPUTS = ("pyproject.toml", "setup.py", ".gitattributes", "README.md", "LICENSE", "NOTICE", "baseagent",
                "augment",
                "experiments/harness/llm_uniformity.json", "experiments/harness/uniformity_policy_pin.py",
                # 0.2.3: the evidence files the manifest's reasoning_reporting rows name (setup.py ships them)
                "experiments/harness/evidence/manifest_preflight_2026-10-02_core_probe.json.gz",
                "experiments/harness/evidence/manifest_preflight_2026-10-02_core_probe_gemini-int31.json.gz")
# The builder: any interpreter with setuptools>=64 already installed (offline: no build isolation).
# BASEAGENT_WHEEL_PYTHON names it; otherwise the interpreter running this script.
DEFAULT_BUILDER = os.environ.get("BASEAGENT_WHEEL_PYTHON") or sys.executable

CHILD = r"""
import json, os, sys
sim, action, commit = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, sim)
out = {}
try:
    import ac_sim02 as S
except RuntimeError as e:
    print(json.dumps({'import': 'refused: ' + str(e)})); sys.exit(0)
out = {'source': S.FRAMEWORK_SOURCE, 'code_id': S.CODE_ID, 'baseagent': S.baseagent.__file__}


def attempt(key, check=None):
    try:
        (check or S.require_verified_harness)()
        out[key] = 'accepted'
    except RuntimeError as e:
        out[key] = 'refused: ' + str(e)


def verify(declared_commit, declared_wheel=None):
    # the verification layer with the declarations T5-1 reads from its configuration (here: this process only)
    return lambda: S.ID.require_verified_v02(S.CODE_ID, S.compose_identity, declared_commit=declared_commit,
                                             declared_wheel_sha256=declared_wheel, installed=S.ID.v02_installed())


if action == 'verify':
    attempt('undeclared')                                   # the paid path: v15 declares no commit, wheel or approval
    wheel = (((S.ID.v02_installed().direct_url or {}).get('archive_info') or {}).get('hashes') or {}).get('sha256')
    out['direct_url_wheel_sha256'] = wheel
    attempt('declared', verify(commit))
    attempt('declared_wheel', verify(commit, wheel))        # T5-1: the commit and the wheel's SHA-256
    attempt('other_wheel', verify(commit, '0' * 64))
    attempt('other_commit', verify('0' * 40))
    target = os.path.join(S.ID.v02_installed().root, 'baseagent', 'markets', 'cda', 'strategies.py')
    with open(target, 'ab') as f:                           # an installed framework file modified after loading
        f.write(b'\n# modified after installation\n')
    attempt('modified_file', verify(commit, wheel))
    out['modified_head'] = S.compose_identity()['harness_head']
print(json.dumps(out))
"""


def sh(args, **kw):
    r = subprocess.run([str(a) for a in args], capture_output=True, text=True, timeout=kw.pop("timeout", 600), **kw)
    if r.returncode != 0:
        raise RuntimeError(f"{' '.join(map(str, args))} failed ({r.returncode}):\n"
                           f"{r.stdout[-2000:]}\n{r.stderr[-4000:]}")
    return r.stdout


def clean_env(**extra):
    env = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "C.UTF-8", "PIP_DISABLE_PIP_VERSION_CHECK": "1",
           "PIP_NO_INDEX": "1", "PIP_NO_CACHE_DIR": "1", "PIP_CONFIG_FILE": os.devnull, "PYTHONDONTWRITEBYTECODE": "1"}
    env.update(extra)
    return env


def canon_sha(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def child(python, sim, action, commit, mode, cwd):
    out = sh([python, "-I", "-c", CHILD, sim, action, commit], cwd=cwd, env=clean_env(EXP1_FRAMEWORK=mode))
    return json.loads(out.strip().splitlines()[-1])


def scratch_dir(workdir=None):
    """(path, created): a new mkdtemp directory (created=True: the only kind this script ever deletes), or `workdir`,
    which must not exist yet or be empty (it is never deleted)."""
    if workdir is None:
        return pathlib.Path(tempfile.mkdtemp(prefix="t32-")).resolve(), True
    p = pathlib.Path(workdir).resolve()
    if p.exists() and (not p.is_dir() or any(p.iterdir())):
        raise SystemExit(f"--workdir {p} exists and is not an empty directory: refused")
    p.mkdir(parents=True, exist_ok=True)
    return p, False


def round_trip(commit=None, workdir=None, builder=DEFAULT_BUILDER, runtime=sys.executable, editable=True):
    """Run steps 1-6 and return (result, scratch, created); absolute scratch paths are not in the result."""
    commit = sh(["git", "-C", REPO, "rev-parse", "--verify", f"{commit or 'HEAD'}^{{commit}}"]).strip()
    scratch, created = scratch_dir(workdir)
    # 1. the checkout at the commit
    clone = scratch / "checkout"
    sh(["git", "clone", "-q", "--shared", "--no-checkout", REPO, clone])
    sh(["git", "-C", clone, "sparse-checkout", "set", *SPARSE])
    sh(["git", "-C", clone, "-c", "advice.detachedHead=false", "checkout", "-q", "--detach", commit])
    sim = clone / KEVIN / "sim"
    checkout = child(runtime, sim, "identity", commit, "checkout", scratch)
    # 2. the wheel from `git archive <commit>`
    src = scratch / "src"
    src.mkdir()
    tar = scratch / "src.tar"
    sh(["git", "-C", REPO, "archive", "--format=tar", "-o", tar, commit, "--", *BUILD_INPUTS])
    with tarfile.open(tar) as t:
        t.extractall(src, filter="data")
    stamp = (src / "baseagent" / "_commit_stamp.txt").read_text().strip()
    out = scratch / "wheel"
    epoch = sh(["git", "-C", REPO, "show", "-s", "--format=%ct", commit]).strip()
    sh([builder, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation", "--no-index", "-q", "-w", out, src],
       cwd=scratch, env=clean_env(SOURCE_DATE_EPOCH=epoch))
    (whl,) = out.glob("baseagent-*.whl")
    wheel_sha = hashlib.sha256(whl.read_bytes()).hexdigest()
    # 3. install with --require-hashes into a fresh venv
    venv = scratch / "venv"
    sh([runtime, "-m", "venv", venv], cwd=scratch, env=clean_env())
    vpy = venv / "bin" / "python"
    req = scratch / "requirements-baseagent.txt"
    req.write_text(f"baseagent @ {whl.as_uri()} --hash=sha256:{wheel_sha}\n")
    sh([vpy, "-m", "pip", "install", "-q", "--no-index", "--no-deps", "--require-hashes", "-r", req], cwd=scratch,
       env=clean_env())
    site = pathlib.Path(sh([vpy, "-I", "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"],
                           cwd=scratch, env=clean_env()).strip())
    (dist_info,) = site.glob("baseagent-*.dist-info")
    direct_url = json.loads((dist_info / "direct_url.json").read_text())
    # a wrong hash is refused by pip itself
    bad = scratch / "requirements-wrong-hash.txt"
    bad.write_text(f"baseagent @ {whl.as_uri()} --hash=sha256:{'0' * 64}\n")
    r = subprocess.run([str(vpy), "-m", "pip", "install", "-q", "--no-index", "--no-deps", "--require-hashes",
                        "--force-reinstall", "-r", str(bad)], capture_output=True, text=True, cwd=scratch,
                       env=clean_env(), timeout=300)
    wrong_hash = "refused" if r.returncode != 0 and "HASH" in (r.stdout + r.stderr).upper() else f"rc={r.returncode}"
    # a VCS requirement cannot carry --require-hashes (why the procedure uses the wheel)
    vcs = scratch / "requirements-vcs.txt"
    vcs.write_text(f"baseagent @ git+{REPO.as_uri()}@{commit} --hash=sha256:{wheel_sha}\n")
    r = subprocess.run([str(vpy), "-m", "pip", "install", "--dry-run", "--no-index", "--no-deps", "--require-hashes",
                        "-r", str(vcs)], capture_output=True, text=True, cwd=scratch, env=clean_env(), timeout=300)
    vcs_hashes = ("refused" if r.returncode != 0 and "hash version control" in (r.stdout + r.stderr)
                  else f"rc={r.returncode}")
    # 4. the installed identity, and 5. verification
    installed = child(vpy, sim, "verify", commit, "installed", scratch)
    # 6. an editable install is refused
    editable_result = None
    if editable:
        evenv = scratch / "venv-editable"
        sh([builder, "-m", "venv", "--system-site-packages", evenv], cwd=scratch, env=clean_env())
        epy = evenv / "bin" / "python"
        sh([epy, "-m", "pip", "install", "-q", "--no-index", "--no-deps", "--no-build-isolation", "-e", src],
           cwd=scratch, env=clean_env())
        editable_result = child(epy, sim, "identity", commit, "installed", scratch)
    a, b = checkout["code_id"], installed["code_id"]
    result = {
        "commit": commit,
        "stamp_in_archive": stamp,
        "wheel": {"name": whl.name, "sha256": wheel_sha, "source_date_epoch": int(epoch)},
        "direct_url": ({k: v for k, v in direct_url.items() if k != "url"}
                       | {"url": "file://<scratch>/wheel/" + whl.name}),
        "pip_wrong_hash": wrong_hash,
        "pip_vcs_requirement_with_hashes": vcs_hashes,
        "checkout": {"source": checkout["source"], "identity_sha256": canon_sha(a), "harness_head": a["harness_head"],
                     "framework_files": len(a["framework_files"])},
        "installed": {"source": installed["source"], "identity_sha256": canon_sha(b), "harness_head": b["harness_head"],
                      "framework_files": len(b["framework_files"]),
                      "baseagent_loaded_from_site_packages": installed["baseagent"].startswith(str(site) + os.sep)},
        "identities_equal": a == b,
        "differing_keys": sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k)),
        "verification": {k: installed[k] for k in ("undeclared", "declared", "declared_wheel", "other_wheel",
                                                   "other_commit", "modified_file")}
                        | {"modified_head": installed["modified_head"],
                           "direct_url_wheel_sha256": installed["direct_url_wheel_sha256"]},
        "editable": None if editable_result is None else editable_result.get("import", "not refused"),
        "builder": sh([builder, "-c", "import sys, setuptools; print(sys.version.split()[0], setuptools.__version__)"],
                      env=clean_env()).strip(),
        "runtime": sh([runtime, "-c", "import sys; print(sys.version.split()[0])"], env=clean_env()).strip(),
    }
    result["accepted"] = accepted(result)
    return result, scratch, created


def accepted(r):
    v = r["verification"]
    return bool(r["identities_equal"] and r["installed"]["harness_head"] == r["commit"]
                and r["stamp_in_archive"] == r["commit"] and r["installed"]["baseagent_loaded_from_site_packages"]
                and r["pip_wrong_hash"] == "refused" and r["pip_vcs_requirement_with_hashes"] == "refused"
                and v["undeclared"].startswith("refused: ") and "refused until T5-1" in v["undeclared"]
                and v["declared"] == "accepted" and v["other_commit"].startswith("refused: ")
                and v["declared_wheel"] == "accepted" and v["direct_url_wheel_sha256"] == r["wheel"]["sha256"]
                and v["other_wheel"].startswith("refused: ")
                and v["modified_file"].startswith("refused: ") and v["modified_head"] is None
                and (r["editable"] is None or "editable install" in r["editable"]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--commit", default=None)
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--evidence", default=None)
    ap.add_argument("--builder", default=DEFAULT_BUILDER)
    ap.add_argument("--runtime", default=sys.executable)
    a = ap.parse_args(argv)
    result, scratch, created = round_trip(a.commit, a.workdir, a.builder, a.runtime)
    try:
        doc = {"schema": "baseagent-evidence/t32-installed-identity/v1", "item": "T3-2",
               "date": datetime.date.today().isoformat(),
               "command": "python3 experiments/harness/t32_installed_identity.py --evidence "
                          + (os.path.relpath(a.evidence, REPO) if a.evidence else "-"),
               **result}
        text = json.dumps(doc, indent=2, sort_keys=False) + "\n"
        if a.evidence:
            pathlib.Path(a.evidence).write_text(text)
        print(text)
    finally:
        if created and not a.keep:                          # only the mkdtemp directory this run created
            shutil.rmtree(scratch, ignore_errors=True)
    print("ACCEPTED" if result["accepted"] else "NOT ACCEPTED", file=sys.stderr)
    return 0 if result["accepted"] else 1


if __name__ == "__main__":
    sys.exit(main())
