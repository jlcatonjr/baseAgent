"""Offline test (zero spend, no real key) of experiments/battery/openrouter_backend.mjs's A12 opt-ins and the Jev
cost fix. The module is copied into a temp tree with a DUMMY .env, and a fake `curl` on PATH records its argv and
stdin and returns canned JSON — nothing leaves the machine."""
import json
import os
import shutil
import stat
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "experiments" / "battery" / "openrouter_backend.mjs"
DUMMY_KEY = "sk-or-v1-DUMMY-NODE-TEST-KEY"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")

FAKE_CURL = textwrap.dedent("""\
    #!{py}
    import json, os, sys
    argv = sys.argv[1:]
    stdin = sys.stdin.read()
    log = os.environ["FAKE_CURL_LOG"]
    with open(log, "a") as f:
        f.write(json.dumps({{"argv": argv, "stdin": stdin}}) + "\\n")
    url = next(a for a in argv if a.startswith("https://"))
    if url.endswith("/alpha/decisions"):
        out = {{"id": "dec-1", "model": "typesafe/jev-1.13-20260917", "provider": "TypeSafe",
               "answers": {{"choice": {{"type": "choice", "choice": "1", "probabilities": {{"0": 0.3, "1": 0.7}},
                                       "confidence": 0.7}}}},
               "usage": {{"input_tokens": 1000, "output_tokens": 0, "cost": 4.2e-05}}}}
    else:
        out = {{"id": "gen-1", "model": "meta-llama/llama-3.1-8b-instruct",
               "choices": [{{"message": {{"content": "1"}}}}],
               "usage": {{"prompt_tokens": 100, "completion_tokens": 1, "cost": 2.04e-06}},
               "openrouter_metadata": {{"attempts": [{{"provider": "DeepInfra", "status": 200}}]}}}}
    sys.stdout.write(json.dumps(out))
""")

DRIVER = textwrap.dedent("""\
    import * as B from "./experiments/battery/openrouter_backend.mjs";
    const out = {};
    const P = "Pick.\\n0: bid 10\\n1: bid 15\\n" + "x".repeat(5000);
    let L = B.makeLedger();
    const llama = B.BATTERY_MODELS.find((m) => m.key === "llama-3.1-8b");
    const jev = B.BATTERY_MODELS.find((m) => m.jev);
    out.def = B.makeBackend(llama, L).answer(P); out.defLedger = { spent: L.spent, receipts: L.receipts.length };
    L = B.makeLedger();
    out.opt = B.makeBackend(llama, L, { provider: "deepinfra/fp8", temperature: null, metadata: true }).answer(P);
    out.optLedger = { spent: L.spent, receipts: L.receipts };
    L = B.makeLedger();
    out.jevDef = B.makeBackend(jev, L).answer(P); out.jevDefLedger = { spent: L.spent, ptoks: L.ptoks, receipts: L.receipts.length };
    L = B.makeLedger();
    out.jevOpt = B.makeBackend(jev, L, { stateLimit: null, instructions: "Fixed sentence.", metadata: true }).answer(P);
    out.jevOptLedger = { spent: L.spent, receipts: L.receipts };
    out.legacyBody = JSON.stringify({ model: "m", temperature: 0, max_tokens: 8, usage: { include: true },
                                      messages: [{ role: "user", content: "p" }] });
    out.chatBody = JSON.stringify(B.chatBody("m", "p", { maxTokens: 8, temperature: 0 }));
    console.log(JSON.stringify(out));
""")


@pytest.fixture()
def run(tmp_path):
    tree = tmp_path / "tree"
    (tree / "experiments" / "battery").mkdir(parents=True)
    shutil.copy(MODULE, tree / "experiments" / "battery" / MODULE.name)
    (tree / ".env").write_text(f"OPENROUTER_API_KEY={DUMMY_KEY}\n")
    bindir = tmp_path / "bin"
    bindir.mkdir()
    curl = bindir / "curl"
    curl.write_text(FAKE_CURL.format(py=sys.executable))
    curl.chmod(curl.stat().st_mode | stat.S_IXUSR)
    (tree / "driver.mjs").write_text(DRIVER)
    log = tmp_path / "curl.log"
    env = {"PATH": f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}", "FAKE_CURL_LOG": str(log),
           "HOME": str(tmp_path)}
    r = subprocess.run(["node", "driver.mjs"], cwd=tree, env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    calls = [json.loads(l) for l in log.read_text().splitlines()]
    return json.loads(r.stdout), calls


def _body(call):
    a = call["argv"]
    return json.loads(a[a.index("-d") + 1])


def test_defaults_are_unchanged(run):
    out, calls = run
    assert out["chatBody"] == out["legacyBody"]                      # byte-identical default request
    b = _body(calls[0])
    assert b["temperature"] == 0 and "provider" not in b and b["usage"] == {"include": True}
    assert "X-OpenRouter-Metadata: enabled" not in calls[0]["argv"]
    assert out["def"] == "1" and out["defLedger"]["receipts"] == 0
    assert out["defLedger"]["spent"] == pytest.approx((100 * 0.05 + 1 * 0.08) / 1e6)   # legacy token pricing
    jb = _body(calls[2])
    assert len(jb["state"]) == 4000 and jb["questions"]["choice"]["instructions"] == "Pick the best option index."


def test_chat_opt_ins(run):
    out, calls = run
    b = _body(calls[1])
    assert b["provider"] == {"order": ["deepinfra/fp8"], "allow_fallbacks": False, "require_parameters": True}
    assert "temperature" not in b
    assert "X-OpenRouter-Metadata: enabled" in calls[1]["argv"]
    rc = out["optLedger"]["receipts"][0]
    assert rc["provider"] == "DeepInfra" and rc["model"] == "meta-llama/llama-3.1-8b-instruct"
    assert rc["cost"] == pytest.approx(2.04e-06) and out["optLedger"]["spent"] == pytest.approx(2.04e-06)


def test_jev_cost_fix_and_opt_ins(run):
    out, calls = run
    assert out["jevDef"] == "1"
    assert out["jevDefLedger"]["spent"] == pytest.approx(4.2e-05) and out["jevDefLedger"]["ptoks"] == [1000]
    jb = _body(calls[3])
    assert len(jb["state"]) > 5000 and jb["questions"]["choice"]["instructions"] == "Fixed sentence."
    rc = out["jevOptLedger"]["receipts"][0]
    assert rc["provider"] == "TypeSafe" and rc["model"] == "typesafe/jev-1.13-20260917"
    assert rc["distribution"] == {"0": 0.3, "1": 0.7} and rc["draw"] == "1"


def test_key_never_on_argv(run):
    _, calls = run
    assert len(calls) == 4
    for c in calls:
        assert all(DUMMY_KEY not in a for a in c["argv"]) and DUMMY_KEY in c["stdin"]


def test_curl_q_is_the_first_argument(run):
    """B1: the fake curl logs sys.argv[1:], so argv[1] of the real process is c["argv"][0]."""
    _, calls = run
    assert len(calls) == 4 and all(c["argv"][0] == "-q" and c["argv"].count("-q") == 1 for c in calls)


GUARD_DRIVER = textwrap.dedent("""\
    import * as B from "./experiments/battery/openrouter_backend.mjs";
    const out = {};
    const P = "Pick.\\n0: bid 10\\n1: bid 15";
    const llama = B.BATTERY_MODELS.find((m) => m.key === "llama-3.1-8b");
    const jev = B.BATTERY_MODELS.find((m) => m.jev);
    let L = B.makeLedger({ capUSD: 1e-9 });                       // below any reservation
    out.tiny = [B.makeBackend(llama, L).answer(P), B.makeBackend(jev, L).answer(P), L.deniedKind, L.calls];
    L = B.makeLedger();
    out.noPrice = [B.makeChatBackend("x/y", 0, 0.1, L).answer(P), B.makeJevBackend("x/j", undefined, L).answer(P), L.deniedKind];
    L = B.makeLedger();
    const body = B.chatBody("m", P, { maxTokens: 8, temperature: 0 });
    out.reserve = B.reserveChat(body, 0.05, 0.08, 8);
    out.bytes = Buffer.byteLength(JSON.stringify(body), "utf8");
    process.env.FAKE_CURL_FAIL = "1";
    out.fail = [B.makeBackend(llama, L).answer(P), L.unsettled, L.spent, L.deniedKind];
    console.log(JSON.stringify(out));
""")


def test_pre_call_reservation_guards_and_export_prefix(tmp_path):
    tree = tmp_path / "tree"
    (tree / "experiments" / "battery").mkdir(parents=True)
    shutil.copy(MODULE, tree / "experiments" / "battery" / MODULE.name)
    (tree / ".env").write_text(f"export OPENROUTER_API_KEY={DUMMY_KEY}\n")     # `export ` prefix accepted
    bindir = tmp_path / "bin"
    bindir.mkdir()
    curl = bindir / "curl"
    curl.write_text(FAKE_CURL.format(py=sys.executable).replace(
        "stdin = sys.stdin.read()", "stdin = sys.stdin.read()\nif os.environ.get('FAKE_CURL_FAIL'): sys.exit(28)"))
    curl.chmod(curl.stat().st_mode | stat.S_IXUSR)
    (tree / "driver.mjs").write_text(GUARD_DRIVER)
    env = {"PATH": f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}", "FAKE_CURL_LOG": str(tmp_path / "curl.log"),
           "HOME": str(tmp_path)}
    r = subprocess.run(["node", "driver.mjs"], cwd=tree, env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr               # the module imported: the `export ` key line was read
    out = json.loads(r.stdout)
    assert out["tiny"][:2] == ["", ""] and out["tiny"][2] == {"global-cap-reserve": 2} and out["tiny"][3] == 0
    assert out["noPrice"][:2] == ["", ""] and out["noPrice"][2] == {"no-price": 2}
    assert out["reserve"] == pytest.approx(((out["bytes"] + 64) * 0.05 + 8 * 0.08) / 1e6)
    assert out["fail"][0] == "" and out["fail"][1] > 0 and out["fail"][2] == 0
    assert out["fail"][3] == {"backend-unavailable": 1}
    assert not (tmp_path / "curl.log").exists()      # refused calls never spawned curl; the failing one exited first


# ------------------------------------------------------------------------------------------ K10: lazy readKey
LAZY_DRIVER = textwrap.dedent("""\
    import fs from "node:fs";
    import { syncBuiltinESMExports } from "node:module";
    const reads = [];
    const orig = fs.readFileSync;
    fs.readFileSync = function (p, ...rest) { reads.push(String(p)); return orig.call(this, p, ...rest); };
    syncBuiltinESMExports();                      // the module's `import { readFileSync }` now sees the spy
    const envReads = () => reads.filter((p) => p.endsWith(".env")).length;
    const B = await import("./experiments/battery/openrouter_backend.mjs");
    const out = { afterImport: envReads() };
    const P = "Pick.\\n0: bid 10\\n1: bid 15";
    const llama = B.BATTERY_MODELS.find((m) => m.key === "llama-3.1-8b");
    B.strictParams({ provider: "p/fp8", slug: "t/m", max_tokens: 8 });
    B.chatBody("m", P);
    let L = B.makeLedger({ capUSD: 1e-9 });
    out.refused = [B.makeBackend(llama, L).answer(P), L.deniedKind];
    out.afterRefused = envReads();
    L = B.makeLedger();
    out.first = [B.makeBackend(llama, L).answer(P), L.deniedKind, L.unsettled];
    out.afterFirst = envReads();
    out.second = B.makeBackend(llama, L).answer(P);
    out.afterSecond = envReads();
    console.log(JSON.stringify(out));
""")


def _lazy_tree(tmp_path, env_line):
    tree = tmp_path / "tree"
    (tree / "experiments" / "battery").mkdir(parents=True)
    shutil.copy(MODULE, tree / "experiments" / "battery" / MODULE.name)
    if env_line is not None:
        (tree / ".env").write_text(env_line)
    bindir = tmp_path / "bin"
    bindir.mkdir()
    curl = bindir / "curl"
    curl.write_text(FAKE_CURL.format(py=sys.executable))
    curl.chmod(curl.stat().st_mode | stat.S_IXUSR)
    (tree / "driver.mjs").write_text(LAZY_DRIVER)
    log = tmp_path / "curl.log"
    env = {"PATH": f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}", "FAKE_CURL_LOG": str(log),
           "HOME": str(tmp_path)}                    # no OPENROUTER_API_KEY in the child's environment
    r = subprocess.run(["node", "driver.mjs"], cwd=tree, env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr               # importing never needs a key
    calls = [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
    return json.loads(r.stdout), calls


def test_import_does_not_read_env_and_the_first_live_call_does(tmp_path):
    out, calls = _lazy_tree(tmp_path, f"OPENROUTER_API_KEY={DUMMY_KEY}\n")
    assert out["afterImport"] == 0                   # import + the pure helpers read no .env
    assert out["refused"] == ["", {"global-cap-reserve": 1}] and out["afterRefused"] == 0   # nor a refused call
    assert out["first"] == ["1", {}, 0] and out["afterFirst"] == 1
    assert out["second"] == "1" and out["afterSecond"] == 1     # read once, then kept
    assert len(calls) == 2 and all(DUMMY_KEY in c["stdin"] and all(DUMMY_KEY not in a for a in c["argv"])
                                   for c in calls)


def test_without_a_key_the_module_imports_and_a_live_call_is_refused_before_curl(tmp_path):
    out, calls = _lazy_tree(tmp_path, None)          # no .env at all: the old eager read failed the import
    assert out["afterImport"] == 0
    # refused, nothing sent, no reservation left unsettled (deniedKind is the ledger's live object: both calls)
    assert out["first"] == ["", {"no-key": 2}, 0]
    assert out["second"] == "" and calls == []
