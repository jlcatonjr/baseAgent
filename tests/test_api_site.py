"""The documentation site's generated parts stay current, cover exactly STABILITY.md's surface, and its examples run.

- `scripts/build_api_site.py --check`: the API reference pages, `docs_src/explorer/api.json` and the explorer's copy of
  the Endo.js core match what the source would generate now, and mkdocs.yml's nav lists every reference page.
- Every name the generator documents as public is named in STABILITY.md, and every name a documented module exports in
  `__all__` is either documented or shown as "exported, not covered" (never silently dropped).
- Each example under `docs_src/snippets/` runs and prints the output the pages show.

Stdlib only; nothing here builds the site (that needs mkdocs, see .github/workflows/docs.yml).
"""
import json
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "build_api_site.py"
API = ROOT / "docs_src" / "explorer" / "api.json"


def test_generated_site_files_are_current():
    r = subprocess.run([sys.executable, str(SCRIPT), "--check"], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr


def test_manuscripts_manifest_exposed_in_api_json_and_staged():
    manifest = json.loads((ROOT / "docs_src" / "manuscripts" / "manifest.json").read_text(encoding="utf-8"))
    ref = json.loads(API.read_text(encoding="utf-8"))
    assert "manuscripts" in ref and len(ref["manuscripts"]) == len(manifest["manuscripts"])
    by_slug = {m["slug"]: m for m in ref["manuscripts"]}
    assert "exp1-stateless-ai-traders" in by_slug
    for m in ref["manuscripts"]:
        assert "source_dist" not in m, f"P09 leak: source_dist exposed in api.json for {m.get('slug')}"
    for m in manifest["manuscripts"]:
        slug = m["slug"]
        for fkey, pkey in (("reader_file", "reader_path"), ("pdf_file", "pdf_path"), ("tex_file", "tex_path")):
            assert m[pkey] == f"manuscripts/{slug}/{m[fkey]}", f"manifest path mismatch: {m[pkey]}"
            p = ROOT / "docs_src" / m[pkey]
            assert p.is_file(), f"missing staged manuscript asset: {p}"
    exp_html = (ROOT / "docs_src" / "explorer" / "index.html").read_text(encoding="utf-8")
    exp_js = (ROOT / "docs_src" / "explorer" / "app.js").read_text(encoding="utf-8")
    assert 'data-view="manuscripts"' in exp_html and 'id="view-manuscripts"' in exp_html
    assert '"manuscripts"' in exp_js and "manuscriptsView" in exp_js


def test_documented_names_are_stability_md_public_names():
    stability = (ROOT / "STABILITY.md").read_text(encoding="utf-8")
    public = stability.split("## Public (documented) surface", 1)[1].split("\n## ", 1)[0]
    ref = json.loads(API.read_text(encoding="utf-8"))
    missing = [f"{m['module']}.{s['name']}" for m in ref["modules"] for s in m["symbols"]
               if not re.search(rf"[`.]{re.escape(s['name'])}`", public)]
    assert not missing, f"documented as public but not named in STABILITY.md's public surface: {missing}"
    for m in ref["modules"]:
        for s in m["symbols"]:
            assert s["kind"] in {"class", "exception", "function", "constant", "module"}, (m["module"], s["name"])


def test_excluded_and_extra_exports_are_shown_not_dropped():
    ref = json.loads(API.read_text(encoding="utf-8"))
    by_mod = {m["module"]: m for m in ref["modules"]}
    assert "augmented_goose_backend" in {n["name"] for n in by_mod["augment"]["not_covered"]}
    assert "augmented_goose_backend" not in {s["name"] for s in by_mod["augment"]["symbols"]}


SNIPPETS = {
    "first_model.py": ["ticks: 20", "total wealth conserved: True", "trader 0 holds: Endowment(exchange)"],
    "capability_error.py": ["Endowment(rng)",
                            "CapabilityError: agent is not endowed with capability 'model' (has: rng)",
                            "('model', 'rng') ('rng',)"],
    "augmented_agent.py": ["[('cheese', 'llm'), ('bread', 'default'), ('bread', 'default')]",
                           "calls: 2 remaining budget: 0"],
}


@pytest.mark.parametrize("name", sorted(SNIPPETS))
def test_snippet_runs_and_prints_what_the_page_shows(name):
    r = subprocess.run([sys.executable, str(ROOT / "docs_src" / "snippets" / name)], capture_output=True, text=True,
                       cwd=ROOT, env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin"}, timeout=60)
    assert r.returncode == 0, r.stderr
    for line in SNIPPETS[name]:
        assert line in r.stdout, f"{name}: expected {line!r} in output:\n{r.stdout}"
    for line in SNIPPETS[name]:
        assert any(line in p.read_text(encoding="utf-8") for p in (ROOT / "docs_src").glob("*.md")), \
            f"{name}: the output line {line!r} is not shown on any page"


# The Models and Guides pages show each example's output in the ```text block that follows its include; the page is the
# expectation, so the shown output cannot drift from what the example prints.
INCLUDE_THEN_OUTPUT = re.compile(r'--8<-- "(docs_src/snippets/(?:models|guides)/[\w.-]+\.py)"\n```.*?```text\n(.*?)```', re.S)


def _example_pages():
    return sorted([*(ROOT / "docs_src" / "models").glob("*.md"), *(ROOT / "docs_src" / "guides").glob("*.md")])


def _page_examples():
    out = []
    for page in _example_pages():
        for m in INCLUDE_THEN_OUTPUT.finditer(page.read_text(encoding="utf-8")):
            out.append(pytest.param(m.group(1), m.group(2), id=f"{page.stem}:{pathlib.Path(m.group(1)).stem}"))
    return out


PAGE_EXAMPLES = _page_examples()


def test_every_model_and_guide_example_shows_its_output():
    included = {m.group(1) for page in _example_pages()
                for m in re.finditer(r'--8<-- "(docs_src/snippets/(?:models|guides)/[\w.-]+\.py)"', page.read_text(encoding="utf-8"))}
    assert included and included == {p.values[0] for p in PAGE_EXAMPLES}


@pytest.mark.parametrize("snippet,shown", PAGE_EXAMPLES)
def test_page_example_prints_what_the_page_shows(snippet, shown):
    r = subprocess.run([sys.executable, str(ROOT / snippet)], capture_output=True, text=True, cwd=ROOT,
                       env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin"}, timeout=300)
    assert r.returncode == 0, r.stderr
    for line in shown.splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            assert line.rstrip() in r.stdout, f"{snippet}: the page shows {line!r}, which it does not print:\n{r.stdout}"


# Named in STABILITY.md's public section but deliberately not documented as public, each for the reason given there.
NOT_PUBLIC_BY_STABILITY = {
    "__all__": "a module attribute, not an API name",
    "augmented_goose_backend": "exported for convenience, excluded from the public surface",
    "compose_v02": "STABILITY.md: 'identity.compose_v02, not a public name'",
}


def test_every_stability_md_public_name_is_documented():
    """The reverse direction: a name STABILITY.md makes public, defined in a documented module, is on the site."""
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import build_api_site as b
    finally:
        sys.path.pop(0)
    stability = (ROOT / "STABILITY.md").read_text(encoding="utf-8")
    public = stability.split("## Public (documented) surface", 1)[1].split("\n## ", 1)[0]
    tokens = {t.split(".")[-1] for t in re.findall(r"`([A-Za-z_][\w.]*)`", public)}
    documented = {n for _, _, _, names in b.SURFACE for n in names}
    missing = []
    for t in sorted(tokens - documented - set(NOT_PUBLIC_BY_STABILITY)):
        defined_in = [mod for _, _, mod, _ in b.SURFACE if (f := b.find(mod, t)) is not None and f.node is not None]
        if defined_in:
            missing.append(f"{t} (defined in {', '.join(defined_in)})")
    assert not missing, f"public in STABILITY.md but missing from scripts/build_api_site.py SURFACE: {missing}"


# Files the site may include verbatim with pymdownx.snippets (`--8<--`). Snippets resolve from the repository root, so
# without this list any page could publish any tracked file (@security, 2026-10-22). Add a file only after review.
SNIPPET_ALLOWLIST = {
    "STABILITY.md", "viz/trace-schema.md",
    "docs_src/snippets/first_model.py", "docs_src/snippets/capability_error.py",
    "docs_src/snippets/augmented_agent.py",
    # whole documents rendered as pages (each reviewed; none carries an include of its own)
    "LICENSE", "docs/glossary.md", "docs/tutorials/zi-vs-llm-on-baseagent.md",
    "wit/baseagent-abm.wit",
    # generated by scripts/build_api_site.py (checked current by test_generated_site_files_are_current)
    "docs_src/reference/_generated/cli.md",
    # the public edition of CHANGELOG.md (P09: role nouns, no internal paths or decision ids), generated by
    # scripts/build_api_site.py and scanned by tests/test_public_site_exposure.py
    "docs_src/project/_generated/changelog-public.md",
    "docs_src/reference/_generated/security-model-references.md",
    "docs_src/reference/_generated/known-limitations-references.md",
    *(f"docs_src/models/_generated/{slug}-{part}.md"
      for slug in ("schelling", "sugarscape", "sugarscape-exchange", "zi-traders", "cda-market", "axtell-firms")
      for part in ("grants", "params")),
    *(f"docs_src/models/_generated/{slug}-references.md"
      for slug in ("schelling", "sugarscape", "sugarscape-exchange", "zi-traders")),
    *(f"docs_src/snippets/models/{slug}.py"
      for slug in ("schelling", "sugarscape", "sugarscape-exchange", "zi-traders", "cda-market", "axtell-firms")),
    # the script harness guide (reviewed 2026-11-16): a golden card (checked against the live code by
    # tests/test_script_seams.py), the seam reference generated by `python -m augment.script docs` (checked current by
    # test_seam_reference_page_is_current), and the script-card contract rendered as a page
    "tests/golden/script_cards/cda.zi/zic_buyer_33.txt", "docs_src/guides/_generated/script-seams.md",
    "docs/specs/script-card.spec.md",
    *(f"docs_src/snippets/guides/{name}.py" for name in ("majority_model", "narrow_capabilities", "llm_capability",
                                                         "reproducible_run", "parity_check", "export_trace",
                                                         "script_mode")),
}


def test_snippet_includes_are_allowlisted():
    found = {}
    for p in (ROOT / "docs_src").rglob("*.md"):
        for m in re.finditer(r"""-{1,}8<-{1,}\s*["']?([^"'\s]+)""", p.read_text(encoding="utf-8")):
            found.setdefault(m.group(1), []).append(str(p.relative_to(ROOT)))
    assert found, "no snippet includes found: the pattern is broken"
    stray = {k: v for k, v in found.items() if k not in SNIPPET_ALLOWLIST}
    assert not stray, f"snippet includes outside the reviewed allowlist: {stray}"
    mk = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    assert "check_paths: true" in mk and "auto_append" not in mk


def _docs_workflow_paths() -> list[str]:
    text = (ROOT / ".github" / "workflows" / "docs.yml").read_text(encoding="utf-8")
    block = text[text.index("  pull_request:"):text.index("  push:")]
    return re.findall(r'^\s+- "([^"]+)"', block, re.M)


def _covered(path: str, patterns: list[str]) -> bool:
    return any(path == p or (p.endswith("/**") and path.startswith(p[:-2])) for p in patterns)


def test_docs_workflow_rebuilds_when_any_page_source_changes():
    """docs.yml runs only when a listed path changes, so every file a page includes or is generated from is listed."""
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import build_api_site as b
    finally:
        sys.path.pop(0)
    patterns = _docs_workflow_paths()
    push = (ROOT / ".github" / "workflows" / "docs.yml").read_text(encoding="utf-8")
    assert all(f'      - "{p}"' in push.split("  push:")[1] for p in patterns), "push paths differ from pull_request paths"
    sources = {s for s in SNIPPET_ALLOWLIST}
    sources |= {py for _, py, _, _, _ in b.MODEL_PAGES} | {js for *_, js in b.MODEL_PAGES if js}
    sources |= {b.SES[0], "scripts/build_api_site.py"}
    sources |= {f"baseagent/checks/{name}.py" for name in b.CHECK_RUNNERS}
    mk = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    hooks = mk.split("\nhooks:\n", 1)[1].split("\n\n", 1)[0] if "\nhooks:\n" in mk else ""
    sources |= set(re.findall(r'^\s+- (\S+)', hooks, re.M))           # MkDocs hooks change every built page
    missing = sorted(s for s in sources if not _covered(s, patterns))
    assert not missing, f"docs.yml paths do not cover these page sources: {missing}"


def test_source_comments_are_stripped_from_built_pages():
    """The provenance comments beside claims never reach a reader (docs_hooks/strip_source_comments.py)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("strip", ROOT / "docs_hooks" / "strip_source_comments.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    html = '<p>claim.</p>\n<!-- source: a.md:1 -->\n<p>next</p> <!-- source: multi\nline -->\n<!-- keep -->'
    out = mod.on_page_content(html, None, None, None)
    assert "source:" not in out and "<!-- keep -->" in out and "<p>next</p>" in out
