#!/usr/bin/env python3
"""Round-7 witnesses, reproduced on our own code (no reviewer code is run). Usage: python3 repro.py OUT.json.
Runs on v10 (before the repairs) and v11 (after); where v11 changed an interface (the entry points' checks under the
directory lock, the validating transport, the analysis's directory state) the witness takes the v11 path. Offline only: no key is set, so a production client's calls fail
inside the transport before any network use."""
import os, sys, json, tempfile, re, copy, math, glob, inspect, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'sim')); sys.path.insert(0, os.path.join(ROOT, 'analysis'))
os.environ.pop('OPENROUTER_API_KEY', None)
import ac_sim as S
import llm_runner as R
import calllog as CL
import service as SV
from test_ac_sim import n_options
OUT = {}
V11 = hasattr(R, '_state_checks')                            # the v11 entry points check under the directory lock
LLAMA = 'meta-llama/llama-3.1-8b-instruct'
CHAT = {'provider': 'deepinfra/fp8', 'slug': LLAMA, 'temperature': 1.0, 'max_tokens': 8}
JEV = {'provider': 'typesafe', 'slug': 'typesafe/jev-1.13', 'temperature': None, 'max_tokens': None,
       'jev_instruction': S.CFG['llm']['jev_instruction']}
PROF = {'provider': 'scripted', 'slug': 'm', 'temperature': 1.0, 'max_tokens': 8}
PRICING = {'input_usd_per_mtok': 1.0, 'output_usd_per_mtok': 5.0, 'max_output_tokens': 8, 'overhead_tokens': 64,
           'input_copies': 1}


def w(name, fn):
    try:
        OUT[name] = fn()
    except Exception as exc:                                  # noqa: BLE001
        OUT[name] = {'raised': type(exc).__name__, 'message': str(exc)[:300]}


class Scripted:
    def __init__(self, profile, meta=None, reply=None):
        self.profile = dict(profile); self.meta = meta; self.reply = reply; self.n = 0

    def ask(self, aid, oid, ps, text):
        self.n += 1
        m = self.meta(self.n) if callable(self.meta) else (dict(self.meta) if isinstance(self.meta, dict) else self.meta)
        return S._Ok(self.reply(text) if self.reply else str(n_options(text) // 2), meta=m)


def injected(profile, meta=None):
    return lambda: Scripted(profile, meta)


def r71_injected_resume():
    with tempfile.TemporaryDirectory() as tmp:
        st = R.run_cell(CHAT, 'LS-B', 'pilot', [1], R.client_for(CHAT), tmp, periods=1)   # production; no key: halts
        try:
            st2 = R.run_cell(CHAT, 'LS-B', 'pilot', [1], injected(CHAT, {'provider': 'DeepInfra', 'model': LLAMA}), tmp,
                             periods=1)
        except Exception as exc:                              # noqa: BLE001
            return {'first': st.get('status'), 'resume_refused': type(exc).__name__, 'message': str(exc)[:200]}
        rows = R.collect_results(tmp)
        return {'first': st.get('status'), 'resumed': st2.get('status'),
                'published_fixture': rows[0]['fixture'] if rows else None}


def r72_live_handle():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'X.calllog.jsonl'); hdr = dict(kind='witness', model=PROF)
        with R.Coordinator(tmp, PROF) as co:
            log = CL.CallLog(path, hdr, gate=co)
            client = Scripted(PROF, meta=lambda n: {'provider': 'P', 'model': 'v1' if n == 1 else 'v2'})
            log.ask(client, 'i1', hashlib.sha256(b'a').hexdigest(), 'a')
            co.state['halt'] = {'reason': 'witness'}; co._save()
            co.resolve_halt('witness resolution')
            try:
                r2, _ = log.ask(client, 'i2', hashlib.sha256(b'b').hexdigest(), 'b')
            except Exception as exc:                          # noqa: BLE001
                return {'old_handle_refused': type(exc).__name__}
            log.close()
            return {'old_handle_new_call_reply': r2, 'cohort': co.state['cohort'], 'served_by_now': co.state['served_by'],
                    'receipts_in_archived_file': sum(1 for l in open(os.path.join(tmp, 'cohort1', 'X.calllog.jsonl'))
                                                     if '"j":"recv"' in l)}


def r72_check_then_lock():
    with tempfile.TemporaryDirectory() as tmp:
        new = 'offline_client' in inspect.signature(R.run_screen_for_model).parameters
        R.run_screen_for_model(PROF, tmp, offline_client=Scripted(PROF))
        orig_ri = R.run_interleaved; orig_co = R.Coordinator

        def resolve_first():
            with orig_co(tmp, PROF) as co:
                co.state['halt'] = {'reason': 'witness'}; co._save(); co.resolve_halt('race witness')
        hit = {'done': False}

        def wrapped(*a, **k):
            if not hit['done']:
                hit['done'] = True; resolve_first()
            return orig_ri(*a, **k)
        if V11:                                               # the resolution is attempted after the checks, under the lock
            orig_rt = R._run_tasks
            attempt = {}

            def wrapped_rt(*a, **k):
                try:
                    resolve_first(); attempt['resolution'] = 'happened'
                except Exception as exc:                      # noqa: BLE001
                    attempt['resolution'] = f'refused: {type(exc).__name__}'
                return orig_rt(*a, **k)
            R._run_tasks = wrapped_rt
            try:
                st = R.run_pilot(PROF, tmp, offline_factory=injected(PROF), max_calls_per_run=3)
            finally:
                R._run_tasks = orig_rt
            return {'resolution_during_pilot': attempt.get('resolution'), 'pilot_status': st.get('status'),
                    'cohort_after': R.load_state(tmp)['cohort']}
        R.run_interleaved = wrapped
        try:
            try:
                R.run_pilot(PROF, tmp, offline_factory=injected(PROF), max_calls_per_run=3)
            except Exception as exc:                          # noqa: BLE001
                return {'refused': type(exc).__name__, 'message': str(exc)[:200], 'resolution_happened': hit['done']}
        finally:
            R.run_interleaved = orig_ri
        return {'pilot_ran_in_cohort': R.load_state(tmp)['cohort'], 'requests_in_new_cohort': R.recorded_usage(tmp)[0]
                - 240, 'screen_passed_now': R.screen_passed(tmp, PROF, fixture=True)}


def r73_no_allocation():
    if V11:
        out = {}
        with tempfile.TemporaryDirectory() as tmp:
            try:
                R.run_screen_for_model(CHAT, tmp)
                out['production_screen_without_allocation'] = {'calls': R.recorded_usage(tmp)[0]}
            except Exception as exc:                          # noqa: BLE001
                out['production_screen_without_allocation'] = {'refused': type(exc).__name__, 'calls': R.recorded_usage(tmp)[0]}
        with tempfile.TemporaryDirectory() as tmp:
            for bad in (0.0, float('nan'), float('inf'), -1.0, True):
                try:
                    R.Coordinator(tmp, PROF, allocation_usd=bad, pricing=PRICING).close()
                    out[f'allocation {bad!r}'] = 'accepted'
                except Exception as exc:                      # noqa: BLE001
                    out[f'allocation {bad!r}'] = f'refused: {type(exc).__name__}'
        return out
    with tempfile.TemporaryDirectory() as tmp:
        R.run_screen_for_model(PROF, tmp, offline_client=Scripted(PROF, meta={'cost': 1e-5}), pricing=PRICING)
        return {'screen_without_allocation_calls': R.recorded_usage(tmp)[0], 'recorded_usd': R.recorded_usage(tmp)[1],
                'production_requires_allocation': 'allocation' in inspect.getsource(R.run_screen_for_model).split('ident =')[1][:400]}


def r73_nan_price():
    from augment.backends import openrouter as OR
    orig = OR.load_snapshot
    snap = {'data': {'id': LLAMA, 'endpoints': [{'tag': 'deepinfra/fp8', 'supported_parameters': ['max_tokens', 'temperature'],
            'pricing': {'prompt': 'NaN', 'completion': '0.00000005'}}]}}
    OR.load_snapshot = lambda slug, directory=None: snap
    try:
        try:
            p = R.pricing_for(CHAT)
            out = {'pricing_accepted': {k: (str(v) if isinstance(v, float) and math.isnan(v) else v) for k, v in p.items()}}
        except Exception as exc:                              # noqa: BLE001
            out = {'pricing_refused': type(exc).__name__, 'message': str(exc)[:160]}
        snap['data']['endpoints'][0]['pricing'] = {}
        try:
            out['missing_prices'] = R.pricing_for(CHAT)
        except Exception as exc:                              # noqa: BLE001
            out['missing_prices_refused'] = type(exc).__name__
    finally:
        OR.load_snapshot = orig
    bad = dict(PRICING, input_usd_per_mtok=float('nan'))
    with tempfile.TemporaryDirectory() as tmp:
        try:
            R.run_cell(PROF, 'LS-B', 'pilot', [1], injected(PROF, {'cost': 1e-5}), tmp, periods=1, allocation_usd=1e-4,
                       pricing=bad)
            out['nan_recipe_run'] = {'calls': R.recorded_usage(tmp)[0], 'allocation': 1e-4}
        except Exception as exc:                              # noqa: BLE001
            out['nan_recipe_refused'] = type(exc).__name__
    return out


def r74_plan_cohort_and_pilot():
    import test_analysis as TA
    import planner as PL
    rows = []
    for c in PL.CORE:
        for i, s in enumerate(PL.pilot_seeds(c)):
            r = TA._row(c, 'pilot', s, TA.m(0.95, 1.5))
            r['cohort'] = 1 + (i % 2); r['served_by'] = [['host-a', 'v1' if i % 2 else 'v2']]
            rows.append(r)
    try:
        PL.validate_pilot(rows, TA.PROFILE, TA.SIM)
        return {'mixed_cohort_and_version_pilot_accepted': True}
    except Exception as exc:                                  # noqa: BLE001
        return {'refused': type(exc).__name__, 'message': str(exc)[:200]}


def r75_ledger():
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        R.run_cell(PROF, 'LS-B', 'pilot', [1], injected(PROF, {'prompt_tokens': 100, 'completion_tokens': 2}), tmp, periods=1,
                   allocation_usd=5.0, pricing=PRICING)
        jp = glob.glob(os.path.join(tmp, '*.journal.jsonl'))[0]
        lines = open(jp).read().splitlines()
        for i, l in enumerate(lines):
            r = json.loads(l)
            if r.get('j') == 'recv' and 'cost' in r:
                del r['cost']; lines[i] = json.dumps(r, sort_keys=True, separators=(',', ':')); break
        open(jp, 'w').write('\n'.join(lines) + '\n')
        try:
            with R.Coordinator(tmp, PROF) as co:
                out['cost_deleted'] = {'accepted': True}
        except Exception as exc:                              # noqa: BLE001
            out['cost_deleted'] = {'refused': type(exc).__name__}
    with tempfile.TemporaryDirectory() as tmp:
        R.run_cell(PROF, 'LS-B', 'pilot', [1], injected(PROF, {'prompt_tokens': 100, 'completion_tokens': 2}), tmp, periods=1,
                   allocation_usd=5.0, pricing=PRICING)
        low = dict(PRICING, input_usd_per_mtok=0.5, output_usd_per_mtok=2.5)
        with R.Coordinator(tmp, PROF, pricing=low, amend_reason='witness: a later price reduction') as co:
            pass
        jp = glob.glob(os.path.join(tmp, '*.journal.jsonl'))[0]
        lines = open(jp).read().splitlines()
        for i, l in enumerate(lines):
            r = json.loads(l)
            if r.get('j') == 'recv' and r.get('cost_source') == 'tokens':
                r['cost'] = (100 * 0.5 + 2 * 2.5) / 1e6; lines[i] = json.dumps(r, sort_keys=True, separators=(',', ':')); break
        open(jp, 'w').write('\n'.join(lines) + '\n')
        try:
            with R.Coordinator(tmp, PROF) as co:
                out['old_receipt_at_later_price'] = {'accepted': True}
        except Exception as exc:                              # noqa: BLE001
            out['old_receipt_at_later_price'] = {'refused': type(exc).__name__}
    with tempfile.TemporaryDirectory() as tmp:
        ident = R.execution_identity(CHAT)
        with R.Coordinator(tmp, CHAT, allocation_usd=5.0, pricing=ident['pricing']) as co:
            co.record_execution(ident)
        zero = dict(ident['pricing'], input_usd_per_mtok=0.0, output_usd_per_mtok=0.0)
        with R.Coordinator(tmp, CHAT, pricing=zero, amend_reason='witness: zero rates') as co:
            pass
        try:
            if V11:
                with R.Coordinator(tmp, CHAT) as co:
                    R._state_checks(co, R.execution_identity(CHAT))
            else:
                R._production_checks(CHAT, tmp, False)
            out['gate_pricing_differs_from_execution'] = {'production_check_passed': True}
        except Exception as exc:                              # noqa: BLE001
            out['gate_pricing_differs_from_execution'] = {'refused': type(exc).__name__, 'message': str(exc)[:160]}
    return out


def r76_screen_projection():
    with tempfile.TemporaryDirectory() as tmp:
        R.run_screen_for_model(PROF, tmp, offline_client=Scripted(PROF, reply=lambda t: 'no idea'))
        res = json.load(open(os.path.join(tmp, 'SCREEN_RESULT.json')))
        before = R.screen_passed(tmp, PROF, fixture=True)
        res['passed'] = True; res['panel'] = '0' * 64
        json.dump(res, open(os.path.join(tmp, 'SCREEN_RESULT.json'), 'w'))
        return {'failed_screen_passed_before_edit': before, 'after_editing_result_only': R.screen_passed(tmp, PROF, fixture=True)}


def r77_identity_validity():
    out = {}
    jevp = dict(PROF, jev_instruction=S.CFG['llm']['jev_instruction'])
    for label, meta in (('blank_strings', {'provider': '', 'model': ''}), ('unexpected_first_pair', {'provider': 'another-service', 'model': 'another-model'})):
        with tempfile.TemporaryDirectory() as tmp:
            prof = jevp
            if V11 and label == 'unexpected_first_pair':      # the expected service comes from the execution identity
                prof = CHAT; ident = R.execution_identity(CHAT)
                with R.Coordinator(tmp, CHAT) as co:
                    co.record_execution(ident)
                out['expected_service'] = ident['expected_service']
            try:
                R.run_cell(prof, 'LS-B', 'pilot', [1], injected(prof, meta), tmp, periods=1)
                out[label] = {'accepted': True}
            except Exception as exc:                          # noqa: BLE001
                out[label] = {'refused': type(exc).__name__, 'message': str(exc)[:160]}
    out['empty_served_by_conflicts'] = SV.service_conflicts([[]])
    if V11:                                                   # the analysis: a run with calls but no identity evidence
        import test_analysis as TA
        import analyze as Z
        r = copy.deepcopy(TA.RUNS); r[0]['served_by'] = []
        out['analysis_run_without_identity_evidence'] = 'refused' if TA.refused(runs=r) else 'accepted'
    return out


def r78_key_in_dict_key():
    key = 'sk-or-witness-0123456789'

    def jev(url, body, headers, k, timeout):
        d = json.loads(body); crit = d['questions']['choice']['criteria']
        out = {'id': 'd', 'model': 'typesafe/jev-1.13-20260917', 'provider': 'TypeSafe',
               'answers': {'choice': {'choice': '0', 'probabilities': {key: 0.5, '0': 0.5}}},
               'usage': {'input_tokens': 10, 'output_tokens': 0, 'cost': 1e-9}}
        return 200, json.dumps(out).encode()
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        try:
            R.run_cell(JEV, 'LS-B', 'pilot', [1], R.client_for(JEV, key=key, transport=jev), tmp, periods=1)
        except Exception as exc:                              # noqa: BLE001
            out = {'refused': type(exc).__name__, 'message': str(exc)[:200]}
        text = ''.join(open(p).read() for p in glob.glob(os.path.join(tmp, '*.jsonl')))
        out['key_in_records'] = key in text
    meta = {key: 1, 'nested': {'x' + key: [key, {key: key}]}, '***': 'kept'}
    R._redact_meta(meta, [key])
    out['direct_redaction_leaves_key'] = key in json.dumps(meta)
    out['direct_redaction_keys'] = sorted(meta)
    return out


def n71_diagnostic_in_directory():
    import test_analysis as TA
    import analyze as Z
    with tempfile.TemporaryDirectory() as tmp:
        pp = os.path.join(tmp, 'plan.json'); json.dump(TA.PLAN, open(pp, 'w'))
        st = dict(approved_plan=dict(sha=TA.PLAN['plan_sha'], path=pp, cohort=1))
        if V11:
            st.update(cohort=1, execution=dict(expected_service={'provider': 'host-a', 'model': 'v1'}))
        json.dump(st, open(os.path.join(tmp, 'MODEL_STATE.json'), 'w'))
        for i, x in enumerate(TA.RUNS):
            json.dump(x, open(os.path.join(tmp, f'{i}.result.json'), 'w'))
        diag = dict(TA.RUNS[0], cell='LL-B-g1', phase='diagnostic', seed=600001, grid_step=1, world='lopsided')
        json.dump(diag, open(os.path.join(tmp, 'diag.result.json'), 'w'))
        try:
            rep = Z.analyze_directory(tmp, TA.CTRL)
            return {'analysed': True, 'side_runs': rep.get('side_runs')}
        except Exception as exc:                              # noqa: BLE001
            return {'refused': type(exc).__name__, 'message': str(exc)[:200]}


def n72_execution_transition():
    with tempfile.TemporaryDirectory() as tmp:
        ident = R.execution_identity(CHAT)
        with R.Coordinator(tmp, CHAT, allocation_usd=5.0, pricing=ident['pricing']) as co:
            co.record_execution(ident)
            co.state['halt'] = {'reason': 'witness'}; co._save()
            co.resolve_halt('witness: a code correction')
            new = dict(ident, code_sha='f' * 64)
            try:
                co.record_execution(new)
                return {'new_identity_recorded': True, 'cohort': co.state['cohort']}
            except Exception as exc:                          # noqa: BLE001
                return {'refused': type(exc).__name__, 'execution_kept': co.state.get('execution') is not None}


def n73_invalid_raw_usage():
    from augment.backends import openrouter as OR

    def tr(url, body, headers, key, timeout):
        d = json.loads(body); n = n_options(d['messages'][0]['content'])
        return 200, json.dumps({'id': 'g', 'model': LLAMA, 'choices': [{'message': {'content': str(n // 2)}}],
                                'usage': {'prompt_tokens': 1.5, 'completion_tokens': 1, 'cost': None},
                                'openrouter_metadata': {'attempts': [{'provider': 'DeepInfra', 'status': 200}]}}).encode()
    if V11:                                                   # the production client validates the raw response
        cl = R.client_for(CHAT, key='offline', transport=tr)()
        res = cl.ask('witness', 'o1', 'ps', 'rules\n0: a\n1: b')
        recv = {'err': {'kind': getattr(res.error, 'kind', None), 'detail': getattr(res.error, 'reason', '')}} if not res.is_ok \
            else {'meta': res.meta}
        return {'is_ok': res.is_ok, 'receipt': recv, 'settlement': list(R._settle_receipt(PRICING, 0.002, recv))}
    be = R.backend_for(CHAT, key='offline', transport=tr)
    rep = be.answer('rules\n0: a\n1: b')
    meta = rep.meta
    return {'meta_keys': sorted(meta), 'settlement': list(R._settle_receipt(PRICING, 0.002, {'meta': meta}))}


for name, fn in [('R7.1_injected_resume', r71_injected_resume), ('R7.2_live_handle', r72_live_handle),
                 ('R7.2_check_then_lock', r72_check_then_lock), ('R7.3_no_allocation', r73_no_allocation),
                 ('R7.3_nan_price', r73_nan_price), ('R7.4_mixed_pilot', r74_plan_cohort_and_pilot),
                 ('R7.5_ledger', r75_ledger), ('R7.6_screen_projection', r76_screen_projection),
                 ('R7.7_identity_validity', r77_identity_validity), ('R7.8_key_in_dict_key', r78_key_in_dict_key),
                 ('N7.1_diagnostic_in_directory', n71_diagnostic_in_directory),
                 ('N7.2_execution_transition', n72_execution_transition), ('N7.3_invalid_raw_usage', n73_invalid_raw_usage)]:
    w(name, fn)
json.dump(OUT, open(sys.argv[1], 'w'), indent=1, default=str)
print(json.dumps(OUT, indent=1, default=str))
