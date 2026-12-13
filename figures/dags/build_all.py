"""Build every baseAgent DAG, audit it, and write the gallery (python3 figures/dags/build_all.py [--check] [--no-trace]).

  1. extractors: imports.py, classes.py, integration.py, calltrace.py (the last runs the models; --no-trace skips it)
  2. curated specs: specs_source.py writes specs/*.json
  3. dagtool.py validates and renders every spec (fails closed); out/audit.json records the results
  4. out/index.html: the gallery (gallery.py): subject tabs, then graph tabs, as listed in gallery.json

--check  rebuilds nothing. Reports (and exits 1 on) any of:
           STALE        an extracted graph whose recorded inputs (code files and its generator) changed since it was built
           EVIDENCE     a spec (curated or extracted) that no longer validates against today's code (drifted citations)
           DOT-DIFFERS  a spec whose regenerated DOT differs from the committed out/<id>.dot
           NOT BUILT    a spec with no rendered DOT
"""
from __future__ import annotations

import hashlib
import html
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = HERE / "out"
LEVELS = [("architecture", "baseAgent architecture"), ("model", "Models, at several levels of analysis"),
          ("integration", "Experiment 1 and baseAgent"), ("plan", "The integration plan")]


def run(args):
    r = subprocess.run([sys.executable] + args, cwd=REPO)
    if r.returncode != 0:
        sys.exit(f"step failed: {' '.join(args)}")


def check() -> int:
    bad = 0
    for p in sorted((OUT / "extracted").glob("*.json")):
        spec = json.loads(p.read_text())
        prov = spec["provenance"]
        h = hashlib.sha256()
        missing = []
        for rel in prov["inputs"]:
            f = REPO / rel
            if not f.exists():
                missing.append(rel)
                continue
            h.update(rel.encode()); h.update(f.read_bytes())
        private = bool(missing) and all(m.startswith(("Projects/AgenticCapital/integration/",)) for m in missing)
        status = ("PRIVATE" if private else "UNREACHABLE") if missing else (
            "FRESH" if h.hexdigest() == prov["inputs_sha256"] else "STALE")
        bad += status not in ("FRESH", "PRIVATE")      # PRIVATE: inputs the public repository leaves out on purpose
        print(f"{status:11s} {spec['id']}" + (f"  missing: {missing}" if missing else ""))
    sys.path.insert(0, str(HERE))
    import dagtool
    plan = sorted((HERE / "plan").glob("*.json")) if (HERE / "plan").exists() else []
    for p in sorted((HERE / "specs").glob("*.json")) + sorted((OUT / "extracted").glob("*.json")) + plan:
        spec = json.loads(p.read_text())
        gid = spec["id"]
        res = dagtool.validate(spec)
        if res["errors"]:
            bad += 1
            print(f"{'EVIDENCE':11s} {gid}: " + "; ".join(res["errors"][:3]))
        dotp = OUT / f"{gid}.dot"
        if not dotp.exists():
            bad += 1
            print(f"{'NOT BUILT':11s} {gid}")
        elif dotp.read_text() != dagtool.to_dot(spec):
            bad += 1
            print(f"{'DOT-DIFFERS':11s} {gid}")
    from collections import Counter
    for src, n in sorted(Counter(u.split(": ", 1)[1] for u in dagtool.UNAVAILABLE).items()):
        print(f"{'UNAVAILABLE':11s} {src}  (cited by {n} nodes/edges; not in the public repository)")
    if not bad:
        print("all graphs fresh, valid and rendered from their current specs")
    return bad


def gallery():
    sys.path.insert(0, str(HERE))
    import gallery as G   # two tab layers from gallery.json (figures/dags/gallery.py)
    G.build()


def main():
    if "--check" in sys.argv:
        sys.exit(1 if check() else 0)
    for x in ("imports.py", "classes.py", "integration.py"):
        run([str(HERE / "extract" / x)])
    if "--no-trace" not in sys.argv:
        run([str(HERE / "extract" / "calltrace.py")])
    run([str(HERE / "specs_source.py")])
    if (HERE / "plan_source.py").exists():
        run([str(HERE / "plan_source.py")])
    (OUT / "audit.json").unlink(missing_ok=True)
    plan = sorted((HERE / "plan").glob("*.json")) if (HERE / "plan").exists() else []
    run([str(HERE / "dagtool.py")] + [str(p) for p in sorted((HERE / "specs").glob("*.json")) + sorted((OUT / "extracted").glob("*.json")) + plan])
    gallery()
    print("gallery:", (OUT / "index.html").relative_to(REPO))


if __name__ == "__main__":
    main()
