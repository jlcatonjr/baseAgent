"""Draw the integration plan as graphs (python3 figures/dags/plan_source.py). Input: the plan's items.json.

  P1-integration-plan   each work item is a node; an edge says "this must be done first"; tiers are stacked layers and
                        the layer rule forbids an item from depending on a later tier
  I2-integration-target the integration graph I1 with each component moved to the depth the plan promises before the final runs

Both specs are written to figures/dags/plan/ and built by build_all.py. Evidence points at items.json (derived specs).
"""
import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
ITEMS = REPO / "Projects/AgenticCapital/integration/baseagent-integration-plan-2026-10-12/data/items.json"
OUTD = HERE / "plan"


def main():
    plan = json.loads(ITEMS.read_text())
    rel = str(ITEMS.relative_to(REPO))
    tiers = {int(k): v for k, v in plan["tiers"].items()}
    nodes, edges = [], []
    for it in plan["items"]:
        flags = []
        if it["pinned"]:
            flags.append("touches pinned files")
        if it["decision"]:
            flags.append("needs a decision")
        label = f"{it['id']} · {it['title']}\n[{it['version']}] effort {it['effort']}, risk {it['risk']}" + (f"\n({'; '.join(flags)})" if flags else "")
        nodes.append({"id": it["id"], "label": label, "kind": "planned" if it["version"] == "0.2" else "work",
                      "cluster": f"t{it['tier']}", "evidence": [{"path": rel, "expect": f'"id": "{it["id"]}"'}]})
        for d in it["depends_on"]:
            edges.append({"from": d, "to": it["id"], "rel": "precedes", "evidence": [{"path": rel, "expect": f'"id": "{it["id"]}"'}]})
    spec = {"schema": "baseagent-dag/v1", "id": "P1-integration-plan", "level": "plan",
            "title": "P1 · The integration plan as a dependency graph (from items.json)",
            "question": "In what order can the work be done? Arrow = must be done first. Tiers run left to right; dashed boxes are 0.2 work, solid boxes [0.1] work.",
            "layout": {"rankdir": "LR", "ranksep": 0.9}, "layer_order": [f"t{t}" for t in sorted(tiers)], "layer_rows": True,
            "allow_warnings": ["transitive"],
            "clusters": [{"id": f"t{t}", "label": f"Tier {t} · {tiers[t]}", "fill": ["#e9f5e9", "#eef4fc", "#fdf8ec", "#f4f3f0", "#efeafa", "#fbe3e3"][t]} for t in sorted(tiers)],
            "notes": ["Items marked [0.1] touch no pinned file and may land on the frozen 0.1 line; [0.2] items change baseAgent 0.2 only.",
                      "Experiment 1's 0.1 record (pilot, screens, controls) stays on v0.1.0; its final runs move to 0.2.0 (T5-1) once Tiers 0 to 4 are done (D21)."],
            "nodes": nodes, "edges": edges, "provenance": {"kind": "derived", "source": rel}}
    OUTD.mkdir(exist_ok=True)
    (OUTD / "P1-integration-plan.json").write_text(json.dumps(spec, indent=1, ensure_ascii=False) + "\n")

    # I2: I1 with the promised depths
    i1 = json.loads((HERE / "out/extracted/I1-integration-now.json").read_text())
    target = {}
    for it in plan["items"]:
        if it["tier"] > 4:
            continue
        for cid, change in it["components"].items():
            m = re.search(r"->\s*(native|adapted|parallel|unused)", change)
            if m:
                target[cid] = (m.group(1), it["id"])
    depth = {"native": 3, "adapted": 2, "parallel": 1, "unused": 0}
    color = {3: "#256abf", 2: "#5598e7"}
    i2 = json.loads(json.dumps(i1))
    i2["id"], i2["level"] = "I2-integration-target", "plan"
    i2["title"] = "I2 · How Experiment 1 would use baseAgent before the final runs (Tiers 0 to 4; from items.json)"
    i2["question"] = "The same graph as I1, with each component at the depth the plan promises. Compare with I1."
    i2["notes"] = [f"Changed by the plan: " + ", ".join(f"{c} → {s} ({by})" for c, (s, by) in sorted(target.items())),
                   "Components the plan leaves at I1's depth include deliberate ones: C-14 (the registered analysis is stronger than the "
                   "validity gates), C-12 and C-13 (the experiment keeps its own identity and replayable record, with "
                   "baseAgent's checks and trace export beside them), C-18 (Lean results mirrored by tested checks)."]
    for n in i2["nodes"]:
        if n["id"] in target:
            n["status"] = target[n["id"]][0]
            n["kind"] = "class"
    for e in i2["edges"]:
        if e["to"] in target:
            d = depth[target[e["to"]][0]]
            e["rel"] = "depends_on" if d >= 2 else e["rel"]
            e["color"] = color.get(d, e.get("color"))
            e["penwidth"] = 2.2 if d == 3 else 1.4
    i2["provenance"] = {"kind": "derived", "source": rel, "from": "out/extracted/I1-integration-now.json"}
    (OUTD / "I2-integration-target.json").write_text(json.dumps(i2, indent=1, ensure_ascii=False) + "\n")
    print("P1:", len(nodes), "items,", len(edges), "dependencies; I2 changes:", sorted(target))


if __name__ == "__main__":
    main()
