"""parse_index_ref.py — CANONICAL strict index parser (python reference / source of truth for D4 inline).

Exact rule to be inlined into augment/llm_choice.py (parse_index and parse_int_in_range, per D2 global).
Must match parse_index_ref.mjs byte-for-byte on accept/reject/index. Contract: return "" on reject
(never a string containing a stray digit) or "<idx>" on accept.
"""
import json
import os
import re
import subprocess
import sys

_TOK = re.compile(r"^-?\d+$")
_THINK = re.compile(r"<think(?:ing)?>.*?</think(?:ing)?>", re.I | re.S)
_FENCE = re.compile(r"```[a-zA-Z]*\n?")


def parse_index_strict(raw, n):
    if raw is None:
        return ""
    s = str(raw)
    if s == "":
        return ""
    s = _THINK.sub("", s, count=1)          # strip one reasoning block
    s = _FENCE.sub("", s).replace("```", "")  # strip code fences
    s = s.strip()
    if s == "":
        return ""
    if _TOK.match(s):                        # whole reply is an integer
        tok = s
    else:
        first = re.split(r"\s+", s)[0]       # else first whitespace token
        if _TOK.match(first):
            tok = first
        else:
            return ""
    idx = int(tok)
    if idx < 0 or idx >= n:                  # range check [0,n)
        return ""
    return str(idx)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    fx = json.load(open(os.path.join(here, "parse_index.fixtures.json")))
    actual = [parse_index_strict(c["raw"], c["n"]) for c in fx]
    fails = 0
    for i, c in enumerate(fx):
        if actual[i] != c["expect"]:
            fails += 1
            print(f"FAIL [{i}] raw={c['raw']!r} n={c['n']} expect={c['expect']!r} got={actual[i]!r} ({c['why']})",
                  file=sys.stderr)
    print(f"PY parse_index_strict: {len(fx) - fails}/{len(fx)} fixtures pass")

    # Cross-language conformance: run the JS reference, diff actual-vs-actual on identical fixtures.
    js_out = os.path.join(here, ".js_actual.json")
    r = subprocess.run(["node", os.path.join(here, "parse_index_ref.mjs"), js_out],
                       capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip())
    drift = 0
    if os.path.exists(js_out):
        js_actual = json.load(open(js_out))
        for i, c in enumerate(fx):
            if js_actual[i] != actual[i]:
                drift += 1
                print(f"DRIFT [{i}] raw={c['raw']!r} js={js_actual[i]!r} py={actual[i]!r}", file=sys.stderr)
        os.remove(js_out)
        print(f"cross-language: {len(fx) - drift}/{len(fx)} identical (JS==PY)")
    else:
        drift = 1
        print("cross-language: JS reference did not emit output", file=sys.stderr)

    sys.exit(1 if (fails or drift or r.returncode) else 0)
