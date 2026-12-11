#!/usr/bin/env python3
"""Build the generated parts of the documentation site (`docs_src/`) from the source tree.

What it writes (and, with `--check`, verifies are current; exit 1 with a list of stale files otherwise):

- `docs_src/api-reference/*.md`: one page per public module, plus the overview `index.md` and `schemas.md`.
- `docs_src/explorer/api.json`: the same reference as data, read by the interactive explorer.
- `docs_src/explorer/endojs/`: a byte-identical copy of the Endo.js core (`ports/endojs/core/`), the five models the
  explorer runs (and `genetics.mjs`, which the DGA imports) and `ports/endojs/engines.mjs`; and
  `docs_src/explorer/ses.umd.js`, a copy of `viz/vendor/ses.umd.js`. Copies, not links, so that the built site has no
  path outside `docs_src/`; `--check` fails when a copy differs from its source.
- `docs_src/models/_generated/`: each Models page's grant table, parameter table and reference list.
- `docs_src/reference/_generated/cli.md`: the check runners' command-line options.
- `docs_src/project/_generated/changelog-public.md`: the public edition of `CHANGELOG.md` the site shows, with names
  replaced by roles and internal paths and decision ids removed (P09; `CHANGELOG.md` itself is never edited).
- `docs_src/manuscripts/index.md` and `docs_src/manuscripts/<slug>/`: the manuscripts catalog and staged reader bundles
  indexed from `docs_src/manuscripts/manifest.json` (also exposed in `docs_src/explorer/api.json` with `source_dist` stripped).

Scope is the public surface listed in STABILITY.md, held in `SURFACE` below; nothing else is documented. A name
exported by a module's `__all__` but absent from STABILITY.md is listed on its page as "exported, not covered", never
promoted to public. The reference is extracted from source by AST: nothing is imported, because importing must have
no side effects and `baseagent.production.calllog` refuses import until a simulation is bound.

Stdlib only. Run from anywhere: paths resolve from this file's repository.

    python3 scripts/build_api_site.py          # write
    python3 scripts/build_api_site.py --check  # verify (tests/test_api_site.py runs this)
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs_src"
API_DIR = DOCS / "api-reference"
EXPLORER = DOCS / "explorer"
REPO_URL = "https://github.com/jlcatonjr/baseAgent"

# The public surface, transcribed from STABILITY.md ("Public (documented) surface"). Each entry: page slug, group,
# module, the public names it documents there. Keep in step with STABILITY.md: tests/test_api_site.py checks that
# every name here resolves to a definition and that each module's `__all__` holds no name this list does not account
# for (those are shown as "exported, not covered").
SURFACE: list[tuple[str, str, str, list[str]]] = [
    ("baseagent", "Core", "baseagent", [
        "Agent", "Augmentation", "Capability", "CapabilityError", "Endowment", "NO_ENDOWMENT", "Grid", "LocaleView", "Model",
        "RNGStream", "Scheduler", "RandomActivation", "SimultaneousActivation", "__version__"]),
    ("baseagent-errors", "Core", "baseagent.errors", ["BaseAgentError", "SchemaError", "CheckInputError"]),
    ("baseagent-mutation", "Core", "baseagent.mutation", ["mutate_boolean"]),
    ("augment", "Augmented tier", "augment", [
        "Ask", "AskError", "CapabilityManager", "ModelAccess", "ModelBackend",
        "assert_tier_ran", "fallback_share", "outcome_shift", "exceeds_noise", "two_control", "mechanism_report",
        "MechanismReport",
        "Caveat", "CaveatSet", "Decision", "NO_CAVEATS", "PINNED_VOCABULARY",
        "max_prompt_len", "prompt_prefix", "deny_substring", "expires_after_tick", "max_calls"]),
    ("augment-llm-choice", "Augmented tier", "augment.llm_choice", [
        "llm_choice", "Choice", "request_choice", "request_value", "classify_reply", "parse_index",
        "parse_int_in_range", "encode_choices", "tally_decisions", "SUBSTITUTE", "NO_QUOTE"]),
    ("augment-sealed", "Augmented tier", "augment.sealed", [
        "freeze_profile", "profile_sha256", "sealed_backend", "check_manifest", "assert_session", "ScriptedBackend",
        "SealedBackendRefused", "ProfileMismatch", "UniformityError", "KINDS", "is_ci_run"]),
    ("augment-gateway-client", "Augmented tier", "augment.gateway_client", [
        "GatewayClient", "GatewayProtocolError", "UnsafeSocketDirectory", "check_socket_directory", "validate_request", "encode_request", "encode_reply", "decode_reply",
        "prompt_sha256", "PROTOCOL", "REQUEST_KEYS", "ERROR_KINDS", "MAX_REQUEST_BYTES", "MAX_REPLY_BYTES"]),
    ("markets-zi-traders", "Markets", "baseagent.markets.zi_traders", [
        "Market", "MarketHandle", "ZITrader", "LLMTrader", "ZIMarketModel", "competitive_equilibrium"]),
    ("markets-cda", "Markets", "baseagent.markets.cda", ["CDAMarketModel"]),
    ("markets-cda-strategies", "Markets", "baseagent.markets.cda.strategies", [
        "STRATEGY_NAMES", "CDATrader", "make_strategy", "ZIP_PUBLISHED"]),
    ("markets-cda-institutions", "Markets", "baseagent.markets.cda.institutions", [
        "INSTITUTIONS", "clear_call", "CallResult"]),
    ("markets-cda-market", "Markets", "baseagent.markets.cda.market", ["ObservedMarket", "ShoutEvent"]),
    ("markets-cda-capabilities", "Markets", "baseagent.markets.cda.capabilities", ["ShoutFeed"]),
    ("markets-cda-information", "Markets", "baseagent.markets.cda.information", [
        "mint", "mint_exp1", "render_information", "TREATMENT_STRINGS", "EXP1_TREATMENTS", "ALL_TREATMENTS",
        "InformedLLMTrader"]),
    ("markets-cda-exp1-prompt", "Markets", "baseagent.markets.cda.exp1_prompt", [
        "render_prompt", "prompt_inputs", "renderer", "PROMPTS_SHA256"]),
    ("markets-cda-v15", "Markets", "baseagent.markets.cda.v15", [
        "run", "canonical_sha", "recorded_sha", "resolve_arm", "WORLDS", "ARMS"]),
    ("production", "Production layer", "baseagent.production", [
        "bind", "science", "call_record", "item_set_hash", "science_module"]),
    ("production-decider", "Production layer", "baseagent.production.decider", [
        "Decider", "make", "MediatedClient", "EndowedClient", "endowment_custody", "RecordedClient",
        "InfrastructureInterrupt", "CustodyError", "check_trader_budget"]),
    ("production-journal", "Production layer", "baseagent.production.journal", [
        "Journal", "resume_from_journal", "finalize_journal", "scan_journal", "read_journal"]),
    ("production-identity", "Production layer", "baseagent.production.identity", [
        "compose", "require_verified_harness", "HARNESS_FILES", "HARNESS_DIRS", "PRODUCTION_DIR"]),
    ("production-conformance", "Production layer", "baseagent.production.conformance", [
        "verdict", "assert_session", "GateError"]),
    ("production-calllog", "Production layer", "baseagent.production.calllog", ["CallLog"]),
]

# Names a module exports in `__all__` that STABILITY.md names as excluded (shown with that reason, not as public).
EXCLUDED = {("augment", "augmented_goose_backend"):
            "exported for convenience, excluded from the public surface by STABILITY.md"}

# The Endo.js port's counterpart of each core name (ports/endojs/core/index.mjs). The explorer runs these.
JS_COUNTERPART = {
    "Agent": ("Agent", "core/agent.mjs"),
    "CapabilityError": ("CapabilityError", "core/capability.mjs"),
    "Endowment": ("makeEndowment()", "core/capability.mjs"),
    "NO_ENDOWMENT": ("NO_ENDOWMENT", "core/capability.mjs"),
    "Capability": ("a hardened closure object (no base class)", "core/capability.mjs"),
    "Grid": ("Grid", "core/space.mjs"),
    "LocaleView": ("makeLocaleView()", "core/space.mjs"),
    "Model": ("Model", "core/model.mjs"),
    "RNGStream": ("makeRNGStream()", "core/rng.mjs"),
    "Scheduler": ("Scheduler", "core/scheduler.mjs"),
    "RandomActivation": ("RandomActivation", "core/scheduler.mjs"),
    "SimultaneousActivation": ("SimultaneousActivation", "core/scheduler.mjs"),
}

GROUP_BLURB = {
    "Core": "The plain agent-based-modelling core: agents, endowments, the model as authority root, schedulers, "
            "space. Standard library only; no LLM and no confinement cost.",
    "Augmented tier": "The optional LLM capability an agent may be endowed with, its caveats, the decision "
                      "protocol, the sealed-backend recipe and the gateway client.",
    "Markets": "The double-auction markets packaged since 0.2 (`baseagent.markets`): zero-intelligence traders, "
               "the CDA model, its strategies, institutions and information treatments.",
    "Production layer": "The production layer (`baseagent.production`) that serves Experiment 1 and Experiment 2: "
                        "the decider, the run journal, code identity and the conformance gate.",
}

VENDOR = [  # (source under ports/endojs, destination under docs_src/explorer/endojs)
    *[(f"core/{p.name}", f"core/{p.name}") for p in sorted((ROOT / "ports/endojs/core").glob("*.mjs"))],
    *[(f"models/{m}.mjs", f"models/{m}.mjs") for m in
      ("schelling", "sugarscape", "sugarscape_exchange", "genetics", "zi_traders", "axtell_firms")],
    ("engines.mjs", "engines.mjs"),
]
# SES, the same vendored build the viz app locks its realm with (byte-identical copy).
SES = ("viz/vendor/ses.umd.js", "ses.umd.js")

# The Models pages' generated tables: (page slug, Python file, class, functions whose grants are listed, Endo.js file).
MODEL_PAGES = [
    ("schelling", "models/schelling.py", "SchellingModel", ["__init__"], "ports/endojs/models/schelling.mjs"),
    ("sugarscape", "models/sugarscape.py", "SugarscapeModel", ["__init__"], "ports/endojs/models/sugarscape.mjs"),
    ("sugarscape-exchange", "models/sugarscape.py", "SugarscapeModel", ["_build_two_good_agents", "_reproduce"],
     "ports/endojs/models/sugarscape_exchange.mjs"),
    ("zi-traders", "baseagent/markets/zi_traders.py", "ZIMarketModel", ["_make_trader"],
     "ports/endojs/models/zi_traders.mjs"),
    ("cda-market", "baseagent/markets/cda/model.py", "CDAMarketModel", ["_make_trader"], None),
    ("axtell-firms", "models/axtell_firms.py", "AxtellModel", ["__init__"], "ports/endojs/models/axtell_firms.mjs"),
]
MODELS_GEN = DOCS / "models" / "_generated"
REFERENCE_GEN = DOCS / "reference" / "_generated"
PROJECT_GEN = DOCS / "project" / "_generated"
CHECK_RUNNERS = ["trace", "manifest", "drift"]
REFERENCED_PAGES = ["security-model.md", "known-limitations.md"]   # top-level pages with `<!-- cite:Key -->` markers

CONST_MAX = 240  # characters of a constant's source shown before truncation
GENERATED = "<!-- GENERATED by scripts/build_api_site.py from the source; do not edit (tests/test_api_site.py) -->\n"


# ---------------------------------------------------------------------------------------------------------------
# Source resolution
# ---------------------------------------------------------------------------------------------------------------

def module_path(mod: str) -> Path:
    base = ROOT.joinpath(*mod.split("."))
    if (base / "__init__.py").is_file():
        return base / "__init__.py"
    if base.with_suffix(".py").is_file():
        return base.with_suffix(".py")
    raise FileNotFoundError(f"no source for module {mod}")


_TREES: dict[Path, ast.Module] = {}


def tree_of(path: Path) -> ast.Module:
    if path not in _TREES:
        _TREES[path] = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return _TREES[path]


def _top_level(body: list[ast.stmt]):
    """Top-level statements, descending into module-level if/try blocks (conditional definitions)."""
    for node in body:
        if isinstance(node, ast.If):
            yield from _top_level(node.body)
            yield from _top_level(node.orelse)
        elif isinstance(node, ast.Try):
            yield from _top_level(node.body)
            for h in node.handlers:
                yield from _top_level(h.body)
        else:
            yield node


def _resolve_from(mod: str, node: ast.ImportFrom) -> str:
    if node.level == 0:
        return node.module or ""
    is_pkg = module_path(mod).name == "__init__.py"
    parts = mod.split(".")
    base = parts if is_pkg else parts[:-1]
    base = base[: len(base) - (node.level - 1)] if node.level > 1 else base
    return ".".join(base + ([node.module] if node.module else []))


def module_all(mod: str) -> list[str] | None:
    for node in _top_level(tree_of(module_path(mod)).body):
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets):
            try:
                return list(ast.literal_eval(node.value))
            except ValueError:
                return None
    return None


@dataclass
class Found:
    module: str
    path: Path
    node: ast.AST | None  # None: the name is a submodule
    submodule: str | None = None


def find(mod: str, name: str, depth: int = 0) -> Found | None:
    if depth > 8:
        return None
    path = module_path(mod)
    for node in _top_level(tree_of(path).body):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return Found(mod, path, node)
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return Found(mod, path, node)
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == name:
            return Found(mod, path, node)
    for node in _top_level(tree_of(path).body):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if (alias.asname or alias.name) == name:
                    target = _resolve_from(mod, node)
                    sub = f"{target}.{alias.name}" if target else alias.name
                    if _is_module(sub):
                        return Found(sub, module_path(sub), None, submodule=sub)
                    return find(target, alias.name, depth + 1)
    if name == mod.rsplit(".", 1)[-1]:  # a module documenting itself (augment.llm_choice's "llm_choice")
        return Found(mod, path, None, submodule=mod)
    return None


def _is_module(mod: str) -> bool:
    try:
        module_path(mod)
        return True
    except FileNotFoundError:
        return False


# ---------------------------------------------------------------------------------------------------------------
# Extraction
# ---------------------------------------------------------------------------------------------------------------

def _sig(fn: ast.FunctionDef | ast.AsyncFunctionDef, drop_self: bool) -> str:
    args = fn.args
    if drop_self and (args.posonlyargs or args.args):
        args = ast.arguments(
            posonlyargs=args.posonlyargs[1:] if args.posonlyargs else [],
            args=args.args if args.posonlyargs else args.args[1:],
            vararg=args.vararg, kwonlyargs=args.kwonlyargs, kw_defaults=args.kw_defaults,
            kwarg=args.kwarg, defaults=args.defaults)
    s = f"({ast.unparse(args)})"
    if fn.returns is not None:
        s += f" -> {ast.unparse(fn.returns)}"
    return s


def _decorators(node) -> list[str]:
    return [ast.unparse(d) for d in getattr(node, "decorator_list", [])]


def _is_dataclass(cls: ast.ClassDef) -> bool:
    return any(d.split("(")[0].split(".")[-1] == "dataclass" for d in _decorators(cls))


def _summary(doc: str) -> str:
    para = doc.strip().split("\n\n")[0] if doc else ""
    return " ".join(para.split())


def _const_src(node: ast.Assign | ast.AnnAssign) -> str:
    if node.value is None:
        return ""
    src = ast.unparse(node.value)
    return src if len(src) <= CONST_MAX else src[:CONST_MAX].rstrip() + " …"


_COMMENTS: dict[Path, dict[int, str]] = {}


def _trailing_comments(path: Path) -> dict[int, str]:
    """Line number -> the `#` comment that ends that line after code (found with tokenize, so a `#` in a string is
    never mistaken for one)."""
    if path not in _COMMENTS:
        import io
        import tokenize
        found: dict[int, str] = {}
        code_lines: set[int] = set()
        for tok in tokenize.generate_tokens(io.StringIO(path.read_text(encoding="utf-8")).readline):
            if tok.type == tokenize.COMMENT:
                if tok.start[0] in code_lines:
                    found[tok.start[0]] = tok.string.lstrip("#").strip()
            elif tok.type not in (tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT):
                code_lines.add(tok.start[0])
        _COMMENTS[path] = found
    return _COMMENTS[path]


def _comment_doc(path: Path, node: ast.stmt) -> str:
    """A constant's documentation: the `#:` or `#` comment block directly above it, a trailing comment on its lines,
    or a string right after it."""
    lines = path.read_text(encoding="utf-8").splitlines()
    trailing = _trailing_comments(path)
    tail = [trailing[n] for n in range(node.lineno, (node.end_lineno or node.lineno) + 1) if n in trailing]
    if tail:
        return " ".join(tail)
    out: list[str] = []
    i = node.lineno - 2
    while i >= 0 and lines[i].lstrip().startswith("#"):
        out.append(lines[i].lstrip().lstrip("#").lstrip(":").strip())
        i -= 1
    if out:
        return " ".join(reversed(out)).strip()
    body = tree_of(path).body
    for a, b in zip(body, body[1:]):
        if a is node and isinstance(b, ast.Expr) and isinstance(b.value, ast.Constant) and isinstance(b.value.value, str):
            return b.value.value.strip()
    return ""


def describe(name: str, f: Found) -> dict:
    rel = f.path.relative_to(ROOT).as_posix()
    entry: dict = {"name": name, "defined_in": f.module, "source": rel}
    node = f.node
    if node is None:
        doc = ast.get_docstring(tree_of(f.path)) or ""
        entry.update(kind="module", signature="", doc=doc, summary=_summary(doc))
        return entry
    if isinstance(node, ast.ClassDef):
        doc = ast.get_docstring(node) or ""
        bases = [ast.unparse(b) for b in node.bases]
        is_exc = any(re.search(r"(Error|Exception|Refused|Interrupt|Mismatch)$", b) for b in bases)
        init = next((n for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                     and n.name == "__init__"), None)
        if init is not None:
            sig = _sig(init, drop_self=True)
        elif _is_dataclass(node) or "NamedTuple" in bases:
            fields = [f"{ast.unparse(n.target)}: {ast.unparse(n.annotation)}"
                      + (f" = {ast.unparse(n.value)}" if n.value is not None else "")
                      for n in node.body if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name)
                      and not n.target.id.startswith("_")]
            sig = f"({', '.join(fields)})"
        else:
            sig = ""
        members = []
        for n in node.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and not n.name.startswith("_"):
                decs = _decorators(n)
                kind = ("property" if "property" in decs or any(d.endswith(".setter") for d in decs)
                        else "classmethod" if "classmethod" in decs
                        else "staticmethod" if "staticmethod" in decs else "method")
                mdoc = ast.get_docstring(n) or ""
                members.append({"name": n.name, "kind": kind,
                                "signature": "" if kind == "property" else _sig(n, drop_self=kind != "staticmethod"),
                                "doc": mdoc, "summary": _summary(mdoc)})
            elif isinstance(n, ast.Assign) and all(isinstance(t, ast.Name) and t.id.isupper() for t in n.targets):
                adoc = _comment_doc(f.path, n)   # its `#:` comment block, or a trailing comment
                for t in n.targets:
                    members.append({"name": t.id, "kind": "attribute", "signature": f" = {_const_src(n)}",
                                    "doc": adoc, "summary": _summary(adoc)})
        entry.update(kind="exception" if is_exc else "class", signature=sig, bases=bases,
                     decorators=_decorators(node), doc=doc, summary=_summary(doc), members=members)
        return entry
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        doc = ast.get_docstring(node) or ""
        entry.update(kind="function", signature=_sig(node, drop_self=False), doc=doc, summary=_summary(doc))
        return entry
    target = _alias_target(f.module, node)
    if target is not None:  # `Name = _mod.Name`: document the class or function it names
        aliased = describe(name, target)
        aliased["alias_of"] = f"{target.module}.{ast.unparse(node.value).split('.')[-1]}"
        aliased["defined_in"] = target.module
        return aliased
    doc = _comment_doc(f.path, node)
    if _extended(f.path, name):
        doc = (doc + "\n\n" if doc else "") + "Extended later in the module (`+=`); the value shown is the first " \
              "assignment. See the source for the full value."
    entry.update(kind="constant", signature=f" = {_const_src(node)}", doc=doc, summary=_summary(doc))
    return entry


def _alias_target(mod: str, node: ast.stmt) -> Found | None:
    value = getattr(node, "value", None)
    if not (isinstance(value, ast.Attribute) and isinstance(value.value, ast.Name)):
        return None
    base = value.value.id
    for imp in _top_level(tree_of(module_path(mod)).body):
        if isinstance(imp, ast.ImportFrom):
            for alias in imp.names:
                if (alias.asname or alias.name) == base:
                    pkg = _resolve_from(mod, imp)
                    sub = f"{pkg}.{alias.name}" if pkg else alias.name
                    if _is_module(sub):
                        hit = find(sub, value.attr)
                        if hit is not None and isinstance(hit.node, (ast.ClassDef, ast.FunctionDef)):
                            return hit
    return None


def _extended(path: Path, name: str) -> bool:
    return any(isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name) and n.target.id == name
               for n in _top_level(tree_of(path).body))


def build_reference() -> dict:
    version = re.search(r'__version__\s*=\s*"([^"]+)"', (ROOT / "baseagent/_version.py").read_text()).group(1)
    modules = []
    for slug, group, mod, names in SURFACE:
        path = module_path(mod)
        mdoc = ast.get_docstring(tree_of(path)) or ""
        symbols = []
        for name in names:
            if name == "__version__":
                symbols.append({"name": name, "kind": "constant", "defined_in": "baseagent._version",
                                "source": "baseagent/_version.py", "signature": f' = "{version}"',
                                "doc": "The package version (single source: `baseagent/_version.py`).",
                                "summary": "The package version (single source: `baseagent/_version.py`)."})
                continue
            f = find(mod, name)
            if f is None:
                raise SystemExit(f"build_api_site: {mod}.{name} is listed in SURFACE but has no definition")
            symbols.append(describe(name, f))
        exported = module_all(mod) or []
        on_sub_pages = {n for _, _, other, ns in SURFACE if other.startswith(mod + ".") for n in ns}
        extra = [{"name": n, "reason": EXCLUDED.get((mod, n), "in __all__ but not listed in STABILITY.md")}
                 for n in exported if n not in names and n not in on_sub_pages]
        modules.append({"slug": slug, "group": group, "module": mod, "source": path.relative_to(ROOT).as_posix(),
                        "doc": mdoc, "summary": _summary(mdoc), "symbols": symbols, "not_covered": extra})
    for m in modules:
        for s in m["symbols"]:
            if m["module"] == "baseagent" and s["name"] in JS_COUNTERPART:
                js, src = JS_COUNTERPART[s["name"]]
                s["endojs"] = {"name": js, "source": f"ports/endojs/{src}"}
    return {"schema": "baseagent-api-reference/v1", "version": version, "repo": REPO_URL,
            "groups": [{"name": g, "blurb": b} for g, b in GROUP_BLURB.items()],
            "modules": modules, "schemas": build_schemas()}


def build_schemas() -> list[dict]:
    out = []
    for p in sorted((ROOT / "baseagent/schemas").glob("*.schema.json")):
        s = json.loads(p.read_text(encoding="utf-8"))
        props = s.get("properties", {})
        out.append({"file": p.relative_to(ROOT).as_posix(), "id": s.get("$id", ""), "title": s.get("title", ""),
                    "description": s.get("description", ""), "required": s.get("required", []),
                    "properties": [{"name": k, "type": _schema_type(v), "description": v.get("description", "")}
                                   for k, v in props.items()]})
    return out


def _schema_type(v: dict) -> str:
    if "const" in v:
        return f"const {json.dumps(v['const'])}"
    if "enum" in v:
        return "enum " + " | ".join(json.dumps(e) for e in v["enum"])
    t = v.get("type", v.get("$ref", "any"))
    return " | ".join(t) if isinstance(t, list) else str(t)


# ---------------------------------------------------------------------------------------------------------------
# Markdown rendering
# ---------------------------------------------------------------------------------------------------------------

_CODE_SPAN = re.compile(r"(`+)(.+?)\1", re.S)


def md_text(doc: str) -> str:
    """A docstring as Markdown: escape raw HTML outside code spans, and keep the author's line structure."""
    if not doc:
        return ""
    out, last = [], 0
    for m in _CODE_SPAN.finditer(doc):
        out.append(_esc(doc[last:m.start()]))
        out.append(m.group(0))
        last = m.end()
    out.append(_esc(doc[last:]))
    text = "".join(out)
    # A docstring line indented 4+ spaces is prose continuation, not a Markdown code block.
    return "\n".join(line.lstrip() if line.startswith("    ") else line for line in text.splitlines())


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def src_link(path: str) -> str:
    return f"[`{path}`]({REPO_URL}/blob/main/{path})"


def render_module(m: dict) -> str:
    L = [f"# `{m['module']}`", "",
         f"> *{m['group']}* · source {src_link(m['source'])} · [open in the explorer](../explorer/index.html#/api/"
         f"{m['module']})", ""]
    if m["doc"]:
        L += [md_text(m["doc"]), ""]
    L += ["## Public names", "", "| Name | Kind | Summary |", "|---|---|---|"]
    for s in m["symbols"]:
        L.append(f"| [`{s['name']}`](#{_anchor(s['name'])}) | {s['kind']} | "
                 f"{_cell(s['summary'])} |")
    L.append("")
    if m["not_covered"]:
        L += ["!!! note \"Exported, not covered by STABILITY.md\"",
              "    " + "; ".join(f"`{n['name']}` ({n['reason']})" for n in m["not_covered"]) + ".",
              "    These may change in any release.", ""]
    L += ["---", ""]
    for s in m["symbols"]:
        L += [f"## `{s['name']}` {{#{_anchor(s['name'])}}}", ""]
        meta = [f"*{s['kind']}*"]
        if s.get("bases"):
            meta.append("bases " + ", ".join(f"`{b}`" for b in s["bases"]))
        if s.get("alias_of"):
            meta.append(f"the same object as `{s['alias_of']}`")
        elif s["defined_in"] != m["module"]:
            meta.append(f"defined in `{s['defined_in']}`")
        meta.append("source " + src_link(s["source"]))
        if s.get("endojs"):
            meta.append(f"Endo.js: `{s['endojs']['name']}` ({src_link(s['endojs']['source'])})")
        L += [" · ".join(meta), ""]
        if s["kind"] != "module":
            prefix = "class " if s["kind"] in ("class", "exception") else "def " if s["kind"] == "function" else ""
            L += ["```python", f"{prefix}{s['name']}{s['signature']}", "```", ""]
        if s["doc"]:
            L += [md_text(s["doc"]), ""]
        elif s["kind"] != "module":
            L += ["*No docstring in source.*", ""]
        if s["kind"] == "module":
            L += [f"The module `{s['defined_in']}`; its public names are documented on this page.", ""]
        members = s.get("members") or []
        if members:
            L += ["**Members**", ""]
            for mem in members:
                sig = mem["signature"]
                tag = "" if mem["kind"] == "method" else f" *({mem['kind']})*"
                L.append(f"- `{mem['name']}{sig}`{tag}" + (f" — {md_text(mem['summary'])}" if mem["summary"] else ""))
            L.append("")
        L += ["---", ""]
    return "\n".join(L).rstrip() + "\n"


def _anchor(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "name"


def _cell(s: str) -> str:
    s = md_text(s).replace("|", "\\|").replace("\n", " ")
    return s if len(s) <= 160 else s[:157].rstrip() + "…"


def render_index(ref: dict) -> str:
    L = ["# API reference", "",
         f"Generated from the source of baseAgent **{ref['version']}** by `scripts/build_api_site.py`. Do not edit "
         "these pages by hand: change the docstring, then re-run the script (`tests/test_api_site.py` fails while they "
         "are stale).", "",
         "**Scope is the public surface in [Stability](../stability.md)** and nothing else. A name a module exports "
         "but STABILITY.md does not list is shown on its page as *exported, not covered*. Every page has a twin in the "
         "[interactive explorer](../explorer/index.html), which also runs the Endo.js core in your browser.", ""]
    for g in ref["groups"]:
        mods = [m for m in ref["modules"] if m["group"] == g["name"]]
        L += [f"## {g['name']}", "", md_text(g["blurb"]), "", "| Module | Public names | Summary |", "|---|---|---|"]
        for m in mods:
            L.append(f"| [`{m['module']}`]({m['slug']}.md) | {len(m['symbols'])} | {_cell(m['summary'])} |")
        L.append("")
    L += ["## Data formats", "",
          "| Format | Where |", "|---|---|",
          "| JSON Schemas shipped in `baseagent/schemas/` | [Schemas](schemas.md) |",
          "| Trace format `baseagent-trace/v1` | [Trace format](../trace-format.md) |", ""]
    return "\n".join(L)


def render_schemas(ref: dict) -> str:
    L = ["# JSON Schemas", "",
         "Shipped in `baseagent/schemas/` (Draft 2020-12). Those that [Stability](../stability.md) lists are public; the others are experimental and say so in their description. Validated in "
         "the package with a stdlib validator, so `jsonschema` is not a runtime dependency.", ""]
    for s in ref["schemas"]:
        L += [f"## `{Path(s['file']).name}`", "", f"source {src_link(s['file'])}" + (f" · `$id` `{s['id']}`"
                                                                                    if s["id"] else ""), ""]
        if s["title"]:
            L += [f"**{md_text(s['title'])}**", ""]
        if s["description"]:
            L += [md_text(s["description"]), ""]
        if s["properties"]:
            L += ["| Property | Required | Type | Description |", "|---|---|---|---|"]
            for p in s["properties"]:
                L.append(f"| `{p['name']}` | {'yes' if p['name'] in s['required'] else ''} | `{_cell(p['type'])}` | "
                         f"{_cell(p['description'])} |")
            L.append("")
    return "\n".join(L)


# ---------------------------------------------------------------------------------------------------------------
# Models pages: grant tables, parameter tables, references; the check runners' CLI reference
# ---------------------------------------------------------------------------------------------------------------

def _python_grants(path: str, cls: str, funcs: list[str]) -> list[tuple[str, str, bool]]:
    """(capability name, function, conditional) for every key of the `caps` dicts granted in `cls.funcs`: keys of
    `name = dict(k=...)` / `{"k": ...}` assignments are unconditional; `name["k"] = ...` assignments are conditional."""
    tree = tree_of(ROOT / path)
    c = next(n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == cls)
    out: list[tuple[str, str, bool]] = []
    for fn in [n for n in c.body if isinstance(n, ast.FunctionDef) and n.name in funcs]:
        granted = {k.value.id for n in ast.walk(fn) if isinstance(n, ast.Call)
                   for k in n.keywords if k.arg is None and isinstance(k.value, ast.Name)}
        for n in ast.walk(fn):
            if isinstance(n, ast.Assign) and len(n.targets) == 1:
                t = n.targets[0]
                if isinstance(t, ast.Name) and t.id in granted:
                    v = n.value
                    if isinstance(v, ast.Call) and ast.unparse(v.func) == "dict":
                        out += [(k.arg, fn.name, False) for k in v.keywords if k.arg]
                    elif isinstance(v, ast.Dict):
                        out += [(k.value, fn.name, False) for k in v.keys if isinstance(k, ast.Constant)]
                elif (isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) and t.value.id in granted
                      and isinstance(t.slice, ast.Constant)):
                    out.append((t.slice.value, fn.name, True))
            elif (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "augmented"
                  and any(k.arg is None and isinstance(k.value, ast.Name) for k in n.keywords)):
                src = next(k.value.id for k in n.keywords if k.arg is None)
                maker = next((ast.unparse(m.value.func) for m in ast.walk(fn) if isinstance(m, ast.Assign)
                              and any(isinstance(t, ast.Name) and t.id == src for t in m.targets)
                              and isinstance(m.value, ast.Call)), src)
                out.append((f"views added by `{maker}`", fn.name, True))
    seen, uniq = set(), []
    for g in out:
        if (g[0], g[2]) not in seen:
            seen.add((g[0], g[2]))
            uniq.append(g)
    return uniq


_JS_ENDOW = re.compile(r"\.endow\(\{(.*?)\}\)", re.S)


def _js_grants(path: str | None) -> list[str]:
    if path is None:
        return []
    names: list[str] = []
    for body in _JS_ENDOW.findall((ROOT / path).read_text(encoding="utf-8")):
        for m in re.finditer(r"^\s*([A-Za-z_]\w*)\s*:", body, re.M):
            if m.group(1) not in names:
                names.append(m.group(1))
    return names


def render_grants(path: str, cls: str, funcs: list[str], js: str | None) -> str:
    py = _python_grants(path, cls, funcs)
    js_names = _js_grants(js)
    L = [GENERATED, "| Capability | Granted (Python) | Endo.js |", "|---|---|---|"]
    for name, fn, cond in py:
        where = f"`{cls}.{fn}`" + (" (only some agents)" if cond else "")
        cap = name if name.startswith("views added") else f"`{name}`"
        L.append(f"| {cap} | {where} | {'yes' if name in js_names else ('—' if js is None else 'no')} |")
    for name in js_names:
        if name not in {g[0] for g in py}:
            L.append(f"| `{name}` | no | yes |")
    L += ["", f"Read from the source: {src_link(path)}" + (f" and {src_link(js)}" if js else "") +
          ". An agent holds exactly these capabilities and reaches nothing else."]
    return "\n".join(L) + "\n"


def render_params(path: str, cls: str) -> str:
    c = next(n for n in ast.walk(tree_of(ROOT / path)) if isinstance(n, ast.ClassDef) and n.name == cls)
    init = next(n for n in c.body if isinstance(n, ast.FunctionDef) and n.name == "__init__")
    a = init.args
    pos = a.args[1:]
    rows = []
    defaults = [None] * (len(pos) - len(a.defaults)) + list(a.defaults)
    for arg, d in zip(pos, defaults):
        rows.append((arg.arg, arg.annotation, d))
    for arg, d in zip(a.kwonlyargs, a.kw_defaults):
        rows.append((arg.arg, arg.annotation, d))
    L = [GENERATED, f"`{cls}(...)` in {src_link(path)}:", "", "| Parameter | Type | Default |", "|---|---|---|"]
    for name, ann, d in rows:
        L.append(f"| `{name}` | {'`' + _cell(ast.unparse(ann)) + '`' if ann is not None else ''} | "
                 f"{'`' + _cell(ast.unparse(d)) + '`' if d is not None else '(required)'} |")
    return "\n".join(L) + "\n"


def _bib_entries(path: Path) -> dict[str, dict[str, str]]:
    text = path.read_text(encoding="utf-8")
    out = {}
    for m in re.finditer(r"@(\w+)\{([^,]+),(.*?)\n\}", text, re.S):
        fields = {}
        for f in re.finditer(r"(\w+)\s*=\s*\{((?:[^{}]|\{[^{}]*\})*)\}", m.group(3), re.S):
            fields[f.group(1).lower()] = " ".join(f.group(2).split())
        fields["_type"] = m.group(1).lower()
        out[m.group(2).strip()] = fields
    return out


_LATEX_ACCENTS = {"'": "\u0301", "`": "\u0300", "^": "\u0302", '"': "\u0308", "~": "\u0303", "=": "\u0304",
                  ".": "\u0307", "c": "\u0327", "v": "\u030c", "u": "\u0306", "H": "\u030b", "r": "\u030a"}
_LATEX_LETTERS = {"o": "\u00f8", "O": "\u00d8", "ss": "\u00df", "ae": "\u00e6", "AE": "\u00c6", "l": "\u0142",
                  "L": "\u0141", "i": "\u0131", "aa": "\u00e5", "AA": "\u00c5", "&": "&"}


def _delatex(s: str) -> str:
    """BibTeX text to plain text: accent commands, braced or not ({\\'e}, \\'e, \\v{s}), a few letters (\\o, \\ss),
    NFC-composed; other braces are dropped. Not a TeX parser: enough for the bibliography's names and titles."""
    accent = lambda m: unicodedata.normalize("NFC", m.group(2) + _LATEX_ACCENTS[m.group(1)])
    s = re.sub(r"\\(['`^\"~=.])\s*\{?\s*([A-Za-z])\}?", accent, s)                  # \'e, \'{e}
    s = re.sub(r"\\([cvuHr])(?:\s+|\{)\s*([A-Za-z])\}?", accent, s)                    # \v{s}, \c c
    s = re.sub(r"\\(ss|ae|AE|aa|AA|o|O|l|L|i|&)(?![A-Za-z])\s?", lambda m: _LATEX_LETTERS[m.group(1)], s)
    return s.replace("{", "").replace("}", "")


def _split_authors(field: str) -> list[str]:
    """Split a BibTeX author list on " and " outside braces, so {Smith and Sons} stays one author."""
    out, depth, cur, i = [], 0, "", 0
    while i < len(field):
        if field.startswith(" and ", i) and depth == 0:
            out.append(cur); cur = ""; i += 5; continue
        depth += {"{": 1, "}": -1}.get(field[i], 0)
        cur += field[i]; i += 1
    return [a.strip() for a in [*out, cur] if a.strip()]


def _chicago(key: str, e: dict[str, str]) -> str:
    authors = [_delatex(x) for x in _split_authors(e.get("author", ""))]
    e = {k: (_delatex(v) if k in ("title", "journal", "publisher", "booktitle", "school", "institution") else v) for k, v in e.items()}
    a = authors[0] if authors else ""
    if len(authors) > 1:
        def given_first(name: str) -> str:   # Chicago: only the first author is inverted
            if "," not in name:
                return name
            surname, given = [x.strip() for x in name.split(",", 1)]
            return f"{given} {surname}"
        others = [given_first(x) for x in authors[1:]]
        a = authors[0] + (f", and {others[0]}" if len(others) == 1 else
                          ", " + ", ".join(others[:-1]) + f", and {others[-1]}")
    link = f"https://doi.org/{e['doi']}" if e.get("doi") else e.get("url", "")
    title = e.get("title", "")
    if e["_type"] == "book":
        body = f"*{title}*. {e.get('publisher', '')}"
    elif e["_type"] == "phdthesis":
        body = f"\u201c{title}.\u201d PhD diss., {e.get('school', '')}"
    elif e["_type"] == "techreport":
        body = f"\u201c{title}.\u201d {e.get('institution', '')}" + (f" {e['number']}" if e.get("number") else "")
    else:
        body = f"\u201c{title}.\u201d *{e.get('journal', '')}* {e.get('volume', '')}"
        if e.get("number"):
            body += f" ({e['number']})"
        if e.get("pages"):
            body += ": " + e["pages"].replace("--", "\u2013")
    a = a.rstrip(".")   # "Thomas C." would otherwise print "C.."
    return f"- {a}. {e.get('year', '')}. {body}. [{link}]({link})"


CITE = re.compile(r"<!-- cite:([\w:-]+) -->")


def render_references(page: Path) -> str | None:
    """The reference list for one page: every key it cites (`<!-- cite:Key -->`), from docs_src/references.bib, in
    Chicago style with the source link. None when the page cites nothing."""
    bib = _bib_entries(DOCS / "references.bib")
    cited = list(dict.fromkeys(CITE.findall(page.read_text(encoding="utf-8"))))
    if not cited:
        return None
    missing = [k for k in cited if k not in bib]
    if missing:
        raise SystemExit(f"build_api_site: {page.name} cites keys not in docs_src/references.bib: {missing}")
    lines = [_chicago(k, bib[k]) for k in sorted(cited, key=lambda k: bib[k].get("author", ""))]
    return GENERATED + "\n".join(lines) + "\n"


def render_cli() -> str:
    L = [GENERATED, "Each runner prints one JSON document on stdout (its schema: `check-report.schema.json`) and its "
         "notes on stderr. Flags are read from each runner's source.", ""]
    for name in CHECK_RUNNERS:
        path = f"baseagent/checks/{name}.py"
        tree = tree_of(ROOT / path)
        doc = (ast.get_docstring(tree) or "").split("\n\n")[0]
        L += [f"## `python -m baseagent.checks.{name}`", "", md_text(doc), "", f"source {src_link(path)}", "",
              "| Argument | Help |", "|---|---|"]
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "add_argument":
                flags = [a.value for a in n.args if isinstance(a, ast.Constant)]
                kw = {k.arg: k.value for k in n.keywords}
                help_ = kw.get("help")
                text = ""
                if isinstance(help_, ast.Constant):
                    text = help_.value
                elif help_ is not None:
                    try:
                        text = ast.literal_eval(help_)
                    except ValueError:
                        text = ast.unparse(help_)
                meta = kw.get("metavar")
                label = " ".join(flags) + (f" {meta.value}" if isinstance(meta, ast.Constant) else "")
                L.append(f"| `{label}` | {_cell(text)} |")
        L.append("")
    return "\n".join(L)


# ---------------------------------------------------------------------------------------------------------------
# The public changelog edition (P09)
# ---------------------------------------------------------------------------------------------------------------

# Names to roles, most specific first. KEEP IN STEP with PATTERNS in tests/test_public_site_exposure.py (the denylist
# the built site is scanned with): every name it denies has a role here, and _INTERNAL and _DECISION mirror its path and
# decision-id patterns. tests/test_public_site_exposure.py::test_changelog_roles_cover_every_denied_name checks the
# names. Roles only, full names included (operator ruling of 2026-11-17). CHANGELOG.md keeps the names (it is a governance record and is never edited);
# the site shows this edition. tests/test_public_site_exposure.py scans the built page.
_ROLES = [
    (r"Jim\s+Caton\s+\(operator,\s*", "the operator ("),
    (r"Kevin\s+Vallier\s+\(PI\)", "the PI"),
    (r"Kevin\s+Vallier\s+as\s+PI", "the PI"),
    (r"Kevin\s+Vallier's\s+decision\s+as\s+PI", "the PI's decision"),
    (r"John\s+Schuler's", "the co-investigator's"),
    (r"John\s+Schuler", "the co-investigator"),
    (r"Kevin's\s+and\s+John's", "the investigators'"),
    (r"John\s+and\s+Kevin|Kevin\s+and\s+John", "the investigators"),
    (r"Jim\s+Caton's|Jim's", "the operator's"),
    (r"Jim\s+Caton|\bJim\b", "the operator"),
    (r"Kevin\s+Vallier's|Kevin's", "the PI's"),
    (r"Kevin\s+Vallier|\bKevin\b", "the PI"),
    (r"John's", "the co-investigator's"),
    (r"\bJohn\b", "the co-investigator"),
    (r"Vallier's", "the PI's"),
    (r"\bVallier\b", "the PI"),
    (r"Schuler's", "the co-investigator's"),
    (r"\bSchuler\b", "the co-investigator"),
]
# Every repository `references/` path (handoffs, pin evidence, releases, bridges, the security logs) is internal on the
# changelog page. It is wider than the site-wide denylist, which allows the analytics guide's `references/releases/`.
_INTERNAL = r"(?:Projects-private/|Projects/|tmp/|\.claude/|references/|workSummaries/)"
_DECISION = r"D(?!3\b)\d{1,3}"          # a decision id; D3 is the library
_DECISIONS = [
    (rf"\s*\({_DECISION}(?:,\s*{_DECISION})*\)", ""),                                 # " (D73)"
    (rf"\bdecisions\s+{_DECISION}(?:,\s*{_DECISION})*(?:,?\s*and\s+{_DECISION})?\b", "recorded decisions"),
    (rf"\bdecision\s+{_DECISION}\b", "a recorded decision"),
    (rf"\bas\s+{_DECISION}\s+decided\b", "as decided"),
    (rf"(?<=\(){_DECISION},\s*", ""),                                                   # "(D51, Jim, ...)"
    (rf"[,;]\s*{_DECISION}\b(?=[),;])", ""),                                            # "(T5-1, D32)"
    (rf"\b{_DECISION}\b", "a recorded decision"),
]


def _sentence_start(text: str, i: int) -> bool:
    line = text[text.rfind("\n", 0, i) + 1:i]
    head = line.rstrip(" *_(")
    return not head.strip(" -") or head.rstrip().endswith((".", "!", "?")) and not head.endswith("(")


def _sub(pattern: str, repl: str, text: str) -> str:
    def f(m: re.Match) -> str:
        return repl[:1].upper() + repl[1:] if repl and _sentence_start(text, m.start()) else repl
    return re.sub(pattern, f, text)


# A string only this page carries: tests/test_public_site_exposure.py checks the built changelog page has it.
PUBLIC_CHANGELOG_MARKER = "<!-- baseagent-public-changelog-edition (P09) -->"


def render_public_changelog() -> str:
    """CHANGELOG.md with names replaced by roles, internal paths and decision ids removed (the site's edition)."""
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    text = text.split("\n", 1)[1] if text.startswith("# ") else text      # the page has its own title
    for pat, repl in _ROLES:
        text = _sub(pat, repl, text)
    text = re.sub(rf"\(`[^`\n]*{_INTERNAL}[^`\n]*`\)", "*(internal)*", text)
    text = re.sub(rf"`[^`\n]*{_INTERNAL}[^`\n]*`", "*(internal)*", text)
    text = re.sub(rf"[\w./-]*{_INTERNAL}[\w./-]*", "*(internal)*", text)
    for pat, repl in _DECISIONS:
        text = _sub(pat, repl, text)
    head = ("This is the public edition of the repository's `CHANGELOG.md`: people are named by role (the operator, "
            "the PI and co-investigator of the experiments), and internal paths and decision ids are left out. The "
            "repository's file is the record.\n")
    return GENERATED + PUBLIC_CHANGELOG_MARKER + "\n\n" + head + text


# ---------------------------------------------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------------------------------------------

def load_manuscripts() -> list[dict]:
    """Read docs_src/manuscripts/manifest.json (multi-manuscript registry for API & docs site)."""
    manifest_path = DOCS / "manuscripts" / "manifest.json"
    if not manifest_path.exists():
        return []
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    return list(data.get("manuscripts", []))


def render_manuscripts_index(manuscripts: list[dict]) -> str:
    """Render docs_src/manuscripts/index.md from docs_src/manuscripts/manifest.json."""
    lines = [
        GENERATED,
        "# Manuscripts",
        "",
        "Research manuscripts tied to `baseAgent`, indexed from `docs_src/manuscripts/manifest.json` and exposed "
        "programmatically in `docs_src/explorer/api.json` (`manuscripts`).",
        "",
    ]
    for m in manuscripts:
        slug = m["slug"]
        title = m["title"]
        subtitle = m.get("subtitle", "")
        authors = ", ".join(m.get("authors", []))
        affiliations = m.get("affiliations", "")
        status = m.get("status", "draft")
        date = m.get("date", "")
        exp_ref = m.get("experiment_ref", "")
        versions = ", ".join(f"`{v}`" for v in m.get("baseagent_versions", []))
        reader_rel = f"{slug}/{m['reader_file']}"
        pdf_rel = f"{slug}/{m['pdf_file']}"
        tex_rel = f"{slug}/{m['tex_file']}"
        heading = f"## {title}" + (f": {subtitle}" if subtitle else "")
        lines += [
            heading,
            "",
            f"- **Authors:** {authors}",
            *(
                [f"- **Affiliations:** {affiliations}"]
                if affiliations else []
            ),
            f"- **Status / Date:** `{status}` ({date})" + (f" · {exp_ref}" if exp_ref else ""),
            *(
                [f"- **baseAgent versions:** {versions}"]
                if versions else []
            ),
            f"- **Read & Download:** [Open interactive reader →]({reader_rel}) · [View PDF]({pdf_rel}) · [LaTeX source (.tex)]({tex_rel})",
            "",
            m.get("abstract", ""),
            "",
        ]
    return "\n".join(line for line in lines if line is not None) + "\n"


def outputs() -> dict[Path, bytes]:
    ref = build_reference()
    manuscripts = load_manuscripts()
    # Strip internal repository source_dist path before publishing into explorer/api.json (P09 exposure gate).
    ref["manuscripts"] = [{k: v for k, v in m.items() if k != "source_dist"} for m in manuscripts]
    files: dict[Path, bytes] = {API_DIR / "index.md": (GENERATED + render_index(ref)).encode(),
                                API_DIR / "schemas.md": (GENERATED + render_schemas(ref)).encode(),
                                EXPLORER / "api.json": (json.dumps(ref, indent=1, ensure_ascii=False) + "\n").encode()}
    if manuscripts:
        ms_dir = DOCS / "manuscripts"
        files[ms_dir / "index.md"] = render_manuscripts_index(manuscripts).encode()
        for m in manuscripts:
            src_dist = m.get("source_dist")
            if not src_dist:
                continue
            src_root = ROOT / src_dist
            dst_root = ms_dir / m["slug"]
            if src_root.is_dir():
                for p in sorted(src_root.rglob("*")):
                    if p.is_file():
                        files[dst_root / p.relative_to(src_root)] = p.read_bytes()
    for m in ref["modules"]:
        files[API_DIR / f"{m['slug']}.md"] = (GENERATED + render_module(m)).encode()
    for src, dst in VENDOR:
        files[EXPLORER / "endojs" / dst] = (ROOT / "ports/endojs" / src).read_bytes()
    files[EXPLORER / SES[1]] = (ROOT / SES[0]).read_bytes()
    for slug, path, cls, funcs, js in MODEL_PAGES:
        files[MODELS_GEN / f"{slug}-grants.md"] = render_grants(path, cls, funcs, js).encode()
        files[MODELS_GEN / f"{slug}-params.md"] = render_params(path, cls).encode()
    for page in sorted((DOCS / "models").glob("*.md")):
        refs = render_references(page)
        if refs is not None:
            files[MODELS_GEN / f"{page.stem}-references.md"] = refs.encode()
    for page in REFERENCED_PAGES:   # pages outside Models that cite: their lists go beside the CLI reference
        refs = render_references(DOCS / page)
        if refs is not None:
            files[REFERENCE_GEN / f"{Path(page).stem}-references.md"] = refs.encode()
    files[REFERENCE_GEN / "cli.md"] = render_cli().encode()
    files[PROJECT_GEN / "changelog-public.md"] = render_public_changelog().encode()
    return files


def nav_pages() -> list[str]:
    """The generated reference pages mkdocs.yml must list (checked, so a new module cannot be left out of the nav)."""
    pages = ["api-reference/index.md"] + [f"api-reference/{s}.md" for s, *_ in SURFACE] + ["api-reference/schemas.md"]
    if load_manuscripts():
        pages.append("manuscripts/index.md")
    return pages


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="verify the generated files are current; write nothing")
    a = ap.parse_args(argv)
    files = outputs()
    expected_dirs = {API_DIR, EXPLORER / "endojs", EXPLORER / "endojs" / "core", EXPLORER / "endojs" / "models",
                     MODELS_GEN, REFERENCE_GEN, PROJECT_GEN, DOCS / "manuscripts"}
    strays = [p for d in expected_dirs if d.is_dir() for p in d.iterdir()
              if p.is_file() and p not in files and p.suffix in (".md", ".mjs")]
    if a.check:
        stale = [p for p, b in files.items() if not p.is_file() or p.read_bytes() != b] + strays
        mk = (ROOT / "mkdocs.yml").read_text(encoding="utf-8") if (ROOT / "mkdocs.yml").is_file() else ""
        missing_nav = [p for p in nav_pages() if p not in mk]
        for p in stale:
            print(f"stale: {p.relative_to(ROOT)}", file=sys.stderr)
        for p in missing_nav:
            print(f"not in mkdocs.yml nav: {p}", file=sys.stderr)
        if stale or missing_nav:
            print("run: python3 scripts/build_api_site.py", file=sys.stderr)
            return 1
        print(f"api site current ({len(files)} generated files)")
        return 0
    for p, b in files.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.is_file() or p.read_bytes() != b:
            p.write_bytes(b)
    for p in strays:
        p.unlink()
    print(f"wrote {len(files)} generated files under {DOCS.relative_to(ROOT)}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
