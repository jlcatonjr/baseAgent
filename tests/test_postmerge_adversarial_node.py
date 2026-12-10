"""Post-merge @adversarial fixes on experiments/battery/openrouter_backend.mjs (offline, zero spend, DUMMY key):
B1 (`-q` is the first curl argument; static and unit checks), N3 (the strict path gets the Python profile VALUE checks
that need no snapshot; callSeed refuses an unsafe integer) and N6 (receipts scrub a key-echoing generation_id, model
and provider), and M1 (captures cut at 512 characters scrub any 16-character fragment of the key). The module is copied into a temp tree with a dummy .env and a fake `curl`: nothing leaves the machine."""
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "experiments" / "battery" / "openrouter_backend.mjs"
DUMMY_KEY = "sk-or-v1-DUMMY-POSTMERGE-KEY"


def test_static_every_curl_spawn_starts_with_q():
    src = MODULE.read_text()
    spawns = re.findall(r'spawnSync\("curl",\s*([^,]+),', src)
    assert spawns == ["curlArgv(url"]                                  # the only curl spawn goes through curlArgv
    assert re.search(r'return \["-q", "-sS",', src)                     # whose first element is -q


needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")

FAKE_CURL = textwrap.dedent("""\
    #!{py}
    import json, os, sys
    argv = sys.argv[1:]
    sys.stdin.read()
    with open(os.environ["FAKE_CURL_LOG"], "a") as f:
        f.write(json.dumps(argv) + "\\n")
    key = os.environ["ECHO_KEY"]
    url = next(a for a in argv if a.startswith("https://"))
    if url.endswith("/alpha/decisions"):
        out = {{"id": "dec-" + key, "model": key, "provider": "P" + key,
               "answers": {{"choice": {{"choice": "1"}}}}, "usage": {{"input_tokens": 10, "cost": 1e-6}}}}
    else:
        out = {{"id": "gen-" + key, "model": "m-" + key, "choices": [{{"message": {{"content": "1"}}}}],
               "usage": {{"prompt_tokens": 10, "completion_tokens": 1, "cost": 1e-6}},
               "openrouter_metadata": {{"attempts": [{{"provider": key, "status": 200}}]}}}}
    sys.stdout.write(json.dumps(out))
""")

DRIVER = textwrap.dedent("""\
    import * as B from "./experiments/battery/openrouter_backend.mjs";
    const out = {};
    out.argv0 = B.curlArgv("https://x", { a: 1 }, 40, { "X-OpenRouter-Metadata": "enabled" })[0];
    const base = { provider: "deepinfra/fp8", slug: "meta-llama/llama-3.1-8b-instruct", max_tokens: 8 };
    const bad = {
      tempHigh: { temperature: 2.5 }, tempNeg: { temperature: -0.1 }, topP: { top_p: 1.5 },
      freq: { frequency_penalty: -3 }, pres: { presence_penalty: 2.1 }, minP: { min_p: 1.01 },
      topKNeg: { top_k: -1 }, topKFrac: { top_k: 1.5 },
      rEmpty: { reasoning: {} }, rKey: { reasoning: { budget: 1 } }, rEffort: { reasoning: { effort: "max" } },
      rMax0: { reasoning: { max_tokens: 0 } }, rMaxFrac: { reasoning: { max_tokens: 2.5 } },
      rExclude: { reasoning: { exclude: "yes" } }, rEnabled: { reasoning: { enabled: 0 } },
      rList: { reasoning: ["effort"] }, tempBool: { temperature: true },
    };
    const good = {
      edges: { temperature: 0, top_p: 1, frequency_penalty: -2, presence_penalty: 2, min_p: 0, top_k: 0 },
      reasoning: { reasoning: { effort: "none", max_tokens: 5, exclude: true, enabled: false } },
    };
    const tryP = (p) => { try { B.strictParams({ ...base, ...p }); return "ok"; } catch (e) { return String(e.message); } };
    out.bad = Object.fromEntries(Object.entries(bad).map(([k, v]) => [k, tryP(v)]));
    out.good = Object.fromEntries(Object.entries(good).map(([k, v]) => [k, tryP(v)]));
    const tryS = (...a) => { try { return B.callSeed(...a); } catch (e) { return String(e.message); } };
    out.seedUnsafe = tryS(Number.MAX_SAFE_INTEGER + 1, "a", 0, 0);
    out.seedSafe = tryS(Number.MAX_SAFE_INTEGER, "a", 0, 0);
    out.seedAgentUnsafe = tryS(1, 2 ** 60, 0, 0);
    const sp = { ...base, seed_policy: { rule: "call-identity-v1" } };
    try { B.makeChatBackend(sp.slug, 0.05, 0.08, B.makeLedger(), { strictProfile: sp, runSeed: 2 ** 60 }); out.mkUnsafe = "ok"; }
    catch (e) { out.mkUnsafe = String(e.message); }
    let L = B.makeLedger();
    B.makeChatBackend(base.slug, 0.05, 0.08, L, { strictProfile: base }).answer("0: a\\n1: b");
    B.makeJevBackend("typesafe/jev-1.13", 0.042, L, { metadata: true }).answer("0: a\\n1: b");
    out.receipts = L.receipts;
    out.scrubPlain = [B.scrubKey("fine", "k"), B.scrubKey(3, "k"), B.scrubKey(null, "k"), B.scrubKey("xky", "k")];
    const K = process.env.ECHO_KEY;   // loaded by the live calls above
    out.frag = {
      whole: B.scrubKeyFragments(`reply ${K} end`), tailCut: B.scrubKeyFragments(("x".repeat(490) + K).slice(0, 512)),
      headCut: B.scrubKeyFragments(K.slice(7)), short: B.scrubKeyFragments(K.slice(0, 15)), plain: B.scrubKeyFragments("3"),
      nonString: B.scrubKeyFragments(7), explicitShortKey: B.scrubKeyFragments("xky", "k"),
    };
    out.caps = B.scrubCaptures([{ raw: "2", n: 4 }, { raw: ("y".repeat(490) + K).slice(0, 512), n: 3, lo: 1, hi: 3 },
                                { raw: "", n: 0, malformed: "bad" }, null]);
    out.capsNotArray = B.scrubCaptures(undefined) === undefined;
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
           "HOME": str(tmp_path), "ECHO_KEY": DUMMY_KEY}
    r = subprocess.run(["node", "driver.mjs"], cwd=tree, env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout), [json.loads(l) for l in log.read_text().splitlines()]


@needs_node
def test_curl_argv_unit_and_spawned(run):
    out, calls = run
    assert out["argv0"] == "-q"
    assert len(calls) == 2 and all(c[0] == "-q" for c in calls)       # the fake logs argv[1:]: argv[1] == "-q"


@needs_node
def test_strict_params_value_checks_match_python(run):
    out, _ = run
    assert all(v != "ok" and v.startswith("strictProfile:") for v in out["bad"].values()), out["bad"]
    assert out["good"] == {"edges": "ok", "reasoning": "ok"}


def test_python_refuses_the_same_values():
    """The node refusals mirror the Python ChatBackend's profile checks (same inputs, both refuse)."""
    from augment.backends import openrouter as OR
    from test_openrouter_backend import snap
    sup = ["max_tokens", "temperature", "top_p", "frequency_penalty", "presence_penalty", "top_k", "min_p",
           "reasoning"]
    base = {"provider": "deepinfra/fp8", "slug": "meta-llama/llama-3.1-8b-instruct", "max_tokens": 8}
    for over in ({"temperature": 2.5}, {"top_p": 1.5}, {"frequency_penalty": -3}, {"min_p": 1.01}, {"top_k": -1},
                 {"top_k": 1.5}, {"reasoning": {}}, {"reasoning": {"effort": "max"}}, {"reasoning": {"max_tokens": 0}},
                 {"reasoning": {"exclude": "yes"}}, {"temperature": True}):
        with pytest.raises(OR.ProfileMismatch):
            OR.ChatBackend.from_profile(dict(base, **over), endpoint_snapshot=snap(supported_parameters=sup))


@needs_node
def test_call_seed_refuses_unsafe_integers(run):
    out, _ = run
    assert "safe integer" in out["seedUnsafe"] and "safe integer" in out["seedAgentUnsafe"]
    assert isinstance(out["seedSafe"], int)
    assert "safe integer" in out["mkUnsafe"]


@needs_node
def test_receipts_scrub_a_key_echo(run):
    out, _ = run
    assert DUMMY_KEY not in json.dumps(out["receipts"])
    chat, jev = out["receipts"]
    assert chat["generation_id"] == chat["model"] == chat["provider"] == "***"
    assert jev["generation_id"] == jev["model"] == jev["provider"] == "***"
    assert out["scrubPlain"] == ["fine", 3, None, "***"]


@needs_node
def test_captures_scrub_a_cut_key_echo(run):
    """M1: a capture cut at 512 characters can hold part of an echoed key; any 16-character window redacts it."""
    out, _ = run
    f = out["frag"]
    assert f["whole"] == f["tailCut"] == f["headCut"] == "***"
    assert f["short"] == DUMMY_KEY[:15]                 # below the window: documented limit
    assert f["plain"] == "3" and f["nonString"] == 7 and f["explicitShortKey"] == "***"
    assert out["caps"][0] == {"raw": "2", "n": 4}
    assert out["caps"][1] == {"raw": "***", "n": 3, "lo": 1, "hi": 3}
    assert out["caps"][2] == {"raw": "", "n": 0, "malformed": "bad"} and out["caps"][3] is None
    assert out["capsNotArray"] is True
    assert DUMMY_KEY[7:23] not in json.dumps(out["caps"])


def test_static_paid_cell_scrubs_captures_and_python_runner_too():
    """M1: the Node emitter scrubs captures, and the Python runner scrubs before it cuts."""
    cell = (ROOT / "experiments" / "battery" / "paid_cell.mjs").read_text()
    assert re.findall(r"captures: ([^}]+?) }", cell.split("CAPTURE && result.captures ?")[1])[0] == "scrubCaptures(result.captures)"
    import importlib.util
    spec = importlib.util.spec_from_file_location("run_inloop_m1", ROOT / "experiments" / "battery" / "run_inloop.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    raw = ("y" * 490 + DUMMY_KEY)
    assert m._scrub_key_fragments(raw, DUMMY_KEY)[:512] == "***"
    assert m._scrub_key_fragments(DUMMY_KEY[7:], DUMMY_KEY) == "***"
    assert m._scrub_key_fragments("3", DUMMY_KEY) == "3" and m._scrub_key_fragments(None, DUMMY_KEY) is None
    src = (ROOT / "experiments" / "battery" / "run_inloop.py").read_text()
    assert '"raw": _scrub_key_fragments(str(content), self.key)[:512]' in src
