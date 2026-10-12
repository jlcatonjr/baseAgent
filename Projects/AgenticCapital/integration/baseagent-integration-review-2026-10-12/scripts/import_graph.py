"""Static import graph of the AgenticCapital ZI work against baseAgent's layers (python3 <this> from the repo root).

For every Python file in the ZI work it records each import of a baseAgent module (including imports inside
functions), and, for module aliases (`import models.zi_traders as Z`), every attribute the file uses on the alias
(`Z.ZIMarketModel`). Output: data/import-graph.json. Standard library only; reads files, runs nothing."""
import ast, json, pathlib, collections

ROOT = pathlib.Path(__file__).resolve().parents[5]
OUT = pathlib.Path(__file__).resolve().parents[1] / "data" / "import-graph.json"

SCOPE = {   # component -> globs (repo-relative)
    "experiment1/sim": ["Projects/AgenticCapital/experiment1/sim/*.py"],
    "experiment1/analysis": ["Projects/AgenticCapital/experiment1/analysis/*.py"],
    "experiment1/spec": ["Projects/AgenticCapital/experiment1/spec/*.py"],
    "production layer": ["experiments/agenticcapital_production/*.py"],
    "harness": ["experiments/harness/*.py"],
    "models/cda": ["models/cda/*.py"],
    "models/zi_traders": ["models/zi_traders.py"],
}
LAYERS = [  # (prefix, layer) — first match wins
    ("baseagent.checks", "core: checks and schemas"), ("baseagent.schemas", "core: checks and schemas"),
    ("baseagent.trace", "core: trace"), ("baseagent.space", "core: space"),
    ("baseagent", "core: agent, capability, model, scheduler"),
    ("augment.backends", "augment: backends"), ("augment.manager", "augment: capability manager"),
    ("augment.caveat", "augment: caveats"), ("augment.llm_choice", "augment: LLM decision protocol"),
    ("augment.llm_params", "augment: LLM parameters"), ("augment.harness", "augment: minimal harness"),
    ("augment.validity", "augment: validity gates"), ("augment.live_goose", "augment: Goose harness"),
    ("augment", "augment: other"),
    ("models.zi_traders", "models: ZI market"), ("models.cda", "models: CDA package"), ("models", "models: other"),
    ("experiments.agenticcapital_production", "production layer"), ("experiments.harness", "harness"),
    ("experiments", "experiments: other"),
]
LOCAL_SIBLINGS = {"prompts", "ac_sim", "diagnostics", "screen", "run_controls", "make_golden", "analysis", "analyze",
                  "calibration", "planner", "simengine", "freeze_analysis", "production_check", "stats_checks",
                  "bootstrap_calibration", "collapse_illustration", "dryrun"}

def layer(mod):
    for p, l in LAYERS:
        if mod == p or mod.startswith(p + "."):
            return l
    return None

def resolve_rel(path, node):
    """Resolve `from .x import y` inside a package to an absolute module name."""
    rel = path.relative_to(ROOT).with_suffix("")
    parts = list(rel.parts)[:-1]
    if node.level:
        parts = parts[: len(parts) - (node.level - 1)] if node.level > 1 else parts
        base = ".".join(parts)
        return f"{base}.{node.module}" if node.module else base
    return node.module

files = []
for comp, globs in SCOPE.items():
    for g in globs:
        for p in sorted(ROOT.glob(g)):
            if p.name.startswith("test_") or p.name == "__init__.py" and comp != "production layer":
                kind = "test" if p.name.startswith("test_") else "init"
            else:
                kind = "source"
            files.append((comp, p, kind))

edges = []
uses = {"source": collections.defaultdict(lambda: collections.defaultdict(set)),
        "test": collections.defaultdict(lambda: collections.defaultdict(set))}
per_file = []
for comp, p, kind in files:
    tree = ast.parse(p.read_text(), filename=str(p))
    bucket = uses["test" if kind == "test" else "source"]
    # every alias binding in the file, baseAgent or not: an alias bound to two modules is ambiguous and skipped
    bindings = collections.defaultdict(set)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                bindings[a.asname or a.name.split(".")[0]].add(a.name)
        elif isinstance(node, ast.ImportFrom):
            for a in node.names:
                bindings[a.asname or a.name].add(f"{node.module}.{a.name}")
    ambiguous = {k for k, v in bindings.items() if len(v) > 1}
    aliases = {}
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if layer(a.name):
                    aliases[a.asname or a.name.split(".")[0]] = a.name
                    imported.append({"module": a.name, "names": [], "line": node.lineno,
                                     "toplevel": node.col_offset == 0})
        elif isinstance(node, ast.ImportFrom):
            mod = resolve_rel(p, node) if node.level else node.module
            if mod and mod.startswith("models.cda") is False and str(p).find("/models/cda/") >= 0 and node.level:
                pass
            if mod and layer(mod):
                names = [a.name for a in node.names]
                for a in node.names:
                    full = f"{mod}.{a.name}"
                    if layer(full) and full.count(".") >= 1:
                        aliases[a.asname or a.name] = full if any(full.startswith(x) for x in (
                            "experiments.agenticcapital_production.", "augment.", "baseagent.", "models.cda.")) and a.name.islower() else mod
                    bucket[mod][a.name].add(str(p.relative_to(ROOT)))
                imported.append({"module": mod, "names": names, "line": node.lineno, "toplevel": node.col_offset == 0})
    for node in ast.walk(tree):
        if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in aliases
                and node.value.id not in ambiguous):
            bucket[aliases[node.value.id]][node.attr].add(str(p.relative_to(ROOT)))
    rel = str(p.relative_to(ROOT))
    # do not count a package importing itself as integration
    own = rel.replace("/", ".").removesuffix(".py")
    ext = [i for i in imported if not own.startswith(".".join(i["module"].split(".")[:2]))]
    per_file.append({"file": rel, "component": comp, "kind": kind,
                     "baseagent_imports": [dict(i, layer=layer(i["module"])) for i in ext]})
    for i in ext:
        edges.append({"from_component": comp, "file": rel, "kind": kind, "module": i["module"], "layer": layer(i["module"]),
                      "names": i["names"], "line": i["line"], "deferred_import": not i["toplevel"]})

matrix = collections.defaultdict(lambda: collections.defaultdict(int))
for e in edges:
    if e["kind"] == "source":
        matrix[e["from_component"]][e["layer"]] += 1
out = {"schema": "integration-import-graph/v1", "date": "2026-10-12", "root_commit_note": "working tree at main 8dabd90",
       "scope": SCOPE, "files": per_file, "edges": edges,
       "matrix_source_files": {c: dict(v) for c, v in matrix.items()},
       "symbols_used": {m: {n: sorted(fs) for n, fs in sorted(v.items())} for m, v in sorted(uses["source"].items())},
       "symbols_used_by_tests": {m: {n: sorted(fs) for n, fs in sorted(v.items())} for m, v in sorted(uses["test"].items())}}
OUT.write_text(json.dumps(out, indent=1) + "\n")
print(json.dumps(out["matrix_source_files"], indent=1))
for m in sorted(out["symbols_used"]):
    if m.startswith(("baseagent", "models", "augment")):
        print(m, "->", sorted(out["symbols_used"][m]))
