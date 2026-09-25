"""reparse_ab.py — offline SAME-STRING A/B: apply each v0-legacy parser and v1-strict to the identical
captured completions, producing a paired per-model per-substrate impact table. Deterministic, zero LLM
spend. This is report #12's "decisive test", done on the small A/B capture.

Usage: python3 experiments/battery/tests/reparse_ab.py <node-runs.jsonl> [python-runs.jsonl]
Node captures carry {raw, n}; python captures carry {prompt, raw} (n derived from the prompt).
"""
import json
import re
import sys

# ---- v1-strict (single authority; mirrors parse_index_ref / the wired hosts) ----
_TOK = re.compile(r"^-?\d+$")
_THINK = re.compile(r"<think(?:ing)?>.*?</think(?:ing)?>", re.I | re.S)
_FENCE = re.compile(r"```[a-zA-Z]*\n?")


def v1_strict(raw, n):
    if not raw:
        return None
    s = str(raw)[:8192]
    s = _THINK.sub("", s, count=1)
    s = _FENCE.sub("", s).replace("```", "")
    s = s.strip()
    if not s:
        return None
    if _TOK.match(s):
        tok = s
    else:
        first = re.split(r"\s+", s)[0]
        if not _TOK.match(first):
            return None
        tok = first
    v = int(tok)
    return v if 0 <= v < n else None


# ---- v0-legacy: native (JS parseInt(trim) leading integer) ----
def v0_native(raw, n):
    m = re.match(r"[+-]?\d+", str(raw or "").strip())
    if not m:
        return None
    v = int(m.group())
    return v if 0 <= v < n else None


# ---- v0-legacy: wasm (JS /-?\d{1,9}/ anywhere in first 256) ----
_WASM = re.compile(r"-?\d{1,9}")


def v0_wasm(raw, n):
    m = _WASM.search(str(raw or "")[:256])
    if not m:
        return None
    v = int(m.group())
    return v if 0 <= v < n else None


# ---- v0-legacy: python (clean_answer THEN lenient parse_index) — faithful to the pre-fix pipeline ----
_INT = re.compile(r"(?<![\d.])-?\d{1,9}(?!\.?\d)")
_CUE = re.compile(r"(?i)\b(answer|index|reply|choose|chosen|pick|select|option)\b|:")
_INT_RE = re.compile(r"-?\d{1,9}")


def _clean_answer_v0(text):
    s = text or ""
    if re.search(r"<think(?:ing)?>", s, flags=re.I):
        if re.search(r"</think(?:ing)?>", s, flags=re.I):
            s = re.split(r"</think(?:ing)?>", s, flags=re.I)[-1]
        else:
            s = re.split(r"<think(?:ing)?>", s, flags=re.I)[0]
    s = re.sub(r"\d+\.\d+", " ", s).strip()
    m = re.fullmatch(r"\s*(-?\d{1,9})\s*", s)
    if m:
        return m.group(1)
    ints = [(mm.start(), mm.group()) for mm in _INT.finditer(s)]
    if not ints:
        return s[:32]
    cues = list(_CUE.finditer(s))
    if cues:
        after = [v for pos, v in ints if pos >= cues[-1].start()]
        if after:
            return after[-1]
    return ints[-1][1]


def v0_python(raw, n):
    cleaned = _clean_answer_v0(raw)
    m = _INT_RE.search(cleaned[:256])
    if not m:
        return None
    v = int(m.group())
    return v if 0 <= v < n else None


def n_from_prompt(prompt):
    p = str(prompt or "")
    m = re.search(r"one of (\d+) legal", p)          # minimal prompt
    if m:
        return int(m.group(1))
    opts = re.findall(r"(?m)^(\d+):", p)              # rich prompt option lines
    return (max(int(x) for x in opts) + 1) if opts else 0


V0 = {"native": v0_native, "wasm": v0_wasm, "python": v0_python}


def cls_of(substrate):
    if substrate.endswith("-wasm"):
        return "wasm"
    if substrate.endswith("-native") or substrate == "python-native":
        return "python" if substrate == "python-native" else "native"
    return "native"


def main(argv):
    # model -> class -> {"v0_ok","v1_ok","n"}
    agg = {}
    total_caps = 0

    def add(model, cls, raw, n):
        nonlocal total_caps
        if not n:
            return
        # Exclude empty/denied captures: an empty raw is a per-cell/global CAP denial (backend returned
        # "" without an API call), NOT a model response. The live format_ok denominator is LLM calls that
        # reached the backend, so these must not count. (Real empty model responses are negligible.)
        if not str(raw or "").strip():
            return
        total_caps += 1
        a = agg.setdefault(model, {}).setdefault(cls, {"v0": 0, "v1": 0, "n": 0})
        a["n"] += 1
        if V0[cls](raw, n) is not None:
            a["v0"] += 1
        if v1_strict(raw, n) is not None:
            a["v1"] += 1

    # node runs: captures {raw, n}; substrate gives class
    for l in open(argv[0]):
        l = l.strip()
        if not l:
            continue
        r = json.loads(l)
        cls = cls_of(r["substrate"])
        for c in (r.get("captures") or []):
            add(r["model"], cls, c.get("raw"), c.get("n"))
    # python runs (optional): captures {prompt, raw}; derive n; class = python
    if len(argv) > 1:
        for l in open(argv[1]):
            l = l.strip()
            if not l:
                continue
            r = json.loads(l)
            model = r["model"].split("/")[-1]
            for c in (r.get("captures") or []):
                add(model, "python", c.get("raw"), n_from_prompt(c.get("prompt")))

    def slug(m):
        return m.split("/")[-1]

    print(f"SAME-STRING A/B re-parse — {total_caps} captured decisions\n")
    print(f"{'model':16}{'class':8}{'v0_format_ok':>13}{'v1_format_ok':>13}{'delta':>9}{'decisions':>11}")
    print("-" * 70)
    for model in sorted(agg, key=slug):
        for cls in ("native", "wasm", "python"):
            a = agg[model].get(cls)
            if not a or not a["n"]:
                continue
            v0 = a["v0"] / a["n"]
            v1 = a["v1"] / a["n"]
            print(f"{slug(model):16}{cls:8}{v0:13.3f}{v1:13.3f}{(v1 - v0):+9.3f}{a['n']:11d}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    main(sys.argv[1:])
