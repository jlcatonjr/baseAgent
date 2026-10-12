"""Extract baseAgent's extension points as a DAG (python3 figures/dags/extract/classes.py).

Parses (ast) every module in the import extractor's scope and records each class whose base is another in-scope class.
Edges point from subclass to base ("extends"); a DAG by construction of Python's class hierarchy. The graph is cut to
the classes that descend from the framework's extension points, so the picture answers: what does each model and
experiment build on, and where?

  A5-extension-points   subclasses of Agent, Capability, Model, Scheduler, ModelBackend/Backend roots, CaveatSet, Trace
"""
import ast
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _common import REPO, write_spec  # noqa: E402
from imports import collect, layer_of  # noqa: E402

ROOTS = {"baseagent.agent:Agent", "baseagent.capability:Capability", "baseagent.model:Model", "baseagent.scheduler:Scheduler",
         "baseagent.trace:Trace"}


def main():
    mods = collect()
    classes, bases = {}, {}
    for m, (pid, p) in mods.items():
        tree = ast.parse(p.read_text(), filename=str(p))
        imported = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                module = node.module
                if node.level:                   # a relative import (the packaged market, T2-8): make it absolute
                    pkg = m.split(".") if p.name == "__init__.py" else m.split(".")[:-1]
                    module = ".".join(pkg[:len(pkg) - (node.level - 1)] + [node.module])
                for a in node.names:
                    imported[a.asname or a.name] = (module, a.name)
            elif isinstance(node, ast.Import):
                for a in node.names:
                    imported[a.asname or a.name.split(".")[0]] = (a.name, None)
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                cid = f"{m}:{node.name}"
                classes[cid] = (pid, p, node.lineno)
                bl = []
                for b in node.bases:
                    if isinstance(b, ast.Name):
                        if b.id in imported and imported[b.id][1]:
                            mod, name = imported[b.id]
                            mod = {"baseagent": None}.get(mod, mod)
                            bl.append((mod, name))
                        else:
                            bl.append((m, b.id))
                    elif isinstance(b, ast.Attribute) and isinstance(b.value, ast.Name) and b.value.id in imported:
                        bl.append((imported[b.value.id][0], b.attr))
                bases[cid] = bl
    # resolve base names to class ids ("baseagent" package re-exports: search its modules)
    by_name = {}
    for cid in classes:
        by_name.setdefault(cid.split(":")[1], []).append(cid)
    edges, ambiguous = [], []
    for cid, bl in bases.items():
        for mod, name in bl:
            cands = [c for c in by_name.get(name, []) if mod is None or c.startswith(mod + ":") or c.split(":")[0].startswith(str(mod))]
            if not cands and mod in (None, "baseagent", "augment"):
                cands = [c for c in by_name.get(name, []) if c.startswith(("baseagent", "augment"))]
            if len(cands) == 1 and cands[0] != cid:
                edges.append((cid, cands[0]))
            elif len(cands) > 1:
                ambiguous.append(f"{cid} extends {name}: {len(cands)} candidates, not drawn")
    parents = {}
    for a, b in edges:
        parents.setdefault(a, []).append(b)
    keep = set()

    def descends(c, seen=()):
        if c in ROOTS:
            return True
        return any(descends(p, seen + (c,)) for p in parents.get(c, []) if p not in seen)
    for c in classes:
        if descends(c):
            keep.add(c)
    nodes = []
    for c in sorted(keep):
        pid, p, line = classes[c]
        nodes.append({"id": c, "label": c.split(":")[1] + "\n" + c.split(":")[0], "kind": "class",
                      "cluster": layer_of(pid), "evidence": [{"path": str(p.relative_to(REPO)), "lines": str(line),
                                                               "expect": "class " + c.split(":")[1]}]})
    es = [{"from": a, "to": b, "rel": "subclasses", "evidence": [{"path": str(classes[a][1].relative_to(REPO)), "lines": str(classes[a][2])}]}
          for a, b in sorted(set(edges)) if a in keep and b in keep]
    order = ["exp1", "harness", "serving", "hosted", "checks", "models", "augment", "core"]
    labels = {"exp1": "Experiment 1", "harness": "Experiment runners and checks", "serving": "Serving plane", "hosted": "Hosted experiment code",
              "checks": "Check runners", "models": "Models", "augment": "baseAgent augmentation", "core": "baseAgent core"}
    used = [c for c in order if any(n["cluster"] == c for n in nodes)]
    write_spec({"id": "A5-extension-points", "level": "architecture",
                "title": "A5 · What builds on baseAgent's extension points (extracted from the code)",
                "question": "Which classes extend Agent, Capability, Model, Scheduler and Trace, and in which layer? Arrow = subclass → base.",
                "layout": {"rankdir": "RL", "ranksep": 0.6}, "layer_order": used, "layer_rows": False,
                "notes": ["Only classes descending from Agent, Capability, Model, Scheduler or Trace are drawn. Classes that satisfy a "
                          "protocol (such as ModelBackend) without subclassing it do not appear."] + ambiguous,
                "allow_warnings": ["transitive"],
                "clusters": [{"id": c, "label": labels[c], "fill": "#e9f5e9" if c == "core" else "#eef4fc" if c == "augment" else "#fdf8ec" if c == "models" else "#f4f3f0"} for c in used],
                "nodes": nodes, "edges": es}, "classes.py", [p for _, p in mods.values()], [{"kind": "ambiguous-base", "detail": a} for a in ambiguous])
    print("A5:", len(nodes), "classes,", len(es), "edges")


if __name__ == "__main__":
    main()
