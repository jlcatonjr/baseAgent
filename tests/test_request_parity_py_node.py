"""K1 X6 (offline, zero spend): request parity between the Python harness backend (augment/backends/openrouter.py)
and the OPT-IN `strictProfile` of experiments/battery/openrouter_backend.mjs, plus a golden test that the battery's
DEFAULT Node path is byte-identical to its pre-K1 requests.

The Node module is copied into a temp tree with a DUMMY .env, and a fake `curl` on PATH logs argv and returns canned
JSON: nothing leaves the machine and the real .env is never read. Parity is canonical JSON identity of the whole
request (URL, allowlisted headers, body including the per-call seed), up to JSON number spelling (Python writes
`1.0`, JavaScript `1`: the same JSON number)."""
import json
import os
import shutil
import stat
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from augment.backends import openrouter as OR

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "experiments" / "battery" / "openrouter_backend.mjs"
MANIFEST = ROOT / "experiments" / "harness" / "llm_uniformity.json"
DUMMY_KEY = "sk-or-v1-DUMMY-PARITY-TEST-KEY"

pytestmark = pytest.mark.skipif(shutil.which("node") is None,
                                reason="node not installed: Python/Node request parity (K1 X6) NOT checked")

FAKE_CURL = textwrap.dedent("""\
    #!{py}
    import json, os, sys
    argv = sys.argv[1:]
    sys.stdin.read()
    with open(os.environ["FAKE_CURL_LOG"], "a") as f:
        f.write(json.dumps(argv) + "\\n")
    url = next(a for a in argv if a.startswith("https://"))
    if url.endswith("/alpha/decisions"):
        out = {{"answers": {{"choice": {{"choice": "1"}}}}, "usage": {{"input_tokens": 10, "cost": 1e-6}}}}
    else:
        out = {{"choices": [{{"message": {{"content": "1"}}}}], "usage": {{"prompt_tokens": 10, "completion_tokens": 1}}}}
    sys.stdout.write(json.dumps(out))
""")

PROMPT = "Pick one.\n0: bid 10\n1: bid 15\nReply with the number."

# The pre-K1 default requests (captured from the committed module at af775ca with the GOLDEN_DRIVER below).
GOLDEN = [
    ["-sS", "-m", "40", "https://openrouter.ai/api/v1/chat/completions", "-H", "Content-Type: application/json", "--config", "-", "-d", "{\"model\":\"openai/gpt-5-nano\",\"temperature\":0,\"max_tokens\":2000,\"usage\":{\"include\":true},\"messages\":[{\"role\":\"user\",\"content\":\"Pick one.\\n0: bid 10\\n1: bid 15\\nReply with the number.\"}]}"],
    ["-sS", "-m", "40", "https://openrouter.ai/api/v1/chat/completions", "-H", "Content-Type: application/json", "--config", "-", "-d", "{\"model\":\"qwen/qwen-2.5-7b-instruct\",\"temperature\":0,\"max_tokens\":8,\"usage\":{\"include\":true},\"messages\":[{\"role\":\"user\",\"content\":\"Pick one.\\n0: bid 10\\n1: bid 15\\nReply with the number.\"}]}"],
    ["-sS", "-m", "40", "https://openrouter.ai/api/v1/chat/completions", "-H", "Content-Type: application/json", "--config", "-", "-d", "{\"model\":\"meta-llama/llama-3.1-8b-instruct\",\"temperature\":0,\"max_tokens\":8,\"usage\":{\"include\":true},\"messages\":[{\"role\":\"user\",\"content\":\"Pick one.\\n0: bid 10\\n1: bid 15\\nReply with the number.\"}]}"],
    ["-sS", "-m", "40", "https://openrouter.ai/api/v1/chat/completions", "-H", "Content-Type: application/json", "--config", "-", "-d", "{\"model\":\"mistralai/mistral-nemo\",\"temperature\":0,\"max_tokens\":8,\"usage\":{\"include\":true},\"messages\":[{\"role\":\"user\",\"content\":\"Pick one.\\n0: bid 10\\n1: bid 15\\nReply with the number.\"}]}"],
    ["-sS", "-m", "40", "https://openrouter.ai/api/alpha/decisions", "-H", "Content-Type: application/json", "--config", "-", "-d", "{\"model\":\"typesafe/jev-1.13\",\"state\":\"Pick one.\\n0: bid 10\\n1: bid 15\\nReply with the number.\",\"questions\":{\"choice\":{\"type\":\"choice\",\"instructions\":\"Pick the best option index.\",\"criteria\":{\"0\":\"bid 10\",\"1\":\"bid 15\"}}}}"],
    ["-sS", "-m", "40", "https://openrouter.ai/api/v1/chat/completions", "-H", "Content-Type: application/json", "-H", "X-OpenRouter-Metadata: enabled", "--config", "-", "-d", "{\"model\":\"meta-llama/llama-3.1-8b-instruct\",\"max_tokens\":8,\"usage\":{\"include\":true},\"messages\":[{\"role\":\"user\",\"content\":\"Pick one.\\n0: bid 10\\n1: bid 15\\nReply with the number.\"}],\"provider\":{\"order\":[\"deepinfra/fp8\"],\"allow_fallbacks\":false,\"require_parameters\":true}}"],
]

GOLDEN_DRIVER = textwrap.dedent("""\
    import * as B from "./experiments/battery/openrouter_backend.mjs";
    const P = "Pick one.\\n0: bid 10\\n1: bid 15\\nReply with the number.";
    for (const m of B.BATTERY_MODELS) { const L = B.makeLedger(); B.makeBackend(m, L).answer(P); }
    const L = B.makeLedger();
    B.makeBackend(B.BATTERY_MODELS[2], L, { provider: "deepinfra/fp8", temperature: null, metadata: true }).answer(P);
""")

STRICT_DRIVER = textwrap.dedent("""\
    import { readFileSync } from "node:fs";
    import * as B from "./experiments/battery/openrouter_backend.mjs";
    const cases = JSON.parse(readFileSync("cases.json", "utf8"));
    const out = { params: [], seeds: [], texts: [] };
    for (const c of cases) {
      const L = B.makeLedger();
      const be = B.makeChatBackend(c.profile.slug, 0.05, 0.08, L, { strictProfile: c.profile, runSeed: c.run_seed });
      out.texts.push(be.answer(c.prompt, c.ident ? { agentId: c.ident[0], period: c.ident[1], callNumber: c.ident[2] } : null));
      out.params.push(B.strictParams(c.profile));
      out.seeds.push(c.ident ? B.callSeed(c.run_seed, ...c.ident) : null);
    }
    // refusals
    const r = {};
    const P0 = cases.find((c) => c.profile.seed_policy).profile;   // a seeded profile (AC-G1 item 4: a synthetic one)
    const tryMake = (p) => { try { B.makeChatBackend(p.slug, 0.05, 0.08, B.makeLedger(), { strictProfile: p, runSeed: 1 }); return "ok"; }
                             catch (e) { return String(e.message); } };
    const { max_tokens, ...noMax } = P0;
    r.noMax = tryMake(noMax);
    r.unknown = tryMake({ ...P0, repetition_penalty: 1 });
    r.badSeed = tryMake({ ...P0, seed_policy: { rule: "h32-v1" } });
    r.int31 = tryMake({ ...P0, seed_policy: { rule: "call-identity-v1-int31" } });
    let L = B.makeLedger();
    r.noIdent = [B.makeChatBackend(P0.slug, 0.05, 0.08, L, { strictProfile: P0, runSeed: 1 }).answer("x"), L.deniedKind];
    try { B.makeChatBackend(P0.slug, 0.05, 0.08, B.makeLedger(), { strictProfile: P0 }); r.noRunSeed = "ok"; }
    catch (e) { r.noRunSeed = String(e.message); }
    out.refusals = r;
    console.log(JSON.stringify(out));
""")


def _tree(tmp_path, driver):
    tree = tmp_path / "tree"
    (tree / "experiments" / "battery").mkdir(parents=True)
    shutil.copy(MODULE, tree / "experiments" / "battery" / MODULE.name)
    (tree / ".env").write_text(f"OPENROUTER_API_KEY={DUMMY_KEY}\n")
    bindir = tmp_path / "bin"
    bindir.mkdir()
    curl = bindir / "curl"
    curl.write_text(FAKE_CURL.format(py=sys.executable))
    curl.chmod(curl.stat().st_mode | stat.S_IXUSR)
    (tree / "driver.mjs").write_text(driver)
    log = tmp_path / "curl.log"
    env = {"PATH": f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}", "FAKE_CURL_LOG": str(log),
           "HOME": str(tmp_path)}
    return tree, env, log


def _run(tree, env, log):
    r = subprocess.run(["node", "driver.mjs"], cwd=tree, env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    calls = [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
    return r.stdout, calls


def norm(x):
    """JSON-number-spelling-insensitive canonical form (1 and 1.0 are the same JSON number)."""
    if isinstance(x, dict):
        return {k: norm(v) for k, v in x.items()}
    if isinstance(x, list):
        return [norm(v) for v in x]
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return float(x)
    return x


def canon(x):
    return OR.canonical_json(norm(x))


# ------------------------------------------------------------------------------------------ golden default path
def test_default_node_path_is_byte_identical_to_pre_k1(tmp_path):
    tree, env, log = _tree(tmp_path, GOLDEN_DRIVER)
    _, calls = _run(tree, env, log)
    # B1 (post-merge @adversarial): `-q` is prepended as the FIRST curl argument (no ~/.curlrc); everything after it,
    # the request body included, is byte-identical to the pre-K1 capture.
    assert all(c[0] == "-q" for c in calls)
    assert [c[1:] for c in calls] == GOLDEN


# ------------------------------------------------------------------------------------------ strict parity
ALL_SUP = ["max_tokens", "temperature", "top_p", "frequency_penalty", "presence_penalty", "top_k", "min_p", "seed",
           "reasoning", "include_reasoning"]


INT31 = {"rule": "call-identity-v1-int31"}
# AC-G1 item 4: every seeded chat entry is on the int31 rule, which Node strictProfile refuses, so the manifest entries
# inside this parity check are exactly the unseeded ones. Asserted (test_the_covered_manifest_set_is_exact) so that the
# manifest part of the check can never silently become empty or change.
COVERED = {"claude-haiku-4.5/core", "claude-haiku-4.5/t0",
           "claude-haiku-5.5/core"}             # post-1.4.0: unseeded too (R12), core only


def _cases():
    """Every manifest variant (with its committed snapshot), plus synthetic profiles that exercise the other keys."""
    m = json.loads(MANIFEST.read_text())
    cases = []
    for i, e in enumerate(m["models"]):
        if e["profile"].get("seed_policy") == INT31:
            continue                    # Node strictProfile does not implement the int31 rule: it refuses it
        assert e["profile"].get("seed_policy") is None, (e["model"], e["condition"])   # no third kind of entry
        snap = json.loads((OR.SNAPSHOT_DIR / e["snapshot"]["file"]).read_text())
        cases.append({"name": f"{e['model']}/{e['condition']}", "profile": e["profile"], "snapshot": snap,
                      "run_seed": 20260930 + i, "ident": [f"agent-{i}", i, 3 * i + 1], "prompt": PROMPT})
    synth = {"fetched_at": "x", "response": {"data": {"id": "t/m", "endpoints": [
        {"tag": "prov/fp8", "provider_name": "Prov", "quantization": "fp8", "max_completion_tokens": 4096,
         "supported_parameters": ALL_SUP}]}}}
    base = {"provider": "prov/fp8", "slug": "t/m", "max_tokens": 300}
    cases += [
        {"name": "top_p-only (temperature provider-fixed)", "profile": dict(base, temperature=None, top_p=1),
         "snapshot": synth, "run_seed": 1, "ident": None, "prompt": PROMPT},
        {"name": "reasoning off, fractional values, seed, unicode identity",
         "profile": dict(base, temperature=0.7, top_p=0.95, frequency_penalty=-0.5, presence_penalty=0.25, top_k=40,
                         min_p=0.05, reasoning={"effort": "none"}, seed_policy={"rule": "call-identity-v1"}),
         "snapshot": synth, "run_seed": "run-é ", "ident": ["käufer-\U0001F600", 0, 0],
         "prompt": "Wähle.\n0: a\n1: b"},
        {"name": "no seed_policy", "profile": dict(base, temperature=0.0), "snapshot": synth, "run_seed": None,
         "ident": None, "prompt": PROMPT},
    ]
    return cases


def test_the_covered_manifest_set_is_exact():
    """The manifest entries the parity check covers (every entry not on the int31 rule), exactly."""
    m = json.loads(MANIFEST.read_text())
    covered = {f"{e['model']}/{e['condition']}" for e in m["models"] if e["profile"].get("seed_policy") != INT31}
    assert covered == COVERED
    names = [c["name"] for c in _cases()]
    assert set(names[:len(COVERED)]) == COVERED and len(names) == len(COVERED) + 3     # + the synthetic profiles
    assert "the unseeded claude-haiku-4.5 core and t0 entries" in m["coverage"]["node makeChatBackend strictProfile"]


def _python_request(case):
    t_calls = []

    def transport(url, body, headers, key, timeout):
        t_calls.append({"url": url, "body": json.loads(body), "headers": dict(headers)})
        return 200, json.dumps({"choices": [{"message": {"content": "1"}}]}).encode()

    be = OR.ChatBackend.from_profile(case["profile"], key="k", transport=transport, endpoint_snapshot=case["snapshot"])
    if case["run_seed"] is not None:
        be.bind_run(case["run_seed"])
    if case["ident"]:
        with be.call_identity(*case["ident"]):
            be.answer(case["prompt"])
    else:
        be.answer(case["prompt"])
    return be, t_calls[0]


def _node_request(argv):
    url = next(a for a in argv if a.startswith("https://"))
    headers = {}
    for i, a in enumerate(argv):
        if a == "-H" and not argv[i + 1].startswith("Content-Type"):
            k, _, v = argv[i + 1].partition(": ")
            headers[k] = v
    return {"url": url, "body": json.loads(argv[argv.index("-d") + 1]), "headers": headers}


@pytest.fixture(scope="module")
def strict_run(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("parity")
    cases = _cases()
    tree, env, log = _tree(tmp_path, STRICT_DRIVER)
    (tree / "cases.json").write_text(json.dumps([{k: c[k] for k in ("profile", "run_seed", "ident", "prompt")}
                                                 for c in cases], ensure_ascii=False))
    stdout, calls = _run(tree, env, log)
    return cases, json.loads(stdout), calls


def test_every_case_was_sent_once(strict_run):
    cases, out, calls = strict_run
    assert len(calls) == len(cases) and out["texts"] == ["1"] * len(cases)


@pytest.mark.parametrize("i", range(len(_cases())))
def test_python_and_strict_node_send_canonically_identical_requests(strict_run, i):
    cases, out, calls = strict_run
    case = cases[i]
    be, py = _python_request(case)
    node = _node_request(calls[i])
    assert canon(node) == canon(py), case["name"]
    # the request parameters (no prompt, no per-call seed) equal Python's sealed settings
    assert canon(out["params"][i]) == canon(be.effective_settings()["request"]), case["name"]
    assert "usage" not in node["body"]
    if case["ident"] and case["profile"].get("seed_policy"):   # haiku (R12/R17 carve-out) has no seed_policy
        assert out["seeds"][i] == OR.call_seed(case["run_seed"], *case["ident"]) == node["body"]["seed"]
    else:
        assert "seed" not in node["body"]


def test_strict_refusals(strict_run):
    _, out, _ = strict_run
    r = out["refusals"]
    assert "max_tokens" in r["noMax"] and "unknown key" in r["unknown"] and "seed_policy" in r["badSeed"]
    assert r["noIdent"] == ["", {"no-call-identity": 1}]
    assert "runSeed" in r["noRunSeed"]
    # P3 harness-a12-v3, AC-G1 item 4: the int31 seed rule (every seeded manifest entry) is Python-only; Node strict
    # refuses it (fail-closed) instead of sending a different seed, so those entries are outside this parity check.
    assert "seed_policy" in r["int31"]
