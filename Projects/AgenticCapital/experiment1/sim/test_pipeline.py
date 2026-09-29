#!/usr/bin/env python3
"""Tests for the paid-run pipeline v7: the reliability screen (screen.py), the diagnostics (diagnostics.py), the
durable call log (calllog.py) and the paid-run writer (llm_runner.py), with scripted model backends. The screen's
state selection reads the recorded control streams (the configuration's screen.states_from). Includes the round-4
witnesses as regressions: a resumed or finalized run is published from its journal, never from the caller's
arguments; another model or run under a recorded key is refused; a complete journal without a result is published
by replay; the call cap and the model's call ceiling hold across restarts; the screen and the reversed-menu
diagnostic keep every call and resume; two usable diagnostic states are not enough. Run: python3 test_pipeline.py."""
import os, sys, json, tempfile, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ac_sim as S
import screen as SC
import diagnostics as D
import calllog as CL
import llm_runner as R
from test_ac_sim import PROFILE, MiddleBackend, ScriptBackend, n_options


class Fixed:
    """A direct client (no mediation layer) answering by a rule on the displayed options."""
    def __init__(self, rule, profile=PROFILE):
        self.rule = rule; self.profile = dict(profile); self.calls = 0

    def ask(self, aid, oid, ps, text):
        self.calls += 1
        return S._Ok(self.rule(text))


class Down:
    def __init__(self, after=0):
        self.profile = dict(PROFILE); self.after = after; self.calls = 0

    def ask(self, *a):
        self.calls += 1
        if self.calls > self.after:
            raise TimeoutError('down')
        return S._Ok('0')


class CrashNow(BaseException):
    """Stands for the process being killed during a call (not an Exception, so nothing catches it)."""


class CrashAfter:
    def __init__(self, k):
        self.k = k; self.calls = 0

    def answer(self, prompt):
        self.calls += 1
        if self.calls > self.k:
            raise CrashNow()
        return str(n_options(prompt) // 2)


def factory(be, profile=PROFILE):
    return lambda: S.MediatedClient(be, profile)


# ------------------------------------------------------------------------------------ the screen
def test_screen_cutoff_and_selection():
    assert SC.cutoff(240) == 6
    prompts, shortfall = SC.select_prompts()
    assert len(prompts) == 240 and not shortfall
    combos = {}
    for p in prompts:
        combos[(p['tier'], p['unconstrained'], p['cap'])] = combos.get((p['tier'], p['unconstrained'], p['cap']), 0) + 1
    assert set(combos.values()) == {30} and len(combos) == 8
    assert all(('Market now' in p['text']) == (p['tier'] == 'B') for p in prompts)
    assert all(('At most 5 trades' in p['text']) == (p['cap'] == 5) for p in prompts)
    again, _ = SC.select_prompts()
    assert [p['ps'] for p in again] == [p['ps'] for p in prompts]          # the declared seed fixes the set


def test_screen_passes_and_fails():
    prompts, _ = SC.select_prompts()
    with tempfile.TemporaryDirectory() as tmp:
        ok = SC.run_screen(S.MediatedClient(MiddleBackend(), PROFILE), prompts, os.path.join(tmp, 'a.jsonl'))
        assert ok['passed'] and ok['unusable'] == 0 and ok['prompts'] == 240
        k = {'n': 0}

        def seven_bad(text):
            k['n'] += 1
            return 'no' if k['n'] <= 7 else '0'
        bad = SC.run_screen(Fixed(seven_bad), prompts, os.path.join(tmp, 'b.jsonl'))
        assert not bad['passed'] and bad['unusable'] == 7


def test_screen_halt_keeps_the_record_and_resumes_only_unfinished_prompts():
    prompts, _ = SC.select_prompts()
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'screen.jsonl')
        down = Down(after=100)                                                   # answers 100 prompts, then fails
        try:
            SC.run_screen(down, prompts, path)
            raise AssertionError('a screen that cannot reach the model must stop')
        except SC.ScreenHalted:
            pass
        recs = [json.loads(l) for l in open(path)]
        assert sum(1 for r in recs if r.get('j') == 'recv' and 'reply' in r) == 100
        assert sum(1 for r in recs if r.get('j') == 'recv' and 'err' in r) == 3  # the failed prompt's three attempts
        good = Fixed(lambda t: '0')
        res = SC.run_screen(good, prompts, path)
        assert good.calls == 140 and res['prompts'] == 240 and res['infrastructure_attempts'] == 3
        other = Fixed(lambda t: '0', profile=dict(PROFILE, slug='another-model'))
        try:
            SC.run_screen(other, prompts, path)
            raise AssertionError('a record of another model was reused')
        except CL.CallLogMismatch:
            assert other.calls == 0


def test_a_screen_record_torn_in_its_header_starts_afresh():
    prompts, _ = SC.select_prompts()
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'screen.jsonl')
        open(path, 'w').write('{"j":"header","kind":"reliab')                   # stopped while writing the header
        good = Fixed(lambda t: '0')
        res = SC.run_screen(good, prompts, path)
        assert res['prompts'] == 240 and good.calls == 240 and os.path.exists(path + '.torn-1')


# ------------------------------------------------------------------------------------ the diagnostics
def _pilot_streams(seeds=range(1, 7), cell='LS-B', phase='pilot'):
    out = []
    for seed in seeds:
        r = S.run_one('symmetric', S.llm_arm('LLM-B', PROFILE), None, seed,
                      client=S.MediatedClient(MiddleBackend(), PROFILE), run_info={'cell': cell, 'phase': phase})
        out.append(r['events'])
    return out


def test_reversed_menu_detects_a_position_effect_and_not_its_absence():
    states, found = D.reversed_menu_states(list(reversed(_pilot_streams())))    # given out of order: sorted by seed
    assert found['found_empty'] == 25 and found['found_both'] == 25 and len(states) == 50
    assert [s['seed'] for _, s, _ in states][:25] == sorted(s['seed'] for _, s, _ in states[:25])
    with tempfile.TemporaryDirectory() as tmp:
        first = D.run_reversed_menu(states, Fixed(lambda t: '0'), os.path.join(tmp, 'a.jsonl'))
        assert first['price']['position_effect'] is True and first['price']['exact_sign_test_p'] < 1e-6

        def near60(text):
            lines = [l for l in text.splitlines() if l[:1].isdigit() and ': ' in l]
            prices = [int(l.split(' ')[2].rstrip(',')) for l in lines]
            return str(min(range(len(prices)), key=lambda i: abs(prices[i] - 60)))
        same = D.run_reversed_menu(states, Fixed(near60), os.path.join(tmp, 'b.jsonl'))
        assert same['price']['position_effect'] is False and same['price']['difference'] == 0
        call = first['rows'][0]['calls'][2]
        assert call['which'] == 'desc' and call['reply'] == '0' and len(call['ps']) == 64


def test_reversed_menu_two_usable_states_are_not_enough():
    states, _ = D.reversed_menu_states(_pilot_streams())
    k = {'n': 0}

    def two_usable(text):
        k['n'] += 1
        return '0' if k['n'] <= 6 else 'no'                                       # three calls per state
    with tempfile.TemporaryDirectory() as tmp:
        out = D.run_reversed_menu(states, Fixed(two_usable), os.path.join(tmp, 'r.jsonl'))
    assert out['halves']['empty']['usable'] == 2 and out['halves']['empty']['status'].startswith('unavailable')
    assert out['price'].startswith('unavailable')
    unusable = out['rows'][5]['calls'][0]
    assert unusable['reply'] == 'no' and unusable['unusable'] == 'unparseable'


def test_reversed_menu_transport_failure_keeps_the_record_and_resumes():
    states, _ = D.reversed_menu_states(_pilot_streams())
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'r.jsonl')
        try:
            D.run_reversed_menu(states, Down(after=30), path)
            raise AssertionError('expected the diagnostic to stop')
        except D.DiagnosticHalted:
            pass
        good = Fixed(lambda t: '0')
        out = D.run_reversed_menu(states, good, path)
        assert good.calls == 150 - 30 and out['states'] == 50
        failed = [c for r in out['rows'] for c in r['calls'] if c['infrastructure_attempts']]
        assert len(failed) == 1 and [a['kind'] for a in failed[0]['infrastructure_attempts']] == ['exception'] * 3


def test_reversed_menu_refuses_streams_that_are_not_ls_b_pilot_runs():
    for streams in (_pilot_streams(seeds=[1], phase='confirmatory'), _pilot_streams(seeds=[1], cell='LS-A')):
        try:
            D.reversed_menu_states(streams)
            raise AssertionError('a stream that is not an LS-B pilot run was accepted')
        except ValueError:
            pass


def test_finer_grid_agreement_is_point_estimate_agreement():
    assert D.finer_grid_agreement(-6.0, [3.0, 4.0], [11.0, 12.0])['agree'] is True
    assert D.finer_grid_agreement(-6.0, [8.0, 9.0], [11.0, 12.0])['agree'] is False
    assert D.finer_grid_agreement(-6.0, [None], [11.0])['agree'] is None


# ------------------------------------------------------------------------------------ the paid-run writer
def _rows(tmp):
    return [json.loads(l) for l in open(os.path.join(tmp, 'runs.jsonl'))]


def test_run_cell_publishes_replayed_results_and_skips_done_runs():
    with tempfile.TemporaryDirectory() as tmp:
        be = MiddleBackend()
        st = R.run_cell(PROFILE, 'LS-B', 'pilot', [1, 2], factory(be), tmp, periods=1)
        assert st['status'] == 'complete'
        recs = _rows(tmp)
        assert [r['seed'] for r in recs] == [1, 2] and all(r['model'] == PROFILE for r in recs)
        assert all(r['replay'] == 'ok' and r['world'] == 'symmetric' and r['grid_step'] == 5 and r['periods'] == 1
                   and r['tier'] == 'B' and not r['unconstrained'] and not r['fixture'] for r in recs)
        calls = be.calls
        R.run_cell(PROFILE, 'LS-B', 'pilot', [1, 2], factory(be), tmp, periods=1)
        assert be.calls == calls                                                  # nothing was asked again


def test_run_cell_resumes_after_a_process_stop_during_a_call():
    with tempfile.TemporaryDirectory() as tmp:
        ref = S.run_one('symmetric', S.llm_arm('LLM-B', PROFILE), None, 3, periods=1,
                        client=S.MediatedClient(MiddleBackend(), PROFILE))
        crash = CrashAfter(150)
        try:
            R.run_cell(PROFILE, 'LS-B', 'confirmatory', [3], factory(crash), tmp, periods=1)
            raise AssertionError('expected the simulated process stop')
        except CrashNow:
            pass
        assert not os.path.exists(os.path.join(tmp, 'LS-B_confirmatory_3.result.json'))
        live = MiddleBackend()
        st = R.run_cell(PROFILE, 'LS-B', 'confirmatory', [3], factory(live), tmp, periods=1)
        assert st['status'] == 'complete'
        rec = _rows(tmp)[0]
        assert rec['measures'] == S.run_measures(ref) and rec['model_calls'] == ref['model_calls'] + 1
        assert live.calls == ref['opportunities'] - 150 and [s['kind'] for s in rec['sessions']] == ['start', 'resume']
        acc = rec['call_accounting']
        assert acc['unknown'] == 1 and acc['attempts'] == rec['model_calls'] == acc['successes'] + 1


def test_run_cell_keeps_the_recorded_cap_unless_amended_with_a_reason():
    with tempfile.TemporaryDirectory() as tmp:
        be = MiddleBackend()
        st = R.run_cell(PROFILE, 'LS-B', 'confirmatory', [4], factory(be), tmp, max_calls_per_run=40, periods=1)
        assert st['status'] == 'halted' and st['budget'] and be.calls == 40
        st = R.run_cell(PROFILE, 'LS-B', 'confirmatory', [4], factory(be), tmp, periods=1)   # the cap omitted
        assert st['status'] == 'halted' and be.calls == 40
        try:
            R.run_cell(PROFILE, 'LS-B', 'confirmatory', [4], factory(be), tmp, max_calls_per_run=10 ** 6, periods=1)
            raise AssertionError('a larger cap without a reason was accepted')
        except S.ReplayMismatch:
            assert be.calls == 40
        st = R.run_cell(PROFILE, 'LS-B', 'confirmatory', [4], factory(be), tmp, max_calls_per_run=10 ** 6, periods=1,
                        amend_reason='test: authorized increase')
        assert st['status'] == 'complete' and _rows(tmp)[0]['limits']['max_calls'] == 10 ** 6


def test_run_cell_refuses_another_model_or_run_under_a_recorded_key():
    with tempfile.TemporaryDirectory() as tmp:
        R.run_cell(PROFILE, 'LS-B', 'pilot', [8], factory(MiddleBackend()), tmp, periods=1)
        other = dict(PROFILE, slug='another-model'); be = MiddleBackend()
        try:
            R.run_cell(other, 'LS-B', 'pilot', [8], factory(be, other), tmp, periods=1)
            raise AssertionError('another model was skipped as done')
        except R.IdentityConflict:
            assert be.calls == 0
        try:
            R.run_cell(PROFILE, 'LS-B', 'pilot', [8], factory(be), tmp, periods=2)
            raise AssertionError('a run with other settings was skipped as done')
        except R.IdentityConflict:
            assert be.calls == 0
    with tempfile.TemporaryDirectory() as tmp:
        try:
            R.run_cell(PROFILE, 'LS-B', 'pilot', [9], factory(CrashAfter(30)), tmp, periods=1)
        except CrashNow:
            pass
        be = MiddleBackend()
        try:
            R.run_cell(PROFILE, 'LS-B', 'pilot', [9], factory(be), tmp, periods=2)   # journal says one period
            raise AssertionError('a journal of another run was resumed under this request')
        except R.IdentityConflict:
            assert be.calls == 0
        st = R.run_cell(PROFILE, 'LS-B', 'pilot', [9], factory(be), tmp, periods=1)
        rec = _rows(tmp)[0]
        start, _ = S.journal_header(os.path.join(tmp, 'LS-B_pilot_9.journal.jsonl'))
        assert st['status'] == 'complete' and rec['grid_step'] == start['grid_step'] == 5 and rec['periods'] == 1


def test_a_complete_journal_without_a_result_is_published_by_replay():
    with tempfile.TemporaryDirectory() as tmp:
        jpath = os.path.join(tmp, 'LS-B_pilot_7.journal.jsonl'); j = S.Journal(jpath)
        out = S.run_one('symmetric', S.llm_arm('LLM-B', PROFILE), None, 7, periods=1, journal=j,
                        client=S.MediatedClient(MiddleBackend(), PROFILE), run_info={'cell': 'LS-B', 'phase': 'pilot'})
        j.close()                                                                 # the process stopped before publishing
        be = MiddleBackend()
        st = R.run_cell(PROFILE, 'LS-B', 'pilot', [7], factory(be), tmp, periods=1)
        rec = _rows(tmp)[0]
        assert st['status'] == 'complete' and be.calls == 0 and rec['trace_sha'] == out['trace_sha']


def test_a_journal_stopped_before_its_first_call_is_set_aside_and_restarted():
    with tempfile.TemporaryDirectory() as tmp:
        jpath = os.path.join(tmp, 'LS-B_pilot_5.journal.jsonl')
        start = S.Run('symmetric', S.llm_arm('LLM-B', PROFILE), None, 5, periods=1,
                      client=S.MediatedClient(MiddleBackend(), PROFILE), run_info={'cell': 'LS-B', 'phase': 'pilot'},
                      record=True).events[0]
        open(jpath, 'w').write(S.canon(start) + '\n{"j":"lim')                   # stopped while writing the limits
        st = R.run_cell(PROFILE, 'LS-B', 'pilot', [5], factory(MiddleBackend()), tmp, periods=1)
        assert st['status'] == 'complete' and os.path.exists(jpath + '.unstarted-1')
        assert _rows(tmp)[0]['sessions'][0]['kind'] == 'start'


def test_the_model_call_ceiling_stops_before_asking():
    with tempfile.TemporaryDirectory() as tmp:
        be = MiddleBackend()
        st = R.run_cell(PROFILE, 'LS-B', 'pilot', [1], factory(be), tmp, periods=1, max_calls_per_run=1000,
                        call_ceiling=1500)
        assert st['status'] == 'complete'
        st = R.run_cell(PROFILE, 'LS-B', 'pilot', [2], factory(be), tmp, periods=1, max_calls_per_run=1000)
        assert st['status'] == 'ceiling' and be.calls == _rows(tmp)[0]['model_calls']
        try:
            R.run_cell(PROFILE, 'LS-B', 'pilot', [2], factory(be), tmp, periods=1, max_calls_per_run=1000,
                       call_ceiling=10 ** 6)
            raise AssertionError('the ceiling was changed without a reason')
        except R.IdentityConflict:
            pass
        st = R.run_cell(PROFILE, 'LS-B', 'pilot', [2], factory(be), tmp, periods=1, max_calls_per_run=1000,
                        call_ceiling=10 ** 6, amend_reason='test: reserve released')
        assert st['status'] == 'complete'


def test_run_interleaved_runs_one_of_each_cell_in_turn():
    with tempfile.TemporaryDirectory() as tmp:
        seeds = {'LS-B': [500001, 500002], 'LT-B': [510001], 'LS-A': [530001, 530002]}
        st = R.run_interleaved(PROFILE, seeds, 'confirmatory', factory(MiddleBackend()), tmp, periods=1)
        assert st['status'] == 'complete'
        order = [r['seed'] for r in sorted(R.collect_results(tmp), key=lambda r: r['published'])]
        assert order == [500001, 510001, 530001, 500002, 530002]


def test_paid_runs_need_a_verified_harness_and_fixture_runs_are_labelled():
    saved = S.CODE_ID['harness_head']
    S.CODE_ID['harness_head'] = None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            try:
                R.run_cell(PROFILE, 'LS-B', 'pilot', [1], factory(MiddleBackend()), tmp, periods=1)
                raise AssertionError('an unverified harness was accepted for a paid run')
            except RuntimeError:
                pass
            R.run_cell(PROFILE, 'LS-B', 'pilot', [1], factory(MiddleBackend()), tmp, periods=1, fixture=True)
            assert _rows(tmp)[0]['fixture'] is True
    finally:
        S.CODE_ID['harness_head'] = saved


def test_provider_drift_halts_at_the_changed_receipt_and_the_halt_persists():
    """Round 5: the change is caught at the receipt that shows it (not after the run), the receipt is kept, and a
    restart cannot skip past the halt until a resolution is recorded."""
    class Served:
        def __init__(self, version, switch_after=None):
            self.profile = dict(PROFILE); self.version = version; self.n = 0; self.switch = switch_after

        def ask(self, aid, oid, ps, text):
            self.n += 1
            v = self.version if self.switch is None or self.n <= self.switch else 'v2'
            return S._Ok(str(n_options(text) // 2), meta={'provider': 'host-a', 'model': v})
    with tempfile.TemporaryDirectory() as tmp:
        st = R.run_cell(PROFILE, 'LS-B', 'pilot', [1], lambda: Served('v1'), tmp, periods=1)
        assert st['status'] == 'complete' and _rows(tmp)[0]['served_by'] == [['host-a', 'v1']]
        sw = Served('v1', switch_after=3)
        try:
            R.run_cell(PROFILE, 'LS-B', 'pilot', [2], lambda: sw, tmp, periods=1)
            raise AssertionError('a changed model version was not stopped')
        except R.ProviderDrift:
            assert sw.n == 4                                                      # stopped at the fourth receipt
        _, pend, _, _ = S.read_journal(os.path.join(tmp, 'LS-B_pilot_2.journal.jsonl'))
        assert pend['reply'] is not None                                          # the changed receipt is kept
        again = Served('v1')
        for seeds in ([1], [2], [3]):                                             # a published run, the halted run, a new run
            try:
                R.run_cell(PROFILE, 'LS-B', 'pilot', seeds, lambda: again, tmp, periods=1)
                raise AssertionError('a halted directory accepted work')
            except R.Halted:
                pass
        assert again.n == 0
        with R.Coordinator(tmp, PROFILE) as co:
            co.resolve_halt('test: a new cohort starts from here under its own plan')
        st = R.run_cell(PROFILE, 'LS-B', 'pilot', [3], lambda: again, tmp, periods=1)
        assert st['status'] == 'complete' and R.load_state(tmp)['resolutions'][0]['reason'].startswith('test')


def test_parallel_runs_cannot_overspend_the_call_ceiling_and_one_process_owns_the_directory():
    import threading
    barrier = threading.Barrier(2, timeout=5)

    class Held:
        def __init__(self):
            self.calls = 0

        def answer(self, prompt):
            self.calls += 1
            if self.calls == 1:
                try:
                    barrier.wait()                                                # hold the first run until the second enters
                except threading.BrokenBarrierError:
                    pass
            return str(n_options(prompt) // 2)
    with tempfile.TemporaryDirectory() as tmp:
        bes = {1: Held(), 2: Held()}; k = {'i': 0}; lock = threading.Lock()

        def fac():
            with lock:
                k['i'] += 1
                return S.MediatedClient(bes[k['i']], PROFILE)
        with R.Coordinator(tmp, PROFILE, call_ceiling=150) as co:
            sts = co.run(PROFILE, [('LS-B', 'pilot', 1), ('LS-B', 'pilot', 2)], fac, workers=2, max_calls_per_run=100,
                         periods=1)
        assert sorted(x['status'] for x in sts) == ['ceiling', 'halted'] and R.recorded_attempts(tmp) == 100
        with R.Coordinator(tmp, PROFILE):
            try:
                R.Coordinator(tmp, PROFILE)
                raise AssertionError('two coordinators held one directory')
            except R.DirectoryBusy:
                pass


PRICING = {'input_usd_per_mtok': 1.0, 'output_usd_per_mtok': 5.0, 'max_output_tokens': 8, 'overhead_tokens': 64,
           'input_copies': 1}


def test_the_dollar_allocation_is_enforced_per_request_and_rebuilt_from_the_records():
    class Billed:
        profile = dict(PROFILE)

        def ask(self, aid, oid, ps, text):
            return S._Ok(str(n_options(text) // 2), meta={'cost': 0.0005})
    with tempfile.TemporaryDirectory() as tmp:
        st = R.run_cell(PROFILE, 'LS-B', 'pilot', [1, 2], lambda: Billed(), tmp, periods=1, allocation_usd=0.35,
                        pricing=PRICING)
        assert st['status'] == 'halted' and st['gate']
        calls, usd = R.recorded_usage(tmp)
        assert usd <= 0.35 and calls > 562                                       # the first run fits; the second stops
        rec = R.collect_results(tmp)[0]
        assert rec['model_calls'] == 562
        with R.Coordinator(tmp, PROFILE) as co:                                  # the ledger is rebuilt from the records
            assert abs(co.usd_recorded - usd) < 1e-12
        try:
            R.run_cell(PROFILE, 'LS-B', 'pilot', [2], lambda: Billed(), tmp, periods=1, allocation_usd=1.0, pricing=PRICING)
            raise AssertionError('an allocation was raised without a reason')
        except R.IdentityConflict:
            pass
        st = R.run_cell(PROFILE, 'LS-B', 'pilot', [2], lambda: Billed(), tmp, periods=1, allocation_usd=1.0,
                        pricing=PRICING, amend_reason='test: reserve released')
        assert st['status'] == 'complete'


def test_a_saved_answer_is_bound_to_its_prompt_and_receipts_must_be_unique():
    import hashlib as H
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, 'c.calllog.jsonl'); hdr = dict(kind='t', model=PROFILE)
        cl = Fixed(lambda t: '2')
        ps1 = H.sha256(b'text one').hexdigest(); ps2 = H.sha256(b'another prompt').hexdigest()
        log = CL.CallLog(p, hdr); log.ask(cl, 'k', ps1, 'text one'); log.close()
        log = CL.CallLog(p, hdr)
        for args in (('k', ps2, 'another prompt'), ('k', ps1, 'not text one')):
            try:
                log.ask(cl, *args)
                raise AssertionError('a saved answer was served for another prompt')
            except CL.CallLogMismatch:
                pass
        log.close()
        rv = next(l for l in open(p).read().splitlines() if '"j":"recv"' in l)
        for extra in (rv.replace('"reply":"2"', '"reply":"7"'), rv.replace('"rid":1', '"rid":99')):
            q = os.path.join(tmp, 'dup.calllog.jsonl')
            open(q, 'w').write(open(p).read() + extra + '\n')
            try:
                CL.CallLog(q, hdr)
                raise AssertionError('a duplicate or orphan receipt was accepted')
            except S.JournalCorrupt:
                pass
        assert cl.calls == 1


def test_the_diagnostic_requires_the_pilot_model_and_binds_the_state_contents():
    states, _ = D.reversed_menu_states(_pilot_streams(seeds=[1, 2]))
    with tempfile.TemporaryDirectory() as tmp:
        try:
            D.run_reversed_menu(states, Fixed(lambda t: '0', profile=dict(PROFILE, slug='another-model')),
                                os.path.join(tmp, 'r.calllog.jsonl'))
            raise AssertionError('another model was asked about this pilot')
        except ValueError:
            pass
        path = os.path.join(tmp, 'd.calllog.jsonl')
        try:
            D.run_reversed_menu(states, Down(after=5), path)
        except D.DiagnosticHalted:
            pass
        changed = [(h, s, dict(o, n=o['n'] + 1)) if i == 0 else (h, s, o) for i, (h, s, o) in enumerate(states)]
        try:
            D.run_reversed_menu(changed, Fixed(lambda t: '0'), path)
            raise AssertionError('a record was reused for different states')
        except CL.CallLogMismatch:
            pass


def test_the_temperature_zero_extension_requires_its_temperature():
    assert R.manifest(dict(PROFILE, temperature=0.0), 'LS-B-t0', 'extension', 630001)['cell'] == 'LS-B-t0'
    try:
        R.manifest(PROFILE, 'LS-B-t0', 'extension', 630001)
        raise AssertionError('the temperature-zero cell accepted temperature 1')
    except R.IdentityConflict:
        pass
    with tempfile.TemporaryDirectory() as tmp:                                    # same model, same directory and budget
        R.run_cell(PROFILE, 'LS-B', 'pilot', [1], factory(MiddleBackend()), tmp, periods=1)
        t0 = dict(PROFILE, temperature=0.0)
        st = R.run_cell(t0, 'LS-B-t0', 'extension', [630001], factory(MiddleBackend(), t0), tmp, periods=1)
        assert st['status'] == 'complete'


def test_production_entry_points_require_a_passed_screen_and_an_approved_plan():
    with tempfile.TemporaryDirectory() as tmp:
        for fn in (lambda: R.run_pilot(PROFILE, factory(MiddleBackend()), tmp),
                   lambda: R.run_confirmatory(PROFILE, factory(MiddleBackend()), tmp)):
            try:
                fn()
                raise AssertionError('a production entry point ran without its precondition')
            except R.PreconditionMissing:
                pass
        R._write_atomic(os.path.join(tmp, 'SCREEN_RESULT.json'), dict(model=PROFILE, passed=True))
        try:
            R.run_confirmatory(PROFILE, factory(MiddleBackend()), tmp)
            raise AssertionError('confirmatory runs started without an approved plan')
        except R.PreconditionMissing:
            pass


def test_a_fixture_run_stays_a_fixture_when_published():
    with tempfile.TemporaryDirectory() as tmp:
        try:
            R.run_cell(PROFILE, 'LS-B', 'pilot', [9], factory(CrashAfter(30)), tmp, periods=1, fixture=True)
        except CrashNow:
            pass
        R.run_cell(PROFILE, 'LS-B', 'pilot', [9], factory(MiddleBackend()), tmp, periods=1)   # finished as a paid run
        assert _rows(tmp)[0]['fixture'] is True


def test_parallel_and_serial_runs_record_the_same_markets():
    seeds = {'LS-B': [500001, 500002], 'LT-B': [510001, 510002], 'LS-A': [530001]}
    with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
        R.run_interleaved(PROFILE, seeds, 'confirmatory', factory(MiddleBackend()), a, periods=1)
        R.run_interleaved(PROFILE, seeds, 'confirmatory', factory(MiddleBackend()), b, periods=1, workers=4)
        ta = {(r['cell'], r['seed']): r['trace_sha'] for r in R.collect_results(a)}
        tb = {(r['cell'], r['seed']): r['trace_sha'] for r in R.collect_results(b)}
        assert ta == tb and len(ta) == 5


def test_final_comparator_mode_needs_the_freeze_and_never_overwrites():
    import subprocess
    sys.path.insert(0, os.path.join(S.ROOT, 'analysis'))
    import analyze as Z
    run = lambda *a: subprocess.run([sys.executable, os.path.join(HERE, 'run_controls.py'), '--final', *a],   # noqa: E731
                                    capture_output=True, text=True, timeout=600)
    with tempfile.TemporaryDirectory() as tmp:
        out, marker = os.path.join(tmp, 'out'), os.path.join(tmp, 'frozen.json')
        r = run('--out', out, '--marker', marker, '--seeds', '1')
        assert 'no analysis freeze marker' in r.stdout + r.stderr and not os.path.exists(os.path.join(out, 'controls_final_v8.json'))
        json.dump({'analysis_code': '0' * 64}, open(marker, 'w'))
        r = run('--out', out, '--marker', marker, '--seeds', '1')
        assert 'differs from the frozen analysis' in r.stdout + r.stderr
        json.dump({'analysis_code': Z.analysis_code_hash()}, open(marker, 'w'))
        r = run('--out', out, '--marker', marker, '--seeds', '1')
        res = json.load(open(os.path.join(out, 'controls_final_v8.json')))
        assert r.returncode == 0 and res['seeds'] == '300001-300001' and res['violations_total'] == 0 and len(res['cells']) == 44
        r = run('--out', out, '--marker', marker, '--seeds', '1')
        assert 'never overwritten' in r.stdout + r.stderr


if __name__ == '__main__':
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith('test_') and callable(v)]
    failed = 0
    for name, fn in tests:
        try:
            fn(); print('PASS', name)
        except Exception as exc:                      # noqa: BLE001
            failed += 1; print('FAIL', name, type(exc).__name__, str(exc)[:400])
    print(f'{len(tests) - failed}/{len(tests)} passed')
    sys.exit(1 if failed else 0)
