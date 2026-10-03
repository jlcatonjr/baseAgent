"""failure_labels.py (harness-a12-v3, P3 step 5, deliverable 8): a descriptive second axis on the reliability screen's
unusable replies. It never decides usability: the base reason is exactly the experiment's `ac_sim.classify_reply`
reason ('empty', 'out_of_range' or 'unparseable'; None for a usable reply), and the label only says what the unusable
reply looks like, so a reader of a failed screen can tell a model that reasons aloud and is cut at the token cap from
one that echoes an option line or answers a price instead of an index. `verify_screen`, the pass rule and the counts
do not read this module.

Why the base is reimplemented here. `ac_sim` imports this package (and binds itself to it), so this package may not
import `ac_sim`; `base()` is `classify_reply` line for line, on the same strict parser (`augment.llm_choice`'s
`parse_index` and `_strict_int`), and a test holds the two equal on every fixture.

The labels are a second axis and are not forced to nest inside the base reasons (an out-of-range number from a
model that leaked its reasoning is `reasoning_leak`; "1." is `unparseable` by base and `index_with_punctuation` by
label). For an unusable reply the first rule that matches gives the label (the precedence):

  1. `reasoning_leak`: the receipt's meta reports reasoning (`reasoning_present` true, or `reasoning_tokens` > 0), or
     the reply carries a `<think` tag (the backend's own reasoning_present test; this covers replies without meta);
  2. `empty_at_cap` / `empty_other`: the stripped reply is empty, at the token cap or not (unknown counts as not);
  3. `out_of_range_grid_price` / `out_of_range_ambiguous` / `out_of_range_other`: the strict parser read an integer
     outside [0, n). A price of the grid ABOVE `max_index` (default 20) is `out_of_range_grid_price`; a price of the
     grid at or below `max_index` is `out_of_range_ambiguous`, since it could equally be an option index (Experiment
     1's menus have at most 21 options, indices 0..20); any other integer is `out_of_range_other`. No grid given
     means `out_of_range_other`. An integer too long for int() is `out_of_range_other`;
  4. `echoed_option_line`: the reply starts with an option line, an integer, a colon and more text ("11: bid 65");
  5. `index_with_punctuation`: the reply's first token is an integer followed only by punctuation ("1.", "16.", "3)");
  6. `marked_up_number`: the reply's first token is an integer wrapped in markup ("**3**", "`3`", "_3_", "[3]",
     '"3"'), optionally followed by punctuation;
  7. `visible_reasoning_cut` / `prose_complete`: the reply is prose-led (its first character is a letter, '#', '*',
     '_', '>' or '-') and was cut at the token cap, or was not. Without the cap's evidence (no `finish_reason` and no
     `completion_tokens` in the meta) a prose-led reply that does not end in sentence punctuation (. ! ?, optionally
     followed by a closing quote or bracket) counts as cut;
  8. `other`.

"At the cap": the meta's `finish_reason` == 'length' when it is reported; otherwise `completion_tokens` >= max_tokens
when both are known; otherwise unknown.

The screen's labels file (`screen_labels`, written by the runner as SCREEN_RESULT[.<condition>].labels.json beside the
screen result) is built from the call record's receipts only (the reply and its meta), so it can be recomputed from
the record at any time (`recompute`). Its name starts with SCREEN_RESULT, so a new cohort moves it with the result.
"""
import hashlib
import json
import os
import re

from augment import llm_choice as LC

LABELS = ('reasoning_leak', 'empty_at_cap', 'empty_other', 'out_of_range_grid_price', 'out_of_range_ambiguous',
          'out_of_range_other',
          'echoed_option_line', 'index_with_punctuation', 'marked_up_number', 'visible_reasoning_cut',
          'prose_complete', 'other')                                      # in precedence order
BASES = ('empty', 'out_of_range', 'unparseable')
MAX_INDEX = 20          # Experiment 1's menus have at most 21 options (0..20): a grid price <= 20 may be an index
SCHEMA = 'screen failure labels v1'
LABELLER = 'experiments/agenticcapital_production/failure_labels.py'

_THINK = re.compile(r'<think', re.I)
_ECHO = re.compile(r'^-?\d+\s*:\s*\S')
_PUNCT = re.compile(r'^-?\d+[.,;:!?)\]]+$')
_MARKUP = re.compile(r'^([*_`"\'\[(]+)\s*-?\d+\s*([*_`"\')\]]+)[.,;:!?]*$')
_PROSE_LEAD = re.compile(r'^[^\W\d]|^[#*_>\-]', re.U)
_SENTENCE_END = re.compile(r'[.!?]["\')\]*_`]*$')


def base(reply, n):
    """`ac_sim.classify_reply(reply, n)` exactly: (index, None) for a usable reply, else (None, reason). Total."""
    try:
        idx = LC.parse_index(reply, n)
    except ValueError:
        return None, 'out_of_range'
    except Exception:                                   # noqa: BLE001
        return None, 'unparseable'
    if idx is not None:
        return idx, None
    if not reply.strip():
        return None, 'empty'
    try:
        v = LC._strict_int(reply)
    except ValueError:
        return None, 'out_of_range'
    except Exception:                                   # noqa: BLE001
        return None, 'unparseable'
    return None, ('out_of_range' if v is not None else 'unparseable')


def at_cap(meta, max_tokens):
    """True or False when the meta shows whether the reply stopped at the token cap; None when it cannot tell."""
    meta = meta if isinstance(meta, dict) else {}
    fr = meta.get('finish_reason')
    if isinstance(fr, str) and fr:
        return fr == 'length'
    ct = meta.get('completion_tokens')
    if isinstance(ct, int) and not isinstance(ct, bool) and isinstance(max_tokens, int) and not isinstance(max_tokens, bool):
        return ct >= max_tokens
    return None


def _reasoning(reply, meta):
    meta = meta if isinstance(meta, dict) else {}
    rt = meta.get('reasoning_tokens')
    return (meta.get('reasoning_present') is True or (isinstance(rt, (int, float)) and not isinstance(rt, bool) and rt > 0)
            or bool(_THINK.search(reply)))


def _in_grid(v, grid):
    if grid is None:
        return False
    if isinstance(grid, dict):
        lo, hi, step = grid.get('low'), grid.get('high'), grid.get('step')
        if not all(isinstance(x, int) and not isinstance(x, bool) for x in (lo, hi, step)) or step <= 0:
            return False
        return lo <= v <= hi and (v - lo) % step == 0
    return v in set(grid)


def _first_token(s):
    return s.split(None, 1)[0] if s else ''


def label(reply, n, meta=None, max_tokens=8, grid=None, max_index=MAX_INDEX):
    """(base, label) for one screen reply: (None, None) when the reply is usable, else classify_reply's reason and
    the descriptive label (the module docstring gives the precedence). `grid` is a price grid, either
    {'low', 'high', 'step'} or a collection of prices; `max_index` is the largest option index of any menu (a grid
    price at or below it is ambiguous). Total: never raises on a string reply."""
    _, why = base(reply, n)
    if why is None:
        return None, None
    s = reply.strip()
    cap = at_cap(meta, max_tokens)
    if _reasoning(reply, meta):
        return why, 'reasoning_leak'
    if not s:
        return why, 'empty_at_cap' if cap else 'empty_other'
    if why == 'out_of_range':
        try:
            v = LC._strict_int(reply)
        except Exception:                               # noqa: BLE001  (too many digits for int())
            v = None
        if v is None or not _in_grid(v, grid):
            return why, 'out_of_range_other'
        return why, 'out_of_range_grid_price' if v > max_index else 'out_of_range_ambiguous'
    tok = _first_token(s)
    if _ECHO.match(s):
        return why, 'echoed_option_line'
    if _PUNCT.match(tok):
        return why, 'index_with_punctuation'
    if _MARKUP.match(tok) or _MARKUP.match(s):
        return why, 'marked_up_number'
    if _PROSE_LEAD.match(s):
        cut = cap if cap is not None else not _SENTENCE_END.search(s)
        return why, 'visible_reasoning_cut' if cut else 'prose_complete'
    return why, 'other'


# ------------------------------------------------------------------------------------------------ the screen's file
def labeller_sha():
    """The sha256 of this module's file, recorded in every labels file."""
    with open(os.path.abspath(__file__), 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def _sha(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def read_record(path):
    """A call record's header and its receipts by key ({key: (reply, meta)}; a later receipt of a key replaces an
    earlier one, as verify_screen reads them). A malformed final line (a torn write) is ignored; a malformed line
    before the end raises ValueError."""
    with open(path, 'rb') as f:
        lines = f.read().split(b'\n')
    recs = []
    for k, raw in enumerate(lines):
        if not raw.strip():
            continue
        try:
            recs.append(json.loads(raw))
        except ValueError:
            if any(x.strip() for x in lines[k + 1:]):
                raise ValueError(f'{path}: malformed record before the end')
    hdr = recs[0] if recs and recs[0].get('j') == 'header' else {}
    got = {}
    for r in recs:
        if r.get('j') == 'recv' and 'reply' in r:
            got[r.get('key')] = (r['reply'], r.get('meta'))
    return hdr, got


def screen_labels(record_path, ns, condition, grid=None, max_tokens=None, max_index=MAX_INDEX):
    """The labels file's content for a screen record: the record's name and sha256, its cohort, the condition, the
    labeller's sha256, the token cap (the record's model profile's max_tokens unless given), the grid, `max_index`, a
    histogram {label: count} of the unusable replies and one item per unusable reply (prompt index, base, label). `ns`
    is the option count of each prompt of the panel, in order. A prompt without a reply is listed under `missing`."""
    hdr, got = read_record(record_path)
    if max_tokens is None:
        max_tokens = (hdr.get('model') or {}).get('max_tokens')
    hist, items, missing = {}, [], []
    for i, n in enumerate(ns):
        if str(i) not in got:
            missing.append(i)
            continue
        reply, meta = got[str(i)]
        b, lab = label(reply, n, meta=meta, max_tokens=max_tokens, grid=grid, max_index=max_index)
        if b is not None:
            hist[lab] = hist.get(lab, 0) + 1
            items.append(dict(i=i, base=b, label=lab))
    return dict(schema=SCHEMA, record=os.path.basename(record_path), record_sha=_sha(record_path),
                cohort=hdr.get('cohort'), condition=condition, labeller=LABELLER, labeller_sha=labeller_sha(),
                max_tokens=max_tokens, grid=grid, max_index=max_index, prompts=len(ns), unusable=len(items), histogram=hist,
                items=items, missing=missing)


def recompute(labels_path, record_path, ns, condition, grid=None, max_tokens=None, max_index=MAX_INDEX):
    """Rebuild a labels file from its record. Returns (equal, rebuilt): equal is True when the stored file is the
    rebuilt one (a changed record, labeller, panel or grid makes it False)."""
    rebuilt = screen_labels(record_path, ns, condition, grid=grid, max_tokens=max_tokens, max_index=max_index)
    try:
        with open(labels_path) as f:
            stored = json.load(f)
    except (OSError, ValueError):
        return False, rebuilt
    return stored == rebuilt, rebuilt
