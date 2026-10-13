"""Write out/index.html: the DAG gallery with two tab layers (python3 figures/dags/gallery.py; build_all.py calls it).

Layer 1 = broad subjects, layer 2 = the graphs under each, both taken from gallery.json (chosen with Jim, 2026-10-12).
Fails if gallery.json does not list every built graph exactly once. The tabs follow the ARIA tabs pattern (arrow keys,
Home/End, one tab stop per row) and write a deep link (#subject/graph) to the address bar. Without JavaScript every
panel is shown in order, which is also how the page prints.
"""
from __future__ import annotations

import html
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"
E = html.escape

CSS = """
:root{color-scheme:light;--bg:#fcfcfb;--s:#fff;--s2:#f4f3f0;--b:#dddcd7;--t:#0b0b0b;--t2:#52514e;--l:#1c5cab;--sel:#1c5cab;--selt:#fff}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){color-scheme:dark;--bg:#141413;--s:#1a1a19;--s2:#242422;--b:#3a3a37;--t:#fff;--t2:#c3c2b7;--l:#86b6ef;--sel:#86b6ef;--selt:#0b0b0b}}
:root[data-theme="dark"]{color-scheme:dark;--bg:#141413;--s:#1a1a19;--s2:#242422;--b:#3a3a37;--t:#fff;--t2:#c3c2b7;--l:#86b6ef;--sel:#86b6ef;--selt:#0b0b0b}
*{box-sizing:border-box} body{margin:0;background:var(--bg);color:var(--t);font:16px/1.5 system-ui,-apple-system,sans-serif} a{color:var(--l)}
.w{max-width:1240px;margin:0 auto;padding:16px 16px 64px} h1{margin:8px 0} .intro{color:var(--t2);font-size:.92rem}
code{font-size:.85em;overflow-wrap:anywhere} li{font-size:.85rem;overflow-wrap:anywhere} p{overflow-wrap:anywhere}
[role=tablist]{display:flex;flex-wrap:wrap;gap:6px}
.tl1{border-bottom:2px solid var(--b);padding-bottom:8px;margin-top:16px}
.tl2{margin:12px 0 8px;padding:8px;background:var(--s2);border-radius:8px}
button[role=tab]{font:inherit;cursor:pointer;border:1px solid var(--b);background:var(--s);color:var(--t);border-radius:8px;padding:6px 12px}
.t1{font-weight:650;font-size:1rem} .t2{font-size:.9rem;padding:4px 10px}
button[role=tab][aria-selected=true]{background:var(--sel);color:var(--selt);border-color:var(--sel)}
button[role=tab]:focus-visible,[role=tabpanel]:focus-visible,a:focus-visible,summary:focus-visible{outline:3px solid var(--l);outline-offset:2px}
.n{font-size:.78rem;opacity:.85;font-weight:500} .blurb{color:var(--t2);margin:12px 0 0}
.p2{background:var(--s);border:1px solid var(--b);border-radius:8px;padding:4px 16px 16px;margin-top:8px}
.gt{margin:12px 0 4px;font-size:1.05rem} .meta{color:var(--t2);font-size:.86rem} .ok{font-weight:650}
.img{overflow:auto;background:#fff;border-radius:6px;padding:8px;margin-top:8px;max-height:80vh}
.img img{max-width:100%;height:auto;display:block}
.js .nojs-h{display:none} .js [role=tabpanel][hidden]{display:none} html:not(.js) [role=tablist]{display:none}
.themebtn{float:right;font:inherit;font-size:.85rem;padding:4px 10px;border-radius:6px;border:1px solid var(--b);background:var(--s);color:var(--t);cursor:pointer}
footer{margin-top:32px;color:var(--t2);font-size:.88rem}
@media print{.themebtn,[role=tablist]{display:none} .js [role=tabpanel][hidden]{display:block} .img{max-height:none} .js .nojs-h{display:block}}
"""

JS = """
(function () {
  "use strict";
  var root = document.documentElement, btn = document.getElementById("themebtn");
  function cur() { var t = root.getAttribute("data-theme"); if (t) return t;
    return window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"; }
  function lab() { btn.textContent = cur() === "dark" ? "Switch to light theme" : "Switch to dark theme"; }
  btn.hidden = false; lab();
  btn.addEventListener("click", function () { root.setAttribute("data-theme", cur() === "dark" ? "light" : "dark"); lab(); });

  function select(tab, focus) {
    var tabs = Array.prototype.slice.call(tab.parentElement.querySelectorAll('[role="tab"]'));
    tabs.forEach(function (t) {
      var on = t === tab;
      t.setAttribute("aria-selected", on ? "true" : "false");
      t.tabIndex = on ? 0 : -1;
      document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
    });
    if (focus) tab.focus();
  }
  function current() {
    var gid = document.querySelector('.t1[aria-selected="true"]').dataset.group;
    var s = document.querySelector('#panel-' + gid + ' .t2[aria-selected="true"]');
    return gid + "/" + s.dataset.graph;
  }
  function writeHash() { var h = "#" + current(); if (location.hash !== h) history.replaceState(null, "", h); }
  document.querySelectorAll('[role="tablist"]').forEach(function (list) {
    var tabs = Array.prototype.slice.call(list.querySelectorAll('[role="tab"]'));
    tabs.forEach(function (t, i) {
      t.addEventListener("click", function () { select(t, false); writeHash(); });
      t.addEventListener("keydown", function (e) {
        var j = null;
        if (e.key === "ArrowRight") j = (i + 1) % tabs.length;
        else if (e.key === "ArrowLeft") j = (i - 1 + tabs.length) % tabs.length;
        else if (e.key === "Home") j = 0;
        else if (e.key === "End") j = tabs.length - 1;
        if (j !== null) { e.preventDefault(); select(tabs[j], true); writeHash(); }
      });
    });
    select(list.querySelector('[aria-selected="true"]') || tabs[0], false);
  });
  function fromHash() {
    var m = /^#([\\w-]+)(?:\\/([\\w-]+))?$/.exec(location.hash || "");
    if (!m) return;
    var g = document.getElementById("tab-" + m[1]);
    if (!g) return;
    select(g, false);
    if (m[2]) { var s = document.getElementById("tab-" + m[1] + "-" + m[2]); if (s) select(s, false); }
  }
  fromHash();
  window.addEventListener("hashchange", fromHash);
})();
"""


def load_specs():
    specs = {}
    for p in sorted((HERE / "specs").glob("*.json")) + sorted((OUT / "extracted").glob("*.json")) + sorted((HERE / "plan").glob("*.json")):
        s = json.loads(p.read_text())
        specs[s["id"]] = (s, p)
    return specs


def card(s, a):
    prov = s.get("provenance", {})
    kind = prov.get("kind", "curated")
    how = {"extracted": f"extracted from the code by <code>{E(prov.get('generator', ''))}</code> ({len(prov.get('inputs', []))} input files)",
           "derived": f"derived from <code>{E(prov.get('source', ''))}</code>"}.get(
        kind, "curated in <code>figures/dags/specs_source.py</code>; every node and edge cites code")
    lists = [("What this graph leaves out or transforms", s.get("notes", [])),
             ("Findings recorded by the extractor", [json.dumps(f, ensure_ascii=False) for f in prov.get("findings", [])]),
             ("Validator warnings", a.get("warnings", []))]
    det = "".join(f"<details><summary>{E(t)}</summary><ul>{''.join(f'<li>{E(x)}</li>' for x in xs)}</ul></details>" for t, xs in lists if xs)
    gid = s["id"]
    return (f'<h3 class="gt">{E(s["title"])}</h3><p>{E(s["question"])}</p>'
            f'<p class="meta"><span class="ok">audit: {E(a.get("status", "not built"))}</span> · {a.get("nodes", "?")} nodes · '
            f'{a.get("edges", "?")} edges · longest path {a.get("depth", "?")} · {how} · '
            f'<a href="{E(gid)}.svg" target="_blank" rel="noopener">open full size</a> · <code>{E(gid)}</code></p>{det}'
            f'<div class="img"><img src="{E(gid)}.svg" alt="{E(s["title"])}. {E(s["question"])}" loading="lazy"></div>')


def build():
    audit = json.loads((OUT / "audit.json").read_text())
    specs = load_specs()
    gal = json.loads((HERE / "gallery.json").read_text())
    listed = [g["id"] for grp in gal["groups"] for g in grp["graphs"]]
    dup = sorted({x for x in listed if listed.count(x) > 1})
    missing, unknown = sorted(set(specs) - set(listed)), sorted(set(listed) - set(specs))
    if dup or missing or unknown:
        sys.exit(f"gallery.json: duplicates {dup}, not listed {missing}, unknown {unknown}")
    top_tabs, top_panels = [], []
    for gi, grp in enumerate(gal["groups"]):
        gk = grp["id"]
        sub_tabs, sub_panels = [], []
        for si, g in enumerate(grp["graphs"]):
            tid, pid = f"tab-{gk}-{g['id']}", f"panel-{gk}-{g['id']}"
            sub_tabs.append(f'<button role="tab" class="t2" id="{tid}" aria-controls="{pid}" aria-selected="{"true" if si == 0 else "false"}" '
                            f'tabindex="{0 if si == 0 else -1}" data-graph="{E(g["id"])}">{E(g["label"])}</button>')
            s, _ = specs[g["id"]]
            sub_panels.append(f'<section role="tabpanel" class="p2" id="{pid}" aria-labelledby="{tid}" tabindex="0">'
                              f'<p class="nojs-h"><strong>{E(g["label"])}</strong></p>{card(s, audit["graphs"].get(g["id"], {}))}</section>')
        tid, pid = f"tab-{gk}", f"panel-{gk}"
        top_tabs.append(f'<button role="tab" class="t1" id="{tid}" aria-controls="{pid}" aria-selected="{"true" if gi == 0 else "false"}" '
                        f'tabindex="{0 if gi == 0 else -1}" data-group="{E(gk)}">{E(grp["label"])} '
                        f'<span class="n">({len(grp["graphs"])} graphs)</span></button>')
        top_panels.append(f'<section role="tabpanel" class="p1" id="{pid}" aria-labelledby="{tid}">'
                          f'<h2 class="nojs-h">{E(grp["label"])}</h2><p class="blurb">{E(grp["blurb"])}</p>'
                          f'<div role="tablist" class="tl2" aria-label="{E(grp["label"])}: graphs">{"".join(sub_tabs)}</div>'
                          f'{"".join(sub_panels)}</section>')
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1"><title>baseAgent DAG Gallery</title>'
            f'<link rel="icon" href="data:,"><style>{CSS}</style>'
            '<script>document.documentElement.classList.add("js")</script></head><body><div class="w">'
            '<button class="themebtn" id="themebtn" type="button" hidden>Switch theme</button><h1>baseAgent DAG Gallery</h1>'
            '<p class="intro">Directed acyclic graphs of baseAgent and its models, built by <code>figures/dags/build_all.py</code> '
            'from code (AST and runtime traces) and from curated specs whose every node and edge cites code by file, lines and an '
            'anchor checked on every build. Every graph passed the validator, acyclic after the exceptions each graph discloses in '
            'its own legend. Method: <code>figures/dags/README.md</code>; reviews: <code>figures/dags/REVIEW.md</code>; audit: '
            f'<code>figures/dags/out/audit.json</code>; renderer {E(audit.get("renderer", ""))}. Choose a subject, then a graph; '
            'a link such as <code>#zi/M-EXP1-period</code> opens a graph directly.</p>'
            f'<div role="tablist" class="tl1" aria-label="Subjects">{"".join(top_tabs)}</div>{"".join(top_panels)}'
            '<footer><strong>Not yet drawn:</strong> the serving plane (<code>serve/</code>); the Route-W WIT worlds and Wasm '
            'confinement layers; authority over time (revocation and delegation); provenance for studies other than Experiment 1; '
            'authority graphs for Schelling, Sugarscape and Axtell.</footer></div>'
            f'<script>{JS}</script></body></html>')
    (OUT / "index.html").write_text(page)
    return len(gal["groups"]), len(listed)


if __name__ == "__main__":
    print("gallery: %d subjects, %d graphs" % build())
