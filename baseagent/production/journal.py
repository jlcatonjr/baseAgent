"""The durable run journal of Experiment 1 (moved unchanged from `ac_sim.py` v11, K9 step 3).

A run's journal is append-only JSON lines, each flushed and synced to disk before the caller goes on: the run's events
(from the simulation's event sink), its limits and runtime when it starts, a request record with a run-unique request
id before every model call and a receipt naming that id after it (decider.py). Resumption from the journal: a torn
final record is cut at the last complete record (and kept aside), every request is matched to its receipt by id (a
request without a receipt stays an attempt of unknown outcome, however many stops there were), the committed prefix is
re-driven and checked event by event, the interrupted opportunity must match exactly, a reply already received is
applied without asking again, the recorded call cap holds unless an amendment is recorded, and each opportunity is
applied once; a complete journal is finalized by replaying it from disk (the simulation's replay_run), without the
model."""
import hashlib
import json
import os
import time
from collections import defaultdict

from . import science
from .decider import RecordedClient, PENDING_KEYS, make


class JournalCorrupt(Exception):
    """A journal record other than the last is malformed, or the records contradict each other."""


KEEP = object()                                         # resume with the call cap recorded in the journal


class Journal:
    """Append-only JSON lines, each flushed and synced to disk before the caller goes on. A fresh run's journal must
    not exist yet (or be empty); resume_from_journal() reopens an existing one after recover_journal()."""
    def __init__(self, path, known_ps=None, fresh=True):
        if fresh and os.path.exists(path) and os.path.getsize(path) > 0:
            raise JournalCorrupt(f'{path}: a fresh run cannot start on an existing journal')
        self.path = path; self.f = open(path, 'a'); self.known_ps = set(known_ps or ())
        self._canon = science().canon

    def write(self, rec):
        """Append `rec` as one line in the simulation's canonical form (`canon`), flushed and synced to disk before
        returning."""
        self.f.write(self._canon(rec) + '\n'); self.f.flush(); os.fsync(self.f.fileno())

    def close(self):
        """Close the journal's file."""
        self.f.close()


# ------------------------------------------------------------------------------------------------ resume
def _max_rid(opps, pending=None):
    rids = [0]
    for e in opps:
        llm = e.get('llm')
        if llm:
            rids += [a.get('rid') or 0 for a in llm['att']] + [llm.get('rid') or 0]
    if pending:
        rids += [a.get('rid') or 0 for a in pending.get('att', [])] + [pending.get('rid') or 0]
    return max(rids)


def resume_run(prefix_events, pending, live_client, journal=None, max_calls=None, next_rid=None, gate=None):
    """Resume a run that halted: re-drive the committed prefix from the record (same seed, same scheduler draws,
    same book, fills and period; every recorded reply re-applied to a byte-identical prompt), check each re-driven
    event against the prefix, require the next opportunity to equal the interrupted one field by field, apply a
    reply that was already received without asking again, and only then call the live model. A per-trader budget of
    the live client is charged in the harness's own unit: one successful call per committed opportunity, and one for
    a reply received before the stop. Request ids continue after the largest recorded one. Each opportunity is
    applied exactly once."""
    S = science()
    start = prefix_events[0]
    if start['code'] != S.CODE_ID:
        raise S.ReplayMismatch('cannot resume with different code or configuration')
    opps = [e for e in prefix_events if e['k'] == 'opp']
    if hasattr(live_client, 'restore_usage'):
        used = defaultdict(int)
        for e in opps:
            if 'llm' in e:
                used[e['a']] += 1
        if pending is not None and pending.get('reply') is not None:
            used[pending['a']] += 1
        live_client.restore_usage(used)
    kw = S._start_kwargs(start)
    dec = make(client=RecordedClient(opps, live=live_client, pending=pending), journal=journal,       # K12 step 4
               journal_from=len(prefix_events), max_calls=max_calls,
               next_rid=max(next_rid or 1, _max_rid(opps, pending) + 1), gate=gate)
    r = S.Run(kw.pop('world'), kw.pop('arm'), kw.pop('Q'), kw.pop('seed'), record=True, decider=dec, **kw)
    n_prefix = len(prefix_events)
    orig_emit = r.emit

    def checked_emit(k, **data):
        i = r.n_events
        orig_emit(k, **data)
        if i < n_prefix and r.events[i] != prefix_events[i]:
            raise S.ReplayMismatch(f'resumed event {i} differs from the committed prefix')
    r.emit = checked_emit
    return r.run()


# ------------------------------------------------------------------------------------------------ reading
def _parse_record(raw):
    try:
        obj = json.loads(raw.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return None
    return obj if isinstance(obj, dict) else None


def scan_journal(path):
    """Read a journal without changing it. Returns (records, end, tail): the complete records; the byte offset just
    after the last complete record; and tail = None, ('torn', bytes) for a malformed final record (a write the
    process did not finish), or ('no_newline', b'') for a complete final record whose newline is missing. A
    malformed record followed by any other record raises JournalCorrupt: only the last record can be torn."""
    with open(path, 'rb') as f:
        data = f.read()
    segs = data.split(b'\n'); last = segs.pop()
    recs, off = [], 0
    for i, raw in enumerate(segs):
        obj = _parse_record(raw)
        if obj is None:
            if i == len(segs) - 1 and not last:
                return recs, off, ('torn', data[off:])
            raise JournalCorrupt(f'{path}: malformed record at byte {off}, followed by further records')
        recs.append(obj); off += len(raw) + 1
    if last:
        obj = _parse_record(last)
        if obj is None:
            return recs, off, ('torn', data[off:])
        recs.append(obj)
        return recs, len(data), ('no_newline', b'')
    return recs, off, None


def recover_journal(path):
    """Prepare an interrupted journal for appending: a torn final record is cut at the last complete record (the cut
    bytes are kept, synced, in path + '.torn-<k>'), and a missing final newline is added. Returns the complete
    records and what was done: 'cut', 'newline' or None."""
    recs, end, tail = scan_journal(path)
    if tail is None:
        return recs, None
    if tail[0] == 'torn':
        k = 1
        while os.path.exists(f'{path}.torn-{k}'):
            k += 1
        with open(f'{path}.torn-{k}', 'wb') as f:
            f.write(tail[1]); f.flush(); os.fsync(f.fileno())
        with open(path, 'r+b') as f:
            f.truncate(end); f.flush(); os.fsync(f.fileno())
        return recs, 'cut'
    with open(path, 'ab') as f:
        f.write(b'\n'); f.flush(); os.fsync(f.fileno())
    return recs, 'newline'


def journal_state(recs, path='journal'):
    """Interpret a journal's complete records and reconcile them (round 5: the committed events must agree with the raw
    call records, not only in number). Checked, each an error: events numbered consecutively from the start event;
    every request with a unique request id; every receipt naming exactly one request and written after it; every
    prompt hash with its text recorded once and matching it; for every committed opportunity, its requests (in
    journal order) are exactly the event's attempts followed by its successful call, each with the opportunity's
    context and prompt hash, all written after the previous opportunity was committed and before this one; each failed
    attempt equals its error receipt, an unknown attempt has no receipt, and the successful receipt's reply and
    metadata equal the event's, written before the commitment; requests open for at most one opportunity, with one
    context and prompt, none after a received reply, none in a complete run; one limits record. Returns events,
    pending (the open opportunity with every attempt so far in request order: an error receipt is a failed attempt,
    a request without a receipt an attempt of unknown outcome, however many stops there were), known prompt hashes,
    complete, limits (amendments applied), amendments, sessions, requests, next_rid and raw call accounting."""
    def bad(msg):
        raise JournalCorrupt(f'{path}: {msg}')
    events = [r for r in recs if 'k' in r]
    if any(e.get('e') != i for i, e in enumerate(events)):
        bad('events are not numbered consecutively')
    if events and events[0]['k'] != 'start':
        bad('the first event is not the start of a run')
    complete = bool(events) and events[-1]['k'] == 'end'
    pos_req, pos_recv, reqs, by_rid = {}, {}, [], {}
    for i, r in enumerate(recs):
        if r.get('j') == 'req':
            if r.get('rid') is None or r['rid'] in pos_req:
                bad('a request has no id, or an id repeats')
            pos_req[r['rid']] = i; reqs.append(r)
        elif r.get('j') == 'recv':
            rid = r.get('rid')
            if rid not in pos_req or rid in pos_recv:
                bad(f'receipt {rid} names no earlier request, or repeats')
            pos_recv[rid] = i; by_rid[rid] = r
    texts = {}
    for q in reqs:
        if 'text' in q:
            if hashlib.sha256(q['text'].encode()).hexdigest() != q['ps'] or q['ps'] in texts:
                bad(f"request {q['rid']}: its text does not match its prompt hash, or is recorded twice")
            texts[q['ps']] = pos_req[q['rid']]
    for q in reqs:
        if q['ps'] not in texts or texts[q['ps']] > pos_req[q['rid']]:
            bad(f"request {q['rid']}: its prompt text is not recorded at or before it")
    pos_opp = {r['oid']: i for i, r in enumerate(recs) if r.get('k') == 'opp'}
    committed = {e['oid']: e for e in events if e['k'] == 'opp'}
    per_oid = defaultdict(list)
    for q in reqs:
        per_oid[q['oid']].append(q)
    order = sorted(pos_opp.items(), key=lambda t: t[1])
    prev_pos = {oid: (order[k - 1][1] if k else -1) for k, (oid, _) in enumerate(order)}
    ckeys = PENDING_KEYS
    for oid, e in committed.items():
        qs = per_oid.get(oid, [])
        if 'llm' not in e:
            if qs:
                bad(f'opportunity {oid} has requests but no model record')
            continue
        llm = e['llm']
        want = [a.get('rid') for a in llm['att']] + [llm.get('rid')]
        if [q['rid'] for q in qs] != want:
            bad(f'opportunity {oid}: its requests {[q["rid"] for q in qs]} are not its recorded calls {want}')
        ctx = {k: e.get(k) for k in ckeys}
        for q in qs:
            if {k: q['ctx'].get(k) for k in ckeys} != ctx or q['ps'] != llm['ps']:
                bad(f"request {q['rid']} does not carry opportunity {oid}'s context and prompt")
            if not prev_pos[oid] < pos_req[q['rid']] < pos_opp[oid]:
                bad(f"request {q['rid']} is outside opportunity {oid}'s span of the journal")
        for a in llm['att']:
            rv = by_rid.get(a['rid'])
            if a.get('kind') == 'unknown':
                if rv is not None:
                    bad(f"attempt {a['rid']} is recorded as unknown but has a receipt")
            elif rv is None or rv.get('err') != a or pos_recv[a['rid']] > pos_opp[oid]:
                bad(f"failed attempt {a['rid']} does not match its receipt")
        rv = by_rid.get(llm.get('rid'))
        if rv is None or 'reply' not in rv or rv['reply'] != llm['rp'] or rv.get('meta') != llm.get('meta') \
                or pos_recv[llm['rid']] > pos_opp[oid]:
            bad(f"opportunity {oid}: the committed reply does not match its receipt")
    open_q = [q for q in reqs if q['oid'] not in committed]
    pending = None
    if open_q:
        if complete:
            bad('a complete run has an open request')
        q0 = open_q[0]
        last_commit = max(pos_opp.values(), default=-1)
        if any(q['oid'] != q0['oid'] or q['ctx'] != q0['ctx'] or q['ps'] != q0['ps'] or pos_req[q['rid']] < last_commit
               for q in open_q):
            bad('open requests disagree about the interrupted opportunity, or precede a commitment')
        att, rep = [], None
        for q in open_q:
            if rep is not None:
                bad(f"opportunity {q0['oid']}: a request after a received reply")
            rv = by_rid.get(q['rid'])
            if rv is None:
                att.append({'kind': 'unknown', 'detail': 'no receipt: the process stopped during the call',
                            'rid': q['rid']})
            elif 'err' in rv:
                if rv['err'].get('rid') != q['rid']:
                    bad(f"receipt {q['rid']} carries another request's error")
                att.append(dict(rv['err']))
            else:
                rep = rv
        pending = dict(q0['ctx'], ps=q0['ps'], att=att, reply=(rep['reply'] if rep else None),
                       meta=(rep.get('meta') if rep else None), rid=(rep['rid'] if rep else None))
    lim = [r for r in recs if r.get('j') == 'limits']
    if events and len(lim) != 1:
        bad('the run has no limits record, or more than one')
    limits = {k: v for k, v in (lim[0].items() if lim else ()) if k != 'j'}
    amends = [r for r in recs if r.get('j') == 'amend']
    for a in amends:
        limits['max_calls'] = a['max_calls']
    return dict(events=events, pending=pending, known=set(texts), complete=complete, limits=limits,
                amendments=amends, sessions=[r for r in recs if r.get('j') == 'session'], requests=len(reqs),
                next_rid=max(pos_req, default=0) + 1, raw_accounting=call_accounting_raw(recs))


def call_accounting_raw(recs):
    """The accounting categories of call_accounting(), derived from the raw request and receipt records."""
    recv = {r['rid']: r for r in recs if r.get('j') == 'recv'}
    acc = dict(successes=0, denied_before_provider=0, provider_or_transport_errors=0, unknown=0)
    for q in (r for r in recs if r.get('j') == 'req'):
        rv = recv.get(q['rid'])
        k = ('unknown' if rv is None else 'successes' if 'reply' in rv else
             'denied_before_provider' if rv['err'].get('kind') in MEDIATION_DENIALS else 'provider_or_transport_errors')
        acc[k] += 1
    acc['attempts'] = sum(acc.values())
    return acc


MEDIATION_DENIALS = ('rate-limited', 'refused')        # the harness denies these before the backend is reached


def call_accounting(events):
    """Model-call accounting from a run's record, in separate categories: attempts (every request); successes (a
    reply received, usable or not); denied before the provider (the mediation layer's rate-limited or refused: the
    backend was never reached); provider or transport errors (the provider was, or may have been, reached); and
    attempts of unknown outcome (no receipt: the process stopped during the call). Billing is the provider's own
    usage record (reply metadata), not these counts."""
    acc = dict(successes=0, denied_before_provider=0, provider_or_transport_errors=0, unknown=0)
    for e in events:
        llm = e.get('llm') if e.get('k') == 'opp' else None
        if not llm:
            continue
        acc['successes'] += 1
        for a in llm['att']:
            k = a.get('kind')
            acc['unknown' if k == 'unknown' else 'denied_before_provider' if k in MEDIATION_DENIALS
                else 'provider_or_transport_errors'] += 1
    acc['attempts'] = sum(acc.values())
    return acc


def read_journal(path):
    """Read-only view of a run journal: (events, pending, known prompt hashes, complete). A torn final record is
    left in place and ignored here; resume_from_journal() cuts it before appending."""
    recs, _, _ = scan_journal(path)
    s = journal_state(recs, path)
    return s['events'], s['pending'], s['known'], s['complete']


def journal_header(path):
    """The start event and state of a journal, read-only (the writer checks a run's identity with it)."""
    recs, _, _ = scan_journal(path)
    s = journal_state(recs, path)
    if not s['events']:
        raise JournalCorrupt(f'{path}: the journal has no start event')
    return s['events'][0], s


def resume_from_journal(path, live_client, max_calls=KEEP, amend_reason=None, gate=None):
    """Resume an LLM run from its journal after a halt or a process stop; appends to the same journal. A torn final
    record is cut first (and kept aside). The call cap is the one recorded when the run started, or by its last
    amendment; a different cap needs a reason, recorded as an amendment before any call. The live client's
    per-trader budget must be the recorded one (and, in endowment custody, its recorded opt-out from it). A session
    record (runtime) marks every resumption."""
    S = science()
    recs, fix = recover_journal(path)
    s = journal_state(recs, path)
    if s['complete']:
        raise S.ReplayMismatch('the journal records a complete run; finalize it with finalize_journal()')
    cap = s['limits'].get('max_calls')
    new_cap = cap if max_calls is KEEP else max_calls
    if new_cap != cap and not amend_reason:
        raise S.ReplayMismatch(f'the recorded call cap is {cap}; changing it to {new_cap} needs a recorded reason')
    tb = getattr(live_client, 'budget', None)
    if tb != s['limits'].get('trader_budget'):
        raise S.ReplayMismatch(f"the live client's per-trader budget {tb} differs from the recorded "
                               f"{s['limits'].get('trader_budget')}")
    oo = getattr(live_client, 'budget_opt_out', None)                  # T2-5: endowment custody's recorded opt-out
    if oo != s['limits'].get('trader_budget_opt_out'):
        raise S.ReplayMismatch(f"the live client's opt-out from the per-trader budget {oo!r} differs from the recorded "
                               f"{s['limits'].get('trader_budget_opt_out')!r}")
    check = getattr(gate, 'check_resume', None)          # opt-in: a gate may refuse a journal before anything is written
    if check is not None:
        check(recs)
    j = Journal(path, known_ps=s['known'], fresh=False)
    try:
        if new_cap != cap:
            j.write({'j': 'amend', 'max_calls': new_cap, 'previous': cap, 'reason': amend_reason, 'wall': time.time()})
        j.write({'j': 'session', 'kind': 'resume', 'runtime': S.RUNTIME, 'wall': time.time(), 'recovered': fix})
        return resume_run(s['events'], s['pending'], live_client, journal=j, max_calls=new_cap, next_rid=s['next_rid'],
                          gate=gate)
    finally:
        j.close()


def finalize_journal(path):
    """A complete journal, re-read from disk, reconciled (journal_state: every committed decision against its raw
    requests and receipts) and replayed without the model: every event compared, every recorded reply, which the
    reconciliation has shown to be the received one, re-applied to a byte-identical prompt, and the call accounting
    of the events equal to that of the raw records.
    Returns (replayed result, journal state). A journal that is incomplete, torn after its end, or does not replay,
    raises."""
    S = science()
    recs, _, tail = scan_journal(path)
    if tail is not None and tail[0] == 'torn':
        raise JournalCorrupt(f'{path}: a torn record follows the end of the run')
    s = journal_state(recs, path)
    if not s['complete']:
        raise S.ReplayMismatch(f'{path}: the run is not complete')
    res = S.replay_run(s['events'])
    if res['model_calls'] != s['requests'] or call_accounting(s['events']) != s['raw_accounting']:
        raise S.ReplayMismatch(f"{path}: the events' call accounting {call_accounting(s['events'])} differs from the "
                               f"raw call records {s['raw_accounting']}")
    return res, s


# The names STABILITY.md documents as public (T2-8); appended at the end so no cited line moves.
__all__ = ['Journal', 'resume_from_journal', 'finalize_journal', 'scan_journal', 'read_journal']
