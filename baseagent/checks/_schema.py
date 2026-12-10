"""baseagent.checks._schema — load the shipped schemas and validate against them with the stdlib only.

The base install has no dependencies, so the runners cannot rely on `jsonschema`. This module implements the subset
of JSON Schema Draft 2020-12 that the shipped schemas use. It is FAIL-CLOSED: a schema keyword it does not
implement raises `SchemaError` instead of being ignored, so editing a schema can never silently weaken a check. The
tests (`dev` extra) check that every shipped schema is a valid Draft 2020-12 schema and that this validator and
`jsonschema` agree on the samples and on mutated negatives.
"""
from __future__ import annotations

import functools
import json
import pathlib
import re
from typing import Iterator

from baseagent.errors import SchemaError

__all__ = ["SCHEMA_DIR", "SCHEMAS", "load_schema", "iter_errors", "check_supported"]

SCHEMA_DIR = pathlib.Path(__file__).resolve().parent.parent / "schemas"
SCHEMAS = ("trace", "check-report", "llm-uniformity-manifest", "stream", "table", "run", "manifest", "analysis", "experiment", "release", "measures", "conformance", "agentteams-runner")

# Annotation keywords carry no assertion; the rest are the assertions implemented below.
_ANNOTATIONS = frozenset({"$schema", "$id", "$comment", "title", "description", "examples", "default", "$defs",
                          "deprecated", "readOnly", "writeOnly"})
_ASSERTIONS = frozenset({"type", "enum", "const", "required", "properties", "additionalProperties",
                         "patternProperties", "propertyNames", "items", "prefixItems", "minItems", "maxItems",
                         "uniqueItems", "minLength", "pattern", "minimum", "maximum", "minProperties", "$ref",
                         "anyOf", "oneOf", "allOf", "not"})
_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}


def load_schema(name: str) -> dict:
    """The shipped schema `<name>.schema.json` (raises SchemaError when missing, not JSON, or using anything the
    validator does not support)."""
    if name not in SCHEMAS:
        raise SchemaError(f"unknown schema {name!r} (known: {list(SCHEMAS)})")
    p = SCHEMA_DIR / f"{name}.schema.json"
    try:
        schema = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SchemaError(f"schema {p.name} unreadable: {type(exc).__name__}") from None
    check_supported(schema)          # the whole schema, up front (fail-closed)
    return schema


def _is_type(v, t: str) -> bool:
    if t == "integer":
        return (isinstance(v, int) and not isinstance(v, bool)) or (isinstance(v, float) and v.is_integer())
    if t == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    if t not in _TYPES:
        raise SchemaError(f"unknown type {t!r}")
    if t == "boolean":
        return isinstance(v, bool)
    return isinstance(v, _TYPES[t])


def _equal(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_equal(a[k], b[k]) for k in a)
    return a == b


@functools.lru_cache(maxsize=None)
def _compile(pattern: str) -> "re.Pattern":
    """The pattern with ECMA-262 `$` semantics: a bare `$` anchor matches only at the very end (Python's `$` also
    matches before a trailing newline, which would let "<64 hex>\\n" pass `^[0-9a-f]{64}$`). Stricter than
    `jsonschema`, which uses `re.search` unchanged. Fail-closed: a `$` inside a character class or an escaped `\\$`
    (which a rewrite could get wrong) and a pattern Python cannot compile raise SchemaError."""
    if not isinstance(pattern, str):
        raise SchemaError(f"a pattern must be a string, not {type(pattern).__name__}")
    out, i, in_class = [], 0, False
    while i < len(pattern):
        c = pattern[i]
        if c == "\\":
            if i + 1 < len(pattern) and pattern[i + 1] == "$":
                raise SchemaError(f"unsupported pattern {pattern!r}: an escaped '\\$' (fail-closed)")
            out.append(pattern[i:i + 2])
            i += 2
            continue
        if in_class:
            if c == "$":
                raise SchemaError(f"unsupported pattern {pattern!r}: '$' inside a character class (fail-closed)")
            if c == "]":
                in_class = False
            out.append(c)
        elif c == "[":
            in_class = True
            out.append(c)
            if pattern[i + 1:i + 2] == "^":          # a negation, then a literal leading ']' stays in the class
                out.append("^")
                i += 1
            if pattern[i + 1:i + 2] == "]":
                out.append("]")
                i += 1
        else:
            out.append(r"\Z" if c == "$" else c)
        i += 1
    try:
        return re.compile("".join(out))
    except re.error as exc:
        raise SchemaError(f"pattern {pattern!r} does not compile: {exc}") from None


def _search(pattern: str, text: str) -> bool:
    return _compile(pattern).search(text) is not None


_SUBSCHEMA = ("additionalProperties", "items", "propertyNames", "not")
_SUBSCHEMA_MAP = ("properties", "patternProperties", "$defs")
_SUBSCHEMA_LIST = ("prefixItems", "allOf", "anyOf", "oneOf")


def check_supported(schema, root=None, where: str = "#") -> None:
    """Walk the WHOLE schema (every subschema, whether or not an instance would reach it) and raise SchemaError on
    any unsupported keyword, unknown type name, unresolvable `$ref` or unsupported pattern. `load_schema` calls it, so
    fail-closed does not depend on which parts of a schema an instance happens to visit."""
    root = schema if root is None else root
    if isinstance(schema, bool):
        return
    if not isinstance(schema, dict):
        raise SchemaError(f"{where}: a schema must be an object or a boolean")
    unknown = set(schema) - _ANNOTATIONS - _ASSERTIONS
    if unknown:
        raise SchemaError(f"{where}: unsupported schema keyword(s) {sorted(unknown)} (fail-closed)")
    if "type" in schema:
        for t in schema["type"] if isinstance(schema["type"], list) else [schema["type"]]:
            if t not in _TYPES and t not in ("integer", "number"):
                raise SchemaError(f"{where}: unknown type {t!r}")
    if "$ref" in schema:
        _resolve(root, schema["$ref"])
    if "pattern" in schema:
        _compile(schema["pattern"])
    for pat in schema.get("patternProperties", {}):
        _compile(pat)
    for k in _SUBSCHEMA:
        if k in schema:
            check_supported(schema[k], root, f"{where}/{k}")
    for k in _SUBSCHEMA_MAP:
        for name, sub in schema.get(k, {}).items():
            check_supported(sub, root, f"{where}/{k}/{name}")
    for k in _SUBSCHEMA_LIST:
        for i, sub in enumerate(schema.get(k, [])):
            check_supported(sub, root, f"{where}/{k}/{i}")


def _ptr(path: tuple) -> str:
    return "/" + "/".join(str(p).replace("~", "~0").replace("/", "~1") for p in path) if path else ""


def _resolve(root: dict, ref: str) -> dict:
    if not ref.startswith("#/$defs/") or ref.count("/") != 2:
        raise SchemaError(f"unsupported $ref {ref!r} (only '#/$defs/<name>')")
    try:
        return root["$defs"][ref.split("/")[2]]
    except (KeyError, TypeError):
        raise SchemaError(f"unresolved $ref {ref!r}") from None


def iter_errors(instance, schema: dict, root: dict | None = None, path: tuple = ()) -> Iterator[tuple]:
    """Yield (json-pointer, message) for every violation of `schema` by `instance`."""
    root = schema if root is None else root
    if schema is True:
        return
    if schema is False:
        yield _ptr(path), "no value is allowed here"
        return
    if not isinstance(schema, dict):
        raise SchemaError(f"a schema must be an object or a boolean at {_ptr(path) or '/'}")
    unknown = set(schema) - _ANNOTATIONS - _ASSERTIONS
    if unknown:
        raise SchemaError(f"unsupported schema keyword(s) {sorted(unknown)} (fail-closed)")
    here = _ptr(path)
    if "$ref" in schema:
        yield from iter_errors(instance, _resolve(root, schema["$ref"]), root, path)
    if "type" in schema:
        ts = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_is_type(instance, t) for t in ts):
            yield here, f"expected type {'/'.join(ts)}, got {type(instance).__name__}"
            return
    if "const" in schema and not _equal(instance, schema["const"]):
        yield here, f"must equal {schema['const']!r}"
    if "enum" in schema and not any(_equal(instance, e) for e in schema["enum"]):
        yield here, f"must be one of {schema['enum']!r}"
    for sub in schema.get("allOf", ()):
        yield from iter_errors(instance, sub, root, path)
    if "anyOf" in schema and not any(not list(iter_errors(instance, s, root, path)) for s in schema["anyOf"]):
        yield here, "matches none of anyOf"
    if "oneOf" in schema:
        n = sum(1 for s in schema["oneOf"] if not list(iter_errors(instance, s, root, path)))
        if n != 1:
            yield here, f"matches {n} of oneOf (exactly one required)"
    if "not" in schema and not list(iter_errors(instance, schema["not"], root, path)):
        yield here, "matches a schema it must not match"
    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            yield here, f"shorter than {schema['minLength']}"
        if "pattern" in schema and not _search(schema["pattern"], instance):
            yield here, f"does not match {schema['pattern']!r}"
    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            yield here, f"less than {schema['minimum']}"
        if "maximum" in schema and instance > schema["maximum"]:
            yield here, f"greater than {schema['maximum']}"
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            yield here, f"fewer than {schema['minItems']} item(s)"
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            yield here, f"more than {schema['maxItems']} item(s)"
        if schema.get("uniqueItems") and any(_equal(a, b) for i, a in enumerate(instance)
                                             for b in instance[i + 1:]):
            yield here, "items are not unique"
        prefix = schema.get("prefixItems", [])
        for i, (v, s) in enumerate(zip(instance, prefix)):
            yield from iter_errors(v, s, root, path + (i,))
        if "items" in schema:
            for i, v in enumerate(instance[len(prefix):], start=len(prefix)):
                yield from iter_errors(v, schema["items"], root, path + (i,))
    if isinstance(instance, dict):
        if "minProperties" in schema and len(instance) < schema["minProperties"]:
            yield here, f"fewer than {schema['minProperties']} propert(ies)"
        for k in schema.get("required", ()):
            if k not in instance:
                yield here, f"missing required property {k!r}"
        props = schema.get("properties", {})
        pats = schema.get("patternProperties", {})
        for k, v in instance.items():
            if "propertyNames" in schema:
                for _p, msg in iter_errors(k, schema["propertyNames"], root, path):
                    yield _ptr(path + (k,)), f"property name {k!r}: {msg}"
            matched = False
            if k in props:
                matched = True
                yield from iter_errors(v, props[k], root, path + (k,))
            for pat, s in pats.items():
                if _search(pat, k):
                    matched = True
                    yield from iter_errors(v, s, root, path + (k,))
            if not matched and "additionalProperties" in schema:
                ap = schema["additionalProperties"]
                if ap is False:
                    yield _ptr(path + (k,)), f"unknown property {k!r}"
                else:
                    yield from iter_errors(v, ap, root, path + (k,))
