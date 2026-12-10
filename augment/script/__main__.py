"""python -m augment.script — list, render, check and pin script-card seams (experimental since 1.2).

  list      [--module M ...]                    each seam: description, template hashes (tools off / on)
  render    SEAM FIXTURE [--module M ...]       print one fixture's card
  manifest  SEAM FIXTURE [--module M ...]       print one fixture's card manifest (JSON)
  check     [--golden DIR] [--write] [--module M ...]
            render every fixture of every seam and compare it with DIR/<seam>/<fixture>.txt (exit 1 on any
            difference or missing golden); --write regenerates the goldens instead. DIR defaults to
            tests/golden/script_cards.
  docs      [--out PATH] [--check] [--module M ...]
            write (or, with --check, verify) the generated seam reference page
            docs_src/guides/_generated/script-seams.md (summary table, each seam's script and wording).

Spec modules are loaded by explicit module path (`--module`, repeatable); the default is the in-repository list
(`augment.script.registry.DEFAULT_MODULES`), which needs a source checkout on `sys.path`. Rendering a fixture never
calls a model and never touches an agent's real stream (fixtures carry their own generator).
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from . import registry
from .card import render, template_sha256


def _load(mods):
    return registry.load(mods or registry.DEFAULT_MODULES)


def _card(seam, fixture):
    spec = registry.get(seam)
    fx = registry.fixtures(seam)
    if fixture not in fx:
        raise SystemExit(f"unknown fixture {fixture!r} for {seam}; have {sorted(fx)}")
    agent, kw = fx[fixture]
    return render(spec, agent, **kw)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m augment.script", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("list", "render", "manifest", "check", "docs"):
        p = sub.add_parser(name)
        p.add_argument("--module", action="append", default=[])
        if name in ("render", "manifest"):
            p.add_argument("seam")
            p.add_argument("fixture")
        if name == "docs":
            from .docs import DEFAULT_OUT
            p.add_argument("--out", default=DEFAULT_OUT)
            p.add_argument("--check", action="store_true")
        if name == "check":
            p.add_argument("--golden", default=os.path.join("tests", "golden", "script_cards"))
            p.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    seams = _load(a.module)

    if a.cmd == "list":
        for sid in sorted(seams):
            spec = seams[sid]
            on = template_sha256(spec, tools=True)[:16] if spec.tools else "-"
            print(f"{sid}\t{template_sha256(spec)[:16]}\t{on}\t{spec.description}")
        return 0
    if a.cmd == "render":
        print(_card(a.seam, a.fixture).text)
        return 0
    if a.cmd == "docs":
        from .docs import write_or_check
        return write_or_check(seams, a.out, check=a.check)
    if a.cmd == "manifest":
        print(json.dumps(_card(a.seam, a.fixture).manifest, indent=2, sort_keys=True))
        return 0

    bad = 0
    for sid in sorted(seams):
        for fname in sorted(registry.fixtures(sid)):
            text = _card(sid, fname).text + "\n"
            path = os.path.join(a.golden, sid, fname + ".txt")
            if a.write:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text)
                print(f"wrote {path}")
                continue
            try:
                with open(path, encoding="utf-8") as f:
                    ok = f.read() == text
            except FileNotFoundError:
                print(f"MISSING {path}")
                bad += 1
                continue
            print(f"{'ok  ' if ok else 'DIFF'} {sid}/{fname}")
            bad += 0 if ok else 1
    if not a.write and os.path.isdir(a.golden):
        known = {os.path.join(a.golden, sid, f + ".txt") for sid in seams for f in registry.fixtures(sid)}
        for dirpath, _dirs, files in os.walk(a.golden):
            for fn in files:
                path = os.path.join(dirpath, fn)
                if fn.endswith(".txt") and path not in known:
                    print(f"STALE {path}")
                    bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
