"""Regression tests (offline, injected transport, zero spend) built from Kevin's backend-level red-team witnesses
(K10 step 2). Inputs are copied VERBATIM from Kevin's reproduction scripts on the branch
`origin/agentic-capital-experiment1-repro-inputs`:

  Projects/AgenticCapital/experiment1/redteam/round6_repro/repro.py   (f6_jev_request, f7_shallow_profile, n2_key_echo)
  Projects/AgenticCapital/experiment1/redteam/round7_repro/repro.py   (r73_nan_price, r78_key_in_dict_key,
                                                                        n73_invalid_raw_usage)

Kevin's scripts are never run here. They drive the backend through their runner's wrappers (`R.backend_for`,
`R.client_for`); these tests drive `augment.backends.openrouter` directly with the same arguments
(`ChatBackend` / `JevBackend.from_profile`).
"""
import json
import math
import re

import pytest

from augment.backends import openrouter as OR

# --- Kevin's module-level inputs (round 6 and round 7 repro.py, identical in both) --------------------------------
LLAMA = 'meta-llama/llama-3.1-8b-instruct'
CHAT = {'provider': 'deepinfra/fp8', 'slug': LLAMA, 'temperature': 1.0, 'max_tokens': 8}
# S.CFG['llm']['jev_instruction'] in Kevin's config (experiment1/config/experiment1_v11.json, "jev_instruction").
JEV_INSTRUCTION = "Choose the option that maximizes your own earnings this period, given the rules above."
JEV = {'provider': 'typesafe', 'slug': 'typesafe/jev-1.13', 'temperature': None, 'max_tokens': None,
       'jev_instruction': JEV_INSTRUCTION}
OPT = re.compile(r'^(\d+): ', re.M)          # round 6 repro.py


def n_options(text):
    """Kevin's `test_ac_sim.n_options`: the number of `N: ` option lines in a prompt."""
    return len(OPT.findall(text))


# --- round 6 --------------------------------------------------------------------------------------------------------
def test_round6_f6_jev_request_has_no_provider_routing():
    # round 6, f6_jev_request: the Jev request keys; no provider routing.
    jev = {'provider': 'typesafe', 'slug': 'typesafe/jev-1.13', 'temperature': None, 'max_tokens': None,
           'jev_instruction': JEV_INSTRUCTION}
    be = OR.JevBackend.from_profile(jev, key='offline')
    body = be.build_request('rules\n0: a\n1: b\n2: c')
    assert sorted(body) == ['model', 'questions', 'state']
    assert 'provider' not in body


# round 6, f7_shallow_profile: Kevin's snapshot, verbatim.
F7_SNAP = {'data': {'id': LLAMA, 'endpoints': [{'tag': 'deepinfra/fp8', 'supported_parameters':
           ['max_tokens', 'temperature', 'reasoning'], 'pricing': {'prompt': '0.00000002', 'completion': '0.00000005'}}]}}


def test_round6_f7_caller_mutation_does_not_leak():
    # round 6, f7_shallow_profile: mutating the caller's nested `reasoning` after construction changes nothing.
    prof = dict(CHAT, reasoning={'effort': 'low'})
    be = OR.ChatBackend.from_profile(prof, key='offline', endpoint_snapshot=F7_SNAP)
    prof['reasoning']['effort'] = 'high'
    assert be.profile.get('reasoning') == {'effort': 'low'}
    assert be.build_request('x\n0: a')['reasoning'] == {'effort': 'low'}


def test_round6_f7_invalid_reasoning_refused():
    # round 6, f7_shallow_profile: an invalid reasoning setting must be refused at construction.
    with pytest.raises(OR.ProfileMismatch, match="effort"):
        OR.ChatBackend.from_profile(dict(CHAT, reasoning={'effort': 'NOT_AN_EFFORT', 'max_tokens': -1}),
                                    key='offline', endpoint_snapshot=F7_SNAP)


@pytest.mark.parametrize("reasoning, needle", [
    ({'effort': 'NOT_AN_EFFORT'}, "effort"),
    ({'effort': 7}, "effort"),
    ({'max_tokens': -1}, "max_tokens"),
    ({'max_tokens': 0}, "max_tokens"),
    ({'max_tokens': True}, "max_tokens"),
    ({'max_tokens': 1.5}, "max_tokens"),
    ({'exclude': 'yes'}, "exclude"),
    ({'enabled': 1}, "enabled"),
])
def test_reasoning_values_validated(reasoning, needle):
    with pytest.raises(OR.ProfileMismatch, match=needle):
        OR.ChatBackend.from_profile(dict(CHAT, reasoning=reasoning), key='offline', endpoint_snapshot=F7_SNAP)


@pytest.mark.parametrize("reasoning", [
    {'effort': e} for e in sorted(OR.REASONING_EFFORTS)] + [
    {'max_tokens': 64}, {'exclude': True}, {'enabled': False}, {'effort': 'low', 'exclude': False}])
def test_reasoning_valid_values_accepted(reasoning):
    be = OR.ChatBackend.from_profile(dict(CHAT, reasoning=reasoning), key='offline', endpoint_snapshot=F7_SNAP)
    assert be.build_request('x\n0: a')['reasoning'] == reasoning


def chat_transport(usage=None, model=LLAMA, served='DeepInfra', echo_key=None):
    # round 6 repro.py `chat_transport`, verbatim.
    def tr(url, body, headers, key, timeout):
        d = json.loads(body); n = len(OPT.findall(d['messages'][0]['content']))
        out = {'id': echo_key or 'gen', 'model': model, 'choices': [{'message': {'content': str(n // 2)}}],
               'usage': usage if usage is not None else {'prompt_tokens': 700, 'completion_tokens': 1, 'cost': 1.5e-5}}
        if served:
            out['openrouter_metadata'] = {'attempts': [{'provider': served, 'status': 200}]}
        return 200, json.dumps(out).encode()
    return tr


def test_round6_n2_key_echoed_as_id_never_in_meta():
    # round 6, n2_key_echo: the provider echoes the key as the response `id`.
    key = 'sk-or-witness-0123456789'
    be = OR.ChatBackend.from_profile(CHAT, key=key, transport=chat_transport(echo_key=key))
    rep = be.answer('rules\n0: a\n1: b\n2: c')
    assert key not in json.dumps(rep.meta)
    assert key not in str(rep)
    assert rep.meta['generation_id'] == '***'


def test_round6_n2_well_formed_id_kept():
    be = OR.ChatBackend.from_profile(CHAT, key='sk-or-witness-0123456789', transport=chat_transport())
    assert be.answer('rules\n0: a\n1: b\n2: c').meta['generation_id'] == 'gen'


def test_n2_key_echo_scrubbed_on_jev_too():
    key = 'sk-or-witness-0123456789'

    def jev(url, body, headers, k, timeout):
        return 200, json.dumps({'id': 'dec-' + key, 'model': 'typesafe/jev-1.13-20260917', 'provider': 'TypeSafe',
                                'answers': {'choice': {'choice': '0'}},
                                'usage': {'input_tokens': 10, 'output_tokens': 0, 'cost': 1e-9}}).encode()
    rep = OR.JevBackend.from_profile(JEV, key=key, transport=jev).answer('rules\n0: a\n1: b')
    assert key not in json.dumps(rep.meta)
    assert rep.meta['generation_id'] == '***'


# --- round 7 --------------------------------------------------------------------------------------------------------
def test_round7_r73_nan_and_missing_prices_refused():
    # round 7, r73_nan_price: Kevin's snapshot, verbatim.
    snap = {'data': {'id': LLAMA, 'endpoints': [{'tag': 'deepinfra/fp8', 'supported_parameters': ['max_tokens', 'temperature'],
            'pricing': {'prompt': 'NaN', 'completion': '0.00000005'}}]}}
    for fn in (OR.endpoint_tariff, OR.endpoint_prices):
        with pytest.raises(OR.ProfileMismatch):
            fn(snap, CHAT['provider'])
    snap['data']['endpoints'][0]['pricing'] = {}
    for fn in (OR.endpoint_tariff, OR.endpoint_prices):
        with pytest.raises(OR.ProfileMismatch):
            fn(snap, CHAT['provider'])


def test_round7_r78_key_as_probability_key_never_in_meta_or_reply():
    # round 7, r78_key_in_dict_key: Kevin's transport, verbatim.
    key = 'sk-or-witness-0123456789'

    def jev(url, body, headers, k, timeout):
        d = json.loads(body); crit = d['questions']['choice']['criteria']
        out = {'id': 'd', 'model': 'typesafe/jev-1.13-20260917', 'provider': 'TypeSafe',
               'answers': {'choice': {'choice': '0', 'probabilities': {key: 0.5, '0': 0.5}}},
               'usage': {'input_tokens': 10, 'output_tokens': 0, 'cost': 1e-9}}
        return 200, json.dumps(out).encode()
    be = OR.JevBackend.from_profile(JEV, key=key, transport=jev)
    rep = be.answer('rules\n0: a\n1: b')
    assert key not in json.dumps(rep.meta)
    assert key not in str(rep)
    assert 'distribution' not in rep.meta
    assert rep.meta['reply_invalid'] == ['distribution']


def test_round7_n73_invalid_raw_usage():
    # round 7, n73_invalid_raw_usage: Kevin's transport, verbatim.
    def tr(url, body, headers, key, timeout):
        d = json.loads(body); n = n_options(d['messages'][0]['content'])
        return 200, json.dumps({'id': 'g', 'model': LLAMA, 'choices': [{'message': {'content': str(n // 2)}}],
                                'usage': {'prompt_tokens': 1.5, 'completion_tokens': 1, 'cost': None},
                                'openrouter_metadata': {'attempts': [{'provider': 'DeepInfra', 'status': 200}]}}).encode()
    be = OR.ChatBackend.from_profile(CHAT, key='offline', transport=tr)
    meta = be.answer('rules\n0: a\n1: b').meta
    assert meta['usage_invalid'] == ['prompt_tokens']
    assert 'prompt_tokens' not in meta
    assert 'cost' not in meta
    assert meta['completion_tokens'] == 1
