#!/usr/bin/env python3
"""service.py (moved from Experiment 1's sim/ into the harness, K9 step 3, unchanged; the analysis freeze follows it
here, K-e): the one service-identity rule, used by the coordinator (live, at every receipt and when a directory is
reopened), by the pilot validation, publication and the analysis (rounds 6 and 7).

A receipt reports two identity fields, the upstream provider that served the call and the model version. A field
counts as reported only if it is a non-empty string (round 7: an empty string is not a report). Within one cohort of
one model the two fields are checked separately: a missing value is evidence of neither agreement nor disagreement,
and two different reported values are a conflict. For a backend whose provider is pinned with fallbacks off (the
chat backend) a missing report is tolerated and counted; for a backend without provider routing (the decisions-only
model) every successful receipt must report both fields. For a production model the reported values must also be the
expected service: the provider named for the pinned endpoint in its frozen snapshot, and the profile's model slug,
exactly or followed by a dated version suffix (-YYYYMMDD or -YYYY-MM-DD), or a declared alias of either (the
configuration's llm.expected_service_aliases, carried in the execution identity)."""
import re

FIELDS = ('provider', 'model')
DATED = re.compile(r'-(\d{8}|\d{4}-\d{2}-\d{2})')


def valid(v):
    return isinstance(v, str) and v.strip() != ''


def reported(pairs):
    """The reported values of each field in a list of [provider, model] pairs (missing or empty values ignored)."""
    out = {f: set() for f in FIELDS}
    for p in pairs or ():
        for f, v in zip(FIELDS, p):
            if valid(v):
                out[f].add(v)
    return out


def service_conflicts(pair_lists):
    """The fields with more than one reported value across all the given lists of [provider, model] pairs, as
    {field: sorted values}; an empty dict means no conflict."""
    seen = {f: set() for f in FIELDS}
    for pairs in pair_lists:
        for f, vals in reported(pairs).items():
            seen[f] |= vals
    return {f: sorted(v) for f, v in seen.items() if len(v) > 1}


def unreported_identity(meta, pinned):
    """For a successful receipt's metadata: the identity fields that must be reported but are not. A pinned backend
    needs neither; an unpinned one needs both."""
    if pinned:
        return []
    meta = meta if isinstance(meta, dict) else {}
    return [f for f in FIELDS if not valid(meta.get(f))]


def model_matches(reported_model, slug, aliases=()):
    """The reported model string is the slug, the slug with a dated version suffix, or a declared alias (round 7: any
    other suffix, such as -turbo, is another model)."""
    if reported_model == slug or reported_model in aliases:
        return True
    return reported_model.startswith(slug) and DATED.fullmatch(reported_model[len(slug):]) is not None


def unexpected_service(values, expected):
    """The reported fields (a dict or a [provider, model] pair) that differ from the expected service
    {'provider': display name, 'model': slug, 'provider_aliases': [...], 'model_aliases': [...]}; missing values are not
    checked here."""
    if not expected:
        return []
    if not isinstance(values, dict):
        values = dict(zip(FIELDS, values))
    bad = []
    if valid(values.get('provider')) and values['provider'] != expected.get('provider') and \
            values['provider'] not in (expected.get('provider_aliases') or ()):
        bad.append('provider')
    if valid(values.get('model')) and not model_matches(values['model'], expected.get('model', ''),
                                                        expected.get('model_aliases') or ()):
        bad.append('model')
    return bad
