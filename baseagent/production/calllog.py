#!/usr/bin/env python3
"""calllog.py v11 (moved from Experiment 1's sim/ into the harness, K9 step 3, unchanged in behaviour): a durable record of standalone model calls (the reliability screen and the reversed-menu
diagnostic), round-5 repairs.

The record is a JSON-lines file in the journal format of journal.py: a header binding it to the model profile, to the
set of items asked, and to the code (the simulation's identity and the hashes of this file and of the caller's
module); a session record for every start and resumption; and for every call a request (run-unique request id, the
item's key, the prompt hash, the prompt text the first time that hash appears) synced to disk before the call and a
receipt naming that request after it (the reply, or the infrastructure error). Reopening a record cuts a torn final
record (the cut bytes are kept beside it); a record torn in its header alone starts afresh. A different header is
refused. Every receipt must name one earlier request of the same item, once; every text must match its hash. An item
is bound to its prompt: asking it again with another prompt hash, or with text that does not match the hash, is
refused, and a saved reply is returned only for the same prompt. An item with a received reply is never asked again;
a request without a receipt is an attempt of unknown outcome. An optional gate (the paid-run coordinator) reserves
and settles each call's cost and checks each receipt's provider."""
import os, time, hashlib
from collections import defaultdict
from . import science
from . import journal as J
from . import decider as DC

S = science()                                   # the experiment's simulation (bound when ac_sim was imported)


class CallLogMismatch(Exception):
    """The record on disk belongs to another model, item set or code, or an item is asked with another prompt."""


class StaleHandle(Exception):
    """Round 7: the handle was opened in an earlier cohort of its model directory; it can neither return a saved reply
    nor make a call."""


def _code_identity(code_files):
    h = hashlib.sha256(S.canon(S.CODE_ID).encode())
    for p in [os.path.abspath(__file__)] + [os.path.abspath(p) for p in code_files]:
        with open(p, 'rb') as f:
            h.update(hashlib.sha256(f.read()).digest())
    return h.hexdigest()


class CallLog:
    """A durable record of standalone model calls (the module docstring gives the format and its rules).

    `CallLog(path, header, aid=..., code_files=..., gate=None)` opens or resumes the record at `path`; a different
    header is refused. `ask(client, key, ps, text)` returns `(reply or None, attempts)`, from the record when this item
    already has a reply for the same prompt; `journal()` gives the underlying journal; `close()` closes the file."""
    kind = 'standalone'                                 # K-c: the coordinator tells a call log from a market run by kind

    def __init__(self, path, header, aid='diagnostic', code_files=(), gate=None):
        # K12 (a), R15: the record's run seed for the sealed backend's seed rule: the record's header without its code
        # identity (the model, the item set, the cohort and the status), so a resumed record seeds the same calls
        self.run_seed = hashlib.sha256(S.canon(header).encode()).hexdigest()
        header = dict(header, code=_code_identity(code_files))
        self.path = path; self.aid = aid; self.gate = gate
        self.cohort = gate.current_cohort() if gate is not None and hasattr(gate, 'current_cohort') else None
        recs, fix = ([], None)
        if os.path.exists(path) and os.path.getsize(path) > 0:
            recs, fix = J.recover_journal(path)             # a torn header alone leaves an empty file: start afresh
        if recs:
            if recs[0].get('j') != 'header':
                raise J.JournalCorrupt(f'{path}: no header record')
            old = {k: v for k, v in recs[0].items() if k != 'j'}
            if old != header:
                diff = {k: (old.get(k), header.get(k)) for k in set(old) | set(header) if old.get(k) != header.get(k)}
                raise CallLogMismatch(f'{path} records a different model, item set or code: {sorted(diff)}')
            self.f = J.Journal(path, fresh=False)
            self.f.write({'j': 'session', 'kind': 'resume', 'runtime': S.RUNTIME, 'wall': time.time(), 'recovered': fix})
        else:
            recs = [dict(header, j='header')]
            self.f = J.Journal(path)
            self.f.write(recs[0])
            self.f.write({'j': 'session', 'kind': 'start', 'runtime': S.RUNTIME, 'wall': time.time()})
        self.attempts = defaultdict(list); self.reply = {}; self.meta = {}; self.bound = {}; self.texts = set()
        seen_req, seen_recv = {}, set()
        for r in recs:
            if r.get('j') == 'req':
                if r['rid'] in seen_req:
                    raise J.JournalCorrupt(f"{path}: request id {r['rid']} repeats")
                if 'text' in r:
                    if hashlib.sha256(r['text'].encode()).hexdigest() != r['ps']:
                        raise J.JournalCorrupt(f"{path}: request {r['rid']}: its text does not match its prompt hash")
                    self.texts.add(r['ps'])
                if r['ps'] not in self.texts:
                    raise J.JournalCorrupt(f"{path}: request {r['rid']}: no recorded text for its prompt hash")
                if self.bound.setdefault(r['key'], r['ps']) != r['ps']:
                    raise J.JournalCorrupt(f"{path}: item {r['key']} was asked with two different prompts")
                if r['key'] in self.reply:
                    raise J.JournalCorrupt(f"{path}: item {r['key']} was asked again after its reply")
                seen_req[r['rid']] = r
            elif r.get('j') == 'recv':
                q = seen_req.get(r.get('rid'))
                if q is None or r['rid'] in seen_recv or r.get('key') != q['key']:
                    raise J.JournalCorrupt(f"{path}: receipt {r.get('rid')} names no earlier request of its item, or repeats")
                seen_recv.add(r['rid'])
                if 'err' in r:
                    self.attempts[q['key']].append(r['err'])
                else:
                    self.reply[q['key']] = r['reply']; self.meta[q['key']] = r.get('meta')
        for rid, q in seen_req.items():
            if rid not in seen_recv:
                self.attempts[q['key']].append({'kind': 'unknown', 'detail': 'no receipt: the process stopped during '
                                                                            'the call', 'rid': rid})
        self.next_rid = max(seen_req, default=0) + 1

    def ask(self, client, key, ps, text, retries=S.CFG['llm']['infra_retries']):
        """The item's reply: from the record if one was received for this same prompt, otherwise asked (up to
        1 + retries attempts, each recorded). Returns (reply or None after persistent failure or a refusal by the
        gate, attempts)."""
        if hashlib.sha256(text.encode()).hexdigest() != ps:
            raise CallLogMismatch(f'item {key}: the text does not match its prompt hash')
        if self.bound.setdefault(key, ps) != ps:
            raise CallLogMismatch(f'item {key} is bound to another prompt ({self.bound[key][:12]}); refusing {ps[:12]}')
        if self.gate is not None and hasattr(self.gate, 'current_cohort') and self.gate.current_cohort() != self.cohort:
            raise StaleHandle(f'{self.path}: opened in cohort {self.cohort}; the directory is in cohort {self.gate.current_cohort()}')
        if self.gate is not None and getattr(self.gate, 'halted', lambda: False)():
            return None, list(self.attempts[key])           # round 6: a halted directory returns nothing, not even a saved reply
        if key in self.reply:
            return self.reply[key], list(self.attempts[key])
        DC.bind_run(client, self.run_seed)                  # before any request: a client bound to another run fails here
        for _ in range(1 + retries):
            extra = self.gate.before_request(self, self.next_rid, text) if self.gate is not None else {}
            if extra is None:
                return None, list(self.attempts[key])      # the coordinator refuses (allocation, or a halt)
            rid = self.next_rid; self.next_rid += 1
            req = {'j': 'req', 'rid': rid, 'key': key, 'ps': ps, 'wall': time.time(), **extra}
            if ps not in self.texts:
                req['text'] = text; self.texts.add(ps)
            self.f.write(req)
            t0 = time.time()
            try:
                # R15; P3 deliverable 6
                with DC.call_identity(client, self.aid, 0, rid), DC.reasoning_scope(self.gate):
                    res = client.ask(self.aid, key, ps, text)
            except Exception as exc:                        # noqa: BLE001  (transport failure: infrastructure)
                res = None
                err = {'kind': 'exception', 'detail': type(exc).__name__, 'cause': DC.failure_cause(exc), 'rid': rid}
            else:
                if getattr(res, 'is_ok', False):
                    err = None
                else:
                    e = getattr(res, 'error', None)
                    err = {'kind': getattr(e, 'kind', 'unknown'), 'detail': getattr(e, 'reason', ''), 'rid': rid}
            if err is not None:
                rec = {'j': 'recv', 'rid': rid, 'key': key, 'err': err, 'latency_ms': round(1000 * (time.time() - t0))}
                DC.keep_error_meta(rec, res)                # P3 deliverable 6: a reasoning breach keeps its meta
                if self.gate is not None:
                    rec.update(self.gate.settle(self, req, rec))
                self.f.write(rec)
                self.attempts[key].append(err)
                if self.gate is not None and hasattr(self.gate, 'after_error'):
                    self.gate.after_error(self, rec)          # round 7: an accounting error halts
                continue
            reply = res.value if isinstance(res.value, str) else ''
            meta = getattr(res, 'meta', None)
            rec = {'j': 'recv', 'rid': rid, 'key': key, 'reply': reply, 'latency_ms': round(1000 * (time.time() - t0))}
            if meta is not None:
                rec['meta'] = meta
            if self.gate is not None:
                rec.update(self.gate.settle(self, req, rec))
            self.f.write(rec)
            self.reply[key] = reply; self.meta[key] = meta
            if self.gate is not None:
                self.gate.after_receipt(self, rec)
            return reply, list(self.attempts[key])
        return None, list(self.attempts[key])

    @property
    def journal(self):
        """The record's journal (the coordinator writes a halt record into it: P3 deliverable 6)."""
        return self.f

    def close(self):
        """Close the call log's file."""
        self.f.close()


def item_set_hash(items):
    return hashlib.sha256(S.canon(items).encode()).hexdigest()


# The names STABILITY.md documents as public (T2-8); appended at the end so no cited line moves.
__all__ = ['CallLog']
