"""dagtool — auditable directed acyclic graphs for baseAgent (standard library only; renders with Graphviz `dot`).

A graph is a JSON spec (`specs/*.json`, hand-curated) or the output of an extractor (`extract/*.py`, derived from code
or from a runtime trace). Every spec is validated before it is drawn, and the build fails closed on any error:

  schema      required keys; unique node ids; edge endpoints exist; kinds and relations from the vocabulary below
  evidence    every curated node and edge cites `path` (+ optional `lines` "a-b,c") that exists in the repository;
              an `expect` string, when given, must occur within the cited lines (so a citation cannot silently drift)
  acyclic     Kahn's algorithm; a cycle is reported as an explicit path
  layering    if the spec declares `layer_order` (cluster ids, top to bottom), no edge may point from a lower layer to a
              higher one
  warnings    isolated nodes, edges implied by a longer path (transitive redundancy), graphs over the size budget

Each validated graph is written as DOT and SVG to `out/`, with a legend of the kinds and relations it uses, and its
audit record (counts, checks, warnings, the sha256 of its input) is merged into `out/audit.json`.

Usage: python3 figures/dags/dagtool.py [spec.json ...]   (default: every spec in specs/ and out/extracted/)
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = HERE / "out"
SIZE_BUDGET = 45  # nodes; above this a graph is hard to read and should be split by level

# ---------------------------------------------------------------------------------------------- vocabulary
# Every relation reads "FROM <rel> TO" and points in the direction of dependency, authority or time, so a correct
# graph of that kind is acyclic. Return values and replies are never edges (they would create cycles).
RELATIONS = {
    "imports":    {"label": "imports", "style": "solid", "color": "#52514e"},
    "imports_deferred": {"label": "imports inside a function", "style": "dotted", "color": "#8a8984"},
    "violates":   {"label": "points up a layer (disclosed; not used for layout or the acyclic check)", "style": "dashed",
                   "color": "#b42323", "exempt": True, "constraint": False},
    "subclasses": {"label": "extends", "style": "solid", "color": "#4a3aa7", "arrowhead": "empty"},
    "owns":       {"label": "owns", "style": "solid", "color": "#0b6e4f", "arrowhead": "diamond"},
    "grants":     {"label": "grants", "style": "bold", "color": "#1c5cab", "arrowhead": "normal"},
    "mints":      {"label": "creates (mints)", "style": "bold", "color": "#7a3e9d", "arrowhead": "vee"},
    "holds":      {"label": "is held in", "style": "solid", "color": "#2a78d6", "arrowhead": "odot"},
    "wraps":      {"label": "is wrapped by", "style": "dashed", "color": "#0b6e4f", "arrowhead": "empty"},
    "carries":    {"label": "is carried by", "style": "dashed", "color": "#8a5a00", "arrowhead": "odiamond"},
    "evaluates":  {"label": "is evaluated by", "style": "solid", "color": "#8a5a00", "arrowhead": "tee"},
    "mediates":   {"label": "mediates", "style": "solid", "color": "#8a5a00"},
    "calls":      {"label": "calls", "style": "solid", "color": "#52514e"},
    "precedes":   {"label": "then", "style": "solid", "color": "#0b0b0b"},
    "reads":      {"label": "is read directly by", "style": "dashed", "color": "#b42323"},
    "writes":     {"label": "writes", "style": "solid", "color": "#b42323"},
    "produces":   {"label": "produces", "style": "solid", "color": "#0b6e4f"},
    "feeds":      {"label": "feeds", "style": "solid", "color": "#0b6e4f"},
    "gates":      {"label": "gates", "style": "bold", "color": "#b42323", "arrowhead": "tee"},
    "recorded_in": {"label": "is recorded in", "style": "dotted", "color": "#52514e", "arrowhead": "odot"},
    "implements": {"label": "implements", "style": "dashed", "color": "#4a3aa7", "arrowhead": "empty"},
    "depends_on": {"label": "needs", "style": "solid", "color": "#52514e"},
    "replaces":   {"label": "stands in for", "style": "dotted", "color": "#b42323"},
    "verifies":   {"label": "checks", "style": "dotted", "color": "#0b6e4f"},
}
KINDS = {
    "package":     {"shape": "folder", "fill": "#f4f3f0"},
    "module":      {"shape": "note", "fill": "#ffffff"},
    "class":       {"shape": "box", "fill": "#ffffff"},
    "root":        {"shape": "doubleoctagon", "fill": "#e3f3e3"},
    "agent":       {"shape": "box", "fill": "#e7eef8", "style": "rounded,filled"},
    "capability":  {"shape": "box", "fill": "#cde2fb", "style": "rounded,filled,bold"},
    "institution": {"shape": "box3d", "fill": "#fdf0d2"},
    "process":     {"shape": "box", "fill": "#ffffff", "style": "rounded,filled"},
    "decision":    {"shape": "diamond", "fill": "#fdf0d2"},
    "data":        {"shape": "cylinder", "fill": "#f4f3f0"},
    "external":    {"shape": "box", "fill": "#fbe3e3", "style": "rounded,filled,dashed"},
    "experiment":  {"shape": "box", "fill": "#f4f3f0", "style": "filled"},
    "contract":    {"shape": "component", "fill": "#ecebf8"},
    "work":        {"shape": "box", "fill": "#ffffff", "style": "rounded,filled"},
    "planned":     {"shape": "box", "fill": "#ffffff", "style": "rounded,dashed"},
    "unused":      {"shape": "box", "fill": "#ffffff", "style": "dashed", "fontcolor": "#6b6a66"},
    "cycle":       {"shape": "box", "fill": "#fff3c4", "style": "filled", "peripheries": 2},
    "stub":        {"shape": "box", "fill": "#fbe3e3", "style": "rounded,filled,dashed"},
}
STATUS_STYLE = {"native": "#256abf", "adapted": "#86b6ef", "parallel": "#ffffff", "unused": "#ffffff", "hosted": "#ece3f5"}
STATUS_BORDER = {"native": ("#256abf", 1), "adapted": ("#256abf", 2), "parallel": ("#256abf", 2), "unused": ("#8a8984", 1),
                 "hosted": ("#7a3e9d", 2)}
STATUS_TEXT = {"native": "uses baseAgent natively", "adapted": "uses baseAgent through a workaround",
               "parallel": "own code instead of baseAgent's", "unused": "not used", "hosted": "experiment code hosted in baseAgent"}
SPAN_MAX = 20   # curated evidence may cite at most this many lines
EXPECTED_DOT = "2.50.0"


class SpecError(Exception):
    pass


# ---------------------------------------------------------------------------------------------- evidence
_file_cache: dict[str, list[str]] = {}
_REV_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]*")      # a tag, branch or commit; never a leading "-"


def _lines_of(path: str, rev: str | None = None) -> list[str] | None:
    """The lines of `path` in the working tree, or, with `rev`, as committed at that revision (`git show rev:path`).
    A revision lets a graph of pinned code (e.g. Experiment 1 at v0.1.0) cite the code it traced after the working
    tree has moved on."""
    if rev is not None and not _REV_RE.fullmatch(rev):
        return None                                   # never pass an option-like or odd revision to git
    key = f"{rev}:{path}" if rev else path
    if key not in _file_cache:
        if rev:
            r = subprocess.run(["git", "-C", str(REPO), "show", f"{rev}:{path}"], capture_output=True)
            if r.returncode != 0:
                return None
            _file_cache[key] = r.stdout.decode(errors="replace").splitlines()
        else:
            p = REPO / path
            if not p.is_file():
                return None
            try:
                _file_cache[key] = p.read_text(errors="replace").splitlines()
            except OSError:
                return None
    return _file_cache[key]


def _ranges(spec: str, n: int) -> list[tuple[int, int]]:
    out = []
    for part in str(spec).split(","):
        part = part.strip()
        if not part:
            continue
        a, _, b = part.partition("-")
        lo, hi = int(a), int(b or a)
        if lo < 1 or hi < lo or hi > n:
            raise ValueError(f"line range {part} outside 1..{n}")
        out.append((lo, hi))
    return out


# Inputs the public repository leaves out on purpose: the private integration data, and tags from before the public
# history (v1.4.0). Evidence citing them is reported as unavailable, not as drift; where present it is checked in full.
PRIVATE_PREFIXES = ("Projects/AgenticCapital/integration/",)
UNAVAILABLE: list[str] = []


def _unavailable(path: str, rev: str | None) -> bool:
    if rev:
        if not _REV_RE.fullmatch(rev):
            return False
        r = subprocess.run(["git", "-C", str(REPO), "rev-parse", "-q", "--verify", f"{rev}^{{commit}}"],
                           capture_output=True)
        return r.returncode != 0
    return path.startswith(PRIVATE_PREFIXES) and not (REPO / path).exists()


def check_evidence(ev: dict, where: str, errors: list[str], strict: bool = False) -> None:
    path = ev.get("path")
    if not path:
        errors.append(f"{where}: evidence without path")
        return
    rev = ev.get("rev")
    if not rev and (path.endswith("/") or (REPO / path).is_dir()):
        if not (REPO / path).is_dir():
            errors.append(f"{where}: directory {path} not found")
        elif strict:
            errors.append(f"{where}: curated evidence must cite a file and lines, not the directory {path}")
        return
    if strict:
        if not ev.get("lines"):
            errors.append(f"{where}: curated evidence must give lines ({path})")
        if len(ev.get("expect") or "") < 6:
            errors.append(f"{where}: curated evidence needs an `expect` string of at least 6 characters ({path})")
    lines = _lines_of(path, rev)
    if lines is None and _unavailable(path, rev):
        UNAVAILABLE.append(f"{where}: {path}" + (f" at {rev}" if rev else ""))
        return                                        # private or pre-v1.4.0 input: absent from the public repo
    if lines is None:
        errors.append(f"{where}: file {path} not found" + (f" at {rev}" if rev else ""))
        return
    span = lines
    if ev.get("lines"):
        try:
            rs = _ranges(ev["lines"], len(lines))
        except ValueError as e:
            errors.append(f"{where}: {path}: {e}")
            return
        span = [l for lo, hi in rs for l in lines[lo - 1:hi]]
        if strict and sum(hi - lo + 1 for lo, hi in rs) > SPAN_MAX:
            errors.append(f"{where}: {path}:{ev['lines']} spans more than {SPAN_MAX} lines")
    if ev.get("expect") and not any(ev["expect"] in l for l in span):
        errors.append(f"{where}: {path}:{ev.get('lines', '*')} does not contain {ev['expect']!r}")


# ---------------------------------------------------------------------------------------------- validation
def validate(spec: dict) -> dict:
    errors, warnings = [], []
    for k in ("schema", "id", "title", "level", "question", "nodes", "edges"):
        if k not in spec:
            errors.append(f"missing key {k}")
    if errors:
        raise SpecError("; ".join(errors))
    curated = spec.get("provenance", {}).get("kind", "curated") == "curated"   # extracted / derived specs cite generated evidence
    clusters = {c["id"] for c in spec.get("clusters", [])}
    ids = [n["id"] for n in spec["nodes"]]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        errors.append(f"duplicate node ids {sorted(dup)}")
    nodes = {n["id"]: n for n in spec["nodes"]}
    for n in spec["nodes"]:
        if n.get("kind") not in KINDS:
            errors.append(f"node {n['id']}: unknown kind {n.get('kind')!r}")
        if n.get("cluster") and n["cluster"] not in clusters:
            errors.append(f"node {n['id']}: unknown cluster {n['cluster']!r}")
        if n.get("status") and n["status"] not in STATUS_STYLE:
            errors.append(f"node {n['id']}: unknown status {n['status']!r}")
        evs = n.get("evidence") or []
        if curated and not evs and n.get("kind") not in ("external",):
            errors.append(f"node {n['id']}: no evidence")
        for ev in evs:
            check_evidence(ev, f"node {n['id']}", errors, strict=curated)
    seen = set()
    for i, e in enumerate(spec["edges"]):
        w = f"edge {e.get('from')}->{e.get('to')}"
        if e.get("from") not in nodes or e.get("to") not in nodes:
            errors.append(f"{w}: endpoint not a node")
            continue
        if e["from"] == e["to"]:
            errors.append(f"{w}: self-loop")
        if e.get("rel") not in RELATIONS:
            errors.append(f"{w}: unknown relation {e.get('rel')!r}")
        key = (e["from"], e["to"], e.get("rel"))
        if key in seen:
            errors.append(f"{w}: duplicate edge")
        seen.add(key)
        evs = e.get("evidence") or []
        if curated and not evs:
            errors.append(f"{w}: no evidence")
        for ev in evs:
            check_evidence(ev, w, errors, strict=curated)
    cites = {}
    for e in spec["edges"]:
        for ev in e.get("evidence") or []:
            cites.setdefault((ev.get("path"), ev.get("lines")), []).append(f"{e['from']}->{e['to']}")
    reused = {f"{p}:{l}": v for (p, l), v in cites.items() if len(v) > 2 and l}
    # acyclicity (Kahn) with an explicit cycle when it fails; exempt relations (disclosed exceptions) are left out
    adj = {i: [] for i in nodes}
    indeg = {i: 0 for i in nodes}
    for e in spec["edges"]:
        if e.get("from") in nodes and e.get("to") in nodes and not RELATIONS.get(e.get("rel"), {}).get("exempt"):
            adj[e["from"]].append(e["to"])
            indeg[e["to"]] += 1
    order, frontier, deg = [], [i for i in nodes if indeg[i] == 0], dict(indeg)
    while frontier:
        v = frontier.pop()
        order.append(v)
        for w in adj[v]:
            deg[w] -= 1
            if deg[w] == 0:
                frontier.append(w)
    if len(order) != len(nodes):
        errors.append("cycle: " + " -> ".join(find_cycle(adj, [i for i in nodes if deg[i] > 0])))
    # layering
    lo = spec.get("layer_order")
    if lo:
        rank = {c: i for i, c in enumerate(lo)}
        for e in spec["edges"]:
            if RELATIONS.get(e.get("rel"), {}).get("exempt") or spec.get("layer_rule") is False:
                continue
            a, b = nodes.get(e["from"], {}).get("cluster"), nodes.get(e["to"], {}).get("cluster")
            if a in rank and b in rank and rank[a] > rank[b]:
                errors.append(f"layering: {e['from']} ({a}) -> {e['to']} ({b}) points upward")
    # warnings
    touched = {e["from"] for e in spec["edges"]} | {e["to"] for e in spec["edges"]}
    iso = [i for i in nodes if i not in touched]
    allow = set(spec.get("allow_warnings", []))
    if iso and len(nodes) > 1 and "isolated" not in allow:
        warnings.append(f"isolated nodes: {iso}")
    if not errors and "transitive" not in allow:
        red = transitive_redundant(adj, spec["edges"])
        if red:
            warnings.append(f"edges implied by a longer path: {red[:8]}{' …' if len(red) > 8 else ''}")
    if reused:
        warnings.append(f"one citation supports several edges: {dict(list(reused.items())[:3])}")
    if len(nodes) > SIZE_BUDGET:
        warnings.append(f"{len(nodes)} nodes exceeds the size budget of {SIZE_BUDGET}; consider splitting by level")
    depth = longest_path_depth(adj, order) if len(order) == len(nodes) else None
    exempt = sum(1 for e in spec["edges"] if RELATIONS.get(e.get("rel"), {}).get("exempt"))
    return {"errors": errors, "warnings": warnings, "nodes": len(nodes), "edges": len(spec["edges"]), "disclosed_exceptions": exempt,
            "depth": depth, "topological_order": order if not errors else None}


def find_cycle(adj, candidates):
    colour, stack = {}, []

    def dfs(v):
        colour[v] = 1
        stack.append(v)
        for w in adj[v]:
            if colour.get(w) == 1:
                return stack[stack.index(w):] + [w]
            if not colour.get(w):
                c = dfs(w)
                if c:
                    return c
        colour[v] = 2
        stack.pop()
        return None

    for v in candidates:
        if not colour.get(v):
            c = dfs(v)
            if c:
                return c
    return candidates


def transitive_redundant(adj, edges):
    """Edges u->v such that v is also reachable from u by a path of length >= 2 of the SAME relation (an edge of a
    different relation says something different, e.g. 'grants' beside 'mints then holds')."""
    by_rel = {}
    edges = [e for e in edges if not RELATIONS.get(e["rel"], {}).get("exempt")]
    for e in edges:
        by_rel.setdefault(e["rel"], {}).setdefault(e["from"], []).append(e["to"])
    out = []
    for e in edges:
        u, v = e["from"], e["to"]
        adj = by_rel[e["rel"]]
        adj = {k: adj.get(k, []) for k in set(adj) | {u}}
        stack, seen = [w for w in adj.get(u, []) if w != v], set()
        while stack:
            x = stack.pop()
            if x == v:
                out.append(f"{u}->{v}")
                break
            if x in seen:
                continue
            seen.add(x)
            stack.extend(adj.get(x, []))
    return out


def longest_path_depth(adj, order):
    d = {v: 0 for v in order}
    for v in order:
        for w in adj[v]:
            d[w] = max(d[w], d[v] + 1)
    return max(d.values()) if d else 0


# ---------------------------------------------------------------------------------------------- rendering
def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def wrap(text: str, width: int = 110) -> str:
    out = []
    for para in str(text).split("\n"):
        line = ""
        for w in para.split(" "):
            if line and len(line) + 1 + len(w) > width:
                out.append(line); line = w
            else:
                line = (line + " " + w) if line else w
        out.append(line)
    return "\n".join(out)


def to_dot(spec: dict) -> str:
    lay = spec.get("layout", {})
    title = wrap(spec["title"]) + "\n" + wrap(spec["question"])
    out = [f"digraph {q(spec['id'])} {{",
           f"  graph [rankdir={lay.get('rankdir', 'TB')} labelloc=t labeljust=l fontname=Helvetica fontsize=16 nodesep=0.35 "
           f"ranksep={lay.get('ranksep', 0.5)} pad=0.3 label={q(title)} newrank=true compound=true];",
           "  node [fontname=Helvetica fontsize=11 margin=\"0.14,0.06\"];",
           "  edge [fontname=Helvetica fontsize=9 color=\"#52514e\" arrowsize=0.8];"]
    by_cluster: dict[str | None, list[dict]] = {}
    for n in spec["nodes"]:
        by_cluster.setdefault(n.get("cluster"), []).append(n)

    def node_line(n):
        k = KINDS[n["kind"]]
        style = k.get("style", "filled")
        fill = STATUS_STYLE.get(n.get("status"), k["fill"])
        color, pen = STATUS_BORDER.get(n.get("status"), ("#3a3a37", 1))
        fontcolor = "#ffffff" if n.get("status") == "native" else k.get("fontcolor", "#0b0b0b")
        if n.get("status") == "unused":
            style = "dashed"
        elif n.get("status") == "parallel":
            style = "rounded,filled,dashed"
        label = n.get("label", n["id"])
        if n.get("status"):
            label += f"\n[{n['status']}]"
        tip = "; ".join(f"{e['path']}:{e.get('lines', '')}" for e in n.get("evidence", [])[:3])
        per = f" peripheries={k['peripheries']}" if k.get("peripheries") else ""
        return (f"    {q(n['id'])} [label={q(label)} shape={k['shape']} style={q(style)} fillcolor={q(fill)} color={q(color)} "
                f"penwidth={pen} fontcolor={q(fontcolor)}{per} tooltip={q(tip or n['kind'])}];")

    for c in spec.get("clusters", []):
        out.append(f"  subgraph {q('cluster_' + c['id'])} {{ label={q(c['label'])} style=\"rounded,filled\" "
                   f"fillcolor={q(c.get('fill', '#fafaf8'))} color=\"#c9c8c2\" fontname=\"Helvetica-Bold\" fontsize=12;")
        out += [node_line(n) for n in by_cluster.get(c["id"], [])]
        out.append("  }")
    out += [node_line(n) for n in by_cluster.get(None, [])]
    if spec.get("layer_order") and spec.get("layer_rows"):
        lo = spec["layer_order"]
        for i, c in enumerate(lo):
            members = [n["id"] for n in spec["nodes"] if n.get("cluster") == c]
            out.append(f"  {q('__L' + str(i))} [shape=point style=invis width=0];")
            if members:
                out.append("  { rank=same; " + q("__L" + str(i)) + "; " + "; ".join(q(m) for m in members) + "; }")
        for i in range(len(lo) - 1):
            out.append(f"  {q('__L' + str(i))} -> {q('__L' + str(i + 1))} [style=invis weight=50];")
    for e in spec["edges"]:
        r = RELATIONS[e["rel"]]
        lab = e.get("label", "")
        extra = " constraint=false" if r.get("constraint") is False else ""
        pen = f" penwidth={e['penwidth']}" if e.get("penwidth") else ""
        color = e.get("color", r["color"])
        out.append(f"  {q(e['from'])} -> {q(e['to'])} [style={r['style']} color={q(color)} "
                   f"arrowhead={r.get('arrowhead', 'normal')}{extra}{pen}{' label=' + q(lab) if lab else ''}];")
    # legend: a swatch for every relation, kind and status used; anchored at the bottom
    def esc(s):
        return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    rows = []
    for rname in sorted({e["rel"] for e in spec["edges"]}):
        r = RELATIONS[rname]
        dash = {"dashed": "- - -", "dotted": "· · ·", "bold": "━━━"}.get(r["style"], "───")
        rows.append(f"<TR><TD ALIGN='LEFT'><FONT COLOR='{r['color']}'>{dash}&#9654;</FONT></TD><TD ALIGN='LEFT'>{esc(r['label'])}</TD></TR>")
    for st in sorted({n["status"] for n in spec["nodes"] if n.get("status")}):
        color, pen = STATUS_BORDER[st]
        rows.append(f"<TR><TD BGCOLOR='{STATUS_STYLE[st]}' BORDER='{pen}' COLOR='{color}'> {'&#160;' * 4} </TD>"
                    f"<TD ALIGN='LEFT'>[{st}] {esc(STATUS_TEXT[st])}</TD></TR>")
    for kname in sorted({n["kind"] for n in spec["nodes"]}):
        k = KINDS[kname]
        rows.append(f"<TR><TD BGCOLOR='{k['fill']}' BORDER='1'> {'&#160;' * 4} </TD><TD ALIGN='LEFT'>{esc(kname)} ({k['shape']})</TD></TR>")
    notes = "".join(f"<TR><TD ALIGN='LEFT' COLSPAN='2'>• {esc(wrap(n, 90)).replace(chr(10), '<BR ALIGN=\'LEFT\'/>')}</TD></TR>"
                    for n in spec.get("notes", []))
    if notes:
        notes = "<TR><TD ALIGN='LEFT' COLSPAN='2'><B>What this graph leaves out or transforms</B></TD></TR>" + notes
    out.append("  subgraph cluster_legend { label=\"\" style=invis;")
    out.append(f"    legend [shape=plaintext label=<<TABLE BORDER='1' COLOR='#c9c8c2' CELLBORDER='0' CELLSPACING='2' CELLPADDING='2'>"
               f"<TR><TD ALIGN='LEFT' COLSPAN='2'><B>Legend</B></TD></TR>{''.join(rows)}{notes}"
               f"<TR><TD ALIGN='LEFT' COLSPAN='2'><FONT COLOR='#52514e'>source: {esc(spec['id'])}.json</FONT></TD></TR></TABLE>>];")
    out.append("  }")
    out.append("  { rank=sink; legend; }")
    out.append("}")
    return "\n".join(out) + "\n"


def build(paths: list[pathlib.Path]) -> int:
    OUT.mkdir(exist_ok=True)
    audit_path = OUT / "audit.json"
    audit = json.loads(audit_path.read_text()) if audit_path.exists() else {"schema": "baseagent-dag-audit/v1", "graphs": {}}
    dot = shutil.which("dot")
    audit["renderer"] = (subprocess.run([dot, "-V"], capture_output=True, text=True).stderr.strip() if dot else "none")
    if EXPECTED_DOT not in audit["renderer"]:
        print(f"WARN renderer is {audit['renderer']!r}, not graphviz {EXPECTED_DOT}: SVGs will differ from the recorded ones")
    failed = 0
    for p in paths:
        spec = json.loads(p.read_text())
        try:
            res = validate(spec)
        except SpecError as e:
            res = {"errors": [str(e)], "warnings": []}
        rec = {"source": str(p.relative_to(REPO)), "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
               "title": spec.get("title"), "level": spec.get("level"),
               "provenance": spec.get("provenance", {"kind": "curated"}), **{k: v for k, v in res.items() if k != "topological_order"}}
        if res["errors"]:
            failed += 1
            rec["status"] = "FAILED"
            print(f"FAIL {spec.get('id', p.name)}:\n  " + "\n  ".join(res["errors"]))
        else:
            d = to_dot(spec)
            (OUT / f"{spec['id']}.dot").write_text(d)
            if dot:
                r = subprocess.run([dot, "-Tsvg", "-o", str(OUT / f"{spec['id']}.svg")], input=d, text=True, capture_output=True)
                if r.returncode != 0:
                    failed += 1
                    rec["status"] = "RENDER-FAILED"
                    rec["errors"] = [r.stderr.strip()]
                    print(f"RENDER FAIL {spec['id']}: {r.stderr.strip()}")
                    audit["graphs"][spec.get("id", p.stem)] = rec
                    continue
            rec["status"] = "ok"
            rec["dot_sha256"] = hashlib.sha256(d.encode()).hexdigest()
            svg = OUT / f"{spec['id']}.svg"
            if svg.exists():
                rec["svg_sha256"] = hashlib.sha256(svg.read_bytes()).hexdigest()
            print(f"ok   {spec['id']}: {res['nodes']} nodes, {res['edges']} edges, depth {res['depth']}"
                  + (f"  WARN {res['warnings']}" if res["warnings"] else ""))
        audit["graphs"][spec.get("id", p.stem)] = rec
    audit_path.write_text(json.dumps(audit, indent=1, sort_keys=True) + "\n")
    return failed


if __name__ == "__main__":
    args = [pathlib.Path(a).resolve() for a in sys.argv[1:]]
    if not args:
        args = sorted((HERE / "specs").glob("*.json")) + sorted((OUT / "extracted").glob("*.json"))
    sys.exit(1 if build(args) else 0)
