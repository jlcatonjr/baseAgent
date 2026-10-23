"""wasm/scripts/check-artifacts-fresh.mjs reports each operator-built artifact's recorded-source freshness.

Each test builds a throwaway git repository with a BUILD-INFO.json (the shape wasm/scripts/lib.sh writes), changes
something, and checks the state the checker reports and that every state but FRESH exits 1. Runs under node; skips
when node or git is absent. Nothing outside the temporary directory is read or written.
"""
import json
import pathlib
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECKER = ROOT / "wasm" / "scripts" / "check-artifacts-fresh.mjs"

pytestmark = pytest.mark.skipif(not (shutil.which("node") and shutil.which("git")), reason="node and git are needed")


def sh(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    (r / "ports" / "c").mkdir(parents=True)
    (r / "ports" / "c" / "a.c").write_text("int a;\n")
    (r / "ports" / "c" / "b.c").write_text("int b;\n")
    (r / "wasm" / "endojs").mkdir(parents=True)
    (r / "wasm" / "endojs" / "entry.mjs").write_text('import { x } from "./lib.mjs";\nimport "ses";\n')
    (r / "wasm" / "endojs" / "lib.mjs").write_text("export const x = 1; // see https://example.org\n")
    (r / "wasm" / "wasm-artifacts").mkdir(parents=True)
    (r / ".gitignore").write_text("wasm/wasm-artifacts/\nignored/\n")
    sh(r, "init", "-q")
    sh(r, "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
    sh(r, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "base")
    return r


def record(repo, rel, lang, sources, *, commit=None, dirty=False, wasm=("m.wasm",)):
    d = repo / "wasm" / "wasm-artifacts" / rel
    d.mkdir(parents=True, exist_ok=True)
    for w in wasm:
        (d / w).write_bytes(b"\0asm")
    info = {"lang": lang, "commit": commit or sh(repo, "rev-parse", "HEAD"), "sources": sources,
            "sources_dirty": dirty, "sha256": {w: "0" * 64 for w in wasm}}
    (d / "BUILD-INFO.json").write_text(json.dumps(info))


def run(repo, *extra):
    p = subprocess.run(["node", str(CHECKER), "--repo", str(repo), "--json", *extra], capture_output=True, text=True,
                       timeout=60)
    assert p.returncode in (0, 1), p.stderr
    out = json.loads(p.stdout)
    return p.returncode, {r["dir"]: r for r in out["results"]}, out["untracked"]


def commit_all(repo, msg):
    sh(repo, "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
    sh(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", msg)


def test_unchanged_sources_are_fresh_and_exit_0(repo):
    record(repo, "cmd/c", "c", ["ports/c"])
    code, res, untracked = run(repo)
    assert code == 0 and res["cmd/c"]["state"] == "FRESH" and untracked == []


@pytest.mark.parametrize("change", ["modify", "rename", "delete", "add-untracked"])
def test_any_change_to_a_recorded_source_is_stale(repo, change):
    record(repo, "cmd/c", "c", ["ports/c"])
    c = repo / "ports" / "c"
    if change == "modify":
        (c / "a.c").write_text("int a = 1;\n")
    elif change == "rename":
        (c / "a.c").rename(c / "a2.c")
        sh(repo, "add", "-A")
    elif change == "delete":
        (c / "b.c").unlink()
    else:
        (c / "new.c").write_text("int n;\n")
    code, res, _ = run(repo)
    assert code == 1 and res["cmd/c"]["state"] == "STALE" and res["cmd/c"]["changes"]


def test_a_change_outside_the_recorded_sources_is_not_stale(repo):
    record(repo, "cmd/c", "c", ["ports/c/a.c"])
    (repo / "ports" / "c" / "b.c").write_text("int b = 2;\n")
    assert run(repo)[1]["cmd/c"]["state"] == "FRESH"


def test_ref_compares_with_a_commit_not_the_working_tree(repo):
    record(repo, "cmd/c", "c", ["ports/c"])
    base = sh(repo, "rev-parse", "HEAD")
    (repo / "ports" / "c" / "a.c").write_text("int a = 3;\n")
    commit_all(repo, "change")
    assert run(repo, "--ref", "HEAD")[1]["cmd/c"]["state"] == "STALE"
    assert run(repo, "--ref", base)[1]["cmd/c"]["state"] == "FRESH"


def test_dirty_build_is_never_fresh(repo):
    record(repo, "cmd/c", "c", ["ports/c"], dirty=True)
    code, res, _ = run(repo)
    assert code == 1 and res["cmd/c"]["state"] == "DIRTY-BUILD"


def test_commit_not_in_the_repository_is_unknown(repo):
    record(repo, "cmd/c", "c", ["ports/c"], commit="deadbeef" * 5)
    code, res, _ = run(repo)
    assert code == 1 and res["cmd/c"]["state"] == "UNKNOWN-COMMIT"


def test_gitignored_source_is_unverifiable(repo):
    (repo / "ignored").mkdir()
    (repo / "ignored" / "x").write_text("x")
    record(repo, "cmd/c", "c", ["ports/c", "ignored"])
    code, res, _ = run(repo)
    assert code == 1 and res["cmd/c"]["state"] == "UNVERIFIABLE"


def test_a_composing_build_is_stale_when_a_part_is(repo):
    for part in ("probes/inguest/c", "probes/inguest/cpp", "probes/inguest/rust", "probes/inguest/python",
                 "inguest/cpp", "inguest/rust", "inguest/julia"):
        record(repo, part, "c", ["ports/c/b.c"])
    record(repo, "inguest/c", "c-inguest", ["ports/c"])
    record(repo, "inguest-wasmtime", "inguest-wasmtime", ["wasm/wasm-artifacts/inguest"])
    assert run(repo)[1]["inguest-wasmtime"]["state"] == "UNVERIFIABLE"   # its only source is gitignored
    (repo / "ports" / "c" / "a.c").write_text("int a = 4;\n")
    res = run(repo)[1]
    assert res["inguest/c"]["state"] == "STALE" and res["inguest-wasmtime"]["state"] == "DEPENDENT-STALE"


def test_js_import_outside_the_recorded_sources_is_a_gap(repo):
    record(repo, "endojs-augmented-transpiled", "endojs-augmented", ["wasm/endojs/entry.mjs", "wasm/endojs/lib.mjs"])
    assert run(repo)[1]["endojs-augmented-transpiled"]["state"] == "FRESH"
    record(repo, "endojs-augmented-transpiled", "endojs-augmented", ["wasm/endojs/entry.mjs"])
    res = run(repo)[1]["endojs-augmented-transpiled"]
    assert res["state"] == "IMPORT-GAP" and "wasm/endojs/lib.mjs" in " ".join(res["notes"])


def test_a_wasm_no_record_claims_is_untracked(repo):
    record(repo, "cmd/c", "c", ["ports/c"])
    (repo / "wasm" / "wasm-artifacts" / "stray.component.wasm").write_bytes(b"\0asm")
    code, res, untracked = run(repo)
    assert code == 1 and res["cmd/c"]["state"] == "FRESH" and untracked == ["stray.component.wasm"]


def test_a_record_claims_a_wasm_outside_its_directory(repo):
    (repo / "wasm" / "wasm-artifacts" / "endojs-augmented.component.wasm").write_bytes(b"\0asm")
    record(repo, "endojs-augmented-transpiled", "endojs-augmented", ["wasm/endojs"], wasm=("core.wasm",))
    info_p = repo / "wasm" / "wasm-artifacts" / "endojs-augmented-transpiled" / "BUILD-INFO.json"
    info = json.loads(info_p.read_text())
    info["sha256"]["../endojs-augmented.component.wasm"] = "0" * 64
    info_p.write_text(json.dumps(info))
    code, _, untracked = run(repo)
    assert code == 0 and untracked == []


def test_reading_takes_no_lock_and_writes_nothing(repo):
    record(repo, "cmd/c", "c", ["ports/c"])
    before = sorted(str(p.relative_to(repo)) for p in repo.rglob("*"))
    run(repo)
    assert sorted(str(p.relative_to(repo)) for p in repo.rglob("*")) == before
    assert not (repo / ".git" / "index.lock").exists()


def test_a_composed_part_with_no_record_is_not_fresh(repo):
    record(repo, "inguest-wasmtime", "inguest-wasmtime", ["ports/c"])
    res = run(repo)[1]["inguest-wasmtime"]
    assert res["state"] == "DEPENDENT-STALE" and "no BUILD-INFO" in " ".join(res["notes"])


def test_unreadable_record_is_reported_not_a_crash(repo):
    record(repo, "cmd/c", "c", ["ports/c"])
    (repo / "wasm" / "wasm-artifacts" / "cmd" / "c" / "BUILD-INFO.json").write_text("{not json")
    code, res, _ = run(repo)
    assert code == 1 and res["cmd/c"]["state"] == "UNREADABLE"
    text = subprocess.run(["node", str(CHECKER), "--repo", str(repo)], capture_output=True, text=True, timeout=60)
    assert text.returncode == 1 and "UNREADABLE" in text.stdout, text.stderr


def test_dirty_build_whose_sources_changed_is_stale(repo):
    record(repo, "cmd/c", "c", ["ports/c"], dirty=True)
    (repo / "ports" / "c" / "a.c").write_text("int a = 5;\n")
    assert run(repo)[1]["cmd/c"]["state"] == "STALE"


def test_reads_another_checkouts_artifacts(repo, tmp_path):
    record(repo, "cmd/c", "c", ["ports/c"])
    other = tmp_path / "elsewhere"
    shutil.copytree(repo / "wasm" / "wasm-artifacts", other)
    (repo / "ports" / "c" / "a.c").write_text("int a = 6;\n")
    assert run(repo, "--artifacts", str(other))[1]["cmd/c"]["state"] == "STALE"


def test_import_closure_reads_the_ref_tree(repo):
    record(repo, "endojs-augmented-transpiled", "endojs-augmented", ["wasm/endojs/entry.mjs", "wasm/endojs/lib.mjs"])
    base = sh(repo, "rev-parse", "HEAD")
    (repo / "other").mkdir()
    (repo / "other" / "x.mjs").write_text("export const y = 2;\n")
    (repo / "wasm" / "endojs" / "entry.mjs").write_text('import { x } from "./lib.mjs";\nimport { y } from "../../other/x.mjs";\n')
    commit_all(repo, "import outside")
    (repo / "wasm" / "endojs" / "entry.mjs").write_text('import { x } from "./lib.mjs";\n')   # working tree only
    assert run(repo, "--ref", base)[1]["endojs-augmented-transpiled"]["state"] == "FRESH"
    res = run(repo, "--ref", "HEAD")[1]["endojs-augmented-transpiled"]
    assert res["state"] == "STALE" and "other/x.mjs" in " ".join(res["notes"])   # changed AND a gap; STALE wins


def test_extensionless_and_missing_imports(repo):
    (repo / "wasm" / "endojs" / "entry.mjs").write_text('import { x } from "./lib";\nimport "./gone.mjs";\n')
    commit_all(repo, "imports")
    record(repo, "endojs-augmented-transpiled", "endojs-augmented", ["wasm/endojs"])
    res = run(repo)[1]["endojs-augmented-transpiled"]
    assert res["state"] == "IMPORT-GAP" and "wasm/endojs/gone.mjs" in " ".join(res["notes"])
    assert "wasm/endojs/lib" not in " ".join(res["notes"]).replace("wasm/endojs/lib.mjs", "")


def test_supplement_is_checked_and_labelled(repo):
    (repo / "wasm" / "endojs" / "package.json").write_text('{"devDependencies": {"ses": "1.0.0"}}\n')
    commit_all(repo, "pkg")
    record(repo, "endojs-augmented-transpiled", "endojs-augmented", ["wasm/endojs/entry.mjs", "wasm/endojs/lib.mjs"])
    res = run(repo)[1]["endojs-augmented-transpiled"]
    assert res["state"] == "FRESH" and res["supplements"] == ["wasm/endojs/package.json"]
    (repo / "wasm" / "endojs" / "package.json").write_text('{"devDependencies": {"ses": "2.0.0"}}\n')
    assert run(repo)[1]["endojs-augmented-transpiled"]["state"] == "STALE"


@pytest.mark.parametrize("argv", [["--bogus"], ["--ref"], ["--ref", "no-such-ref"], ["--artifacts", "/no/such/dir"]])
def test_usage_errors_exit_2(repo, argv):
    p = subprocess.run(["node", str(CHECKER), "--repo", str(repo), *argv], capture_output=True, text=True, timeout=60)
    assert p.returncode == 2, (p.stdout, p.stderr)
