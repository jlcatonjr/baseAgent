#!/usr/bin/env python3
"""Round-6 witnesses, reproduced on our own code (no reviewer code is run). Usage: python3 repro.py OUT.json
Each witness records what the code under test does; the same script runs on v9 (before the repairs) and v10 (after)."""
import os, sys, json, tempfile, subprocess, re, copy, math, inspect
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'sim')); sys.path.insert(0, os.path.join(ROOT, 'analysis'))
import ac_sim as S
import llm_runner as R
import calllog as CL
from test_ac_sim import n_options
OUT = {}
LLAMA = 'meta-llama/llama-3.1-8b-instruct'
CHAT = {'provider': 'deepinfra/fp8', 'slug': LLAMA, 'temperature': 1.0, 'max_tokens': 8}
PRICING = {'input_usd_per_mtok': 0.02, 'output_usd_per_mtok': 0.05, 'max_output_tokens': 8, 'overhead_tokens': 64,
           'input_copies': 1}
OPT = re.compile(r'^(\d+): ', re.M)
NEW_API = 'offline_client' in inspect.signature(R.run_screen_for_model).parameters


def screen(profile, tmp, client, **kw):
    return R.run_screen_for_model(profile, tmp, offline_client=client, **kw) if NEW_API else R.run_screen_for_model(profile, client, tmp, **kw)


def w(name, fn):
    try:
        OUT[name] = fn()
    except Exception as exc:                                 # noqa: BLE001
        OUT[name] = {'raised': type(exc).__name__, 'message': str(exc)[:300]}


def chat_transport(usage=None, model=LLAMA, served='DeepInfra', echo_key=None):
    def tr(url, body, headers, key, timeout):
        d = json.loads(body); n = len(OPT.findall(d['messages'][0]['content']))
        out = {'id': echo_key or 'gen', 'model': model, 'choices': [{'message': {'content': str(n // 2)}}],
               'usage': usage if usage is not None else {'prompt_tokens': 700, 'completion_tokens': 1, 'cost': 1.5e-5}}
        if served:
            out['openrouter_metadata'] = {'attempts': [{'provider': served, 'status': 200}]}
        return 200, json.dumps(out).encode()
    return tr


class Scripted:
    def __init__(self, profile, meta=None):
        self.profile = dict(profile); self.meta = meta; self.n = 0

    def ask(self, aid, oid, ps, text):
        self.n += 1
        m = self.meta(self.n) if callable(self.meta) else self.meta
        return S._Ok(str(n_options(text) // 2), meta=m)


def f1_wrong_model_screen():
    a = {'provider': 'scripted', 'slug': 'review-model', 'temperature': 1.0, 'max_tokens': 8}
    b = dict(a, slug='different-model')
    with tempfile.TemporaryDirectory() as tmp:
        try:
            res = screen(a, tmp, Scripted(b))
        except Exception as exc:                             # noqa: BLE001
            return {'screen_refused': type(exc).__name__, 'message': str(exc)[:200]}
        rec = json.load(open(os.path.join(tmp, 'SCREEN_RESULT.json'))).get('record', 'SCREEN.calllog.jsonl')
        hdr = json.loads(open(os.path.join(tmp, rec)).readline())
        passed_a = R.screen_passed(tmp, a) if not NEW_API else R.screen_passed(tmp, a, fixture=False)
        return {'passed': res.get('passed'), 'calllog_model': hdr.get('model', {}).get('slug'),
                'screen_result_model': json.load(open(os.path.join(tmp, 'SCREEN_RESULT.json')))['model']['slug'],
                'screen_passed_for_review_model': passed_a}


def f1_unverified_harness_screen():
    a = {'provider': 'scripted', 'slug': 'review-model', 'temperature': 1.0, 'max_tokens': 8}
    saved = S.CODE_ID['harness_head']; S.CODE_ID['harness_head'] = None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            try:
                if NEW_API:
                    R.run_screen_for_model(CHAT, tmp)          # production: builds its own client
                    return {'screen_ran_without_verified_harness': True}
                res = R.run_screen_for_model(a, Scripted(a), tmp)
                return {'screen_ran_without_verified_harness': True, 'passed': res.get('passed')}
            except Exception as exc:                         # noqa: BLE001
                return {'refused': type(exc).__name__, 'message': str(exc)[:200]}
    finally:
        S.CODE_ID['harness_head'] = saved


def f1_scripted_transport_fixture_status():
    with tempfile.TemporaryDirectory() as tmp:
        try:
            R.run_cell(CHAT, 'LS-B', 'pilot', [1], R.client_for(CHAT, key='offline', transport=chat_transport()), tmp,
                       periods=1)
        except Exception as exc:                             # noqa: BLE001
            return {'refused': type(exc).__name__, 'message': str(exc)[:200]}
        rows = R.collect_results(tmp)
        return {'fixture_recorded': rows[0]['fixture'] if rows else None}


class Crash(Exception):
    pass


def f2_crash_window():
    prof = {'provider': 'scripted', 'slug': 'm', 'temperature': 1.0, 'max_tokens': 8}
    seq = {1: 'v1', 2: 'v2', 3: 'v1'}
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'X.calllog.jsonl')
        items = ['i1', 'i2', 'i3']
        hdr = dict(kind='witness', model=prof, items=CL.item_set_hash(items))
        with R.Coordinator(tmp, prof) as co:
            log = CL.CallLog(path, hdr, gate=co)
            client = Scripted(prof, meta=lambda n: {'provider': 'P', 'model': seq[n]})
            log.ask(client, 'i1', __import__('hashlib').sha256(b'a').hexdigest(), 'a')
            orig = co.after_receipt
            def crash(run, rec):
                raise Crash('process stopped after the durable write')
            co.after_receipt = crash
            try:
                log.ask(client, 'i2', __import__('hashlib').sha256(b'b').hexdigest(), 'b')
            except Crash:
                pass
            co.after_receipt = orig
            log.close()
        try:
            with R.Coordinator(tmp, prof) as co:
                log = CL.CallLog(path, hdr, gate=co)
                r2, _ = log.ask(client, 'i2', __import__('hashlib').sha256(b'b').hexdigest(), 'b')
                client.n = 2
                r3, _ = log.ask(client, 'i3', __import__('hashlib').sha256(b'c').hexdigest(), 'c')
                log.close()
                st = R.load_state(tmp)
                return {'reopened': True, 'halt_on_reopen': st['halt'], 'saved_reply_returned': r2, 'next_call_reply': r3}
        except Exception as exc:                             # noqa: BLE001
            return {'refused_on_reopen': type(exc).__name__, 'message': str(exc)[:200]}


def f2_resolution_keeps_authorization():
    prof = {'provider': 'scripted', 'slug': 'm', 'temperature': 1.0, 'max_tokens': 8}
    with tempfile.TemporaryDirectory() as tmp:
        with R.Coordinator(tmp, prof) as co:
            co.state['approved_plan'] = {'sha': 'x' * 64, 'path': '/nonexistent', 'reason': 'witness'}
            co.state['halt'] = {'reason': 'witness halt'}; co._save()
            co.resolve_halt('witness resolution')
        st = R.load_state(tmp)
        return {'approved_plan_after_resolution': bool(st.get('approved_plan')), 'cohort': st.get('cohort')}


def f3_analysis_service_check():
    def old_rule(runs):
        served = {json.dumps(r.get('served_by') or None) for r in runs}
        return len(served) > 1
    a = [{'served_by': [['P', 'v1']]}, {'served_by': [['P', 'v1'], [None, 'v1']]}]
    b = [{'served_by': [['P', 'v1'], ['P', 'v2']]}, {'served_by': [['P', 'v1'], ['P', 'v2']]}]
    try:
        import service as SV
        new = SV.service_conflicts
    except ImportError:
        new = None
    out = {'v9_rule_refuses_harmless_gap': old_rule(a), 'v9_rule_refuses_two_versions': old_rule(b)}
    if new:
        out['v10_harmless_gap_conflicts'] = new([r['served_by'] for r in a])
        out['v10_two_versions_conflicts'] = new([r['served_by'] for r in b])
    return out


def f4_partial_usage():
    c, src = R._settle_receipt(PRICING, 0.0012, {'meta': {'completion_tokens': 0}})
    neg = R._settle_receipt(PRICING, 0.0012, {'meta': {'cost': -1.0}})
    return {'completion_only': [c, src], 'negative_cost': list(neg)}


def f4_screen_under_tiny_allocation():
    with tempfile.TemporaryDirectory() as tmp:
        try:
            res = screen(CHAT, tmp, R.client_for(CHAT, key='offline', transport=chat_transport(usage={'completion_tokens': 0}))(),
                         allocation_usd=0.003, pricing=PRICING)
        except Exception as exc:                             # noqa: BLE001
            return {'stopped': type(exc).__name__, 'message': str(exc)[:200], 'calls_recorded': R.recorded_usage(tmp)[0],
                    'ledger_usd': R.recorded_usage(tmp)[1]}
        return {'screen_completed': res.get('prompts'), 'passed': res.get('passed'), 'ledger_usd': R.recorded_usage(tmp)[1]}


def f4_tampered_ledger():
    prof = {'provider': 'scripted', 'slug': 'm', 'temperature': 1.0, 'max_tokens': 8}
    with tempfile.TemporaryDirectory() as tmp:
        R.run_cell(prof, 'LS-B', 'pilot', [1], lambda: Scripted(prof, meta={'cost': 1e-5}), tmp, periods=1,
                   allocation_usd=5.0, pricing=PRICING)
        before = R.recorded_usage(tmp)[1]
        jp = [p for p in os.listdir(tmp) if p.endswith('.journal.jsonl')][0]
        lines = open(os.path.join(tmp, jp)).read().splitlines()
        for i, l in enumerate(lines):
            r = json.loads(l)
            if r.get('j') == 'recv' and 'cost' in r:
                r['cost'] = 0.0; lines[i] = json.dumps(r, sort_keys=True, separators=(',', ':')); break
        open(os.path.join(tmp, jp), 'w').write('\n'.join(lines) + '\n')
        try:
            with R.Coordinator(tmp, prof) as co:
                after = co.usd_recorded
            return {'accepted': True, 'usd_before': before, 'usd_after_tamper': after}
        except Exception as exc:                             # noqa: BLE001
            return {'refused': type(exc).__name__, 'message': str(exc)[:200]}


def f5_ceiling_and_screen():
    prof = {'provider': 'scripted', 'slug': 'm', 'temperature': 1.0, 'max_tokens': 8}
    with tempfile.TemporaryDirectory() as tmp:
        try:
            res = screen(prof, tmp, Scripted(prof), call_ceiling=1)
        except Exception as exc:                             # noqa: BLE001
            return {'stopped': type(exc).__name__, 'calls_recorded': R.recorded_usage(tmp)[0], 'ceiling': 1}
        return {'screen_calls_recorded': R.recorded_usage(tmp)[0], 'ceiling': 1, 'status': res.get('status')}


def f6_jev_request():
    from augment.backends import openrouter as OR
    jev = {'provider': 'typesafe', 'slug': 'typesafe/jev-1.13', 'temperature': None, 'max_tokens': None,
           'jev_instruction': S.CFG['llm']['jev_instruction']}
    be = R.backend_for(jev, key='offline')
    body = be.build_request('rules\n0: a\n1: b\n2: c')
    return {'request_keys': sorted(body), 'has_provider_routing': 'provider' in body}


def f7_shallow_profile():
    from augment.backends import openrouter as OR
    snap = {'data': {'id': LLAMA, 'endpoints': [{'tag': 'deepinfra/fp8', 'supported_parameters':
            ['max_tokens', 'temperature', 'reasoning'], 'pricing': {'prompt': '0.00000002', 'completion': '0.00000005'}}]}}
    prof = dict(CHAT, reasoning={'effort': 'low'})
    out = {}
    try:
        be = R.backend_for(prof, key='offline', endpoint_snapshot=snap)
        prof['reasoning']['effort'] = 'high'
        out['backend_profile_after_caller_mutation'] = be.profile.get('reasoning')
        out['request_reasoning'] = be.build_request('x\n0: a')['reasoning']
    except Exception as exc:                                 # noqa: BLE001
        out['construction'] = {'raised': type(exc).__name__, 'message': str(exc)[:200]}
    try:
        R.backend_for(dict(CHAT, reasoning={'effort': 'NOT_AN_EFFORT', 'max_tokens': -1}), key='offline', endpoint_snapshot=snap)
        out['invalid_reasoning_accepted'] = True
    except Exception as exc:                                 # noqa: BLE001
        out['invalid_reasoning_accepted'] = False; out['invalid_reasoning_error'] = str(exc)[:160]
    return out


def f8_cached_harness_check():
    rel = 'augment/backends/openrouter.py'; p = os.path.join(S.BA, rel)
    orig = open(p, 'rb').read()
    try:
        open(p, 'ab').write(b'\n# witness edit\n')
        try:
            S.require_verified_harness()
            accepted = True
        except Exception:                                     # noqa: BLE001
            accepted = False
    finally:
        open(p, 'wb').write(orig)
        subprocess.run(['git', '-C', S.BA, 'checkout', '--', rel], capture_output=True)
    clean = subprocess.run(['git', '-C', S.BA, 'status', '--porcelain'], capture_output=True, text=True).stdout.strip()
    return {'edited_backend_accepted_by_require_verified_harness': accepted, 'checkout_clean_after': clean == '',
            'coordinator_in_code_id': any('llm_runner' in k for k in S.CODE_ID) or 'sim_modules' in S.CODE_ID}


def n2_key_echo():
    with tempfile.TemporaryDirectory() as tmp:
        key = 'sk-or-witness-0123456789'
        try:
            R.run_cell(CHAT, 'LS-B', 'pilot', [1], R.client_for(CHAT, key=key, transport=chat_transport(echo_key=key)),
                       tmp, periods=1, fixture=True)
        except Exception as exc:                             # noqa: BLE001
            return {'refused': type(exc).__name__, 'message': str(exc)[:200]}
        text = ''.join(open(os.path.join(tmp, p)).read() for p in os.listdir(tmp) if p.endswith('.jsonl'))
        return {'key_in_records': key in text}


for name, fn in [('F1_wrong_model_screen', f1_wrong_model_screen), ('F1_unverified_harness_screen', f1_unverified_harness_screen),
                 ('F1_scripted_transport_fixture', f1_scripted_transport_fixture_status), ('F2_crash_window', f2_crash_window),
                 ('F2_resolution_keeps_authorization', f2_resolution_keeps_authorization),
                 ('F3_service_check', f3_analysis_service_check), ('F4_partial_usage', f4_partial_usage),
                 ('F4_screen_tiny_allocation', f4_screen_under_tiny_allocation), ('F4_tampered_ledger', f4_tampered_ledger),
                 ('F5_ceiling_and_screen', f5_ceiling_and_screen), ('F6_jev_request', f6_jev_request),
                 ('F7_shallow_profile', f7_shallow_profile), ('F8_cached_harness_check', f8_cached_harness_check),
                 ('N2_key_echo', n2_key_echo)]:
    w(name, fn)
json.dump(OUT, open(sys.argv[1], 'w'), indent=1, default=str)
print(json.dumps(OUT, indent=1, default=str))
