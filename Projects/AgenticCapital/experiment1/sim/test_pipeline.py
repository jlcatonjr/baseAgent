#!/usr/bin/env python3
"""Tests for the paid-run pipeline v11 (round-7 regressions at the end): the reliability screen (screen.py), the diagnostics (diagnostics.py), the
durable call log (calllog.py) and the paid-run writer (llm_runner.py), with scripted model backends. The screen's
state selection reads the recorded control streams (the configuration's screen.states_from). Includes the round-4
witnesses as regressions: a resumed or finalized run is published from its journal, never from the caller's
arguments; another model or run under a recorded key is refused; a complete journal without a result is published
by replay; the call cap and the model's call ceiling hold across restarts; the screen and the reversed-menu
diagnostic keep every call and resume; two usable diagnostic states are not enough. Run: python3 test_pipeline.py."""
import os, sys, json, glob, tempfile, hashlib, re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ac_sim as S
from experiments.agenticcapital_production import journal as J, decider as DC, identity as ID   # the production layer (K9)
import screen as SC
import diagnostics as D
from experiments.agenticcapital_production import calllog as CL, llm_runner as R
from test_ac_sim import PROFILE, MiddleBackend, ScriptBackend, n_options
from augment.backends.reply import Reply

CHAT = {'provider': 'deepinfra/fp8', 'slug': 'meta-llama/llama-3.1-8b-instruct', 'temperature': 1.0, 'max_tokens': 8}


class Fixed:
    """A direct client (no mediation layer) answering by a rule on the displayed options."""
    def __init__(self, rule, profile=PROFILE):
        self.rule = rule; self.profile = dict(profile); self.calls = 0

    def ask(self, aid, oid, ps, text):
        self.calls += 1
        return DC._Ok(self.rule(text), meta=fx())


class Down:
    def __init__(self, after=0):
        self.profile = dict(PROFILE); self.after = after; self.calls = 0

    def ask(self, *a):
        self.calls += 1
        if self.calls > self.after:
            raise TimeoutError('down')
        return DC._Ok('0', meta=fx())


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
    return lambda: DC.MediatedClient(Fielded(be), profile)


# ------------------------------------------------------------------------------------ v13: fixture cohorts are checked
# AC-G1 item 5 (Kevin, 3 October) and step 8 of the harness-a12-v3 re-pin: from v13 every fixture (offline) cohort
# records the harness contract at its start (fixture_contract=DC.HARNESS_CONTRACT), so the per-call reasoning check
# judges its scripted chat replies, which carry the two v3 fields reporting no reasoning (FIX). The drivers below pass
# the marker for fixture work only, by the harness's own test of a fixture (an offline client or factory that is not a
# production one); production-path calls stay unmarked, because a production cohort records the contract in its
# execution identity and the harness refuses the marker there. A new cohort withdraws the marker, and every driver
# call passes it again (recording the same contract twice is a no-op). Tests that record an execution identity
# themselves call R directly.
MARK = DC.HARNESS_CONTRACT
FIX = {'reasoning_present': False, 'reasoning_tokens': 0}


def fx(meta=None):
    """A scripted chat reply's metadata: the given fields plus the v3 reasoning fields, reporting no reasoning."""
    return {**FIX, **(meta or {})}


class Fielded:
    """A scripted backend (answer(prompt)) whose text replies carry the v3 reasoning fields, as the sealed backends'
    replies do (augment.backends.reply.Reply); every other attribute is the wrapped backend's."""
    def __init__(self, be):
        self.be = be

    def __getattr__(self, name):
        return getattr(self.be, name)

    def answer(self, prompt, **kw):
        v = self.be.answer(prompt)
        return Reply(v, fx()) if type(v) is str else v


def _fixture_factory(fac):
    return fac is not None and not getattr(fac, 'production', False)


def _fixture_client(client):
    return client is not None and not R.is_production(client)


def _marking(fn, is_fixture):
    def driver(*a, **kw):
        if 'fixture_contract' not in kw and is_fixture(a, kw):
            kw['fixture_contract'] = MARK
        return fn(*a, **kw)
    driver.__name__ = fn.__name__
    return driver


def _arg(a, kw, i, name):
    return kw[name] if name in kw else (a[i] if len(a) > i else None)


run_cell = _marking(R.run_cell, lambda a, kw: _fixture_factory(_arg(a, kw, 4, 'client_factory')))
run_interleaved = _marking(R.run_interleaved, lambda a, kw: _fixture_factory(_arg(a, kw, 3, 'client_factory')))
run_screen_for_model = _marking(R.run_screen_for_model, lambda a, kw: _fixture_client(_arg(a, kw, 2, 'offline_client')))
run_reversed_menu_for_model = _marking(R.run_reversed_menu_for_model,
                                       lambda a, kw: _fixture_client(_arg(a, kw, 2, 'offline_client')))
run_pilot = _marking(R.run_pilot, lambda a, kw: _fixture_factory(_arg(a, kw, 2, 'offline_factory')))
run_confirmatory = _marking(R.run_confirmatory, lambda a, kw: _fixture_factory(_arg(a, kw, 2, 'offline_factory')))
run_finer_grid = _marking(R.run_finer_grid, lambda a, kw: _fixture_factory(_arg(a, kw, 2, 'offline_factory')))
run_robustness = _marking(R.run_robustness, lambda a, kw: _fixture_factory(_arg(a, kw, 3, 'offline_factory')))
run_extensions = _marking(R.run_extensions, lambda a, kw: _fixture_factory(_arg(a, kw, 3, 'offline_factory'))
                          or any(_fixture_factory(f) for f in (kw.get('offline_factories') or {}).values()))


def Coordinator(out_dir, profile, **kw):
    """A fixture cohort's coordinator: the marker is recorded at its start (a no-op if already recorded)."""
    kw.setdefault('fixture_contract', MARK)
    return R.Coordinator(out_dir, profile, **kw)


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
        ok = SC.run_screen(DC.MediatedClient(MiddleBackend(), PROFILE), prompts, os.path.join(tmp, 'a.jsonl'))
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
                      client=DC.MediatedClient(MiddleBackend(), PROFILE), run_info={'cell': cell, 'phase': phase})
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
        st = run_cell(PROFILE, 'LS-B', 'pilot', [1, 2], factory(be), tmp, periods=1)
        assert st['status'] == 'complete'
        recs = _rows(tmp)
        assert [r['seed'] for r in recs] == [1, 2] and all(r['model'] == PROFILE for r in recs)
        assert all(r['replay'] == 'ok' and r['world'] == 'symmetric' and r['grid_step'] == 5 and r['periods'] == 1
                   and r['tier'] == 'B' and not r['unconstrained'] and r['fixture'] for r in recs)   # injected: fixtures
        calls = be.calls
        run_cell(PROFILE, 'LS-B', 'pilot', [1, 2], factory(be), tmp, periods=1)
        assert be.calls == calls                                                  # nothing was asked again


def test_run_cell_resumes_after_a_process_stop_during_a_call():
    with tempfile.TemporaryDirectory() as tmp:
        ref = S.run_one('symmetric', S.llm_arm('LLM-B', PROFILE), None, 3, periods=1,
                        client=DC.MediatedClient(MiddleBackend(), PROFILE))
        crash = CrashAfter(150)
        try:
            run_cell(PROFILE, 'LS-B', 'confirmatory', [3], factory(crash), tmp, periods=1)
            raise AssertionError('expected the simulated process stop')
        except CrashNow:
            pass
        assert not os.path.exists(os.path.join(tmp, 'LS-B_confirmatory_3.result.json'))
        live = MiddleBackend()
        st = run_cell(PROFILE, 'LS-B', 'confirmatory', [3], factory(live), tmp, periods=1)
        assert st['status'] == 'complete'
        rec = _rows(tmp)[0]
        assert rec['measures'] == S.run_measures(ref) and rec['model_calls'] == ref['model_calls'] + 1
        assert live.calls == ref['opportunities'] - 150 and [s['kind'] for s in rec['sessions']] == ['start', 'resume']
        acc = rec['call_accounting']
        assert acc['unknown'] == 1 and acc['attempts'] == rec['model_calls'] == acc['successes'] + 1


def test_run_cell_keeps_the_recorded_cap_unless_amended_with_a_reason():
    with tempfile.TemporaryDirectory() as tmp:
        be = MiddleBackend()
        st = run_cell(PROFILE, 'LS-B', 'confirmatory', [4], factory(be), tmp, max_calls_per_run=40, periods=1)
        assert st['status'] == 'halted' and st['budget'] and be.calls == 40
        st = run_cell(PROFILE, 'LS-B', 'confirmatory', [4], factory(be), tmp, periods=1)   # the cap omitted
        assert st['status'] == 'halted' and be.calls == 40
        try:
            run_cell(PROFILE, 'LS-B', 'confirmatory', [4], factory(be), tmp, max_calls_per_run=10 ** 6, periods=1)
            raise AssertionError('a larger cap without a reason was accepted')
        except S.ReplayMismatch:
            assert be.calls == 40
        st = run_cell(PROFILE, 'LS-B', 'confirmatory', [4], factory(be), tmp, max_calls_per_run=10 ** 6, periods=1,
                        amend_reason='test: authorized increase')
        assert st['status'] == 'complete' and _rows(tmp)[0]['limits']['max_calls'] == 10 ** 6


def test_run_cell_refuses_another_model_or_run_under_a_recorded_key():
    with tempfile.TemporaryDirectory() as tmp:
        run_cell(PROFILE, 'LS-B', 'pilot', [8], factory(MiddleBackend()), tmp, periods=1)
        other = dict(PROFILE, slug='another-model'); be = MiddleBackend()
        try:
            run_cell(other, 'LS-B', 'pilot', [8], factory(be, other), tmp, periods=1)
            raise AssertionError('another model was skipped as done')
        except R.IdentityConflict:
            assert be.calls == 0
        try:
            run_cell(PROFILE, 'LS-B', 'pilot', [8], factory(be), tmp, periods=2)
            raise AssertionError('a run with other settings was skipped as done')
        except R.IdentityConflict:
            assert be.calls == 0
    with tempfile.TemporaryDirectory() as tmp:
        try:
            run_cell(PROFILE, 'LS-B', 'pilot', [9], factory(CrashAfter(30)), tmp, periods=1)
        except CrashNow:
            pass
        be = MiddleBackend()
        try:
            run_cell(PROFILE, 'LS-B', 'pilot', [9], factory(be), tmp, periods=2)   # journal says one period
            raise AssertionError('a journal of another run was resumed under this request')
        except R.IdentityConflict:
            assert be.calls == 0
        st = run_cell(PROFILE, 'LS-B', 'pilot', [9], factory(be), tmp, periods=1)
        rec = _rows(tmp)[0]
        start, _ = J.journal_header(os.path.join(tmp, 'LS-B_pilot_9.journal.jsonl'))
        assert st['status'] == 'complete' and rec['grid_step'] == start['grid_step'] == 5 and rec['periods'] == 1


def test_a_complete_journal_without_a_result_is_published_by_replay():
    with tempfile.TemporaryDirectory() as tmp:
        Coordinator(tmp, PROFILE).close()                                         # v13: the fixture cohort is marked first
        jpath = os.path.join(tmp, 'LS-B_pilot_7.journal.jsonl'); j = J.Journal(jpath)
        out = S.run_one('symmetric', S.llm_arm('LLM-B', PROFILE), None, 7, periods=1, journal=j,
                        client=DC.MediatedClient(Fielded(MiddleBackend()), PROFILE),
                        run_info={'cell': 'LS-B', 'phase': 'pilot'}, fixture=True)
        j.close()                                                                 # the process stopped before publishing
        be = MiddleBackend()
        st = run_cell(PROFILE, 'LS-B', 'pilot', [7], factory(be), tmp, periods=1)
        rec = _rows(tmp)[0]
        assert st['status'] == 'complete' and be.calls == 0 and rec['trace_sha'] == out['trace_sha'] and rec['fixture']
    with tempfile.TemporaryDirectory() as tmp:                                    # round 7: provenance on publication
        jpath = os.path.join(tmp, 'LS-B_pilot_7.journal.jsonl'); j = J.Journal(jpath)
        S.run_one('symmetric', S.llm_arm('LLM-B', PROFILE), None, 7, periods=1, journal=j,
                  client=DC.MediatedClient(MiddleBackend(), PROFILE), run_info={'cell': 'LS-B', 'phase': 'pilot'})
        j.close()                                                                 # recorded as a production run
        try:                                                  # unmarked: the directory holds a production journal
            R.run_cell(PROFILE, 'LS-B', 'pilot', [7], factory(MiddleBackend()), tmp, periods=1)
            raise AssertionError('a fixture request published a production journal')
        except R.IdentityConflict:
            assert R.collect_results(tmp) == []


def test_a_journal_stopped_before_its_first_call_is_set_aside_and_restarted():
    with tempfile.TemporaryDirectory() as tmp:
        jpath = os.path.join(tmp, 'LS-B_pilot_5.journal.jsonl')
        start = S.Run('symmetric', S.llm_arm('LLM-B', PROFILE), None, 5, periods=1,
                      client=DC.MediatedClient(MiddleBackend(), PROFILE), run_info={'cell': 'LS-B', 'phase': 'pilot'},
                      record=True).events[0]
        open(jpath, 'w').write(S.canon(start) + '\n{"j":"lim')                   # stopped while writing the limits
        st = run_cell(PROFILE, 'LS-B', 'pilot', [5], factory(MiddleBackend()), tmp, periods=1)
        assert st['status'] == 'complete' and os.path.exists(jpath + '.unstarted-1')
        assert _rows(tmp)[0]['sessions'][0]['kind'] == 'start'


def test_the_model_call_ceiling_stops_before_asking():
    with tempfile.TemporaryDirectory() as tmp:
        be = MiddleBackend()
        st = run_cell(PROFILE, 'LS-B', 'pilot', [1], factory(be), tmp, periods=1, max_calls_per_run=1000,
                        call_ceiling=1500)
        assert st['status'] == 'complete'
        st = run_cell(PROFILE, 'LS-B', 'pilot', [2], factory(be), tmp, periods=1, max_calls_per_run=1000)
        assert st['status'] == 'ceiling' and be.calls == _rows(tmp)[0]['model_calls']
        try:
            run_cell(PROFILE, 'LS-B', 'pilot', [2], factory(be), tmp, periods=1, max_calls_per_run=1000,
                       call_ceiling=10 ** 6)
            raise AssertionError('the ceiling was changed without a reason')
        except R.IdentityConflict:
            pass
        st = run_cell(PROFILE, 'LS-B', 'pilot', [2], factory(be), tmp, periods=1, max_calls_per_run=1000,
                        call_ceiling=10 ** 6, amend_reason='test: reserve released')
        assert st['status'] == 'complete'


def test_run_interleaved_runs_one_of_each_cell_in_turn():
    with tempfile.TemporaryDirectory() as tmp:
        seeds = {'LS-B': [500001, 500002], 'LT-B': [510001], 'LS-A': [530001, 530002]}
        st = run_interleaved(PROFILE, seeds, 'confirmatory', factory(MiddleBackend()), tmp, periods=1)
        assert st['status'] == 'complete'
        order = [r['seed'] for r in sorted(R.collect_results(tmp), key=lambda r: r['published'])]
        assert order == [500001, 510001, 530001, 500002, 530002]


def test_paid_runs_need_a_verified_harness_and_fixture_runs_are_labelled():
    saved = S.CODE_ID['harness_head']
    S.CODE_ID['harness_head'] = None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            try:
                run_cell(CHAT, 'LS-B', 'pilot', [1], R.client_for(CHAT), tmp, periods=1)   # the production client
                raise AssertionError('an unverified harness was accepted for a paid run')
            except RuntimeError:
                pass
        with tempfile.TemporaryDirectory() as tmp:
            run_cell(PROFILE, 'LS-B', 'pilot', [1], factory(MiddleBackend()), tmp, periods=1, fixture=True)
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
            return DC._Ok(str(n_options(text) // 2), meta=fx({'provider': 'host-a', 'model': v}))
    with tempfile.TemporaryDirectory() as tmp:
        st = run_cell(PROFILE, 'LS-B', 'pilot', [1], lambda: Served('v1'), tmp, periods=1)
        assert st['status'] == 'complete' and _rows(tmp)[0]['served_by'] == [['host-a', 'v1']]
        sw = Served('v1', switch_after=3)
        try:
            run_cell(PROFILE, 'LS-B', 'pilot', [2], lambda: sw, tmp, periods=1)
            raise AssertionError('a changed model version was not stopped')
        except R.ProviderDrift:
            assert sw.n == 4                                                      # stopped at the fourth receipt
        _, pend, _, _ = J.read_journal(os.path.join(tmp, 'LS-B_pilot_2.journal.jsonl'))
        assert pend['reply'] is not None                                          # the changed receipt is kept
        again = Served('v1')
        for seeds in ([1], [2], [3]):                                             # a published run, the halted run, a new run
            try:
                run_cell(PROFILE, 'LS-B', 'pilot', seeds, lambda: again, tmp, periods=1)
                raise AssertionError('a halted directory accepted work')
            except R.Halted:
                pass
        assert again.n == 0
        with R.Coordinator(tmp, PROFILE) as co:
            co.resolve_halt('test: a new cohort starts from here under its own plan')
        st = run_cell(PROFILE, 'LS-B', 'pilot', [3], lambda: again, tmp, periods=1)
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
                return DC.MediatedClient(Fielded(bes[k['i']]), PROFILE)
        with Coordinator(tmp, PROFILE, call_ceiling=150) as co:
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
            return DC._Ok(str(n_options(text) // 2), meta=fx({'cost': 0.0005}))
    with tempfile.TemporaryDirectory() as tmp:
        st = run_cell(PROFILE, 'LS-B', 'pilot', [1, 2], lambda: Billed(), tmp, periods=1, allocation_usd=0.35,
                        pricing=PRICING)
        assert st['status'] == 'halted' and st['gate']
        calls, usd = R.recorded_usage(tmp)
        assert usd <= 0.35 and calls > 562                                       # the first run fits; the second stops
        rec = R.collect_results(tmp)[0]
        assert rec['model_calls'] == 562
        with R.Coordinator(tmp, PROFILE) as co:                                  # the ledger is rebuilt from the records
            assert abs(co.usd_recorded - usd) < 1e-12
        try:
            run_cell(PROFILE, 'LS-B', 'pilot', [2], lambda: Billed(), tmp, periods=1, allocation_usd=1.0, pricing=PRICING)
            raise AssertionError('an allocation was raised without a reason')
        except R.IdentityConflict:
            pass
        st = run_cell(PROFILE, 'LS-B', 'pilot', [2], lambda: Billed(), tmp, periods=1, allocation_usd=1.0,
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
            except J.JournalCorrupt:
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
        run_cell(PROFILE, 'LS-B', 'pilot', [1], factory(MiddleBackend()), tmp, periods=1)
        t0 = dict(PROFILE, temperature=0.0)
        st = run_cell(t0, 'LS-B-t0', 'extension', [630001], factory(MiddleBackend(), t0), tmp, periods=1)
        assert st['status'] == 'complete'


def test_production_entry_points_require_a_passed_screen_and_an_approved_plan():
    with tempfile.TemporaryDirectory() as tmp:
        for fn in (lambda: run_pilot(PROFILE, tmp, offline_factory=factory(MiddleBackend())),
                   lambda: run_confirmatory(PROFILE, tmp, offline_factory=factory(MiddleBackend()))):
            try:
                fn()
                raise AssertionError('a production entry point ran without its precondition')
            except R.PreconditionMissing:
                pass
        R._write_atomic(os.path.join(tmp, 'SCREEN_RESULT.json'), dict(model=PROFILE, passed=True))
        assert not R.screen_passed(tmp, PROFILE, fixture=True)                   # an unbound result authorizes nothing
        res = run_screen_for_model(PROFILE, tmp, offline_client=Fixed(lambda t: str(n_options(t) // 2)))
        assert res['passed'] and R.screen_passed(tmp, PROFILE, fixture=True) and not R.screen_passed(tmp, PROFILE)
        try:
            run_confirmatory(PROFILE, tmp, offline_factory=factory(MiddleBackend()))
            raise AssertionError('confirmatory runs started without an approved plan')
        except R.PreconditionMissing:
            pass
        try:
            run_pilot(PROFILE, tmp)                                             # production needs a production screen
            raise AssertionError('a fixture screen authorized a production pilot')
        except R.PreconditionMissing:
            pass


def test_a_fixture_run_stays_a_fixture_when_published():
    with tempfile.TemporaryDirectory() as tmp:
        try:
            run_cell(PROFILE, 'LS-B', 'pilot', [9], factory(CrashAfter(30)), tmp, periods=1, fixture=True)
        except CrashNow:
            pass
        run_cell(PROFILE, 'LS-B', 'pilot', [9], factory(MiddleBackend()), tmp, periods=1)   # finished as a paid run
        assert _rows(tmp)[0]['fixture'] is True


def test_parallel_and_serial_runs_record_the_same_markets():
    seeds = {'LS-B': [500001, 500002], 'LT-B': [510001, 510002], 'LS-A': [530001]}
    with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
        run_interleaved(PROFILE, seeds, 'confirmatory', factory(MiddleBackend()), a, periods=1)
        run_interleaved(PROFILE, seeds, 'confirmatory', factory(MiddleBackend()), b, periods=1, workers=4)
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
        assert 'no analysis freeze marker' in r.stdout + r.stderr and not os.path.exists(os.path.join(out, 'controls_final_v15.json'))
        json.dump({'analysis_code': '0' * 64}, open(marker, 'w'))
        r = run('--out', out, '--marker', marker, '--seeds', '1')
        assert 'differs from the frozen analysis' in r.stdout + r.stderr
        json.dump({'analysis_code': Z.analysis_code_hash()}, open(marker, 'w'))
        r = run('--out', out, '--marker', marker, '--seeds', '1')
        res = json.load(open(os.path.join(out, 'controls_final_v15.json')))
        assert r.returncode == 0 and res['seeds'] == '300001-300001' and res['violations_total'] == 0 and len(res['cells']) == 44
        r = run('--out', out, '--marker', marker, '--seeds', '1')
        assert 'never overwritten' in r.stdout + r.stderr


# ------------------------------------------------------------------------------------ v9: the pinned harness backends
def test_an_unreported_provider_is_counted_and_never_fixes_or_changes_the_recorded_one():
    """v9: OpenRouter can omit the served provider. A receipt without it neither locks the check onto None nor changes
    the recorded provider; the first reported one is recorded; a later different one halts; each run counts the gaps."""
    class Partly:
        def __init__(self, served):
            self.profile = dict(PROFILE); self.served = served; self.n = 0

        def ask(self, aid, oid, ps, text):
            self.n += 1
            return DC._Ok(str(n_options(text) // 2), meta=fx({'provider': self.served(self.n), 'model': 'm1'}))
    with tempfile.TemporaryDirectory() as tmp:
        st = run_cell(PROFILE, 'LS-B', 'pilot', [1], lambda: Partly(lambda n: None if n <= 3 else 'host-a'), tmp,
                        periods=1)
        assert st['status'] == 'complete' and R.load_state(tmp)['served_by'] == {'provider': 'host-a', 'model': 'm1'}
        row = _rows(tmp)[0]
        assert row['unreported']['provider'] == 3 and row['unreported']['model'] == 0
        st = run_cell(PROFILE, 'LS-B', 'pilot', [2], lambda: Partly(lambda n: None), tmp, periods=1)
        assert st['status'] == 'complete' and R.load_state(tmp)['halt'] is None      # never reported: nothing changes
        try:
            run_cell(PROFILE, 'LS-B', 'pilot', [3], lambda: Partly(lambda n: None if n % 2 else 'host-b'), tmp,
                       periods=1)
            raise AssertionError('a reported change of provider was not stopped')
        except R.ProviderDrift:
            assert 'provider changed' in R.load_state(tmp)['halt']['reason']


def test_every_receipt_records_the_source_of_its_settled_cost():
    class Meta:
        def __init__(self, meta):
            self.profile = dict(PROFILE); self.meta = meta

        def ask(self, aid, oid, ps, text):
            return DC._Ok(str(n_options(text) // 2), meta=fx(self.meta))
    for meta, src in (({'cost': 0.0001}, 'reported'), ({'prompt_tokens': 100, 'completion_tokens': 2}, 'tokens'),
                      (None, 'reservation')):
        with tempfile.TemporaryDirectory() as tmp:
            run_cell(PROFILE, 'LS-B', 'pilot', [1], lambda: Meta(meta), tmp, periods=1, allocation_usd=5.0,
                       pricing=PRICING)
            by = R.recorded_usage_by_source(tmp)
            calls, usd = R.recorded_usage(tmp)
            assert by[src]['receipts'] == calls and abs(sum(v['usd'] for v in by.values()) - usd) < 1e-9
            assert list(_rows(tmp)[0]['cost_by_source']) == [src]


def test_the_pinned_backends_run_a_market_offline_through_the_mediation_layer():
    """v9: the chat and decisions backends of harness-a12-v1, built from frozen profiles by client_for, with scripted
    transports (no network, no key): metadata reaches every receipt, costs settle as reported, the served provider is
    recorded, and an undeclared profile key or another instruction sentence is refused before any backend exists
    (v12 declares top_p and the other keys of the uniform standard, so the probe is repetition_penalty, which no
    configuration declares)."""
    import re
    opt = re.compile(r'^(\d+): ', re.M)
    llama = 'meta-llama/llama-3.1-8b-instruct'
    chat_profile = {'provider': 'deepinfra/fp8', 'slug': llama, 'temperature': 1.0, 'max_tokens': 8}

    def chat(url, body, headers, key, timeout):
        d = json.loads(body)
        assert d['provider'] == {'order': ['deepinfra/fp8'], 'allow_fallbacks': False, 'require_parameters': True}
        n = len(opt.findall(d['messages'][0]['content']))
        out = {'id': 'g', 'model': llama, 'choices': [{'message': {'content': str(n // 2)}}],
               'usage': {'prompt_tokens': len(body) // 4, 'completion_tokens': 1, 'cost': 1e-6,
                         'completion_tokens_details': {'reasoning_tokens': 0}},
               'openrouter_metadata': {'attempts': [{'provider': 'DeepInfra', 'status': 200}]}}
        return 200, json.dumps(out).encode()
    jev_profile = {'provider': 'typesafe', 'slug': 'typesafe/jev-1.13', 'temperature': None, 'max_tokens': None,
                   'jev_instruction': S.CFG['llm']['jev_instruction']}

    def jev(url, body, headers, key, timeout):
        d = json.loads(body); crit = d['questions']['choice']['criteria']
        assert d['state'].count('\n') > 5 and d['questions']['choice']['instructions'] == S.CFG['llm']['jev_instruction']
        out = {'id': 'd', 'model': 'typesafe/jev-1.13-20260917', 'provider': 'TypeSafe',
               'answers': {'choice': {'choice': str(len(crit) // 2), 'probabilities': {i: 1 / len(crit) for i in crit}}},
               'usage': {'input_tokens': len(body) // 4, 'output_tokens': 0, 'cost': 2e-7}}
        return 200, json.dumps(out).encode()
    for prof, tr, served in ((chat_profile, chat, 'DeepInfra'), (jev_profile, jev, 'TypeSafe')):
        with tempfile.TemporaryDirectory() as tmp:
            st = run_cell(prof, 'LS-B', 'pilot', [1], R.client_for(prof, key='offline', transport=tr), tmp, periods=1,
                            allocation_usd=1.0, pricing=PRICING)
            assert st['status'] == 'complete'
            row = _rows(tmp)[0]
            assert list(row['cost_by_source']) == ['reported'] and row['unreported']['provider'] == 0
            assert row['unreported']['receipts_with_meta'] == row['model_calls'] > 0
            assert R.load_state(tmp)['served_by']['provider'] == served
            assert 'offline' not in open(glob.glob(os.path.join(tmp, '*.journal.jsonl'))[0]).read()
    for bad in (dict(chat_profile, repetition_penalty=1.1), dict(jev_profile, jev_instruction='Pick the best option.')):
        try:
            R.backend_for(bad)
            raise AssertionError('a profile the configuration does not declare was accepted')
        except ValueError:
            pass


def test_the_development_regression_is_skipped_when_the_previous_summary_is_absent():
    import run_controls as RC
    with tempfile.TemporaryDirectory() as tmp:
        cells = {'a|b|Q0': {'summary': {'eff': {'mean': 0.5}}}}
        assert RC.regression(os.path.join(tmp, 'controls_v8.json'), cells) is None
        json.dump({'cells': {'a|b|Q0': {'summary': {'eff': {'mean': 0.5}, 'x': {'mean': None}}}}},
                  open(os.path.join(tmp, 'controls_v8.json'), 'w'))
        assert RC.regression(os.path.join(tmp, 'controls_v8.json'), cells) == {'compared': 1, 'largest_difference': 0.0}


# ------------------------------------------------------------------------------------ round 6
def _ps(t):
    return hashlib.sha256(t.encode()).hexdigest()


def test_a_screen_is_bound_to_the_model_it_screened_and_production_needs_a_verified_harness():
    other = dict(PROFILE, slug='different-model')
    with tempfile.TemporaryDirectory() as tmp:
        try:
            run_screen_for_model(PROFILE, tmp, offline_client=Fixed(lambda t: '0', profile=other))
            raise AssertionError('a screen of another model was accepted')
        except R.IdentityConflict:
            pass
        run_screen_for_model(PROFILE, tmp, offline_client=Fixed(lambda t: str(n_options(t) // 2)))
        assert R.screen_passed(tmp, PROFILE, fixture=True) and not R.screen_passed(tmp, other, fixture=True)
        rec = os.path.join(tmp, json.load(open(os.path.join(tmp, 'SCREEN_RESULT.json')))['record'])
        with open(rec, 'a') as f:
            f.write('\n')                                                         # the record is altered
        assert not R.screen_passed(tmp, PROFILE, fixture=True)
    saved = S.CODE_ID['harness_head']; S.CODE_ID['harness_head'] = None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            try:
                run_screen_for_model(CHAT, tmp)
                raise AssertionError('a production screen ran on an unverified harness')
            except RuntimeError:
                pass
    finally:
        S.CODE_ID['harness_head'] = saved


def test_a_crash_between_a_receipt_and_its_check_halts_the_directory_when_it_is_reopened():
    seq = {1: 'v1', 2: 'v2', 3: 'v1'}

    class Versioned:
        profile = dict(PROFILE)

        def __init__(self):
            self.n = 0

        def ask(self, aid, oid, ps, text):
            self.n += 1
            return DC._Ok('1', meta=fx({'provider': 'P', 'model': seq[self.n]}))

    class Crash(Exception):
        pass
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'X.calllog.jsonl'); hdr = dict(kind='witness', model=PROFILE)
        client = Versioned()
        with Coordinator(tmp, PROFILE) as co:
            log = CL.CallLog(path, hdr, gate=co)
            log.ask(client, 'i1', _ps('a'), 'a')

            def crash(run, rec):
                raise Crash()
            co.after_receipt = crash                                             # the process stops after the write
            try:
                log.ask(client, 'i2', _ps('b'), 'b')
            except Crash:
                pass
            log.close()
        with R.Coordinator(tmp, PROFILE) as co:
            assert co.halted() and 'conflicting' in co.state['halt']['reason']
            log = CL.CallLog(path, hdr, gate=co)
            assert log.ask(client, 'i2', _ps('b'), 'b')[0] is None                # not even the saved reply
            assert log.ask(client, 'i3', _ps('c'), 'c')[0] is None and client.n == 2
            log.close()


def test_a_resolution_starts_a_new_cohort_and_withdraws_the_screen_and_the_plan():
    with tempfile.TemporaryDirectory() as tmp:
        run_screen_for_model(PROFILE, tmp, offline_client=Fixed(lambda t: str(n_options(t) // 2)))
        run_cell(PROFILE, 'LS-B', 'pilot', [1], factory(MiddleBackend()), tmp, periods=1)
        with R.Coordinator(tmp, PROFILE) as co:
            co.state['approved_plan'] = dict(sha='x' * 64, path='/nonexistent', cohort=1)
            co.state['halt'] = dict(reason='test halt'); co._save()
            co.resolve_halt('test: a new cohort')
        st = R.load_state(tmp)
        assert st['cohort'] == 2 and st['approved_plan'] is None and st['resolutions'][0]['withdrawn_plan']['sha'] == 'x' * 64
        assert not R.screen_passed(tmp, PROFILE, fixture=True) and os.path.isdir(os.path.join(tmp, 'cohort1'))
        assert R.recorded_usage(tmp)[0] > 240                                      # earlier cohorts stay in the ledger
        run_cell(PROFILE, 'LS-B', 'pilot', [1], factory(MiddleBackend()), tmp, periods=1)
        assert _rows(tmp)[0]['cohort'] == 2


def test_usage_is_validated_and_the_settlement_bounded_and_the_ledger_recomputed():
    assert R._settle_receipt(PRICING, 0.002, {'meta': {'completion_tokens': 0}}) == (0.002, 'reservation')
    assert R._settle_receipt(PRICING, 0.002, {'meta': {'cost': -1.0}}) == (0.002, 'invalid')
    assert R._settle_receipt(PRICING, 0.002, {'meta': {'prompt_tokens': 1.5, 'completion_tokens': 1}})[1] == 'invalid'
    assert R._settle_receipt(PRICING, 0.002, {'meta': {'prompt_tokens': 100, 'completion_tokens': 2}})[1] == 'tokens'

    class Meta:
        def __init__(self, meta):
            self.profile = dict(PROFILE); self.meta = meta

        def ask(self, aid, oid, ps, text):
            return DC._Ok(str(n_options(text) // 2), meta=fx(self.meta))
    for meta, exc in (({'cost': -1.0}, R.AccountingHalt), ({'cost': 1.0}, R.AccountingHalt)):
        with tempfile.TemporaryDirectory() as tmp:
            try:
                run_cell(PROFILE, 'LS-B', 'pilot', [1], lambda: Meta(meta), tmp, periods=1, allocation_usd=50.0,
                           pricing=PRICING)
                raise AssertionError(f'{meta} did not halt')
            except exc:
                assert R.load_state(tmp)['halt'] is not None
    with tempfile.TemporaryDirectory() as tmp:
        run_cell(PROFILE, 'LS-B', 'pilot', [1], lambda: Meta({'cost': 0.001}), tmp, periods=1, allocation_usd=5.0,
                   pricing=PRICING)
        jp = glob.glob(os.path.join(tmp, '*.journal.jsonl'))[0]
        lines = open(jp).read().splitlines()
        for i, l in enumerate(lines):
            r = json.loads(l)
            if r.get('j') == 'recv' and 'cost' in r:
                r['cost'] = 0.0; lines[i] = json.dumps(r, sort_keys=True, separators=(',', ':')); break
        open(jp, 'w').write('\n'.join(lines) + '\n')
        try:
            R.Coordinator(tmp, PROFILE)
            raise AssertionError('a tampered settled cost was accepted')
        except R.LedgerMismatch:
            pass


def test_screen_and_diagnostic_calls_count_against_the_call_ceiling():
    with tempfile.TemporaryDirectory() as tmp:
        try:
            run_screen_for_model(PROFILE, tmp, offline_client=Fixed(lambda t: '0'), call_ceiling=3)
            raise AssertionError('the screen ran past the call ceiling')
        except Exception as exc:                                                 # noqa: BLE001
            assert type(exc).__name__ == 'ScreenHalted'
        assert R.recorded_usage(tmp)[0] == 3


def test_the_decisions_model_must_report_its_service_identity():
    jev = dict(PROFILE, jev_instruction=S.CFG['llm']['jev_instruction'])

    class NoProvider:
        profile = dict(jev)

        def ask(self, aid, oid, ps, text):
            return DC._Ok(str(n_options(text) // 2), meta={'provider': None, 'model': 'typesafe/jev-1.13-20260917'})
    with tempfile.TemporaryDirectory() as tmp:
        try:
            run_cell(jev, 'LS-B', 'pilot', [1], lambda: NoProvider(), tmp, periods=1)
            raise AssertionError('an unpinned reply without its provider was used')
        except R.ProviderDrift as exc:
            assert 'unpinned' in str(exc)


def test_profiles_are_frozen_and_reasoning_values_validated():
    snap = {'data': {'id': CHAT['slug'], 'endpoints': [{'tag': 'deepinfra/fp8', 'supported_parameters':
            ['max_tokens', 'temperature', 'reasoning'], 'pricing': {'prompt': '0.00000002', 'completion': '0.00000005'}}]}}
    prof = dict(CHAT, reasoning={'effort': 'low'})
    fac = R.client_for(prof, key='offline-key-000', endpoint_snapshot=snap)
    prof['reasoning']['effort'] = 'high'                                          # the caller changes its copy afterwards
    client = fac()
    assert client.profile['reasoning'] == {'effort': 'low'} and fac.production is False
    for bad in ({'effort': 'NOT_AN_EFFORT'}, {'max_tokens': -1}, {'exclude': 'yes'}, {'colour': 'red'}):
        try:
            R.backend_for(dict(CHAT, reasoning=bad), endpoint_snapshot=snap)
            raise AssertionError(f'{bad} was accepted')
        except ValueError:
            pass


def test_the_key_is_redacted_from_reply_metadata():
    """The property: the key never reaches a record. The response echoes it in its `id`, which becomes the receipt's
    `generation_id`; the record holds "***" there, and the key appears nowhere. (K12 (g), test maintenance: since the
    harness's backend redacts the key itself, the coordinator's own redaction, kept as a second line, finds nothing
    left to mark, so the receipt no longer carries `"redacted": true`; the assertion is on the redacted field.)"""
    key = 'sk-or-test-0123456789'

    def echo(url, body, headers, k, timeout):
        d = json.loads(body); n = n_options(d['messages'][0]['content'])
        out = {'id': key, 'model': CHAT['slug'], 'choices': [{'message': {'content': str(n // 2)}}],
               'usage': {'prompt_tokens': 700, 'completion_tokens': 1, 'cost': 1e-6,
                         'completion_tokens_details': {'reasoning_tokens': 0}},
               'openrouter_metadata': {'attempts': [{'provider': 'DeepInfra', 'status': 200}]}}
        return 200, json.dumps(out).encode()
    with tempfile.TemporaryDirectory() as tmp:
        run_cell(CHAT, 'LS-B', 'pilot', [1], R.client_for(CHAT, key=key, transport=echo), tmp, periods=1,
                   allocation_usd=1.0, pricing=PRICING)
        text = open(glob.glob(os.path.join(tmp, '*.journal.jsonl'))[0]).read()
        assert key not in text and '"generation_id":"***"' in text and _rows(tmp)[0]['fixture'] is True


# ------------------------------------------------------------------------------------ round 7
SNAP_OK = {'data': {'id': CHAT['slug'], 'endpoints': [{'tag': 'deepinfra/fp8', 'provider_name': 'DeepInfra',
           'supported_parameters': ['max_tokens', 'temperature'], 'pricing': {'prompt': '0.00000002', 'completion': '0.00000004'}}]}}


def _middle(t):
    return str(n_options(t) // 2)


def test_a_production_journal_is_continued_only_by_a_production_client():
    """R7.1: a production run interrupted by the transport (no key: every attempt fails before the network) cannot be
    continued, or published, by an injected client; nothing new is asked or recorded."""
    # K12 merge review (test maintenance): production work now runs only under a session the conformance gate admitted,
    # so the production journal is made under one (a manifest profile, the gate's session) instead of through run_cell,
    # which refuses a production client without it; the property tested is unchanged.
    os.environ.pop('OPENROUTER_API_KEY', None)
    prof = _manifest_profiles()[('llama-3.1-8b', 'core')]
    with _StandardKeys(), tempfile.TemporaryDirectory() as tmp:
        with R.Coordinator(tmp, prof) as co:
            co.expect_sessions({'core': (R.conformance_gate(prof, 'core'), prof)})
            st = co.run(prof, [('LS-B', 'pilot', 1)], R.client_for(prof), periods=1)[0]
        assert st['status'] == 'halted'
        before = R.recorded_usage(tmp)[0]; be = MiddleBackend()
        try:
            run_cell(prof, 'LS-B', 'pilot', [1], factory(be, prof), tmp, periods=1)
            raise AssertionError('an injected client continued a production journal')
        except R.IdentityConflict:
            assert be.calls == 0 and R.recorded_usage(tmp)[0] == before and R.collect_results(tmp) == []


def test_handles_are_bound_to_their_cohort_and_a_new_cohort_waits_for_work_in_flight():
    """R7.2 and N7.2: a call-log handle opened before a resolution can neither call nor return a saved reply; the gate
    refuses any handle of an earlier cohort; a new cohort is refused while a run is admitted or a standalone call is
    outstanding; a new cohort (with or without a halt) withdraws the execution identity, so a corrected one can be
    recorded."""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'X.calllog.jsonl'); hdr = dict(kind='witness', model=PROFILE)
        client = Fixed(lambda t: '1')
        with R.Coordinator(tmp, PROFILE) as co:
            log = CL.CallLog(path, hdr, gate=co)
            log.ask(client, 'i1', _ps('a'), 'a')
            co.owners.add('a run')
            try:
                co.new_cohort('test: refused while a run is admitted')
                raise AssertionError('a new cohort started with a run in flight')
            except R.IdentityConflict:
                co.owners.discard('a run')
            co.standalone_inflight = 1
            try:
                co.new_cohort('test: refused while a call is outstanding')
                raise AssertionError('a new cohort started with a call outstanding')
            except R.IdentityConflict:
                co.standalone_inflight = 0
            co.record_execution({'code_sha': 'a' * 64})
            co.new_cohort('test: a code correction')
            assert co.state['cohort'] == 2 and co.state['execution'] is None
            co.record_execution({'code_sha': 'b' * 64})                          # the corrected identity is recorded
            for key in ('i1', 'i2'):
                try:
                    log.ask(client, key, _ps('a' if key == 'i1' else 'b'), 'a' if key == 'i1' else 'b')
                    raise AssertionError('a handle of cohort 1 was used in cohort 2')
                except CL.StaleHandle:
                    pass

            class OldHandle:
                cohort = 1
            assert co.before_request(OldHandle(), 1, 'x') is None and client.calls == 1
            log.close()
        assert R.load_state(tmp)['resolutions'][0]['withdrawn_execution'] == {'code_sha': 'a' * 64}


def test_entry_points_check_under_the_directory_lock():
    """R7.2: the authorization and the work share one directory lock: while the pilot runs, no other process can
    open the directory (so no resolution can slip in between the check and the calls)."""
    with tempfile.TemporaryDirectory() as tmp:
        run_screen_for_model(PROFILE, tmp, offline_client=Fixed(_middle))
        seen = {}

        class Probe:
            def answer(self, prompt):
                if 'busy' not in seen:
                    try:
                        R.Coordinator(tmp, PROFILE).close(); seen['busy'] = False
                    except R.DirectoryBusy:
                        seen['busy'] = True
                return _middle(prompt)
        st = run_pilot(PROFILE, tmp, offline_factory=factory(Probe()), max_calls_per_run=3)
        assert seen['busy'] is True and st['status'] == 'halted' and st['budget']


def test_production_needs_a_finite_allocation_and_validated_prices():
    """R7.3: a production screen without an allocation is refused before any call; an allocation must be a finite,
    positive number; a pricing recipe must have finite, nonnegative rates and whole-number limits; the pinned
    endpoint's snapshot must state both prices (an absent price is not zero), and the decisions-only model's output
    price must be zero."""
    os.environ.pop('OPENROUTER_API_KEY', None)
    with tempfile.TemporaryDirectory() as tmp:
        try:
            run_screen_for_model(CHAT, tmp)
            raise AssertionError('a production screen ran without an allocation')
        except R.PreconditionMissing:
            assert R.recorded_usage(tmp)[0] == 0
    with tempfile.TemporaryDirectory() as tmp:
        for bad in (0.0, -1.0, float('nan'), float('inf'), True, '5'):
            try:
                R.Coordinator(tmp, PROFILE, allocation_usd=bad, pricing=PRICING).close()
                raise AssertionError(f'allocation {bad!r} was accepted')
            except ValueError:
                pass
        for bad in (dict(PRICING, input_usd_per_mtok=float('nan')), dict(PRICING, output_usd_per_mtok=-1.0),
                    dict(PRICING, max_output_tokens=8.5), dict(PRICING, input_copies=0), {'input_usd_per_mtok': 1.0}):
            try:
                R.Coordinator(tmp, PROFILE, pricing=bad).close()
                raise AssertionError(f'pricing {bad} was accepted')
            except ValueError:
                pass
    from augment.backends import openrouter as OR
    orig = OR.load_snapshot
    try:
        for prices in ({'prompt': 'NaN', 'completion': '0.00000004'}, {}, {'prompt': '0.00000002'},
                       {'prompt': '-0.00000002', 'completion': '0.00000004'}, {'prompt': 'free', 'completion': '0'}):
            snap = json.loads(json.dumps(SNAP_OK)); snap['data']['endpoints'][0]['pricing'] = prices
            OR.load_snapshot = lambda slug, directory=None, s=snap: s
            try:
                R.pricing_for(CHAT)
                raise AssertionError(f'prices {prices} were accepted')
            except ValueError:
                pass
        OR.load_snapshot = lambda slug, directory=None: SNAP_OK
        assert R.pricing_for(CHAT)['input_usd_per_mtok'] > 0
        assert R.execution_identity(CHAT)['expected_service'] == {'provider': 'DeepInfra', 'model': CHAT['slug'],
                                                                   'provider_aliases': [], 'model_aliases': []}
    finally:
        OR.load_snapshot = orig
    jev = {'provider': 'typesafe', 'slug': 'typesafe/jev-1.13', 'temperature': None, 'max_tokens': None,
           'jev_instruction': S.CFG['llm']['jev_instruction']}
    snap = OR.load_snapshot(jev['slug']); ep = OR.pinned_endpoint(OR.snapshot_data(snap), 'typesafe')
    saved = dict(ep['pricing']); ep['pricing']['completion'] = '0.000001'
    OR.load_snapshot = lambda slug, directory=None: snap
    try:
        R.pricing_for(jev)
        raise AssertionError('an output price for the input-only model was accepted')
    except ValueError:
        pass
    finally:
        OR.load_snapshot = orig; ep['pricing'] = saved


def test_every_request_carries_its_pricing_revision_and_the_ledger_is_recomputed_under_it():
    """R7.5: a receipt whose settled cost was deleted, or rewritten at a later revision's price, is refused when the
    directory is opened; an untouched receipt settled under an earlier revision stays valid after an amendment; the
    recipe in force must be the one derived from the pinned endpoint."""
    tok = {'prompt_tokens': 100, 'completion_tokens': 2}

    class Meta:
        profile = dict(PROFILE)

        def ask(self, aid, oid, ps, text):
            return DC._Ok(_middle(text), meta=fx(tok))
    low = dict(PRICING, input_usd_per_mtok=0.5, output_usd_per_mtok=2.5)
    for edit in ('delete', 'later price', None):
        with tempfile.TemporaryDirectory() as tmp:
            run_cell(PROFILE, 'LS-B', 'pilot', [1], lambda: Meta(), tmp, periods=1, allocation_usd=5.0, pricing=PRICING)
            with R.Coordinator(tmp, PROFILE, pricing=low, amend_reason='test: a price change') as co:
                assert len(co.state['pricing_revisions']) == 2
            jp = glob.glob(os.path.join(tmp, '*.journal.jsonl'))[0]
            lines = open(jp).read().splitlines()
            reqs = [json.loads(l) for l in lines if '"j":"req"' in l]
            assert reqs and all(q['pricing_rev'] == 0 for q in reqs)
            if edit:
                for i, l in enumerate(lines):
                    r = json.loads(l)
                    if r.get('j') == 'recv' and r.get('cost_source') == 'tokens':
                        if edit == 'delete':
                            del r['cost']
                        else:
                            r['cost'] = (100 * 0.5 + 2 * 2.5) / 1e6
                        lines[i] = json.dumps(r, sort_keys=True, separators=(',', ':')); break
                open(jp, 'w').write('\n'.join(lines) + '\n')
                try:
                    R.Coordinator(tmp, PROFILE)
                    raise AssertionError(f'a receipt with its cost edited ({edit}) was accepted')
                except R.LedgerMismatch:
                    pass
            else:
                with R.Coordinator(tmp, PROFILE) as co:                          # the earlier revision still settles
                    assert co.state['pricing'] == low and co.usd_recorded > 0
    from augment.backends import openrouter as OR
    orig = OR.load_snapshot; OR.load_snapshot = lambda slug, directory=None: SNAP_OK
    try:
        ident = R.execution_identity(CHAT)
        with tempfile.TemporaryDirectory() as tmp:
            with R.Coordinator(tmp, CHAT, allocation_usd=5.0, pricing=ident['pricing']) as co:
                co.record_execution(ident)
                R._state_checks(co, ident)                                        # the recipe in force is the derived one
            zero = dict(ident['pricing'], input_usd_per_mtok=0.0, output_usd_per_mtok=0.0)
            with R.Coordinator(tmp, CHAT, pricing=zero, amend_reason='test: zero rates') as co:
                try:
                    R._state_checks(co, ident)
                    raise AssertionError('a recipe other than the derived one passed the production checks')
                except R.IdentityConflict:
                    pass
    finally:
        OR.load_snapshot = orig


def test_the_screen_result_is_recomputed_from_its_record():
    """R7.6: a failed screen whose result file alone is edited to 'passed' authorizes nothing; the result must be the
    one its record gives."""
    with tempfile.TemporaryDirectory() as tmp:
        run_screen_for_model(PROFILE, tmp, offline_client=Fixed(lambda t: 'no idea'))
        p = os.path.join(tmp, 'SCREEN_RESULT.json'); res = json.load(open(p))
        assert not res['passed'] and not R.screen_passed(tmp, PROFILE, fixture=True)
        json.dump(dict(res, passed=True), open(p, 'w'))
        assert not R.screen_passed(tmp, PROFILE, fixture=True)
        json.dump(dict(res, passed=True, unusable=0), open(p, 'w'))
        assert not R.screen_passed(tmp, PROFILE, fixture=True)
        assert R.verify_screen(tmp, dict(res, passed=True, unusable=0)) == 'the result does not match its record'
    with tempfile.TemporaryDirectory() as tmp:
        run_screen_for_model(PROFILE, tmp, offline_client=Fixed(_middle))
        res = json.load(open(os.path.join(tmp, 'SCREEN_RESULT.json')))
        assert R.screen_passed(tmp, PROFILE, fixture=True) and R.verify_screen(tmp, res) is None
        assert R.verify_screen(tmp, dict(res, panel='0' * 64)) is not None
        assert R.verify_screen(tmp, dict(res, cohort=2)) == 'the record belongs to another cohort'


def test_identity_values_must_be_valid_and_the_expected_service():
    """R7.7: an empty string is not a report (the unpinned model must report both fields); a service other than the
    one the execution identity expects halts at its first receipt, even as the first reported one; a dated version
    suffix of the expected slug is the same model."""
    from experiments.agenticcapital_production import service as SV
    assert SV.service_conflicts([[['', 'v1'], ['P', 'v1']]]) == {} and SV.reported([['  ', '']]) == {'provider': set(), 'model': set()}
    assert SV.unexpected_service(['DeepInfra', CHAT['slug'] + '-20260917'], {'provider': 'DeepInfra', 'model': CHAT['slug']}) == []
    assert SV.unexpected_service(['DeepInfra', CHAT['slug'] + 'x'], {'provider': 'DeepInfra', 'model': CHAT['slug']}) == ['model']
    assert SV.unexpected_service(['DeepInfra', CHAT['slug'] + '-turbo'], {'provider': 'DeepInfra', 'model': CHAT['slug']}) == ['model']
    assert SV.unexpected_service(['DeepInfra', CHAT['slug'] + '-2026-09-17'], {'provider': 'DeepInfra', 'model': CHAT['slug']}) == []
    assert SV.unexpected_service(['deepinfra', 'llama-8b'], {'provider': 'DeepInfra', 'model': CHAT['slug'], 'provider_aliases':
                                 ['deepinfra'], 'model_aliases': ['llama-8b']}) == []
    jev = dict(PROFILE, jev_instruction=S.CFG['llm']['jev_instruction'])

    class Blank:
        profile = dict(jev)

        def ask(self, aid, oid, ps, text):
            return DC._Ok(_middle(text), meta=fx({'provider': '', 'model': ''}))
    with tempfile.TemporaryDirectory() as tmp:
        try:
            run_cell(jev, 'LS-B', 'pilot', [1], lambda: Blank(), tmp, periods=1)
            raise AssertionError('blank identity strings from the unpinned model were accepted')
        except R.ProviderDrift:
            pass

    class Other:
        profile = dict(PROFILE)

        def ask(self, aid, oid, ps, text):
            return DC._Ok(_middle(text), meta=fx({'provider': 'another-service', 'model': 'another-model'}))
    with tempfile.TemporaryDirectory() as tmp:
        with R.Coordinator(tmp, PROFILE) as co:
            co.record_execution({'expected_service': {'provider': 'DeepInfra', 'model': CHAT['slug']}})
        try:                                                  # a production cohort (an execution identity): unmarked
            R.run_cell(PROFILE, 'LS-B', 'pilot', [1], lambda: Other(), tmp, periods=1)
            raise AssertionError('an unexpected first service was accepted')
        except R.ProviderDrift as exc:
            assert 'expected' in str(exc) and R.load_state(tmp)['served_by'] is None
        try:
            R.run_cell(PROFILE, 'LS-B', 'pilot', [2], factory(MiddleBackend()), tmp, periods=1)
            raise AssertionError('a halted directory accepted work')
        except R.Halted:
            pass


def test_invalid_raw_usage_and_secrets_in_keys_are_caught():
    """N7.3 and R7.8: the validating transport reads each raw response before the backend parses it; an invalid
    usage field (a fractional token count, a string cost, a usage that is not an object) or decisions probabilities
    outside the offered options become an invalid-usage error receipt and an accounting halt, whether or not the
    directory is priced; a secret in a dictionary key of the metadata is redacted."""
    import re
    opt = re.compile(r'^(\d+): ', re.M)
    key = 'sk-or-test-key-in-a-key-0001'

    def chat(usage):
        def tr(url, body, headers, k, timeout):
            n = len(opt.findall(json.loads(body)['messages'][0]['content']))
            return 200, json.dumps({'id': 'g', 'model': CHAT['slug'], 'choices': [{'message': {'content': str(n // 2)}}],
                                    'usage': usage, 'openrouter_metadata': {'attempts': [{'provider': 'DeepInfra', 'status': 200}]}}).encode()
        return tr
    for usage, priced in (({'prompt_tokens': 1.5, 'completion_tokens': 1}, True), ({'prompt_tokens': 10, 'cost': 'abc'}, False),
                          ('n/a', True), ({'prompt_tokens': 10, 'cost': float('nan')}, True),
                          ({'prompt_tokens': True, 'completion_tokens': 1}, True)):
        with tempfile.TemporaryDirectory() as tmp:
            kw = dict(allocation_usd=1.0, pricing=PRICING) if priced else {}
            try:
                run_cell(CHAT, 'LS-B', 'pilot', [1], R.client_for(CHAT, key='offline', transport=chat(usage)), tmp,
                           periods=1, **kw)
                raise AssertionError(f'usage {usage} was accepted')
            except R.AccountingHalt:
                recs = [json.loads(l) for l in open(glob.glob(os.path.join(tmp, '*.journal.jsonl'))[0])]
                bad = [r for r in recs if r.get('j') == 'recv' and 'err' in r]
                assert bad and bad[-1]['err']['kind'] == 'invalid-usage' and R.load_state(tmp)['halt'] is not None
                if priced:
                    assert bad[-1]['cost_source'] == 'invalid' and bad[-1]['usage_invalid']

    def jev_tr(probs):
        def tr(url, body, headers, k, timeout):
            crit = json.loads(body)['questions']['choice']['criteria']
            return 200, json.dumps({'id': 'd', 'model': 'typesafe/jev-1.13-20260917', 'provider': 'TypeSafe',
                                    'answers': {'choice': {'choice': '0', 'probabilities': probs(crit)}},
                                    'usage': {'input_tokens': 10, 'output_tokens': 0, 'cost': 1e-9}}).encode()
        return tr
    jev = {'provider': 'typesafe', 'slug': 'typesafe/jev-1.13', 'temperature': None, 'max_tokens': None,
           'jev_instruction': S.CFG['llm']['jev_instruction']}
    for probs in (lambda c: {key: 0.5, '0': 0.5}, lambda c: [1.0]):
        with tempfile.TemporaryDirectory() as tmp:
            try:
                run_cell(jev, 'LS-B', 'pilot', [1], R.client_for(jev, key=key, transport=jev_tr(probs)), tmp, periods=1)
                raise AssertionError('decisions probabilities outside the options were accepted')
            except R.AccountingHalt:
                text = ''.join(open(p).read() for p in glob.glob(os.path.join(tmp, '*.jsonl')))
                assert key not in text
    meta = {key: 1, 'n': {'x' + key: [key, {key: 2}]}, '***': 'kept'}
    assert R._redact_meta(meta, [key]) and key not in json.dumps(meta) and meta['***'] == 'kept' and meta['***#1'] == 1


def test_saved_results_are_bound_to_their_cohort_and_accounting_runs_without_an_allocation():
    """R2 of the second review (P16): a published result of an earlier cohort restored into the directory is not a
    completed run of the current cohort. R7.3: with a pricing recipe and no allocation (an uncapped test), every
    request still reserves and every receipt still settles, so the ledger never loses a reported cost; pricing cannot
    be added to a directory that already has unpriced calls."""
    with tempfile.TemporaryDirectory() as tmp:
        run_cell(PROFILE, 'LS-B', 'pilot', [1], factory(MiddleBackend()), tmp, periods=1)
        with R.Coordinator(tmp, PROFILE) as co:
            co.new_cohort('test: a correction')
        import shutil
        shutil.copy(os.path.join(tmp, 'cohort1', 'LS-B_pilot_1.result.json'), tmp)
        be = MiddleBackend()
        try:
            run_cell(PROFILE, 'LS-B', 'pilot', [1], factory(be), tmp, periods=1)
            raise AssertionError('a result of cohort 1 was taken as a completed run of cohort 2')
        except R.IdentityConflict:
            assert be.calls == 0
        try:
            R.Coordinator(tmp, PROFILE, pricing=PRICING, amend_reason='test: pricing added late').close()
            raise AssertionError('pricing was added to a directory with unpriced calls')
        except R.IdentityConflict:
            pass

    class Billed:
        profile = dict(PROFILE)

        def ask(self, aid, oid, ps, text):
            return DC._Ok(_middle(text), meta=fx({'cost': 0.00001}))
    with tempfile.TemporaryDirectory() as tmp:
        run_cell(PROFILE, 'LS-B', 'pilot', [1], lambda: Billed(), tmp, periods=1, pricing=PRICING)
        calls, usd = R.recorded_usage(tmp)
        assert calls > 0 and abs(usd - 0.00001 * calls) < 1e-9 and R.load_state(tmp)['allocation_usd'] is None


def test_an_accounting_halt_is_resolved_by_a_new_cohort_and_not_raised_again():
    """An accounting halt halts the directory until a resolution; the resolution's new cohort is not halted again by the
    earlier cohort's receipts when the directory is reopened, and those receipts stay in the ledger."""
    class Meta:
        profile = dict(PROFILE)

        def ask(self, aid, oid, ps, text):
            return DC._Ok(_middle(text), meta=fx({'cost': -1.0}))
    with tempfile.TemporaryDirectory() as tmp:
        try:
            run_cell(PROFILE, 'LS-B', 'pilot', [1], lambda: Meta(), tmp, periods=1, allocation_usd=5.0, pricing=PRICING)
            raise AssertionError('a negative cost did not halt')
        except R.AccountingHalt:
            pass
        with R.Coordinator(tmp, PROFILE) as co:
            assert co.halted()
            co.resolve_halt('test: the provider corrected its usage report')
        before = R.recorded_usage(tmp)
        with R.Coordinator(tmp, PROFILE) as co:
            assert not co.halted() and co.state['cohort'] == 2
        st = run_cell(PROFILE, 'LS-B', 'pilot', [1], factory(MiddleBackend()), tmp, periods=1)
        assert st['status'] == 'complete' and R.recorded_usage(tmp)[0] > before[0]


def test_every_tariff_component_is_bounded_by_the_recipe():
    """The second review's R3: every component of the pinned endpoint's tariff is validated; a cache or reasoning price
    above the charged price, a per-request price, an unreadable discount or an unknown component is refused."""
    from augment.backends import openrouter as OR
    orig = OR.load_snapshot
    try:
        for extra, ok in (({'discount': 0, 'input_cache_read': '0.00000001'}, True), ({'input_cache_read': '0.00000003'}, False),
                          ({'internal_reasoning': '0.00000009'}, False), ({'request': '0.001'}, False), ({'request': '0'}, True),
                          ({'discount': 1.5}, False), ({'surcharge': '0'}, False)):
            snap = json.loads(json.dumps(SNAP_OK)); snap['data']['endpoints'][0]['pricing'].update(extra)
            OR.load_snapshot = lambda slug, directory=None, s=snap: s
            try:
                R.pricing_for(CHAT)
                assert ok, f'{extra} was accepted'
            except ValueError:
                assert not ok, f'{extra} was refused'
    finally:
        OR.load_snapshot = orig


def test_diagnostics_and_extensions_run_only_through_protected_entry_points():
    """R7 (protected wrappers): the finer grid, the reversed menu and the extensions need this cohort's passed screen,
    run under the model's coordinator with their declared cells, phases and seeds, and record their fixture status;
    the reversed menu takes its states from this cohort's published LS-B pilot journals."""
    with tempfile.TemporaryDirectory() as tmp:
        for fn in (lambda: run_finer_grid(PROFILE, tmp, offline_factory=factory(MiddleBackend())),
                   lambda: run_extensions(PROFILE, tmp, cells=('LS-B-cap',), offline_factory=factory(MiddleBackend())),
                   lambda: run_reversed_menu_for_model(PROFILE, tmp, offline_client=Fixed(_middle))):
            try:
                fn()
                raise AssertionError('a diagnostic ran without a passed screen')
            except R.PreconditionMissing:
                pass
        run_screen_for_model(PROFILE, tmp, offline_client=Fixed(_middle))
        try:
            run_reversed_menu_for_model(PROFILE, tmp, offline_client=Fixed(_middle))
            raise AssertionError('the reversed menu ran without its pilot')
        except R.PreconditionMissing:
            pass
        fg, ext = S.CFG['seed_blocks']['finer_grid'], S.CFG['seed_blocks']['extensions']
        saved = (fg['runs'], ext['runs']); fg['runs'] = 1; ext['runs'] = 1
        try:
            assert run_finer_grid(PROFILE, tmp, offline_factory=factory(MiddleBackend()))['status'] == 'complete'
            t0 = dict(PROFILE, temperature=0.0)
            # R25 (K12, test maintenance): the temperature-zero cell needs the model's passed temperature-zero screen.
            # K13 (R34, test maintenance): the temperature-zero cells run through run_robustness, phase 'robustness'.
            try:
                run_robustness(PROFILE, tmp, cells=('LS-B-t0',), offline_factory=factory(MiddleBackend(), t0))
                raise AssertionError('the temperature-zero cell ran without the temperature-zero screen')
            except R.PreconditionMissing:
                pass
            run_screen_for_model(PROFILE, tmp, offline_client=Fixed(_middle, profile=t0), condition='t0')
            try:
                run_robustness(PROFILE, tmp, cells=('LS-B-t0',), offline_factory=factory(MiddleBackend()))
                raise AssertionError('the temperature-zero cell ran on a fixture client of another profile')
            except R.IdentityConflict:
                pass
            out = run_extensions(PROFILE, tmp, cells=('LS-B-cap',), offline_factory=factory(MiddleBackend()))
            assert out['LS-B-cap']['status'] == 'complete'
            out = run_robustness(PROFILE, tmp, cells=('LS-B-t0',), offline_factory=factory(MiddleBackend(), t0))
            assert out['LS-B-t0']['status'] == 'complete'
        finally:
            fg['runs'], ext['runs'] = saved
        rows = {(r['cell'], r['phase'], r['seed']): r for r in R.collect_results(tmp)}
        assert ('LL-B-g1', 'diagnostic', 600001) in rows and ('LS-B-cap', 'extension', 610001) in rows
        assert rows[('LS-B-t0', 'robustness', 630001)]['model']['temperature'] == 0.0
        assert all(r['fixture'] and r['cohort'] == 1 for r in rows.values())
        run_cell(PROFILE, 'LS-B', 'pilot', R.pilot_seeds('LS-B')[:1], factory(MiddleBackend()), tmp, periods=5)
        pb = S.CFG['seed_blocks']['pilot']; saved = pb['runs']; pb['runs'] = 1
        try:
            out = run_reversed_menu_for_model(PROFILE, tmp, offline_client=Fixed(_middle))
        finally:
            pb['runs'] = saved
        assert out['cohort'] == 1 and out['fixture'] and out['states'] > 0
        hdr = json.loads(open(os.path.join(tmp, 'REVERSED_MENU.c1.calllog.jsonl')).readline())
        assert hdr['fixture'] is True and os.path.exists(os.path.join(tmp, 'REVERSED_MENU_RESULT.c1.json'))


def test_a_plan_is_approved_only_for_its_cohort_s_pilot():
    """R7.4 at the production boundary: approve_plan (under the directory lock) needs the plan's cohort, simulation
    identity and cited pilot runs to be this cohort's published pilot, with the status of a passed screen; the approval
    records the screen's record; a new cohort withdraws it."""
    sys.path.insert(0, os.path.join(S.ROOT, 'analysis'))
    import analyze as Z
    marker = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False)
    json.dump({'analysis_code': Z.analysis_code_hash()}, marker); marker.close()
    saved_marker = Z.FREEZE_MARKER; Z.FREEZE_MARKER = marker.name
    try:
        with tempfile.TemporaryDirectory() as tmp:
            run_screen_for_model(PROFILE, tmp, offline_client=Fixed(_middle))
            frozen = R.canonical(PROFILE); cites = []
            for c in S.CFG['core_cells']:
                for s in R.pilot_seeds(c):
                    m = R.manifest(frozen, c, 'pilot', s); t = hashlib.sha256(f'{c}{s}'.encode()).hexdigest()
                    R._write_atomic(os.path.join(tmp, R._key(m) + '.result.json'), dict(m, cohort=1, fixture=True, trace_sha=t))
                    cites.append([c, s, t])
            n = 60
            plan = dict(version='plan v5', model=frozen, periods=S.CFG['periods_per_run'], cohort=1,
                        cells={c: dict(n=n, seeds=Z.confirmatory_seeds(c, n)) for c in Z.CORE},
                        pilot_seeds={c: Z.pilot_seeds(c) for c in Z.CORE},
                        comparator=dict(block=S.CFG['seed_blocks']['comparator_final'], runs_per_cell=S.CFG['comparator_runs_per_cell']),
                        reserved_blocks=[S.CFG['seed_blocks']['development'], S.CFG['seed_blocks']['zip_training']],
                        analysis_code=Z.analysis_code_hash(), simulation_code=R.code_sha(), max_calls_per_run=3600,
                        identities=dict(pilot=cites))

            def frozen_plan(**kw):
                p = dict(plan, **kw); p.pop('plan_sha', None); p['plan_sha'] = Z.plan_digest(p)
                path = os.path.join(tmp, f"plan_{len(os.listdir(tmp))}.json"); json.dump(p, open(path, 'w'))
                return path
            for bad in (dict(cohort=2), dict(simulation_code='d' * 64), dict(screen_record_sha='e' * 64),
                        dict(identities=dict(pilot=cites[:-1] + [cites[-1][:2] + ['0' * 64]]))):
                try:
                    R.approve_plan(tmp, PROFILE, frozen_plan(**bad), 'test')
                    raise AssertionError(f'a plan with {list(bad)} was approved')
                except R.IdentityConflict:
                    pass
            sha = R.approve_plan(tmp, PROFILE, frozen_plan(), 'test: the plan')
            ap = R.load_state(tmp)['approved_plan']
            assert ap['sha'] == sha and ap['cohort'] == 1 and ap['fixture'] is True and ap['screen_record_sha']
            with R.Coordinator(tmp, PROFILE) as co:
                co.new_cohort('test: a correction')
            try:
                run_confirmatory(PROFILE, tmp, offline_factory=factory(MiddleBackend()))
                raise AssertionError('the plan of an earlier cohort authorized confirmatory runs')
            except R.PreconditionMissing:
                pass
    finally:
        Z.FREEZE_MARKER = saved_marker; os.remove(marker.name)


# ------------------------------------------------------------------------------------ K12: the harness convergence
def _keyless(fn):
    """Run a test without OPENROUTER_API_KEY and restore the environment's value afterwards."""
    import functools

    @functools.wraps(fn)
    def run(*a, **kw):
        saved = os.environ.pop('OPENROUTER_API_KEY', None)
        try:
            return fn(*a, **kw)
        finally:
            if saved is not None:
                os.environ['OPENROUTER_API_KEY'] = saved
    return run
def test_k12_a_plan_approved_under_one_params_digest_refuses_runs_under_another():
    """K12 (c): the execution identity names the seal's params_digest and context_digest; the approval records the
    params_digest, and runs under another one (or an approval that records none, in production) are refused."""
    from augment.backends import openrouter as OR
    orig = OR.load_snapshot; OR.load_snapshot = lambda slug, directory=None: SNAP_OK
    try:
        ident = R.execution_identity(CHAT); be = R.backend_for(CHAT)
        assert ident['params_digest'] == be.params_digest == ident['effective']['params_digest']
        assert ident['context_digest'] == be.context_digest
        other = R.execution_identity(dict(CHAT, max_tokens=9))
        assert other['params_digest'] != ident['params_digest']
    finally:
        OR.load_snapshot = orig
    R.check_approved_digest({'params_digest': ident['params_digest']}, ident)
    R.check_approved_digest({'params_digest': None}, None)                       # a fixture approval and fixture runs
    for ap, now in (({'params_digest': ident['params_digest']}, other), ({}, ident),
                    ({'params_digest': ident['params_digest']}, None)):
        try:
            R.check_approved_digest(ap, now)
            raise AssertionError('runs under another params_digest were accepted')
        except R.IdentityConflict:
            pass


def test_k12_the_drift_reader_through_check_receipt_gives_the_service_rule_s_verdict():
    """K12 (d): the drift reader's verdict (service_verdict, built on uniformity.check_receipt) equals the one-service
    rule's (service.unreported_identity, service.unexpected_service) on every combination of reported values, pinned
    and unpinned, with and without declared aliases."""
    from experiments.agenticcapital_production import service as SV
    slug = CHAT['slug']
    providers = (None, '', '  ', 'DeepInfra', 'deepinfra', 'Groq')
    models = (None, '', slug, slug + '-20260917', slug + '-2026-09-17', slug + '-20261399', slug + '-turbo', 'llama-8b',
              'other')
    expecteds = (None, {'provider': 'DeepInfra', 'model': slug, 'provider_aliases': [], 'model_aliases': []},
                 {'provider': 'DeepInfra', 'model': slug, 'provider_aliases': ['deepinfra'], 'model_aliases': ['llama-8b']})
    n = 0
    for pinned in (True, False):
        for exp in expecteds:
            for p in providers:
                for m in models:
                    meta = {'provider': p, 'model': m}
                    want = (SV.unreported_identity(meta, pinned), SV.unexpected_service([p, m], exp))
                    assert R.service_verdict(meta, exp, pinned) == want, (pinned, exp, p, m)
                    n += 1
    assert n == 2 * 3 * 6 * 9 and R.service_verdict(None, None, False) == (['provider', 'model'], [])


JEV = {'provider': 'typesafe', 'slug': 'typesafe/jev-1.13', 'temperature': None, 'max_tokens': None,
       'jev_instruction': S.CFG['llm']['jev_instruction']}


def _manifest_profiles():
    m = json.load(open(os.path.join(S.BA, 'experiments', 'harness', 'llm_uniformity.json')))
    return {(e['model'], e['condition']): e['profile'] for e in m['models']}


class _StandardKeys:
    """The v11 configuration declares only provider, slug, temperature and max_tokens (and reasoning, jev_instruction)
    as profile keys; the uniformity standard's profiles also set the sampling keys and the seed policy (the planned v12
    keys). These tests declare them for their duration only."""
    KEYS = ['top_p', 'frequency_penalty', 'presence_penalty', 'top_k', 'min_p', 'seed_policy']

    def __enter__(self):
        self.saved = list(S.CFG['llm']['optional_profile_keys'])
        S.CFG['llm']['optional_profile_keys'].extend(self.KEYS)

    def __exit__(self, *exc):
        S.CFG['llm']['optional_profile_keys'][:] = self.saved


@_keyless
def test_k12_the_conformance_gate_admits_only_the_manifest_s_profiles():
    """K12 (e): check_manifest under the approved policy pin, then the exact manifest entry for the model and the
    condition; the decisions-only model only as declared outside the manifest, core only; a manifest that fails
    check_manifest admits nothing; a production screen of a non-conforming profile is refused before any call."""
    from experiments.agenticcapital_production import conformance as CF
    MP = _manifest_profiles()
    llama, haiku = MP[('llama-3.1-8b', 'core')], MP[('claude-haiku-4.5', 'core')]
    with _StandardKeys():
        spec = R.conformance_gate(llama, 'core')
        assert spec['source'] == 'manifest' and spec['params_digest'] == R.backend_for(llama).params_digest
        assert R.conformance_gate(MP[('llama-3.1-8b', 't0')], 't0')['condition'] == 't0'
        assert R.conformance_gate(MP[('claude-haiku-4.5', 't0')], 't0')['model'] == 'claude-haiku-4.5'
        js = R.conformance_gate(JEV, 'core')
        assert js['source'] == 'declared outside the manifest' and js['params_digest'] == R.backend_for(JEV).params_digest
        for prof, cond in ((CHAT, 'core'), (llama, 't0'), (haiku, 't0'), (dict(haiku, temperature=0.0), 't0'),
                           (JEV, 't0'), (llama, 'hot'), (dict(llama, max_tokens=9), 'core')):
            try:
                R.conformance_gate(prof, cond)
                raise AssertionError(f'{prof.get("slug")} was admitted for {cond}')
            except R.NonConforming:
                pass
        bad = json.load(open(CF.MANIFEST)); bad['models'][0]['params_digest'] = '0' * 64
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, 'manifest.json'); json.dump(bad, open(p, 'w'))
            saved = CF.MANIFEST; CF.MANIFEST = p
            try:
                R.conformance_gate(MP[('mistral-nemo', 'core')], 'core')
                raise AssertionError('a manifest that fails check_manifest admitted a profile')
            except R.NonConforming:
                pass
            finally:
                CF.MANIFEST = saved
    os.environ.pop('OPENROUTER_API_KEY', None)
    with tempfile.TemporaryDirectory() as tmp:
        try:
            run_screen_for_model(CHAT, tmp, allocation_usd=1.0)
            raise AssertionError('a non-conforming production screen ran')
        except R.NonConforming:
            assert R.recorded_usage(tmp)[0] == 0 and R.load_state(tmp)['execution'] is None


@_keyless
def test_k12_a_conforming_production_screen_records_its_digest_and_seeds_every_call():
    """K12 (e), (c), (a): a conforming profile passes the gate, the execution identity with its params_digest is recorded
    before any call, and every call reaches the sealed backend's transport with its seed computed (R15): with no key
    every attempt fails there (BackendError), never at the seal for want of a run seed or call identity."""
    os.environ.pop('OPENROUTER_API_KEY', None)
    llama = _manifest_profiles()[('llama-3.1-8b', 'core')]
    with _StandardKeys(), tempfile.TemporaryDirectory() as tmp:
        try:
            run_screen_for_model(llama, tmp, allocation_usd=1.0)
            raise AssertionError('a screen without a key reached the model')
        except SC.ScreenHalted:
            pass
        st = R.load_state(tmp)
        assert st['execution']['params_digest'] == R.conformance_gate(llama, 'core')['params_digest']
        recs = [json.loads(l) for l in open(R.screen_path(tmp, 1))]
        errs = [r['err'] for r in recs if r.get('j') == 'recv']
        assert len(errs) == 1 + S.CFG['llm']['infra_retries'] and {e['detail'] for e in errs} == {'BackendError'}


@_keyless
def test_k12_every_worker_asserts_its_session_with_its_run_seed():
    """K12 (b): the coordinator asserts each admitted session's backend in its own thread; every production worker
    asserts its own sealed backend, bound to its run's seed, before its first call (two worker threads here); a client
    of another profile, a session for another condition, or a backend bound to another seed is refused before any
    call. Without a key the admitted runs halt at their first call, in the transport."""
    from augment.backends import uniformity as U
    from experiments.agenticcapital_production import conformance as CF
    os.environ.pop('OPENROUTER_API_KEY', None)
    MP = _manifest_profiles()
    llama, llama_t0, nemo = MP[('llama-3.1-8b', 'core')], MP[('llama-3.1-8b', 't0')], MP[('mistral-nemo', 'core')]
    with _StandardKeys():
        spec = R.conformance_gate(llama, 'core')
        with tempfile.TemporaryDirectory() as tmp:
            with R.Coordinator(tmp, llama) as co:
                try:
                    co.expect_sessions({'core': (spec, nemo)})
                    raise AssertionError('a session of another model was admitted')
                except U.UniformityError:
                    assert co.sessions is None
                co.expect_sessions({'core': (spec, llama)})
                sts = co.run(llama, [('LS-B', 'pilot', 1), ('LS-B', 'pilot', 2)], R.client_for(llama), workers=2, periods=1)
                assert sorted(x['status'] for x in sts) == ['halted', 'halted']
                assert all(a['detail'] == 'BackendError' for x in sts for a in x['attempts'])
                n = R.recorded_attempts(tmp)
                for prof, fac, task, why in ((llama, R.client_for(llama_t0), ('LS-B', 'pilot', 3), U.UniformityError),
                                             (llama_t0, R.client_for(llama_t0), ('LS-B-t0', 'extension', 630001),
                                              R.NonConforming)):
                    try:
                        co.run(prof, [task], fac, periods=1)
                        raise AssertionError('a worker ran outside its admitted session')
                    except why:
                        pass
                assert R.recorded_attempts(tmp) == n
        be = R.backend_for(llama); be.bind_run(7)
        CF.assert_session(be, spec, run_seed=7)
        try:
            CF.assert_session(be, spec, run_seed=8)
            raise AssertionError('a backend bound to another run seed passed')
        except U.UniformityError:
            pass


def test_k12_worker_threads_give_the_serial_results():
    """K12 step 3: the coordinator with real worker threads (workers=4) publishes exactly what workers=1 publishes, run
    by run, across worlds: the trace, the calls, the measures, the served service, the settled costs and every call's
    seed. The scripted transport (offline) answers by the call's seed, so a call identity, a run seed, a market schedule
    or a reply verdict leaking between threads would change a run; a key echoed in every response never reaches a
    record."""
    import re, threading, time
    opt = re.compile(r'^(\d+): ', re.M)
    key = 'sk-or-k12-thread-key-0001'
    llama = _manifest_profiles()[('llama-3.1-8b', 'core')]
    seen = set()

    def tr(url, body, headers, k, timeout):
        seen.add(threading.get_ident()); time.sleep(0.0005)
        d = json.loads(body); n = len(opt.findall(d['messages'][0]['content']))
        out = {'id': key, 'model': d['model'], 'choices': [{'message': {'content': str(d['seed'] % n)}}],
               'usage': {'prompt_tokens': len(body) // 4, 'completion_tokens': 1, 'cost': len(body) * 1e-9,
                         'completion_tokens_details': {'reasoning_tokens': 0}},
               'openrouter_metadata': {'attempts': [{'provider': 'DeepInfra', 'status': 200}]}}
        return 200, json.dumps(out).encode()
    tasks = [(c, 'pilot', s) for c in ('LS-B', 'LT-B', 'LL-B', 'LS-A') for s in R.pilot_seeds(c)[:2]]

    def published(tmp):
        out = {}
        for r in R.collect_results(tmp):
            recs = J.scan_journal(os.path.join(tmp, r['journal']))[0]
            seeds = [x['meta']['seed'] for x in recs if x.get('j') == 'recv' and 'meta' in x]
            out[(r['cell'], r['seed'])] = (r['trace_sha'], r['model_calls'], r['measures'], r['served_by'],
                                           r['cost_by_source'], seeds)
        return out
    res, threads = {}, {}
    with _StandardKeys():
        for w in (1, 4):
            seen.clear()
            with tempfile.TemporaryDirectory() as tmp:
                with Coordinator(tmp, llama, allocation_usd=5.0, pricing=PRICING) as co:
                    sts = co.run(llama, tasks, R.client_for(llama, key=key, transport=tr), workers=w, periods=1)
                assert [x['status'] for x in sts] == ['complete'] * len(tasks)
                res[w], threads[w] = published(tmp), len(seen)
                assert not any(key in open(p).read() for p in glob.glob(os.path.join(tmp, '*')) if os.path.isfile(p))
    assert threads[1] == 1 and threads[4] > 1 and len(res[1]) == len(tasks)
    assert res[4] == res[1]
    assert len({v[0] for v in res[1].values()}) == len(tasks) and all(v[5] for v in res[1].values())


def test_k12_r25_the_screen_runs_per_model_and_condition():
    """R25 (screening at both temperatures): the temperature-zero profile is the manifest's t0 entry of the same model
    (haiku: the R20 carve-out, temperature 0 sent alone), the same profile at temperature 0 for a model outside the
    manifest, and none for Jev; each condition's screen has its own record and result and authorizes only its own
    condition; the core cells need the core screen and the temperature-zero cells the t0 screen; Jev's
    temperature-zero cell is not run."""
    MP = _manifest_profiles()
    haiku, llama = MP[('claude-haiku-4.5', 'core')], MP[('llama-3.1-8b', 'core')]
    assert R.profile_for_condition(haiku, 't0') == MP[('claude-haiku-4.5', 't0')] and 'top_p' not in R.profile_for_condition(haiku, 't0')
    assert R.profile_for_condition(llama, 't0') == MP[('llama-3.1-8b', 't0')] and R.profile_for_condition(llama, 'core') == llama
    assert R.profile_for_condition(JEV, 't0') is None and R.profile_for_condition(PROFILE, 't0') == dict(PROFILE, temperature=0.0)
    assert [R.condition_of_cell(c) for c in ('LS-B', 'LS-B-t0', 'LL-B-g1')] == ['core', 't0', 'core']
    t0 = dict(PROFILE, temperature=0.0)
    with tempfile.TemporaryDirectory() as tmp:
        try:
            run_screen_for_model(PROFILE, tmp, offline_client=Fixed(_middle), condition='t0')
            raise AssertionError('a core client screened the temperature-zero condition')
        except R.IdentityConflict:
            pass
        run_screen_for_model(PROFILE, tmp, offline_client=Fixed(_middle, profile=t0), condition='t0')
        assert R.screen_passed(tmp, PROFILE, fixture=True, condition='t0') and not R.screen_passed(tmp, PROFILE, fixture=True)
        assert os.path.exists(R.screen_path(tmp, 1, 't0')) and not os.path.exists(R.screen_path(tmp, 1))
        res = json.load(open(R.screen_result_path(tmp, 't0')))
        assert res['condition'] == 't0' and res['model'] == t0 and res['cutoff'] == SC.cutoff(res['prompts'])
        try:
            run_pilot(PROFILE, tmp, offline_factory=factory(MiddleBackend()))
            raise AssertionError('the temperature-zero screen authorized the core cells')
        except R.PreconditionMissing:
            pass
        run_screen_for_model(PROFILE, tmp, offline_client=Fixed(_middle))
        assert R.screen_passed(tmp, PROFILE, fixture=True) and R.screen_passed(tmp, PROFILE, fixture=True, condition='t0')
        with R.Coordinator(tmp, PROFILE) as co:
            co.new_cohort('test: both screens are withdrawn with the cohort')
        assert not R.screen_passed(tmp, PROFILE, fixture=True, condition='t0') and not R.screen_passed(tmp, PROFILE, fixture=True)
    with tempfile.TemporaryDirectory() as tmp:
        try:
            run_screen_for_model(JEV, tmp, offline_client=Fixed(_middle, profile=JEV), condition='t0')
            raise AssertionError('a temperature-zero screen of Jev ran')
        except R.NonConforming:
            pass
        class JevFixed(Fixed):                                   # the unpinned model reports its service
            def ask(self, aid, oid, ps, text):
                self.calls += 1
                return DC._Ok(self.rule(text), meta={'provider': 'TypeSafe', 'model': 'typesafe/jev-1.13-20260917'})
        run_screen_for_model(JEV, tmp, offline_client=JevFixed(_middle, profile=JEV))
        # K13 (R34, test maintenance): Jev's temperature-zero cell is not run: run_robustness refuses it ("no T=0
        # variant"), and the temperature-zero cell is no longer an extension
        try:
            run_robustness(JEV, tmp, cells=('LS-B-t0',), offline_factory=factory(MiddleBackend(), JEV))
            raise AssertionError('a robustness cell of Jev ran')
        except R.NoTemperatureZeroVariant as e:
            assert 'no T=0 variant' in str(e)
        try:
            run_extensions(JEV, tmp, cells=('LS-B-t0',), offline_factory=factory(MiddleBackend(), JEV))
            raise AssertionError('the temperature-zero cell ran as an extension')
        except ValueError:
            pass
        assert R.recorded_usage(tmp)[0] == 240 and not glob.glob(os.path.join(tmp, '*.journal.jsonl'))


@_keyless
def test_k12_r25_a_production_temperature_zero_screen_uses_the_manifest_t0_entry():
    """R25 in production: the temperature-zero screen passes the conformance gate with the manifest's t0 entry, records
    its execution identity apart from the core one (extension_execution), and keeps its own record; the screen of a
    profile the manifest does not name for t0 is refused before any call."""
    os.environ.pop('OPENROUTER_API_KEY', None)
    MP = _manifest_profiles()
    llama = MP[('llama-3.1-8b', 'core')]
    with _StandardKeys():
        assert R.conformance_gate(R.profile_for_condition(MP[('claude-haiku-4.5', 'core')], 't0'), 't0')['condition'] == 't0'
        with tempfile.TemporaryDirectory() as tmp:
            try:
                run_screen_for_model(llama, tmp, condition='t0', allocation_usd=1.0)
                raise AssertionError('a screen without a key reached the model')
            except SC.ScreenHalted:
                pass
            st = R.load_state(tmp)
            assert st['execution'] is None and st['extension_execution']['profile'] == MP[('llama-3.1-8b', 't0')]
            assert st['extension_execution']['params_digest'] == R.conformance_gate(MP[('llama-3.1-8b', 't0')], 't0')['params_digest']
            assert os.path.exists(R.screen_path(tmp, 1, 't0')) and not os.path.exists(R.screen_path(tmp, 1))
        with tempfile.TemporaryDirectory() as tmp:
            try:
                run_screen_for_model(CHAT, tmp, condition='t0', allocation_usd=1.0)
                raise AssertionError('a non-conforming temperature-zero screen ran')
            except R.NonConforming:
                assert R.recorded_usage(tmp)[0] == 0


# ------------------------------------------------------------------------------------ K12 merge review
def _seeded_transport(calls, key='gen'):
    """An offline chat transport answering by the call's seed (R15), counting its calls."""
    import re
    opt = re.compile(r'^(\d+): ', re.M)

    def tr(url, body, headers, k, timeout):
        calls.append(1)
        d = json.loads(body); n = len(opt.findall(d['messages'][0]['content']))
        out = {'id': key, 'model': d['model'], 'choices': [{'message': {'content': str(d['seed'] % n)}}],
               'usage': {'prompt_tokens': len(body) // 4, 'completion_tokens': 1, 'cost': len(body) * 1e-9,
                         'completion_tokens_details': {'reasoning_tokens': 0}},
               'openrouter_metadata': {'attempts': [{'provider': 'DeepInfra', 'status': 200}]}}
        return 200, json.dumps(out).encode()
    return tr


def _production_style(prof, calls):
    """A factory the coordinator treats as production (sessions required and asserted), over an offline transport."""
    fac = R.client_for(prof, key='offline-key-k12-prod', transport=_seeded_transport(calls))
    fac.production = True
    return fac


def test_k12_production_work_without_an_admitted_session_is_refused_before_any_call():
    """Merge review (blocking): a production client handed to run_cell, run_interleaved or Coordinator.run, with no
    session admitted by the conformance gate, is refused before its transport is called and before anything is
    recorded."""
    llama = _manifest_profiles()[('llama-3.1-8b', 'core')]
    calls = []
    with _StandardKeys():
        for go in (lambda tmp: run_cell(llama, 'LS-B', 'pilot', [1], _production_style(llama, calls), tmp, periods=1),
                   lambda tmp: run_interleaved(llama, {'LS-B': [500001]}, 'confirmatory', _production_style(llama, calls),
                                                 tmp, periods=1),
                   lambda tmp: R.Coordinator(tmp, llama).run(llama, [('LS-B', 'pilot', 2)], _production_style(llama, calls),
                                                             periods=1)):
            with tempfile.TemporaryDirectory() as tmp:
                try:
                    go(tmp)
                    raise AssertionError('production work ran without an admitted session')
                except R.NonConforming:
                    assert calls == [] and R.recorded_usage(tmp)[0] == 0 and not glob.glob(os.path.join(tmp, '*.jsonl'))


def test_k12_a_run_not_made_under_the_admitted_digest_is_not_adopted():
    """Merge review (blocking): a published production run is adopted (as a completed confirmatory run, say) only if
    every receipt was made under the admitted session's params_digest; under another digest it is refused, and nothing
    is asked."""
    llama = _manifest_profiles()[('llama-3.1-8b', 'core')]
    calls = []
    with _StandardKeys(), tempfile.TemporaryDirectory() as tmp:
        spec = R.conformance_gate(llama, 'core')
        with R.Coordinator(tmp, llama) as co:
            co.expect_sessions({'core': (spec, llama)})
            assert co.run(llama, [('LS-B', 'confirmatory', 500001)], _production_style(llama, calls), periods=1)[0]['status'] == 'complete'
        n = len(calls); assert n > 0 and R.collect_results(tmp)[0]['fixture'] is False
        with R.Coordinator(tmp, llama) as co:
            co.sessions = {'core': dict(spec, params_digest='0' * 64)}       # a session under another digest
            try:
                co.run(llama, [('LS-B', 'confirmatory', 500001)], _production_style(llama, calls), periods=1)
                raise AssertionError('a run made under another params_digest was adopted')
            except R.IdentityConflict:
                pass
            co.sessions = None; co.expect_sessions({'core': (spec, llama)})
            assert co.run(llama, [('LS-B', 'confirmatory', 500001)], _production_style(llama, calls), periods=1)[0]['status'] == 'complete'
        assert len(calls) == n


def test_k12_production_style_worker_threads_assert_their_sessions_and_give_the_serial_results():
    """Threading with sessions asserted: a production-style factory (offline transport, but sessions required and
    asserted in every worker thread) gives the same runs with workers=4 as with workers=1."""
    llama = _manifest_profiles()[('llama-3.1-8b', 'core')]
    tasks = [(c, 'pilot', s) for c in ('LS-B', 'LT-B', 'LL-B') for s in R.pilot_seeds(c)[:2]]
    out = {}
    with _StandardKeys():
        spec = R.conformance_gate(llama, 'core')
        for w in (1, 4):
            with tempfile.TemporaryDirectory() as tmp:
                with R.Coordinator(tmp, llama) as co:
                    co.expect_sessions({'core': (spec, llama)})
                    sts = co.run(llama, tasks, _production_style(llama, []), workers=w, periods=1)
                assert [x['status'] for x in sts] == ['complete'] * len(tasks)
                out[w] = {(r['cell'], r['seed']): (r['trace_sha'], r['measures'], r['fixture']) for r in R.collect_results(tmp)}
    assert out[4] == out[1] and all(v[2] is False for v in out[1].values())


def test_k12_each_run_builds_its_world_s_market_even_under_threads():
    """Threading: market_model builds each run's roster from its own world's values and costs, concurrently, with
    nothing global patched (a future make_schedule refactor that broke this is caught here)."""
    import threading
    import models.zi_traders as Z
    before = Z.make_schedule; bad = []

    def build(world, seed):
        w = S.CFG['worlds'][world]
        for i in range(20):
            m = S.market_model(seed + i, w)
            vals = sorted(a.valuation for a in m.agents if a.role == 'buyer')
            costs = sorted(a.valuation for a in m.agents if a.role == 'seller')
            if vals != sorted(w['values']) or costs != sorted(w['costs']):
                bad.append(world)
    ts = [threading.Thread(target=build, args=(wd, 10 * k)) for k, wd in enumerate(['symmetric', 'steep', 'lopsided'] * 3)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert not bad and Z.make_schedule is before
    r = S.Run('lopsided', 'ZI-C', None, 3, periods=1)
    w = S.CFG['worlds']['lopsided']
    assert sorted(a.valuation for a in r.model.agents if a.role == 'buyer') == sorted(w['values'])


@_keyless
def test_k12_the_coordinator_s_redaction_backstop_with_a_backend_that_does_not_redact():
    """Redaction end to end, with a client that echoes the key and redacts nothing: the coordinator redacts it from
    every receipt (market journals and call records) using the secrets registered with THAT coordinator; a reply that
    contains the key is refused (SecretInReply); another coordinator, never given the key, does not know it (the
    secrets are per coordinator, not process-global)."""
    key = 'sk-or-k12-leaky-key-000001'
    os.environ.pop('OPENROUTER_API_KEY', None)

    class Leaky:
        profile = dict(PROFILE); secrets = frozenset({key})

        def __init__(self, in_reply=False):
            self.in_reply = in_reply

        def ask(self, aid, oid, ps, text):
            r = _middle(text) + (' ' + key if self.in_reply else '')
            return DC._Ok(r, meta=fx({'generation_id': key, 'echo': {key: [key]}, 'provider': 'P', 'model': 'm'}))

    def fac(in_reply=False):
        f = lambda: Leaky(in_reply)
        f.secrets = frozenset({key})
        return f
    with tempfile.TemporaryDirectory() as tmp:
        assert run_cell(PROFILE, 'LS-B', 'pilot', [1], fac(), tmp, periods=1)['status'] == 'complete'
        run_screen_for_model(PROFILE, tmp, offline_client=Leaky())
        texts = {os.path.basename(p): open(p).read() for p in glob.glob(os.path.join(tmp, '*.jsonl'))}
        assert any(n.endswith('.calllog.jsonl') for n in texts) and any(n.endswith('.journal.jsonl') for n in texts)
        assert all(key not in t for t in texts.values())
        assert all('"redacted":true' in t for n, t in texts.items() if n.endswith(('.calllog.jsonl', '.journal.jsonl')))
    with tempfile.TemporaryDirectory() as tmp:
        try:
            run_cell(PROFILE, 'LS-B', 'pilot', [1], fac(in_reply=True), tmp, periods=1)
            raise AssertionError('a reply containing the key was recorded')
        except R.SecretInReply:
            assert all(key not in open(p).read() for p in glob.glob(os.path.join(tmp, '*.jsonl')))
    with tempfile.TemporaryDirectory() as tmp:
        with R.Coordinator(tmp, PROFILE) as co:
            assert key not in R._secrets(co.secrets)


def test_k12_r28_unreachable_tariff_components_and_the_settlement_guard():
    """R28: claude-haiku-4.5's recipe is accepted, its cache-write and web-search components unreachable by its sealed
    request and the reservation at the prompt price; a request that could trigger them (tools, plugins, cache markers,
    an :online slug) makes them count again and the recipe is refused; a receipt reporting cache or web-search usage
    halts the directory."""
    from augment.backends import openrouter as OR
    haiku = _manifest_profiles()[('claude-haiku-4.5', 'core')]
    with _StandardKeys():
        rec = R.pricing_for(haiku)
        assert abs(rec['input_usd_per_mtok'] - 1.0) < 1e-9 and rec['max_output_tokens'] == haiku['max_tokens']
        be = R.backend_for(haiku)
        sealed = (be.effective_settings()['request'], type(be).PROMPT_SHAPE)
    assert R.request_features(*sealed, haiku['slug']) == {'cache': False, 'search': False, 'modality': False}
    tariff = OR.endpoint_tariff(OR.load_snapshot(haiku['slug']), haiku['provider'])
    for settings, shape, slug in ((dict(sealed[0], tools=[{'type': 'function'}]), sealed[1], haiku['slug']),
                                  (dict(sealed[0], plugins=[{'id': 'web'}]), sealed[1], haiku['slug']),
                                  (sealed[0], {'messages': [{'role': 'user', 'content': [{'type': 'text', 'text': '<prompt>',
                                               'cache_control': {'type': 'ephemeral'}}]}]}, haiku['slug']),
                                  (sealed[0], sealed[1], haiku['slug'] + ':online')):
        f = R.request_features(settings, shape, slug)
        try:
            R.recipe_from_tariff(tariff, False, 8, lambda kind, f=f: f[kind])
            raise AssertionError(f'a reachable component was not counted: {f}')
        except ValueError:
            pass

    class Cached:
        profile = dict(PROFILE)

        def __init__(self, meta):
            self.meta = meta

        def ask(self, aid, oid, ps, text):
            return DC._Ok(_middle(text), meta=fx(self.meta))
    for meta in ({'cost': 1e-7, 'cache_write_tokens': 10}, {'prompt_tokens_details': {'cache_write_tokens': 5}},
                 {'web_search_requests': 1}):
        with tempfile.TemporaryDirectory() as tmp:
            try:
                run_cell(PROFILE, 'LS-B', 'pilot', [1], lambda m=meta: Cached(m), tmp, periods=1, pricing=PRICING)
                raise AssertionError(f'a receipt reporting {meta} did not halt')
            except R.AccountingHalt:
                assert R.load_state(tmp)['halt'] is not None
    for meta in ({'prompt_tokens_details': {'cache_write_tokens': 0}},       # zero usage is not usage, and cache READS
                 {'prompt_tokens_details': {'cached_tokens': 5}}, {'cache_read_input_tokens': 7}):   # are allowed (F5)
        with tempfile.TemporaryDirectory() as tmp:
            st = run_cell(PROFILE, 'LS-B', 'pilot', [1], lambda m=meta: Cached(m), tmp, periods=1, pricing=PRICING)
            assert st['status'] == 'complete', meta



def test_v4_r28_modality_gemini_s_recipe_and_the_audio_and_image_guard():
    """harness-a12-v4, the R28 modality extension (Kevin, 5 Oct 2026; adopted by Jim): gemini-2.5-flash-lite's pinned
    google-ai-studio tariff prices audio, image and input_audio_cache; its text-only sealed request cannot carry
    non-text input or ask for non-text output, so its recipe builds at core and t0 at the prompt and completion prices.
    A request that could (content parts, tools, a modalities or audio setting, an image, audio or file part) makes them
    count again and the recipe is refused; a nonzero per-request price is still refused; a receipt reporting nonzero
    audio or image usage halts the directory, and zero values and cache reads do not."""
    from augment.backends import openrouter as OR
    MP = _manifest_profiles()
    with _StandardKeys():
        for cond in ('core', 't0'):
            g = MP[('gemini-2.5-flash-lite', cond)]
            rec = R.pricing_for(g)
            assert abs(rec['input_usd_per_mtok'] - 0.1) < 1e-9 and abs(rec['output_usd_per_mtok'] - 0.4) < 1e-9
            assert rec['max_output_tokens'] == g['max_tokens'] == 8
            be = R.backend_for(g)
            assert R.request_features(be.effective_settings()['request'], type(be).PROMPT_SHAPE, g['slug']) == \
                {'cache': False, 'search': False, 'modality': False}
        gem = MP[('gemini-2.5-flash-lite', 'core')]               # the variants below start from the core seal
        be = R.backend_for(gem)
        sealed = (be.effective_settings()['request'], type(be).PROMPT_SHAPE)
    tariff = OR.endpoint_tariff(OR.load_snapshot(gem['slug']), gem['provider'])
    assert {k for k in ('audio', 'image', 'input_audio_cache') if tariff.get(k, 0) > 0} == {'audio', 'image',
                                                                                           'input_audio_cache'}
    msg = lambda content: {'messages': [{'role': 'user', 'content': content}]}           # noqa: E731
    reachable = ((sealed[0], msg([{'type': 'text', 'text': '<prompt>'}])),               # content parts
                 (dict(sealed[0], modalities=['text', 'image']), sealed[1]),
                 (dict(sealed[0], audio={'voice': 'alloy', 'format': 'wav'}), sealed[1]),
                 (dict(sealed[0], tools=[{'type': 'function'}]), sealed[1]),
                 (dict(sealed[0], plugins=[{'id': 'file-parser'}]), sealed[1]),
                 (sealed[0], msg([{'type': 'image_url', 'image_url': {'url': '<prompt>'}}])),
                 (sealed[0], msg([{'type': 'input_audio', 'input_audio': {'data': '<prompt>', 'format': 'wav'}}])),
                 (sealed[0], msg([{'type': 'file', 'file': {'filename': 'a.pdf', 'file_data': '<prompt>'}}])),
                 (dict(sealed[0], extra={'type': 'image_url'}), sealed[1]))                # a part type anywhere
    for settings, shape in reachable:
        f = R.request_features(settings, shape, gem['slug'])
        assert f['modality'], (settings, shape)
        try:
            R.recipe_from_tariff(tariff, False, 8, lambda kind, f=f: f[kind])
            raise AssertionError(f'a reachable modality price was not counted: {settings}, {shape}')
        except ValueError as e:
            assert re.search(r'a (audio|image|input_audio_cache) price the reservation does not cover', str(e)), str(e)
    # each modal component on its own: unreachable it is not bounded; reachable a nonzero price is refused, 0 accepted
    base = {'prompt': 1e-7, 'completion': 4e-7, 'discount': 0.0}
    for k in ('audio', 'image', 'input_audio_cache'):
        R.recipe_from_tariff(dict(base, **{k: 3e-7}), False, 8, lambda kind: False)
        R.recipe_from_tariff(dict(base, **{k: 0.0}), False, 8, lambda kind: True)
        try:
            R.recipe_from_tariff(dict(base, **{k: 3e-7}), False, 8, lambda kind: kind == 'modality')
            raise AssertionError(f'a reachable {k} price was not counted')
        except ValueError as e:
            assert f'a {k} price' in str(e)
    # `request` is not modal: a nonzero per-request price is refused even for a text-only seal
    for t in (dict(tariff, request=1e-6), dict(base, request=1e-6)):
        try:
            R.recipe_from_tariff(t, False, 8, lambda kind: False)
            raise AssertionError('a nonzero per-request price was accepted')
        except ValueError as e:
            assert 'a request price' in str(e)
    R.recipe_from_tariff(dict(tariff, request=0.0), False, 8, lambda kind: False)

    class Modal:
        profile = dict(PROFILE)

        def __init__(self, meta):
            self.meta = meta

        def ask(self, aid, oid, ps, text):
            return DC._Ok(_middle(text), meta=fx(self.meta))
    for meta in ({'prompt_tokens_details': {'audio_tokens': 3}}, {'completion_tokens_details': {'audio_tokens': 2}},
                 {'completion_tokens_details': {'image_tokens': 1}}, {'prompt_tokens_details': {'image_tokens': 4}},
                 {'cost': 1e-7, 'audio_tokens': 1}):
        assert R.unreachable_usage(meta), meta
        with tempfile.TemporaryDirectory() as tmp:
            try:
                run_cell(PROFILE, 'LS-B', 'pilot', [1], lambda m=meta: Modal(m), tmp, periods=1, pricing=PRICING)
                raise AssertionError(f'a receipt reporting {meta} did not halt')
            except R.AccountingHalt:
                halt = R.load_state(tmp)['halt']
                assert halt is not None and 'audio or image usage' in halt['reason'], halt
    for meta in ({'prompt_tokens_details': {'audio_tokens': 0, 'cached_tokens': 0, 'cache_write_tokens': 0},
                  'completion_tokens_details': {'reasoning_tokens': 0, 'audio_tokens': 0, 'image_tokens': 0}},
                 {'prompt_tokens_details': {'cached_tokens': 5, 'audio_tokens': 0}}, {'cache_read_input_tokens': 7}):
        assert R.unreachable_usage(meta) == [], meta
        with tempfile.TemporaryDirectory() as tmp:
            st = run_cell(PROFILE, 'LS-B', 'pilot', [1], lambda m=meta: Modal(m), tmp, periods=1, pricing=PRICING)
            assert st['status'] == 'complete', meta

@_keyless
def test_k12_f1_a_production_client_is_never_run_as_a_fixture():
    """Review F1: a production factory or client labelled a fixture (fixture=True, offline_factory, offline_factories,
    offline_client) is refused before any call at every entry point, as is a fixture factory whose clients use the
    real transport."""
    llama = _manifest_profiles()[('llama-3.1-8b', 'core')]
    calls = []
    with _StandardKeys():
        prod = _production_style(llama, calls)
        real = R.client_for(llama, key='offline-k12-f1', endpoint_snapshot=OR_snapshot(llama))   # real transport
        assert not real.production and R.is_production(real()) and R.is_production(prod)
        for go in (lambda t: run_cell(llama, 'LS-B', 'pilot', [1], prod, t, periods=1, fixture=True),
                   lambda t: run_cell(llama, 'LS-B', 'pilot', [1], real, t, periods=1),
                   lambda t: R.Coordinator(t, llama).run(llama, [('LS-B', 'pilot', 1)], prod, periods=1, fixture=True),
                   lambda t: run_pilot(llama, t, offline_factory=prod),
                   lambda t: run_confirmatory(llama, t, offline_factory=prod),
                   lambda t: run_finer_grid(llama, t, offline_factory=prod),
                   lambda t: run_extensions(llama, t, cells=('LS-B-cap',), offline_factories={'LS-B-cap': prod}),
                   lambda t: run_robustness(llama, t, cells=('LS-B-t0',), offline_factory=prod),    # K13 (R34)
                   lambda t: run_screen_for_model(llama, t, offline_client=R.client_for(llama)()),
                   lambda t: run_reversed_menu_for_model(llama, t, offline_client=R.client_for(llama)())):
            with tempfile.TemporaryDirectory() as tmp:
                try:
                    go(tmp)
                    raise AssertionError('a production client ran as a fixture')
                except R.NonConforming:
                    assert calls == [] and R.recorded_usage(tmp)[0] == 0


def OR_snapshot(prof):
    from augment.backends import openrouter as OR
    return OR.load_snapshot(prof['slug'])


def test_k12_f4_a_settlement_without_the_provider_s_cost_is_flagged_for_an_r28_model():
    """Review F4: for a model whose pinned tariff has components R28 classifies unreachable (haiku), a receipt settled
    without the provider's reported cost is flagged cost_unreported_r28 (no halt: the cost guard cannot see a surcharge
    there); a receipt with the reported cost, or a model without such components, is not flagged."""
    MP = _manifest_profiles()

    class Tok:
        profile = dict(PROFILE)

        def __init__(self, meta):
            self.meta = meta

        def ask(self, aid, oid, ps, text):
            return DC._Ok(_middle(text), meta=fx(self.meta))
    for exec_prof, meta, flagged in ((MP[('claude-haiku-4.5', 'core')], {'prompt_tokens': 700, 'completion_tokens': 1}, True),
                                     (MP[('claude-haiku-4.5', 'core')], {'cost': 1e-7}, False),
                                     (MP[('llama-3.1-8b', 'core')], {'prompt_tokens': 700, 'completion_tokens': 1}, False)):
        with tempfile.TemporaryDirectory() as tmp:
            with R.Coordinator(tmp, PROFILE, pricing=PRICING) as co:
                co.record_execution({'profile': exec_prof})             # a production cohort: unmarked
            assert R.run_cell(PROFILE, 'LS-B', 'pilot', [1], lambda m=meta: Tok(m), tmp, periods=1)['status'] == 'complete'
            recs = [json.loads(l) for l in open(glob.glob(os.path.join(tmp, '*.journal.jsonl'))[0])]
            got = {bool(r.get('cost_unreported_r28')) for r in recs if r.get('j') == 'recv'}
            assert got == {flagged}, (exec_prof['slug'], meta)


# ------------------------------------------------------------------------------------ K13: the robustness entry point
V12 = json.load(open(os.path.join(S.ROOT, 'config', 'experiment1_v12.json')))


class _V12Robustness:
    """The draft v12 configuration's temperature-zero robustness cells (LS-B-t0, LT-B-t0, LL-B-t0: llm_cells, their seed
    blocks and seed_blocks.temperature_zero), declared in memory for the test's duration (v11 declares only LS-B-t0), with
    `runs` runs per cell. The configuration file itself, and so the code identity, is unchanged."""
    def __init__(self, runs=1):
        self.runs = runs

    def __enter__(self):
        sb = S.CFG['seed_blocks']
        self.saved = (json.loads(json.dumps(S.CFG['llm_cells'])), json.loads(json.dumps(sb)))
        for c in R.T0_CELLS:
            S.CFG['llm_cells'][c] = dict(V12['llm_cells'][c])
            sb['extensions'][c] = V12['seed_blocks']['extensions'][c]
        sb['temperature_zero'] = dict(V12['seed_blocks']['temperature_zero'], runs=self.runs)
        sb['extensions']['runs'] = self.runs
        return self

    def __exit__(self, *exc):
        cells, sb = self.saved
        S.CFG['llm_cells'].clear(); S.CFG['llm_cells'].update(cells)
        S.CFG['seed_blocks'].clear(); S.CFG['seed_blocks'].update(sb)


T0 = dict(PROFILE, temperature=0.0)


def _failing(t):
    return 'no choice'


def test_k13_robustness_needs_a_passed_temperature_zero_screen_and_runs_all_three_cells():
    """R34: run_robustness runs a model's LS-B-t0, LT-B-t0 and LL-B-t0 (phase 'robustness', the temperature-zero
    profile, the declared seeds) only after its passed temperature-zero screen (and its core screen); without one, or
    with a failed one, it is refused before any run. A cell the configuration does not declare is refused. The
    completeness check reports each cell's completed runs."""
    with tempfile.TemporaryDirectory() as tmp:
        try:
            run_robustness(PROFILE, tmp, cells=('LT-B-t0',), offline_factory=factory(MiddleBackend(), T0))
            raise AssertionError('v11 declares no LT-B-t0, yet it ran')
        except R.PreconditionMissing:
            pass
        with _V12Robustness():
            run_screen_for_model(PROFILE, tmp, offline_client=Fixed(_middle))
            assert R.robustness_complete(tmp, PROFILE, fixture=True)['status'] == 'T=0 screen not run'
            for screen in (None, Fixed(_failing, profile=T0)):
                if screen is not None:
                    res = run_screen_for_model(PROFILE, tmp, offline_client=screen, condition='t0')
                    assert not res['passed']
                try:
                    run_robustness(PROFILE, tmp, offline_factory=factory(MiddleBackend(), T0))
                    raise AssertionError('the robustness cells ran without a passed temperature-zero screen')
                except R.PreconditionMissing:
                    assert not glob.glob(os.path.join(tmp, '*.journal.jsonl'))
            with R.Coordinator(tmp, PROFILE) as co:             # a screen is made once per cohort: screen again in a new one
                co.new_cohort('test: screen both conditions again')
            run_screen_for_model(PROFILE, tmp, offline_client=Fixed(_middle))
            run_screen_for_model(PROFILE, tmp, offline_client=Fixed(_middle, profile=T0), condition='t0')
            rc = R.robustness_complete(tmp, PROFILE, fixture=True)
            assert rc['status'] == 'incomplete' and rc['t0_screen']['passed'] and rc['required_runs'] == 1
            assert {c: v['completed'] for c, v in rc['cells'].items()} == {c: 0 for c in R.T0_CELLS}
            out = run_robustness(PROFILE, tmp, cells=('LS-B-t0',), offline_factory=factory(MiddleBackend(), T0))
            assert out == {'LS-B-t0': dict(status='complete', runs=1)}
            rc = R.robustness_complete(tmp, PROFILE, fixture=True)
            assert rc['status'] == 'incomplete' and rc['cells']['LS-B-t0']['complete'] and not rc['cells']['LL-B-t0']['complete']
            out = run_robustness(PROFILE, tmp, offline_factory=factory(MiddleBackend(), T0))
            assert sorted(out) == sorted(R.T0_CELLS) and all(v['status'] == 'complete' for v in out.values())
            rows = {(r['cell'], r['phase'], r['seed']): r for r in R.collect_results(tmp)}
            assert set(rows) == {(c, 'robustness', V12['seed_blocks']['extensions'][c]) for c in R.T0_CELLS}
            assert all(r['model'] == T0 and r['fixture'] and r['cohort'] == 2 for r in rows.values())
            assert {r['world'] for r in rows.values()} == {'symmetric', 'steep', 'lopsided'}
            rc = R.robustness_complete(tmp, PROFILE, fixture=True)
            assert rc['status'] == 'complete' and rc['complete'] is True
            assert R.load_state(tmp)['parallel_runs'][-1]['phase'] == 'robustness'
            assert R.robustness_complete(tmp, PROFILE)['status'] == 'T=0 screen not run'   # production: none made
            try:
                run_robustness(PROFILE, tmp, cells=('LS-B-cap',), offline_factory=factory(MiddleBackend(), T0))
                raise AssertionError('an extension ran as a robustness cell')
            except ValueError:
                pass


def test_k13_extensions_run_after_a_failed_temperature_zero_screen():
    """R34: the optional extensions (LS-B-cap, LL-B-cap, LL-A; no temperature-zero cell) need only the core screen: a
    failed temperature-zero screen does not block them. The completeness check then reports "not checked at T=0" with
    the temperature-zero screen's count (R31), and the plan reserves nothing for the temperature-zero cells."""
    assert R.EXTENSION_CELLS == ('LS-B-cap', 'LL-B-cap', 'LL-A') and not set(R.EXTENSION_CELLS) & set(R.T0_CELLS)
    with tempfile.TemporaryDirectory() as tmp, _V12Robustness():
        run_screen_for_model(PROFILE, tmp, offline_client=Fixed(_middle))
        res = run_screen_for_model(PROFILE, tmp, offline_client=Fixed(_failing, profile=T0), condition='t0')
        assert not res['passed'] and res['unusable'] > res['cutoff']
        out = run_extensions(PROFILE, tmp, offline_factory=factory(MiddleBackend()))
        assert sorted(out) == sorted(R.EXTENSION_CELLS) and all(v['status'] == 'complete' for v in out.values())
        assert {r['phase'] for r in R.collect_results(tmp)} == {'extension'}
        rc = R.robustness_complete(tmp, PROFILE, fixture=True)
        assert rc['status'] == 'not checked at T=0' and rc['complete'] is None and rc['cells'] == {}
        assert rc['t0_screen']['unusable'] == res['unusable'] and str(res['unusable']) in rc['reason']
        assert R.plan_reserve_usd(tmp, PROFILE, {'LS-B': 1.0, 'LT-B': 1.0, 'LL-B': 1.0}, 5.0, fixture=True) == 5.0
        try:
            run_extensions(PROFILE, tmp, cells=('LS-B-t0',), offline_factory=factory(MiddleBackend(), T0))
            raise AssertionError('a temperature-zero cell ran as an extension')
        except ValueError:
            pass


def test_k13_the_decisions_only_model_has_no_robustness_cells():
    """R34, R32: Jev has no temperature-zero variant: run_robustness refuses it with "no T=0 variant", before any run,
    and the completeness check says so (not the failed-screen wording)."""
    with tempfile.TemporaryDirectory() as tmp, _V12Robustness():
        try:
            run_robustness(JEV, tmp, offline_factory=factory(MiddleBackend(), JEV))
            raise AssertionError('Jev ran robustness cells')
        except R.NoTemperatureZeroVariant as e:
            assert 'no T=0 variant' in str(e) and isinstance(e, R.NonConforming)
        assert R.recorded_usage(tmp)[0] == 0 and not glob.glob(os.path.join(tmp, '*.jsonl'))
        rc = R.robustness_complete(tmp, JEV)
        assert rc['status'] == 'no T=0 variant' and rc['complete'] is None


def _approvable_plan(tmp, Z, budget):
    """A fixture plan made from this cohort's (fixture) pilot results, with `budget`, frozen to a file."""
    frozen = R.canonical(PROFILE); cites = []
    for c in S.CFG['core_cells']:
        for s in R.pilot_seeds(c):
            m = R.manifest(frozen, c, 'pilot', s); t = hashlib.sha256(f'{c}{s}'.encode()).hexdigest()
            R._write_atomic(os.path.join(tmp, R._key(m) + '.result.json'), dict(m, cohort=1, fixture=True, trace_sha=t))
            cites.append([c, s, t])
    p = dict(version='plan v5', model=frozen, periods=S.CFG['periods_per_run'], cohort=1,
             cells={c: dict(n=60, seeds=Z.confirmatory_seeds(c, 60)) for c in Z.CORE},
             pilot_seeds={c: Z.pilot_seeds(c) for c in Z.CORE},
             comparator=dict(block=S.CFG['seed_blocks']['comparator_final'], runs_per_cell=S.CFG['comparator_runs_per_cell']),
             reserved_blocks=[S.CFG['seed_blocks']['development'], S.CFG['seed_blocks']['zip_training']],
             analysis_code=Z.analysis_code_hash(), simulation_code=R.code_sha(), max_calls_per_run=3600,
             identities=dict(pilot=cites), budget=budget)
    p['plan_sha'] = Z.plan_digest(p)
    path = os.path.join(tmp, f'plan_{len(glob.glob(os.path.join(tmp, "plan_*.json")))}.json'); json.dump(p, open(path, 'w'))
    return path


def _freeze_marker():
    """The tests' own analysis freeze (as test_a_plan_is_approved_only_for_its_cohort_s_pilot); returns (Z, restore)."""
    sys.path.insert(0, os.path.join(S.ROOT, 'analysis'))
    import analyze as Z
    marker = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False)
    json.dump({'analysis_code': Z.analysis_code_hash()}, marker); marker.close()
    saved = Z.FREEZE_MARKER; Z.FREEZE_MARKER = marker.name

    def restore():
        Z.FREEZE_MARKER = saved; os.remove(marker.name)
    return Z, restore


def test_k13_the_plan_reserves_the_temperature_zero_cells_when_their_screen_passed():
    """R34, R31 (merge review #2): once the model's temperature-zero screen passed, approve_plan needs the diagnostics'
    own share (diagnostics_share_usd) and refuses a plan whose budget.diagnostics_usd does not cover it plus the
    temperature-zero reserve: the REMAINING runs of the robustness cells the active configuration declares (v11:
    LS-B-t0; v12: all three), each at the pilot's cost per run of the same world's core cell times T0_COST_MARGIN.
    plan_reserve_usd gives the reserve to plan with; the approval records both parts and the screen's outcome. Before
    that screen passed, no such reserve is required."""
    Z, restore = _freeze_marker()
    cpr = {'LS-B': 0.01, 'LT-B': 0.02, 'LL-B': 0.04, 'LS-A': 0.01, 'LS-U': 0.01}
    M = R.T0_COST_MARGIN
    want = 60 * (0.01 + 0.02 + 0.04) * M                          # v12 (active since the re-pin): all three cells
    try:
        assert R.robustness_cells() == R.T0_CELLS and R.robustness_runs() == 60 and M == 1.25
        assert abs(R.robustness_reserve_usd(cpr) - want) < 1e-9
        assert abs(R.robustness_reserve_usd(cpr, done={'LS-B-t0': 20}) - (want - 20 * 0.01 * M)) < 1e-9   # no double count
        assert abs(R.robustness_reserve_usd(cpr, done={'LS-B-t0': 60}) - 60 * (0.02 + 0.04) * M) < 1e-9
        assert R.robustness_reserve_usd(cpr, done={c: 60 for c in R.T0_CELLS}) == 0
        with _V12Robustness(runs=60):
            assert abs(R.robustness_reserve_usd(cpr) - want) < 1e-9
        with tempfile.TemporaryDirectory() as tmp:
            run_screen_for_model(PROFILE, tmp, offline_client=Fixed(_middle))
            assert R.plan_reserve_usd(tmp, PROFILE, cpr, 2.0, fixture=True) == 2.0          # no t0 screen yet
            R.approve_plan(tmp, PROFILE, _approvable_plan(tmp, Z, dict(cost_per_run=cpr, diagnostics_usd=2.0)), 'no t0')
            ap = R.load_state(tmp)['approved_plan']
            assert ap['robustness_reserve_usd'] is None and ap['t0_screen_outcome'] is None
            run_screen_for_model(PROFILE, tmp, offline_client=Fixed(_middle, profile=T0), condition='t0')
            reserve = R.plan_reserve_usd(tmp, PROFILE, cpr, 2.0, fixture=True)
            assert abs(reserve - (2.0 + want)) < 1e-9
            for bad in (dict(cost_per_run=cpr, diagnostics_usd=2.0), dict(cost_per_run=cpr, diagnostics_usd=want),
                        dict(cost_per_run=cpr, diagnostics_usd=reserve - 0.01)):
                try:
                    R.approve_plan(tmp, PROFILE, _approvable_plan(tmp, Z, bad), 'test', diagnostics_share_usd=2.0)
                    raise AssertionError('a plan without the temperature-zero reserve and the diagnostics share was approved')
                except R.IdentityConflict:
                    pass
            for share, budget in ((None, dict(cost_per_run=cpr, diagnostics_usd=reserve)),
                                  (2.0, dict(cost_per_run=None, diagnostics_usd=reserve))):
                try:
                    R.approve_plan(tmp, PROFILE, _approvable_plan(tmp, Z, budget), 'test', diagnostics_share_usd=share)
                    raise AssertionError('a plan was approved without the diagnostics share or the pilot cost per run')
                except R.PreconditionMissing:
                    pass
            R.approve_plan(tmp, PROFILE, _approvable_plan(tmp, Z, dict(cost_per_run=cpr, diagnostics_usd=reserve)),
                           'reserve', diagnostics_share_usd=2.0)
            ap = R.load_state(tmp)['approved_plan']
            assert abs(ap['robustness_reserve_usd'] - want) < 1e-9 and ap['diagnostics_share_usd'] == 2.0
            assert ap['t0_screen_outcome'] == 'passed'
    finally:
        restore()


class _DownT0(Down):
    """A temperature-zero client whose every attempt fails in the infrastructure (the screen stops with its record)."""
    def __init__(self):
        super().__init__(); self.profile = dict(T0)


def test_k13_an_infrastructure_stopped_t0_screen_needs_a_resolution_before_the_plan():
    """Merge review #1: a temperature-zero screen stopped by persistent infrastructure failures keeps its record but has
    no result. The core plan is then refused with a clear message until an operator resolution (close_t0_screen, with
    its reason) records the outcome "not completed"; then it is approved with no temperature-zero reserve, the robustness
    cells are refused, the completeness check reports "not checked at T=0" with the reason, and the closed screen cannot
    be resumed in this cohort."""
    Z, restore = _freeze_marker()
    cpr = {'LS-B': 0.01, 'LT-B': 0.02, 'LL-B': 0.04, 'LS-A': 0.01, 'LS-U': 0.01}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            run_screen_for_model(PROFILE, tmp, offline_client=Fixed(_middle))
            try:
                run_screen_for_model(PROFILE, tmp, offline_client=_DownT0(), condition='t0')
                raise AssertionError('the infrastructure-stopped screen finished')
            except SC.ScreenHalted:
                pass
            assert os.path.exists(R.screen_path(tmp, 1, 't0')) and not os.path.exists(R.screen_result_path(tmp, 't0'))
            oc = R.t0_screen_outcome(tmp, PROFILE, fixture=True)
            assert oc['outcome'] is None and oc['started']
            plan = _approvable_plan(tmp, Z, dict(cost_per_run=cpr, diagnostics_usd=2.0))
            try:
                R.approve_plan(tmp, PROFILE, plan, 'test')
                raise AssertionError('the plan was approved with a T=0 screen of no recorded outcome')
            except R.PreconditionMissing as e:
                assert 'no recorded outcome' in str(e) and 'close_t0_screen' in str(e)
            for why in ('', '   '):
                try:
                    R.close_t0_screen(tmp, PROFILE, why, fixture=True)
                    raise AssertionError('a resolution without a reason was recorded')
                except ValueError:
                    pass
            c = R.close_t0_screen(tmp, PROFILE, 'test: the endpoint failed for two days', fixture=True)
            assert c['cohort'] == 1 and c['record_sha'] and R.load_state(tmp)['amendments'][-1]['field'] == 't0_screen'
            assert R.t0_screen_outcome(tmp, PROFILE, fixture=True)['outcome'] == 'not completed'
            assert R.plan_reserve_usd(tmp, PROFILE, cpr, 2.0, fixture=True) == 2.0
            R.approve_plan(tmp, PROFILE, plan, 'core plan, T=0 not completed')
            ap = R.load_state(tmp)['approved_plan']
            assert ap['robustness_reserve_usd'] is None and ap['t0_screen_outcome'] == 'not completed'
            rc = R.robustness_complete(tmp, PROFILE, fixture=True)
            assert rc['status'] == 'not checked at T=0' and 'two days' in rc['reason']
            try:
                run_robustness(PROFILE, tmp, offline_factory=factory(MiddleBackend(), T0))
                raise AssertionError('the robustness cells ran after a closed T=0 screen')
            except R.PreconditionMissing:
                pass
            try:
                run_screen_for_model(PROFILE, tmp, offline_client=Fixed(_middle, profile=T0), condition='t0')
                raise AssertionError('a closed T=0 screen was resumed')
            except R.PreconditionMissing:
                pass
            with R.Coordinator(tmp, PROFILE) as co:
                co.new_cohort('test: a new cohort withdraws the closure')
            assert R.t0_screen_outcome(tmp, PROFILE, fixture=True)['outcome'] is None
    finally:
        restore()


def test_k13_one_definition_of_the_robustness_cells_in_production_and_analysis():
    """Merge review #3: the production layer (llm_runner.robustness_spec) and the analysis (analyze._robustness_spec)
    derive the same robustness cells and runs from the configuration, under v11 (LS-B-t0, from the temperature-0
    extension cells) and v12 (seed_blocks.temperature_zero). Since the re-pin to harness-a12-v2, v12 is the active
    configuration, so the analysis's module constants are its three cells."""
    sys.path.insert(0, os.path.join(S.ROOT, 'analysis'))
    import analyze as Z
    v11 = json.load(open(os.path.join(S.ROOT, 'config', 'experiment1_v11.json')))
    for cfg in (v11, V12, S.CFG):
        assert R.robustness_spec(cfg) == Z._robustness_spec(cfg)
    assert R.robustness_spec(v11) == (('LS-B-t0',), 60)
    assert R.robustness_spec(S.CFG) == R.robustness_spec(V12) == (R.T0_CELLS, 60) == (Z.ROBUSTNESS, Z.ROBUSTNESS_RUNS)
    assert not set(Z.EXTENSIONS) & set(Z.ROBUSTNESS) and set(Z.EXTENSIONS) == set(R.EXTENSION_CELLS)
    with _V12Robustness(runs=60):
        assert R.robustness_spec() == R.robustness_spec(V12) and R.robustness_cells() == R.T0_CELLS


@_keyless
def test_k13_production_style_robustness_cells_need_the_t0_manifest_entry_and_session():
    """R34 in production (offline, production-style factories): every robustness cell of v12 runs only under the t0
    session the conformance gate admitted from the manifest's t0 entry: a core session does not admit it, nor does the
    core profile; with the t0 session all three cells run, phase 'robustness', and every receipt carries the t0 entry's
    params_digest."""
    MP = _manifest_profiles()
    llama, llama_t0 = MP[('llama-3.1-8b', 'core')], MP[('llama-3.1-8b', 't0')]
    calls = []
    with _StandardKeys(), _V12Robustness(), tempfile.TemporaryDirectory() as tmp:
        spec_core, spec_t0 = R.conformance_gate(llama, 'core'), R.conformance_gate(llama_t0, 't0')
        assert R.profile_for_condition(llama, 't0') == llama_t0 and spec_t0['params_digest'] != spec_core['params_digest']
        tasks = [(c, 'robustness', s) for c in R.T0_CELLS for s in R.robustness_seeds(c)]
        with R.Coordinator(tmp, llama) as co:
            co.expect_sessions({'core': (spec_core, llama)})
            for prof in (llama_t0, llama):
                try:
                    co.run(prof, tasks[:1], _production_style(prof, calls), periods=1)
                    raise AssertionError('a robustness cell ran without its t0 session')
                except (R.NonConforming, R.IdentityConflict):
                    pass
            assert calls == [] and R.recorded_usage(tmp)[0] == 0
            co.expect_sessions({'t0': (spec_t0, llama_t0)})
            sts = co.run(llama_t0, tasks, _production_style(llama_t0, calls), periods=1)
        assert [x['status'] for x in sts] == ['complete'] * 3 and calls
        rows = R.collect_results(tmp)
        assert {(r['cell'], r['phase']) for r in rows} == {(c, 'robustness') for c in R.T0_CELLS}
        assert all(r['model'] == llama_t0 and r['fixture'] is False for r in rows)
        for r in rows:
            assert set(R._receipt_digests(os.path.join(tmp, r['journal']))) == {spec_t0['params_digest']}


def test_k13_every_manifest_profile_passes_the_v12_required_and_declared_keys():
    """v12 compatibility: every profile of the uniformity manifest (both conditions; haiku's core profile states
    temperature null) and the decisions-only profile pass Kevin's required-key and declared-key check (ac_sim.resolve_arm)
    and the production layer's declared-key check (backend_for) under the draft v12 configuration's llm block. v13: the
    harness-a12-v3 manifest has 20 entries (10 models, core and t0) and Jev makes 21; v13 declares v12's keys exactly. v14:
    the harness-a12-v4 manifest is v3's, byte for byte, and v14 declares the same keys. v15: the harness-a12-v5 manifest
    keeps its 20 entries (qwen's annotated excluded; gemma and llama at new endpoints), and v15 declares the same keys."""
    keys = ('profile_keys', 'optional_profile_keys')
    saved = {k: list(S.CFG['llm'][k]) for k in keys}
    for k in keys:
        S.CFG['llm'][k][:] = V12['llm'][k]
    try:
        assert all(saved[k] == V12['llm'][k] for k in keys)                       # v13 and v14 declare v12's profile keys
        assert 'temperature' in V12['llm']['profile_keys']
        profiles = list(_manifest_profiles().items()) + [(('jev-1.13', 'core'), JEV)]
        assert len(profiles) == 21                          # v13, v14: the manifest's 20 entries and Jev
        for (model, cond), prof in profiles:
            for arm in ('LLM-B', 'LLM-A', 'LLM-B-U'):
                S.resolve_arm(S.llm_arm(arm, prof))
            R.backend_for(prof)
        haiku = _manifest_profiles()[('claude-haiku-4.5', 'core')]
        assert 'temperature' in haiku and haiku['temperature'] is None
        assert 'temperature' not in R.backend_for(haiku).effective_settings()['request']   # the request is unchanged
        try:
            S.resolve_arm(S.llm_arm('LLM-B', {k: v for k, v in haiku.items() if k != 'temperature'}))
            raise AssertionError('a profile without temperature passed the v12 required keys')
        except ValueError:
            pass
    finally:
        for k in keys:
            S.CFG['llm'][k][:] = saved[k]


def test_v13_marked_fixture_runs_are_reasoning_checked():
    """v13 (AC-G1 item 5; the harness-a12-v3 re-pin, step 8): the fixture drivers mark each fixture cohort at its start,
    so the per-call reasoning check judges its scripted chat replies. Replies carrying the v3 fields with no reasoning
    run to completion; a reply that shows reasoning stops the run at that request (ReasoningBreach), halts the directory
    with the reasoning-breach kind, and the directory refuses further work; the same scripted model in an unmarked cohort
    (R called directly) is not judged."""
    class Thinking:
        """Scripted chat replies carrying the v3 fields; the third shows reasoning."""
        def __init__(self):
            self.calls = 0

        def answer(self, prompt):
            self.calls += 1
            return Reply(str(n_options(prompt) // 2), fx({'reasoning_present': self.calls == 3}))
    with tempfile.TemporaryDirectory() as tmp:
        st = run_cell(PROFILE, 'LS-B', 'pilot', [1], factory(MiddleBackend()), tmp, periods=1)
        state = R.load_state(tmp)
        assert st['status'] == 'complete' and not state.get('halt')
        assert state['fixture_contract']['harness_contract'] == MARK == DC.HARNESS_CONTRACT
    with tempfile.TemporaryDirectory() as tmp:
        be = Thinking()
        try:
            run_cell(PROFILE, 'LS-B', 'pilot', [1], lambda: DC.MediatedClient(be, PROFILE), tmp, periods=1)
            raise AssertionError('a reply showing reasoning passed in a marked fixture cohort')
        except R.ReasoningBreach as exc:
            assert 'request 3' in str(exc)
        assert be.calls == 3 and R.load_state(tmp)['halt']['kind'] == 'reasoning-breach'
        try:
            run_cell(PROFILE, 'LS-B', 'pilot', [2], factory(MiddleBackend()), tmp, periods=1)
            raise AssertionError('a directory halted by a reasoning breach accepted work')
        except R.Halted:
            pass
    with tempfile.TemporaryDirectory() as tmp:
        be = Thinking()
        st = R.run_cell(PROFILE, 'LS-B', 'pilot', [1], lambda: DC.MediatedClient(be, PROFILE), tmp, periods=1)
        assert st['status'] == 'complete' and be.calls > 3 and R.load_state(tmp).get('fixture_contract') is None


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
