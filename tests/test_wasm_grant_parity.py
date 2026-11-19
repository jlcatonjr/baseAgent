"""Drift guard for the pinned wasmtime grant.

agentteams owns the grant (`agentteams.wasm_exec.GRANT_SPEC`, printed by `python -m agentteams.wasm_exec
--print-spec`); it was seeded from this repository's `experiments/battery/wasmtime_cmd_runner.mjs`. This repository
vendors that output as `experiments/battery/wasm_grant_spec.json` and agentteams' accept/refuse corpus
(`tests/fixtures/wasm/grant_corpus.json`) as `experiments/battery/wasm_grant_corpus.json`. The runner must build and
check exactly that grant. Vendored from agentteams `ad06059e` (origin/dev, 2026-11-19); the spec is unchanged since
2026-10-31. Requested by infrastructure-management (2026-W47, step 1 of the WASM-core review); design from the
2026-W44 grant-spec request, §2.

To take a new grant: re-vendor both files from agentteams, review the diff (@security), update the runner literals,
and re-pin the two digests below. This test never changes the runner.

Known difference, recorded rather than fixed here (agentteams calls it `argv-tail`): agentteams checks a whole argv
ending `--argv0 <name> -- <absolute module>`. This runner checks only the six grant flags and builds
`--argv0 <name> <module> [args...]` for a module and `--invoke <expr> <component>` for a component, with no `--`.
The corpus cases hold flags only; the tail appears only in the corpus's `argv_wrap` note, so it is not compared here.
If agentteams settles the canonical tail and the corpus changes, its digest changes and the pin test below fails
until the corpus is re-vendored and reviewed.
"""
import hashlib
import json
import os
import pathlib
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
BATTERY = ROOT / "experiments" / "battery"
SPEC = BATTERY / "wasm_grant_spec.json"
CORPUS = BATTERY / "wasm_grant_corpus.json"

# agentteams GRANT_SPEC_SHA256 (sha256 of the --print-spec bytes without the trailing newline).
AGENTTEAMS_GRANT_SPEC_SHA256 = "3e35eea32231a96fe9265437b1593b1e768d4cb42589519272051661c34669b1"
# sha256 of the vendored corpus file (agentteams tests/fixtures/wasm/grant_corpus.json, byte copy).
AGENTTEAMS_GRANT_CORPUS_SHA256 = "1e457bc234b3dada0dbd934569e33bd016b4f810d3a5f5be0b6805dc8192e7fd"
CORPUS_CASES = 114


def _spec():
    return json.loads(SPEC.read_text(encoding="utf-8"))


def _corpus():
    return json.loads(CORPUS.read_text(encoding="utf-8"))


def test_vendored_spec_and_corpus_pinned():
    data = SPEC.read_bytes()
    assert data.endswith(b"\n") and not data.endswith(b"\n\n"), "wasm_grant_spec.json must end in exactly one newline"
    assert hashlib.sha256(data[:-1]).hexdigest() == AGENTTEAMS_GRANT_SPEC_SHA256, (
        "wasm_grant_spec.json differs from the reviewed agentteams grant: re-vendor, review (@security), and re-pin.")
    assert hashlib.sha256(CORPUS.read_bytes()).hexdigest() == AGENTTEAMS_GRANT_CORPUS_SHA256, (
        "wasm_grant_corpus.json differs from the reviewed agentteams corpus: re-vendor, review, and re-pin.")
    corpus = _corpus()
    assert corpus["schema"] == "agentteams-wasm-grant-corpus/v1"
    assert corpus["spec_sha256"] == AGENTTEAMS_GRANT_SPEC_SHA256
    assert len(corpus["cases"]) == CORPUS_CASES
    assert {c["profile"] for c in corpus["cases"]} == {"module", "component"}
    assert {c["ba_verdict"] for c in corpus["cases"]} == {"accept", "refuse"}


def test_vendored_spec_is_canonical_json():
    """The vendored bytes are what --print-spec prints: sorted keys, compact separators, one newline."""
    spec = _spec()
    canon = json.dumps(spec, sort_keys=True, separators=(",", ":")).encode("utf-8")
    assert SPEC.read_bytes() == canon + b"\n"
    assert spec["schema"] == "agentteams-wasm-grant/v1" and spec["wasmtime_major"] == 36


def _node(script):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    env = {k: v for k, v in os.environ.items() if not k.startswith("BA_WASMTIME_")}
    out = subprocess.run([node, "--input-type=module", "-e", script], capture_output=True, text=True, cwd=ROOT,
                         env=env, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_runner_matches_vendored_spec():
    spec = _spec()
    got = _node(
        'import { wasmtimeFlags, DEFAULT_LIMITS, LIMIT_BOUNDS } from "./experiments/battery/wasmtime_cmd_runner.mjs";\n'
        "const b = (p) => p.map(String);\n"
        "process.stdout.write(JSON.stringify({ module: wasmtimeFlags({}, 'module'),"
        " component: wasmtimeFlags({}, 'component'), defaults: DEFAULT_LIMITS,"
        " bounds: { fuel: b(LIMIT_BOUNDS.fuel), max_memory_bytes: b(LIMIT_BOUNDS.maxMemory),"
        " timeout_ms: b(LIMIT_BOUNDS.timeoutMs) } }));")
    d = spec["defaults"]
    assert spec["flag_order"] == ["-C", "-W", "-S"] and spec["W_variable"] == ["fuel", "timeout", "max-memory-size"]
    for profile in ("module", "component"):
        want = ["-C", spec["C"], "-W", f"fuel={d['fuel']},timeout={d['timeout']},max-memory-size="
                f"{d['max_memory_bytes']},{spec['W_fixed'][profile]}", "-S", spec["S"]]
        assert got[profile] == want, profile
    assert got["defaults"] == {"fuel": str(d["fuel"]), "maxMemory": str(d["max_memory_bytes"]), "timeout": d["timeout"]}
    assert {k: [int(x) for x in v] for k, v in got["bounds"].items()} == spec["limit_bounds"]


def test_runner_verdicts_match_vendored_corpus():
    corpus = _corpus()
    verdicts = _node(
        'import { readFileSync } from "node:fs";\n'
        'import { assertGrantFlags } from "./experiments/battery/wasmtime_cmd_runner.mjs";\n'
        'const c = JSON.parse(readFileSync("experiments/battery/wasm_grant_corpus.json", "utf8"));\n'
        "process.stdout.write(JSON.stringify(c.cases.map((k) => {"
        " try { assertGrantFlags(k.flags, k.profile); return 'accept'; } catch { return 'refuse'; } })));")
    assert len(verdicts) == len(corpus["cases"])
    wrong = [f"{c['profile']} {c['name']!r}: {v}, corpus {c['ba_verdict']}"
             for c, v in zip(corpus["cases"], verdicts) if v != c["ba_verdict"]]
    assert not wrong, "\n".join(wrong)
    # agentteams' only widening (`agentteams-mounts`) must stay refused here: this runner never passes --dir.
    assert any(c["name"] == "+ --dir H::.::readonly" and c["ba_verdict"] == "refuse" for c in corpus["cases"])


def test_vendored_spec_matches_an_installed_agentteams():
    """When agentteams is installed, its grant must be the one pinned here (an upstream change is noticed here,
    not imposed)."""
    try:
        from agentteams import wasm_exec
    except ImportError:
        pytest.skip("agentteams (with wasm_exec) is not installed")
    if getattr(wasm_exec, "GRANT_SPEC_SHA256", None) != AGENTTEAMS_GRANT_SPEC_SHA256:
        pytest.skip("the installed agentteams ships a different grant spec: review the diff (@security) and "
                    "re-vendor (not a failure of this repository's copy)")
