"""check_rng_vectors.py: check the C port's generator against docs/specs/rng/rng-vectors.json (plan item T4-1).

    python3 ports/c/cda_v15/check_rng_vectors.py [--binary ports/c/cda_v15/build/cda_v15] [--repr-samples N]

Translates every vector into the `cda_v15 rng-vectors` op script, runs it, and compares every result exactly
(integers as decimal strings; floats by their bits, i.e. `float.hex`, and by `repr`). Substream seeds in the
`experiment1_pattern` part are built by the C code itself (`sub G seed key`), so its f"{seed}\\x00{key!r}" string is
tested too. `--repr-samples` adds a check of the port's float repr against Python's on N random doubles (fixed seed).
Exit 0 when every result matches.
"""
import argparse
import os
import random
import struct
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
VECTORS = os.path.join(REPO, "docs/specs/rng/rng-vectors.json")


def bits_of(hexfloat):
    return "%016x" % struct.unpack("<Q", struct.pack("<d", float.fromhex(hexfloat)))[0]


def main(argv=None):
    import json
    ap = argparse.ArgumentParser()
    ap.add_argument("--binary", default=os.path.join(REPO, "ports/c/cda_v15/build/cda_v15"))
    ap.add_argument("--repr-samples", type=int, default=200000)
    a = ap.parse_args(argv)
    with open(VECTORS) as f:
        V = json.load(f)
    script, expect = [], []        # expect: (label, kind, expected)

    group = [None]                 # the case or pattern each op belongs to

    def op(line, label, kind, exp):
        script.append(line)
        expect.append((label, kind, exp, group[0]))

    for ci, case in enumerate(V["cases"]):
        group[0] = ("case", ci)
        sd = case["seed"]
        if sd["type"] == "int":
            op(f"new 0 int {sd['value']}", f"case{ci} seed", "ok", None)
        else:
            op(f"new 0 str {sd['value'].encode('utf-8').hex()}", f"case{ci} seed", "ok", None)
        for oi, o in enumerate(case["ops"]):
            lab = f"case{ci} ({sd['type']} {sd['value']!r}) op{oi} {o['op']}{o['args']}"
            if o["op"] == "getrandbits":
                op(f"bits 0 {o['args'][0]}", lab, "int", o["result"])
            elif o["op"] == "random":
                op("random 0", lab, "float", o["result"])
            elif o["op"] == "randint":
                op(f"randint 0 {o['args'][0]} {o['args'][1]}", lab, "int", o["result"])
            elif o["op"] == "choice":
                seq = o["args"][0]
                op(f"choice 0 {len(seq)}", lab, "choice", (seq, o["result"]))
            elif o["op"] == "shuffle":
                op(f"shuffle 0 {o['args'][0]}", lab, "list", o["result"])
            else:
                raise SystemExit(f"unknown op {o['op']}")
    for pi, pat in enumerate(V["experiment1_pattern"]):
        group[0] = ("pattern", pi)
        seed, nt = pat["model_seed"], int(pat["n_traders"])
        op(f"new 0 int {seed}", f"pattern{pi} model", "ok", None)
        for k in range(nt):
            op(f"sub {k + 1} {seed} {k}", f"pattern{pi} sub{k}", "ok", None)
        for si, st in enumerate(pat["steps"]):
            lab = f"pattern{pi} step{si} {st['op']}{st['args']}"
            if st["op"] == "substream":
                k = int(st["args"][0])
                for j, r in enumerate(st["result"]):
                    op(f"random {k + 1}", f"{lab}[{j}]", "float", r)
            elif st["op"] == "model.shuffle":
                op(f"shuffle 0 {nt}", lab, "list", st["result"])
            elif st["op"] == "substream.randint":
                k, lo, hi = st["args"]
                op(f"randint {int(k) + 1} {lo} {hi}", lab, "int", st["result"])
            else:
                raise SystemExit(f"unknown step {st['op']}")

    p = subprocess.run([a.binary, "rng-vectors"], input="\n".join(script) + "\n", capture_output=True, text=True)
    out = p.stdout.splitlines()
    if p.returncode != 0 or len(out) != len(script):
        print(f"FAIL: exit {p.returncode}, {len(out)} lines for {len(script)} ops; {p.stderr[-300:]} {out[-1:]}")
        return 1
    bad, checked, failed_groups, ops_ok = [], 0, set(), 0
    for (lab, kind, exp, grp), got in zip(expect, out):
        if kind == "ok":
            ok = got == "ok"
        elif kind == "int":
            ok = got == exp
        elif kind == "float":
            b, r = got.split(" ")
            ok = b == bits_of(exp["hex"]) and r == exp["repr"]
        elif kind == "choice":
            seq, res = exp
            ok = seq[int(got)] == res
        else:
            ok = got.split(" ") == exp
        if kind != "ok":
            checked += 1
            ops_ok += ok
        if not ok:
            failed_groups.add(grp)
            bad.append(f"{lab}: expected {exp!r}, got {got!r}")
    n_cases = len(V["cases"])
    n_pat = len(V["experiment1_pattern"])
    cases_ok = sum(1 for i in range(n_cases) if ("case", i) not in failed_groups)
    pats_ok = sum(1 for i in range(n_pat) if ("pattern", i) not in failed_groups)
    print(f"rng vectors: cases {cases_ok}/{n_cases}, ops {ops_ok}/{checked}, patterns {pats_ok}/{n_pat}")
    for b in bad[:20]:
        print("  MISMATCH", b)

    rbad = 0
    if a.repr_samples:
        rnd = random.Random(20261012)
        xs = []
        for i in range(a.repr_samples):
            m = i % 4
            if m == 0:
                x = rnd.random()
            elif m == 1:
                x = struct.unpack("<d", struct.pack("<Q", rnd.getrandbits(64)))[0]
            elif m == 2:
                x = rnd.uniform(-200, 200) * (1 + rnd.random())
            else:
                x = rnd.randint(-10**6, 10**6) / rnd.choice([1, 2, 3, 7, 10, 100, 1000, 3e-5, 1e16])
            if x != x or x in (float("inf"), float("-inf")):
                continue
            xs.append(x)
        xs += [0.0, -0.0, 1e-4, 9.999999999999999e-05, 1e16, 9999999999999998.0, 0.1, 1e-05, 1.2345e-07, 2.5e20,
               5e-324, 1.7976931348623157e308, 2.2250738585072014e-308]
        inp = "\n".join("%016x" % struct.unpack("<Q", struct.pack("<d", x))[0] for x in xs) + "\n"
        q = subprocess.run([a.binary, "repr"], input=inp, capture_output=True, text=True)
        got = q.stdout.splitlines()
        for x, g in zip(xs, got):
            if repr(x) != g:
                rbad += 1
                if rbad <= 10:
                    print(f"  REPR MISMATCH {x.hex()}: python {x!r}, port {g}")
        if len(got) != len(xs):
            rbad += 1
        print(f"float repr: {len(xs)} doubles, {rbad} mismatches")
    verdict = "PASS" if not bad and not rbad else "FAIL"
    print(verdict)
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
