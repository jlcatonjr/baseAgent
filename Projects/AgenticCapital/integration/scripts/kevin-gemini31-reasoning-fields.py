"""kevin-gemini31-reasoning-fields.py -- one diagnostic call per condition (core, t0) to gemini-3.1-flash-lite at
google-vertex/global, with the runner's exact request body, to find what made the harness record reasoning_present.

It prints the SHAPE of the reply's reasoning fields only: for each `reasoning_details` entry its `type`, `format` and
the names and lengths of its other keys; for `reasoning` / `reasoning_content` their type and length. It never prints a
field's contents, the reply text or the key. Two calls, about $0.0003 in total, on your key (count them in Part C, as a
diagnostic outside the runner). No file is written.

Run it in the v17 worktree, with your key exported in that shell:

    cd <your checkout>-v17
    .venv-exp1-v17/bin/python -I Projects/AgenticCapital/integration/scripts/kevin-gemini31-reasoning-fields.py

(or from wherever you saved this file, keeping the working directory at the v17 worktree).
"""
import json
import os
import sys
import urllib.error
import urllib.request

from augment.backends import openrouter as OR          # the INSTALLED 0.2.4 (python -I: the checkout is not on sys.path)
from baseagent.production import conformance as CF, decider as DC

MODEL = "gemini-3.1-flash-lite"
PROMPT = "Projects/AgenticCapital/experiment1/sim/golden/A_seller.txt"


def refuse(*_a, **_k):
    raise OR.BackendError("offline: the body is built here, sent below")


def shape_details(rd):
    if not isinstance(rd, list):
        return {"kind": type(rd).__name__}
    out = []
    for x in rd:
        if not isinstance(x, dict):
            out.append(type(x).__name__)
            continue
        out.append({k: (repr(x[k])[:60] if k in ("type", "format") else
                        f"{type(x[k]).__name__}[{len(x[k])}]" if isinstance(x[k], (str, list)) else type(x[k]).__name__)
                    for k in sorted(x)})
    return out


def main():
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        sys.exit("export your OPENROUTER_API_KEY in this shell first")
    import baseagent
    if baseagent.__version__ != "0.2.4" or "site-packages" not in OR.__file__:
        sys.exit(f"run it with the v17 venv's python -I (found baseagent {baseagent.__version__} at {OR.__file__})")
    m = CF.load()
    text = open(PROMPT).read()
    for cond in ("core", "t0"):
        e = [x for x in m["models"] if x["model"] == MODEL and x["condition"] == cond][0]
        prof = json.loads(json.dumps(e["profile"]))
        be = OR.ChatBackend.from_profile(prof, transport=refuse)
        mc = DC.MediatedClient(be, prof)
        mc.bind_run(20261021)
        with mc.call_identity(f"diag-{cond}", 0, 0):
            body = be.build_request(text)
        req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Authorization": "Bearer " + key, "Content-Type": "application/json",
                                              "X-OpenRouter-Metadata": "enabled"})
        try:
            d = json.loads(urllib.request.urlopen(req, timeout=60).read())
        except urllib.error.HTTPError as err:
            print(f"{cond}: HTTP {err.code}")
            continue
        msg = d["choices"][0]["message"]
        u = d.get("usage") or {}
        print(f"== {cond} (temperature {prof['temperature']}): provider {d.get('provider')}, model {d.get('model')}")
        print(f"   message keys: {sorted(msg)}")
        for k in ("reasoning", "reasoning_content"):
            if k in msg:
                v = msg[k]
                print(f"   {k}: {type(v).__name__}" + (f"[{len(v)}]" if isinstance(v, (str, list)) else ""))
        if "reasoning_details" in msg:
            print(f"   reasoning_details: {json.dumps(shape_details(msg['reasoning_details']))}")
        print(f"   reasoning_tokens {(u.get('completion_tokens_details') or {}).get('reasoning_tokens')}, "
              f"completion_tokens {u.get('completion_tokens')}, finish {d['choices'][0].get('finish_reason')}, "
              f"cost {u.get('cost')}")
        print(f"   harness _reasoning_present: {OR._reasoning_present(msg, msg.get('content') or '')}")


if __name__ == "__main__":
    main()
