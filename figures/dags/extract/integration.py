"""Extract the Experiment 1 ↔ baseAgent integration graph from the integration review's data (python3 figures/dags/extract/integration.py).

Input: Projects/AgenticCapital/integration/baseagent-integration-review-2026-10-12/data/integration-matrix.json (20 rows,
each with a depth and evidence). Each baseAgent component becomes a node coloured by its depth; each part of Experiment 1
becomes a node; an edge says how that part uses the component. The mapping from component to Experiment 1 part is the
table PART below. Components the experiment does not use have no edge and a dashed outline.

  I1-integration-now   the state reviewed on 2026-10-12 (harness-a12-v5)
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _common import REPO, relocate, write_spec  # noqa: E402

MATRIX = REPO / "Projects/AgenticCapital/integration/baseagent-integration-review-2026-10-12/data/integration-matrix.json"
AC = "Projects/AgenticCapital/experiment1/sim/ac_sim.py"
PARTS = {  # Experiment 1 part -> (label, evidence)
    "driver": ("Experiment 1 period driver\nand strategies (sim/ac_sim.py)", {"path": AC, "lines": "674", "expect": "def run_period"}),
    "llm": ("Experiment 1 LLM decision\n(prompts + classify_reply)", {"path": AC, "lines": "475", "expect": "def decide_llm"}),
    "record": ("Experiment 1 event record\nand code identity", {"path": AC, "lines": "313", "expect": "def emit"}),
    "analysis": ("Experiment 1 registered analysis", {"path": "Projects/AgenticCapital/experiment1/analysis/analyze.py"}),
}
PART = {"C-01": "driver", "C-02": "driver", "C-03": "driver", "C-04": "driver", "C-05": "driver", "C-06": "driver",
        "C-07": "driver", "C-19": "driver", "C-20": "driver", "C-08": "llm", "C-09": "llm", "C-10": "llm", "C-11": "llm",
        "C-12": "record", "C-13": "record", "C-14": "analysis", "C-18": "driver"}
STATUS = {3: "native", 2: "adapted", 1: "parallel", 0: "unused", -1: "hosted"}
REL = {3: "depends_on", 2: "depends_on", 1: "replaces", -1: "depends_on"}
LAYER = {"Core": "core", "Institution": "inst", "Augmentation": "augment", "Hosted": "hosted", "Provenance": "prov",
         "Validity": "augment", "Confinement": "else", "Sibling": "else", "Formal": "else"}


def _moved(e):
    """A matrix citation, relocated past plan item T2-8's move (the matrix is a dated record and keeps its paths)."""
    path, lines = relocate(e["path"], e.get("lines"))
    return dict(e, path=path, **({"lines": lines} if lines else {}))


def main():
    rows = json.loads(MATRIX.read_text())["rows"]
    nodes = [{"id": k, "label": lab, "kind": "experiment", "cluster": "exp1", "evidence": [ev]} for k, (lab, ev) in PARTS.items()]
    edges = []
    for r in rows:
        comp = r["component"].split(" (`")[0].replace("`", "")
        words, lines_, cur = comp.split(), [], ""
        for w in words:
            if cur and len(cur) + 1 + len(w) > 24:
                lines_.append(cur); cur = w
            else:
                cur = (cur + " " + w) if cur else w
        lines_.append(cur)
        short = "\n".join(lines_)
        e0 = _moved(r["evidence"][0])
        nodes.append({"id": r["id"], "label": f"{r['id']}\n{short}", "kind": "unused" if r["depth"] == 0 else "class",
                      "cluster": LAYER[r["layer"]], "status": STATUS[r["depth"]],
                      "evidence": [{"path": e0["path"], **({"lines": e0["lines"]} if e0.get("lines") else {})}]})
        if r["depth"] != 0 and r["id"] in PART:
            rel = "verifies" if r["id"] == "C-18" else REL[r["depth"]]
            site = next((_moved(x) for x in r["evidence"] if x["path"].startswith("Projects/AgenticCapital/experiment1") or
                         x["path"].startswith(("baseagent/production", "experiments/agenticcapital_production"))), e0)
            edges.append({"from": PART[r["id"]], "to": r["id"], "rel": rel,
                          "color": {3: "#256abf", 2: "#5598e7", -1: "#7a3e9d"}.get(r["depth"], "#b42323"),
                          "penwidth": {3: 2.2, 2: 1.4}.get(r["depth"], 1.2),
                          "evidence": [{"path": site["path"], **({"lines": site["lines"]} if site.get("lines") else {})}]})
    order = ["exp1", "hosted", "prov", "augment", "inst", "core", "else"]
    labels = {"exp1": "Experiment 1 (its own code)", "hosted": "Hosted production layer", "prov": "baseAgent provenance",
              "augment": "baseAgent augmentation", "inst": "baseAgent institution", "core": "baseAgent core",
              "else": "Elsewhere (not used, or formal)"}
    write_spec({"id": "I1-integration-now", "level": "integration",
                "title": "I1 · How Experiment 1 uses baseAgent today (from the integration review's matrix)",
                "question": "Which baseAgent components does each part of Experiment 1 use, and how deeply? Arrow = uses (native / adapted / hosted) or stands in for (parallel).",
                "layout": {"rankdir": "LR"}, "allow_warnings": ["isolated"],
                "notes": ["Edge colour follows the component's depth (dark blue native, light blue adapted, purple hosted; red dotted = Experiment 1 "
                          "does its own version). Each edge cites where Experiment 1 uses the component.",
                          "Depths and evidence come from the integration review's matrix (integration-matrix.json); the part each component "
                          "serves is the table PART in extract/integration.py."],
                "clusters": [{"id": c, "label": labels[c], "fill": "#f4f3f0" if c in ("exp1", "hosted") else "#fafaf8"} for c in order],
                "nodes": nodes, "edges": edges}, "integration.py", [MATRIX, REPO / AC])
    print("I1:", len(nodes), "nodes,", len(edges), "edges")


if __name__ == "__main__":
    main()
