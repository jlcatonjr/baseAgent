"""Build report/abm-best-practices-audit.html from the JSON in data/ (python3 scripts/build_report.py).

The JSON files are canonical; the HTML is generated. Everything is rendered statically (the page reads in a browser
from disk, over HTTP and in print with JavaScript off). The same JSON is embedded once, so the page's filters work
without fetching. Standard library only.

Inputs (all under data/):
  error-catalogue.json            the error catalogue (scripts/catalogue_source.py writes it)
  findings-<target>.json          one per audited target (AUDIT-PROTOCOL.md schema)
  key-findings.json               the cross-target findings the report leads with
  report-meta.json                title, dates, executive summary, sections of prose, limitations
  report-audit.json               the audit of the report itself and the revisions it led to
  probes/*.json                   probe outputs (listed, not re-run)
Outputs:
  data/audit-summary.json         computed counts (also embedded)
  report/abm-best-practices-audit.html
"""
from __future__ import annotations

import hashlib
import html
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "report" / "abm-best-practices-audit.html"

VERDICTS = ["fail", "partial", "pass", "not-tested", "n/a"]
GLYPH = {"pass": "✓", "partial": "◐", "fail": "✕", "n/a": "–", "not-tested": "?"}
LABEL = {"pass": "Pass", "partial": "Partial", "fail": "Fail", "n/a": "Not applicable", "not-tested": "Not tested"}
SEVS = ["high", "medium", "low", "none"]
TARGET_ORDER = ["architecture", "model-schelling", "model-sugarscape", "model-axtell-firms", "model-zi-traders",
                "model-cda", "experiment1"]


def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def code(s: str) -> str:
    """Escape, then render `backticks` as <code>."""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", esc(s))


def load(name: str):
    return json.loads((DATA / name).read_text())


def load_findings() -> list[dict]:
    found = {}
    for p in sorted(DATA.glob("findings-*.json")):
        d = json.loads(p.read_text())
        d["_file"] = f"data/{p.name}"
        found[d["target"]["id"]] = d
    order = [t for t in TARGET_ORDER if t in found] + sorted(t for t in found if t not in TARGET_ORDER)
    return [found[t] for t in order]


def validate(cat: dict, findings: list[dict]) -> list[str]:
    ids = [e["id"] for e in cat["errors"]]
    problems = []
    for f in findings:
        rows = [r["error_id"] for r in f["results"]]
        if sorted(rows) != sorted(ids):
            missing = sorted(set(ids) - set(rows))
            extra = sorted(set(rows) - set(ids))
            dup = sorted({r for r in rows if rows.count(r) > 1})
            problems.append(f"{f['target']['id']}: missing={missing} extra={extra} dup={dup}")
        for r in f["results"]:
            if r["verdict"] not in VERDICTS:
                problems.append(f"{f['target']['id']} {r['error_id']}: bad verdict {r['verdict']!r}")
            if r.get("severity", "none") not in SEVS:
                problems.append(f"{f['target']['id']} {r['error_id']}: bad severity {r.get('severity')!r}")
            if r["verdict"] in ("pass", "fail", "partial") and not (r.get("evidence") or r.get("probe")):
                problems.append(f"{f['target']['id']} {r['error_id']}: {r['verdict']} without evidence")
        for pr in f.get("probes", []):
            for key in ("script", "output"):
                if not (ROOT / pr[key]).exists():
                    problems.append(f"{f['target']['id']} probe {pr['id']}: missing {key} {pr[key]}")
    return problems


def summarize(cat: dict, findings: list[dict]) -> dict:
    by_target = {}
    for f in findings:
        c = {v: 0 for v in VERDICTS}
        hi = {"fail": 0, "partial": 0}
        for r in f["results"]:
            c[r["verdict"]] += 1
            if r["verdict"] in hi and r.get("severity") == "high":
                hi[r["verdict"]] += 1
        applicable = sum(c[v] for v in ("pass", "partial", "fail"))
        by_target[f["target"]["id"]] = dict(name=f["target"]["name"], kind=f["target"]["kind"], counts=c,
                                            high_fail=hi["fail"], high_partial=hi["partial"],
                                            checked=applicable,
                                            pass_share=(c["pass"] / applicable) if applicable else None,
                                            probes=len(f.get("probes", [])))
    by_cat = {}
    for e in cat["errors"]:
        k = e["category"]
        by_cat.setdefault(k, {v: 0 for v in VERDICTS})
        for f in findings:
            r = next(r for r in f["results"] if r["error_id"] == e["id"])
            by_cat[k][r["verdict"]] += 1
    totals = {v: sum(t["counts"][v] for t in by_target.values()) for v in VERDICTS}
    probe_files = sorted(p.name for p in (DATA / "probes").glob("*.json"))
    return dict(schema="abm-audit-summary/v1", catalogue_errors=len(cat["errors"]), targets=len(findings),
                cells=len(cat["errors"]) * len(findings), totals=totals,
                high_fail=sum(t["high_fail"] for t in by_target.values()),
                high_partial=sum(t["high_partial"] for t in by_target.values()),
                probe_outputs=len(probe_files),
                probe_scripts=len([p for p in (ROOT / "probes").glob("*.py") if not p.name.startswith("_") and not p.name.endswith("_common.py")]),
                by_target=by_target, by_category=by_cat,
                inputs={p.name: hashlib.sha256(p.read_bytes()).hexdigest()[:16]
                        for p in sorted(DATA.glob("*.json")) if p.name != "audit-summary.json"})


def chip(verdict: str, with_label=True) -> str:
    lab = f' <span class="vl">{LABEL[verdict]}</span>' if with_label else ""
    return f'<span class="chip v-{verdict.replace("/", "").replace(" ", "-")}" title="{LABEL[verdict]}">' \
           f'<span aria-hidden="true">{GLYPH[verdict]}</span>{lab}</span>'


def sevcell(s: str) -> str:
    if s in (None, "none"):
        return '<span class="sev s-none">None</span>'
    return f'<span class="sev s-{esc(s)}">{esc(s)}</span>'


def scale_html(meta: dict) -> str:
    rows = "".join(f'<dt>{chip(v)}</dt><dd>{code(meta["verdict_scale"][v])}</dd>' for v in VERDICTS)
    sev = "".join(f'<dt><span class="sev s-{s}">{s.capitalize()}</span></dt><dd>{code(meta["severity_scale"][s])}</dd>'
                  for s in ("high", "medium", "low"))
    return (f'<p>{code(meta["scale_intro"])}</p><h3>Verdicts</h3><dl class="scale">{rows}</dl>'
            f'<h3>Severity</h3><dl class="scale">{sev}</dl>')


def vclass(v: str) -> str:
    return "v-" + v.replace("/", "").replace(" ", "-")


def ev_html(r: dict) -> str:
    items = []
    for e in r.get("evidence") or []:
        loc = esc(e.get("path", ""))
        if e.get("lines"):
            loc += f":{esc(e['lines'])}"
        note = f" — {code(e['note'])}" if e.get("note") else ""
        items.append(f"<li><code>{loc}</code>{note}</li>")
    if r.get("probe"):
        items.append(f"<li>Probe: <code>{esc(r['probe'])}</code></li>")
    return f"<ul class='ev'>{''.join(items)}</ul>" if items else ""


def render(cat, findings, summary, keyf, meta, raudit, bib) -> str:
    cats = {c["id"]: c for c in cat["categories"]}
    errs = {e["id"]: e for e in cat["errors"]}
    tnames = {f["target"]["id"]: f["target"]["name"] for f in findings}
    short = meta.get("target_short", {})

    # ---- stat tiles
    T = summary["totals"]
    tiles = [
        (str(summary["catalogue_errors"]), "catalogue errors, in 12 categories"),
        (str(summary["targets"]), "targets audited (the framework, 5 models, Experiment 1)"),
        (str(summary["cells"]), "verdicts, one per error per target"),
        (str(T["fail"]), "fails"),
        (str(summary["high_fail"]), "high-severity fails"),
        (str(T["not-tested"]), "not tested (applies, could not be checked)"),
        (str(summary["probe_scripts"]), "probe scripts, each with JSON output"),
    ]
    tiles_html = "".join(f'<div class="tile"><div class="n">{esc(n)}</div><div class="l">{esc(l)}</div></div>'
                         for n, l in tiles)

    # ---- key findings
    kf_rows = []
    for k in keyf["findings"]:
        tg = ", ".join(short.get(t, t) for t in k["targets"])
        eids = " ".join(f'<a href="#{esc(e)}"><code>{esc(e)}</code></a>' for e in k["error_ids"])
        kf_rows.append(f"""
<article class="kf sev-{esc(k['severity'])}" id="{esc(k['id'])}">
  <header><span class="kid">{esc(k['id'])}</span> <span class="sev s-{esc(k['severity'])}">{esc(k['severity'].capitalize())}</span>
  <h3>{code(k['title'])}</h3></header>
  <p class="meta">Targets: {esc(tg)} · Catalogue: {eids} · Status: {esc(k['status'])}</p>
  <p>{code(k['finding'])}</p>
  <p><strong>Why it matters.</strong> {code(k['impact'])}</p>
  <p><strong>Proposed fix.</strong> {code(k['recommendation'])}</p>
  {ev_html(k)}
</article>""")

    # ---- matrix
    head = "".join(f'<th scope="col" class="tcol"><span>{esc(short.get(f["target"]["id"], f["target"]["id"]))}</span></th>'
                   for f in findings)
    look = {f["target"]["id"]: {r["error_id"]: r for r in f["results"]} for f in findings}
    body = []
    for cid in [c["id"] for c in cat["categories"]]:
        if body:
            body.append("</tbody>")
        body.append(f'<tbody data-cat="{cid}"><tr class="catrow" data-cat="{cid}"><th colspan="{len(findings) + 1}" scope="rowgroup">'
                    f'{esc(cid)} · {esc(cats[cid]["name"])}</th></tr>')
        for e in [e for e in cat["errors"] if e["category"] == cid]:
            cells = []
            for f in findings:
                r = look[f["target"]["id"]][e["id"]]
                tip = f'{e["id"]} × {tnames[f["target"]["id"]]}: {LABEL[r["verdict"]]}' + \
                      (f' ({r.get("severity")})' if r.get("severity") not in (None, "none") else "") + \
                      f' — {r.get("observation", "")}'
                sevmark = '<span class="hs" aria-hidden="true">!</span>' if (r.get("severity") == "high" and r["verdict"] in ("fail", "partial")) else ""
                cells.append(f'<td class="mc {vclass(r["verdict"])}" data-v="{esc(r["verdict"])}" data-s="{esc(r.get("severity", "none"))}" '
                             f'title="{esc(tip[:600])}"><a href="#r-{esc(f["target"]["id"])}-{esc(e["id"])}">'
                             f'<span aria-hidden="true">{GLYPH[r["verdict"]]}</span>{sevmark}'
                             f'<span class="sr">{esc(e["id"])}, {esc(short.get(f["target"]["id"], f["target"]["id"]))}: {LABEL[r["verdict"]]}{", high severity" if sevmark else ""}</span></a></td>')
            body.append(f'<tr data-cat="{cid}"><th scope="row" class="ename"><a href="#{esc(e["id"])}"><code>{esc(e["id"])}</code></a> '
                        f'<span class="et">{esc(e["title"])}</span></th>{"".join(cells)}</tr>')
    body.append("</tbody>")
    matrix = (f'<table class="matrix" id="matrix"><caption class="sr">Verdict for each catalogue error and target</caption>'
              f'<thead><tr><th scope="col">Error</th>{head}</tr></thead>{"".join(body)}</table>')

    # ---- per-target counts table + stacked bars
    trows = []
    for f in findings:
        s = summary["by_target"][f["target"]["id"]]
        c = s["counts"]
        total = sum(c.values())
        segs = "".join(f'<span class="seg {vclass(v)}" style="width:{100 * c[v] / total:.2f}%" title="{LABEL[v]}: {c[v]}"></span>'
                       for v in VERDICTS if c[v])
        trows.append(f'<tr><th scope="row"><a href="#t-{esc(f["target"]["id"])}">{esc(f["target"]["name"])}</a></th>'
                     + "".join(f'<td class="num">{c[v]}</td>' for v in VERDICTS)
                     + f'<td class="num">{s["high_fail"]}</td><td class="num">{s["probes"]}</td>'
                     + f'<td class="barcell"><div class="bar" role="img" aria-label="{", ".join(f"{LABEL[v]} {c[v]}" for v in VERDICTS)}">{segs}</div></td></tr>')
    counts_tbl = ('<table class="counts"><caption class="sr">Verdict counts by target</caption><thead><tr><th scope="col">Target</th>'
                  + "".join(f'<th scope="col" class="num">{chip(v, False)} {LABEL[v]}</th>' for v in VERDICTS)
                  + '<th scope="col" class="num">High-severity fails</th><th scope="col" class="num">Probes</th>'
                  + f'<th scope="col">Verdicts across the {len(cat["errors"])} errors</th></tr></thead><tbody>' + "".join(trows) + "</tbody></table>")

    # ---- per-target detail
    tdet = []
    for f in findings:
        t = f["target"]
        rows = []
        order = {v: i for i, v in enumerate(VERDICTS)}
        sev = {s: i for i, s in enumerate(SEVS)}
        for r in sorted(f["results"], key=lambda r: (order[r["verdict"]], sev.get(r.get("severity", "none"), 3), r["error_id"])):
            e = errs[r["error_id"]]
            rec = f'<p class="rec"><strong>Fix:</strong> {code(r["recommendation"])}</p>' if r.get("recommendation") else ""
            rows.append(f'<tr id="r-{esc(t["id"])}-{esc(r["error_id"])}" class="{vclass(r["verdict"])}" data-v="{esc(r["verdict"])}" data-s="{esc(r.get("severity", "none"))}" data-cat="{esc(e["category"])}">'
                        f'<td><a href="#{esc(e["id"])}"><code>{esc(e["id"])}</code></a><br><span class="small">{esc(e["title"])}</span></td>'
                        f'<td>{chip(r["verdict"])}</td><td>{sevcell(r.get("severity", "none"))}</td>'
                        f'<td>{code(r.get("observation", ""))}{rec}{ev_html(r)}</td></tr>')
        probes = "".join(f'<li><code>{esc(p.get("script", ""))}</code> → <code>{esc(p.get("output", ""))}</code>: {code(p.get("summary", ""))}</li>'
                         for p in f.get("probes", []))
        paths = ", ".join(f"<code>{esc(p)}</code>" for p in t.get("paths", []))
        tdet.append(f"""
<details class="target" id="t-{esc(t['id'])}">
<summary><h3>{esc(t['name'])}</h3> <span class="small">({esc(t['kind'])}; {sum(1 for r in f['results'] if r['verdict']=='fail')} fail, {sum(1 for r in f['results'] if r['verdict']=='partial')} partial)</span></summary>
<p>{code(f.get('summary', ''))}</p>
<p class="small">Paths: {paths}. Findings file: <code>{esc(f['_file'])}</code>. Auditor: {esc(f.get('auditor', ''))}.</p>
{'<h4>Probes</h4><ul class="probes">' + probes + '</ul>' if probes else ''}
<div class="tw"><table class="detail"><caption class="sr">All {len(cat['errors'])} verdicts for {esc(t['name'])}</caption><thead><tr><th scope="col">Error</th><th scope="col">Verdict</th><th scope="col">Severity</th><th scope="col">Observation, fix and evidence</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
</details>""")

    # ---- catalogue
    crow = []
    for e in cat["errors"]:
        srcs = ", ".join(f'<a href="#bib-{esc(s)}">{esc(s)}</a>' if s in bib else esc(s) for s in e["sources"])
        crow.append(f'<tr id="{esc(e["id"])}" data-cat="{esc(e["category"])}"><td><code>{esc(e["id"])}</code></td><td><strong>{esc(e["title"])}</strong><br>{esc(e["description"])}</td>'
                    f'<td>{esc(e["detection"])}<br><span class="small">{esc(e["test_kind"])}; applies to {esc(", ".join(e["applies_to"]))}; default severity {esc(e["severity_default"])}</span></td>'
                    f'<td class="small">{srcs}</td></tr>')
    catalogue = ('<div class="tw"><table class="cat"><thead><tr><th scope="col">Id</th><th scope="col">Error</th><th scope="col">How it is detected</th>'
                 '<th scope="col">Sources</th></tr></thead><tbody>' + "".join(crow) + "</tbody></table></div>")

    # ---- bibliography
    used = sorted({s for e in cat["errors"] for s in e["sources"] if s in bib} | set(meta.get("extra_cited", [])) & set(bib))
    bibl = "".join(f'<li id="bib-{esc(k)}"><span class="bk">[{esc(k)}]</span> {esc(bib[k])}</li>' for k in used)

    # ---- report audit
    ra = "".join(f'<tr><td><code>{esc(x["id"])}</code></td><td>{esc(x["by"])}</td><td>{code(x["finding"])}</td><td>{code(x["revision"])}</td></tr>'
                 for x in raudit["items"])

    prose = lambda key: "".join(f"<p>{code(p)}</p>" for p in meta.get(key, []))
    lim = "".join(f"<li>{code(x)}</li>" for x in meta.get("limitations", []))
    files = "".join(f"<li><code>{esc(x['path'])}</code>: {esc(x['what'])}</li>" for x in meta.get("files", []))
    ztxt = prose("zi_experiment")

    embedded = json.dumps(dict(summary=summary), ensure_ascii=False).replace("</", "<\\/")
    tmpl = (ROOT / "scripts" / "report_template.html").read_text()
    out = (tmpl.replace("{{TITLE}}", esc(meta["title"]))
           .replace("{{SUBTITLE}}", esc(meta["subtitle"]))
           .replace("{{DATE}}", esc(meta["date"]))
           .replace("{{STATUS}}", code(meta["status"]))
           .replace("{{EXEC}}", prose("executive_summary"))
           .replace("{{SCALE}}", scale_html(meta))
           .replace("{{NERR}}", str(len(cat["errors"])))
           .replace("{{NTGT}}", str(len(findings)))
           .replace("{{TILES}}", tiles_html)
           .replace("{{KEYFINDINGS}}", "".join(kf_rows))
           .replace("{{ZI}}", ztxt)
           .replace("{{ARCH}}", prose("architecture"))
           .replace("{{COUNTS}}", counts_tbl)
           .replace("{{MATRIX}}", matrix)
           .replace("{{TARGETS}}", "".join(tdet))
           .replace("{{METHOD}}", prose("method"))
           .replace("{{LIMITS}}", lim)
           .replace("{{CATALOGUE}}", catalogue)
           .replace("{{REPORTAUDIT}}", ra)
           .replace("{{FILES}}", files)
           .replace("{{BIB}}", bibl)
           .replace("{{CATOPTS}}", "".join(f'<option value="{esc(c["id"])}">{esc(c["id"])} · {esc(c["name"])}</option>' for c in cat["categories"]))
           .replace("{{DATA}}", embedded))
    left = re.findall(r"\{\{[A-Z]+\}\}", out)
    if left:
        sys.exit(f"unfilled placeholders: {left}")
    return out


def parse_bib(path: pathlib.Path) -> dict:
    """Minimal BibTeX → one-line Chicago-ish citation per key (author, year, title, venue, doi/url)."""
    out = {}
    for m in re.finditer(r"@(\w+)\{([^,]+),(.*?)\n\}", path.read_text(), re.S):
        key, body = m.group(2).strip(), m.group(3)
        f = {k.lower(): re.sub(r"[{}\\]", "", re.sub(r"\s+", " ", v)).replace("'e", "é").replace("'a", "á").replace("'o", "ó").replace('"u', "ü").replace("ss", "ss")
             for k, v in re.findall(r"(\w+)\s*=\s*\{(.*?)\}\s*,?\s*(?=\n\s*\w+\s*=|\Z)", body, re.S)}
        authors = f.get("author", "").replace(" and ", "; ")
        venue = f.get("journal") or f.get("booktitle") or f.get("publisher") or f.get("institution") or ""
        vol = f" {f['volume']}" if f.get("volume") else ""
        num = f"({f['number']})" if f.get("number") else ""
        pages = f": {f['pages'].replace('--', '–')}" if f.get("pages") else ""
        link = f" https://doi.org/{f['doi']}" if f.get("doi") else (f" {f['url']}" if f.get("url") else "")
        out[key] = f"{authors} ({f.get('year', 'n.d.')}). {f.get('title', '')}. {venue}{vol}{num}{pages}.{link}".replace("..", ".")
    return out


def main() -> None:
    cat = load("error-catalogue.json")
    findings = load_findings()
    problems = validate(cat, findings)
    if problems:
        print("VALIDATION FAILED (fail-closed):", *problems, sep="\n  ")
        sys.exit(1)
    summary = summarize(cat, findings)
    (DATA / "audit-summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    bib = parse_bib(ROOT / "references" / "bibliography.bib")
    html_out = render(cat, findings, summary, load("key-findings.json"), load("report-meta.json"),
                      load("report-audit.json"), bib)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(html_out)
    print(f"ok: {len(findings)} targets, {summary['cells']} verdicts, totals {summary['totals']} -> {OUT}")


if __name__ == "__main__":
    main()
