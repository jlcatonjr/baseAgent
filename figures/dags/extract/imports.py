"""Extract baseAgent's import structure as DAGs (python3 figures/dags/extract/imports.py).

Parses every module in scope with `ast` (nothing is imported or run). Each import of another in-scope module becomes an
edge, classified as top-level (runs when the module loads) or deferred (inside a function or class body; such imports
are how load-time cycles are usually broken). Two graphs are written to out/extracted/:

  A1-packages     package level: module edges collapsed into edges between packages (edges inside a package dropped)
  A2-core-modules module level for the framework core: baseagent, baseagent.checks, augment, augment.backends

If the edges form a cycle, its members are condensed into one node labelled as a cycle and the cycle is recorded in the
spec's provenance findings, so the drawn graph stays acyclic without hiding the cycle.
"""
import ast
import collections
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _common import REPO, write_spec  # noqa: E402

PACKAGES = [  # (package id, label, glob, module-name prefix)
    ("baseagent", "baseagent (core)", "baseagent/*.py", "baseagent"),
    ("baseagent.checks", "baseagent.checks", "baseagent/checks/*.py", "baseagent.checks"),
    ("augment", "augment", "augment/*.py", "augment"),
    ("augment.backends", "augment.backends", "augment/backends/*.py", "augment.backends"),
    ("baseagent.markets", "baseagent.markets\n(zi_traders)", "baseagent/markets/*.py", "baseagent.markets"),
    ("baseagent.markets.cda", "baseagent.markets.cda", "baseagent/markets/cda/*.py", "baseagent.markets.cda"),
    ("models.schelling", "models/schelling", "models/schelling.py", "models"),
    ("models.sugarscape", "models/sugarscape (4 files)", "models/sugarscape*.py", "models"),
    ("models.axtell_firms", "models/axtell_firms", "models/axtell_firms.py", "models"),
    ("models.ask_entry", "models/ask_entry", "models/ask_entry.py", "models"),
    ("serve", "serve", "serve/*.py", "serve"),
    ("experiments.harness", "experiments/harness", "experiments/harness/*.py", "experiments.harness"),
    ("baseagent.production", "production layer\n(baseagent.production)", "baseagent/production/*.py", "baseagent.production"),
    ("experiments.battery", "experiments/battery (py)", "experiments/battery/*.py", "experiments.battery"),
    ("experiments.dga", "experiments/dga_experiments", "experiments/dga_experiments.py", "experiments"),
    ("experiment1.sim", "Experiment 1 sim", "Projects/AgenticCapital/experiment1/sim/*.py", "experiment1.sim"),
    ("experiment1.analysis", "Experiment 1 analysis", "Projects/AgenticCapital/experiment1/analysis/*.py", "experiment1.analysis"),
]
CLUSTER = {"baseagent": "core", "baseagent.checks": "checks", "augment": "augment", "augment.backends": "augment",
           "serve": "serving", "experiments.harness": "harness", "baseagent.production": "hosted",
           "experiments.battery": "harness", "experiments.dga": "harness", "experiment1.sim": "exp1", "experiment1.analysis": "exp1"}


# T2-8: pre-0.2 import paths that resolve (as aliases) to the packaged modules
ALIASES = {"models.zi_traders": "baseagent.markets.zi_traders", "models.cda": "baseagent.markets.cda",
           "experiments.agenticcapital_production": "baseagent.production"}


# Declared layers, top to bottom. An import must point downward (importer above imported) or stay within a layer.
LAYER_ORDER = ["exp1", "harness", "serving", "hosted", "checks", "models", "augment", "core"]


def layer_of(pid):
    return CLUSTER.get(pid, "models" if pid.startswith(("models", "baseagent.markets")) else None)


def modname(path: pathlib.Path) -> str:
    rel = path.relative_to(REPO).with_suffix("")
    parts = list(rel.parts)
    if parts[:3] == ["Projects", "AgenticCapital", "experiment1"]:
        parts = ["experiment1"] + parts[3:]
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def collect():
    mods = {}  # module name -> (package id, path)
    for pid, _, glob, _ in PACKAGES:
        for p in sorted(REPO.glob(glob)):
            if p.name.startswith("test_"):
                continue
            mods[modname(p)] = (pid, p)
    return mods


def resolve(target: str, importer: str, mods: dict, level: int) -> str | None:
    if level:
        base = importer.split(".")
        pkg = base[:-1] if not (REPO / "/".join(base) / "__init__.py").exists() else base
        pkg = pkg[: len(pkg) - (level - 1)]
        target = ".".join(pkg + ([target] if target else []))
    for old, new in ALIASES.items():          # T2-8: the old checkout paths are aliases of the packaged modules
        if target == old or target.startswith(old + "."):
            target = new + target[len(old):]
    cands = [target]
    # Experiment 1's modules import their siblings by bare name (its own sys.path inserts)
    if importer.startswith("experiment1.") and "." not in target:
        cands.insert(0, importer.rsplit(".", 1)[0] + "." + target)
    for c in cands:
        while c:
            if c in mods:
                return c
            c = c.rpartition(".")[0]
    return None


def reexports(mods):
    """Names a package __init__ re-exports from its submodules: {(package, name): submodule}."""
    out = {}
    for m, (_, p) in mods.items():
        if p.name != "__init__.py":
            continue
        for node in ast.parse(p.read_text()).body:
            if isinstance(node, ast.ImportFrom) and node.level == 1 and node.module:
                for a in node.names:
                    out[(m, a.asname or a.name)] = f"{m}.{node.module}"
    return out


def deferred_nodes(tree):
    """Import nodes nested in a function or lambda (they run on call, not when the module loads). Imports at module
    level inside if/try/with blocks, and in class bodies, run at load and count as top-level."""
    out = set()

    def visit(node, in_fn):
        for ch in ast.iter_child_nodes(node):
            fn = in_fn or isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda))
            if isinstance(ch, (ast.Import, ast.ImportFrom)) and in_fn:
                out.add(id(ch))
            visit(ch, fn)
    visit(tree, False)
    return out


def edges_of(mods):
    out = []  # (importer, imported, line, deferred)
    rex = reexports(mods)
    for m, (_, p) in mods.items():
        tree = ast.parse(p.read_text(), filename=str(p))
        deferred = deferred_nodes(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                targets = [(a.name, 0) for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                targets = [((node.module or ""), node.level)] + [(((node.module + ".") if node.module else "") + a.name, node.level) for a in node.names]
            else:
                continue
            resolved = []
            for t, lvl in targets:
                r = resolve(t, m, mods, lvl)
                # `from baseagent import Agent` -> the module that defines Agent, not the package __init__ hub
                if r and isinstance(node, ast.ImportFrom) and t.rpartition(".")[0] == r and (r, t.rpartition(".")[2]) in rex:
                    r = rex[(r, t.rpartition(".")[2])]
                resolved.append((t, r))
            if isinstance(node, ast.ImportFrom) and len(resolved) > 1:
                pkg = resolved[0][1]
                names = [r for _, r in resolved[1:]]
                if pkg and all(r and r != pkg for r in names):
                    resolved = resolved[1:]          # every name resolved past the package: drop the hub edge
            seen = set()
            for t, r in resolved:
                if r and r != m and r not in seen:
                    seen.add(r)
                    out.append((m, r, node.lineno, id(node) in deferred))
    return out


def sccs(nodes, adj):
    index, low, on, stack, comps, i = {}, {}, set(), [], [], [0]

    def strong(v):
        index[v] = low[v] = i[0]; i[0] += 1; stack.append(v); on.add(v)
        for w in adj.get(v, ()):
            if w not in index:
                strong(w); low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = stack.pop(); on.discard(w); comp.append(w)
                if w == v:
                    break
            comps.append(sorted(comp))
    sys.setrecursionlimit(10000)
    for v in sorted(nodes):
        if v not in index:
            strong(v)
    return comps


def condense(node_ids, edge_list):
    """edge_list: list of (a, b, payload). Returns mapping node->representative and findings for cycles."""
    adj = collections.defaultdict(set)
    for a, b, _ in edge_list:
        adj[a].add(b)
    rep, findings = {}, []
    for comp in sccs(node_ids, adj):
        r = comp[0] if len(comp) == 1 else "cycle:" + "+".join(comp)
        for v in comp:
            rep[v] = r
        if len(comp) > 1:
            findings.append({"kind": "cycle", "members": comp})
    return rep, findings


def main():
    mods = collect()
    E = edges_of(mods)
    labels = {pid: lab for pid, lab, _, _ in PACKAGES}
    inputs = [p for _, p in mods.values()]

    # ---- A1: packages
    pe = collections.defaultdict(list)
    for a, b, line, deferred in E:
        pa, pb = mods[a][0], mods[b][0]
        if pa != pb:
            pe[(pa, pb)].append((a, line, deferred))
    present = sorted({mods[m][0] for m in mods})
    rank = {c: i for i, c in enumerate(LAYER_ORDER)}
    _, full_cycles = condense(present, [(a, b, None) for (a, b) in pe])
    findings = [dict(f, kind="cycle-before-exclusions") for f in full_cycles]
    for (a, b), occ in sorted(pe.items()):
        if rank[layer_of(a)] > rank[layer_of(b)]:
            findings.append({"kind": "upward-dependency", "from": a, "to": b,
                             "sites": [f"{mods[m][1].relative_to(REPO)}:{line}{' (deferred)' if d else ''}" for m, line, d in occ]})
    upward = {(f["from"], f["to"]) for f in findings if f["kind"] == "upward-dependency"}
    rep, cyc = condense(present, [(a, b, None) for (a, b) in pe if (a, b) not in upward])
    findings += cyc
    nodes, edges = {}, {}
    for pid in present:
        r = rep[pid]
        if r not in nodes:
            members = [x for x in present if rep[x] == r]
            files = sorted(str(mods[m][1].relative_to(REPO)) for m in mods if mods[m][0] in members)
            nodes[r] = {"id": r, "label": (labels[r] if r in labels else "CYCLE:\n" + "\n".join(members)) + f"\n({len(files)} modules)",
                        "kind": "package", "cluster": layer_of(members[0]), "evidence": [{"path": files[0]}]}
    for (a, b), occ in pe.items():
        ra, rb = rep[a], rep[b]
        if ra == rb:
            continue
        top = [o for o in occ if not o[2]]
        rel = "violates" if (a, b) in upward else "imports" if top else "imports_deferred"
        key = (ra, rb)
        ex = (top or occ)[0]
        prev = edges.get(key)
        if prev is None or (prev["rel"] == "imports_deferred" and rel == "imports"):
            edges[key] = {"from": ra, "to": rb, "rel": rel, "label": f"{len(occ)}",
                          "evidence": [{"path": str(mods[ex[0]][1].relative_to(REPO)), "lines": str(ex[1])}]}
        else:
            prev["label"] = str(int(prev["label"]) + len(occ))
    excl = [f"{f['from']} → {f['to']} at {', '.join(f['sites'])}" for f in findings if f["kind"] == "upward-dependency"]
    notes = ["Edges are collapsed from module-level imports; imports inside a package are not drawn. Edge label = import sites."]
    notes += [f"Red dashed edge points up a layer (a layering violation, drawn but not used for the acyclic check): {x}" for x in excl]
    notes += [f"Cycle on the full graph before any exclusion: {' ↔ '.join(f['members'])}" for f in findings if f["kind"] == "cycle-before-exclusions"]
    write_spec({"id": "A1-packages", "level": "architecture",
                "title": "A1 · baseAgent package dependencies (extracted from the code)",
                "question": "Which packages depend on which? Arrow = importer → imported; dotted = only inside functions; red dashed = points up a layer.",
                "notes": notes,
                "layout": {"rankdir": "TB"}, "layer_order": LAYER_ORDER, "layer_rows": True, "allow_warnings": ["transitive"],
                "clusters": [{"id": "exp1", "label": "Experiment 1 (Projects/AgenticCapital/experiment1)", "fill": "#f4f3f0"},
                             {"id": "hosted", "label": "Hosted experiment code", "fill": "#f4f3f0"},
                             {"id": "harness", "label": "Experiment runners and checks", "fill": "#fafaf8"},
                             {"id": "serving", "label": "Serving plane", "fill": "#fafaf8"},
                             {"id": "checks", "label": "Check runners (baseagent.checks)", "fill": "#e9f5e9"},
                             {"id": "models", "label": "Models", "fill": "#fdf8ec"},
                             {"id": "augment", "label": "Augmentation (LLM capability)", "fill": "#eef4fc"},
                             {"id": "core", "label": "Core", "fill": "#e9f5e9"}],
                "nodes": list(nodes.values()), "edges": list(edges.values())}, "imports.py", inputs, findings)

    # ---- A2: core modules
    core = {m for m in mods if mods[m][0] in ("baseagent", "baseagent.checks", "augment", "augment.backends")}
    ce = [(a, b, (line, d)) for a, b, line, d in E if a in core and b in core]
    rep2, f2 = condense(sorted(core), ce)
    n2, e2 = {}, {}
    for m in sorted(core):
        r = rep2[m]
        if r not in n2:
            path = str(mods[m][1].relative_to(REPO))
            n2[r] = {"id": r, "label": r if not r.startswith("cycle:") else "CYCLE:\n" + r[6:].replace("+", "\n"),
                     "kind": "module", "cluster": mods[m][0].replace(".", "_"), "evidence": [{"path": path}]}
    for a, b, (line, d) in ce:
        ra, rb = rep2[a], rep2[b]
        if ra == rb:
            continue
        rel = "imports_deferred" if d else "imports"
        k = (ra, rb)
        if k not in e2 or (e2[k]["rel"] == "imports_deferred" and rel == "imports"):
            e2[k] = {"from": ra, "to": rb, "rel": rel, "evidence": [{"path": str(mods[a][1].relative_to(REPO)), "lines": str(line)}]}
    write_spec({"id": "A2-core-modules", "level": "architecture",
                "title": "A2 · Framework core: module dependencies (extracted from the code)",
                "question": "Inside the framework core, which modules import which? Arrow = importer → imported; dotted = only inside functions.",
                "layout": {"rankdir": "TB", "ranksep": 0.35}, "allow_warnings": ["transitive", "isolated"],
                "notes": ["Names imported from a package (`from baseagent import Agent`) are resolved to the module that defines them.",
                          "Modules no other core module imports appear unconnected."],
                "clusters": [{"id": "baseagent", "label": "baseagent", "fill": "#e9f5e9"},
                             {"id": "baseagent_checks", "label": "baseagent.checks", "fill": "#e9f5e9"},
                             {"id": "augment", "label": "augment", "fill": "#eef4fc"},
                             {"id": "augment_backends", "label": "augment.backends", "fill": "#eef4fc"}],
                "nodes": list(n2.values()), "edges": list(e2.values())}, "imports.py", [mods[m][1] for m in core], f2)
    print("A1:", len(nodes), "packages,", len(edges), "edges; cycles:", findings)
    print("A2:", len(n2), "modules,", len(e2), "edges; cycles:", f2)


if __name__ == "__main__":
    main()
