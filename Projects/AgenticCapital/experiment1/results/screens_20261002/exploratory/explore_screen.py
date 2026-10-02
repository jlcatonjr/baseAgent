#!/usr/bin/env python3
"""EXPLORATORY, not a study call: the registered reliability screen's 240 prompts (sim/screen.py, seed 20261002),
the same reply classifier (ac_sim.classify_reply) and pass rule (at most 6 unusable), and the uniform sampling
standard as far as each pinned provider supports it (temperature 1.0 then 0, top_p 1, penalties 0, top_k and min_p
0 where supported, at most 8 output tokens, no reasoning), sent directly to OpenRouter for candidate replacement
models. Kevin's order of 2 October 2026: "Let's go ahead and try some other models to see if they do any better."
A model stops early once it has 7 unusable replies (it cannot pass). Infrastructure failures are retried and never
counted. Output: one JSON line per reply in results/<name>.T<t>.jsonl and a summary in summary.json."""
import os, sys, json, time, hashlib, threading, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
EXP = os.path.expanduser('~/Desktop/TSE_Sim/exp1_run/Projects/AgenticCapital/experiment1')
sys.path.insert(0, os.path.join(EXP, 'sim'))
import ac_sim as S                                                     # noqa: E402
import screen as SC                                                    # noqa: E402
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'results'); os.makedirs(OUT, exist_ok=True)
PROMPTS, _ = SC.select_prompts(); CUT = SC.cutoff(len(PROMPTS))
KEY = os.environ.get('OPENROUTER_API_KEY') or sys.exit('OPENROUTER_API_KEY is not set')
URL = 'https://openrouter.ai/api/v1/chat/completions'
FULL = dict(frequency_penalty=0, presence_penalty=0, top_k=0, min_p=0)
CANDIDATES = [   # (name, slug, pinned provider, extra standard keys the endpoint supports, reasoning switch)
    ('ministral-8b-2512', 'mistralai/ministral-8b-2512', 'mistral', dict(frequency_penalty=0, presence_penalty=0), None),
    ('ministral-14b-2512', 'mistralai/ministral-14b-2512', 'mistral', dict(frequency_penalty=0, presence_penalty=0), None),
    ('qwen3-30b-a3b-instruct-2507', 'qwen/qwen3-30b-a3b-instruct-2507', 'nebius/fp8', dict(frequency_penalty=0, presence_penalty=0, top_k=0), None),
    ('phi-4', 'microsoft/phi-4', 'deepinfra/bf16', FULL, None),
    ('gemma-3-12b-it', 'google/gemma-3-12b-it', 'deepinfra/bf16', FULL, None),
    ('llama-4-scout', 'meta-llama/llama-4-scout', 'deepinfra/fp8', FULL, None),
    ('llama-3.3-70b-instruct', 'meta-llama/llama-3.3-70b-instruct', 'deepinfra/turbo', FULL, None),
    ('mistral-small-24b-instruct-2501', 'mistralai/mistral-small-24b-instruct-2501', 'deepinfra/fp8', FULL, None),
    ('gpt-4.1-mini', 'openai/gpt-4.1-mini', 'openai', {}, None),          # penalties not offered by this endpoint (0 is the default)
    ('gpt-4.1-nano', 'openai/gpt-4.1-nano', 'openai', {}, None),          # penalties not offered by this endpoint (0 is the default)
    ('gemini-2.5-flash-lite', 'google/gemini-2.5-flash-lite', 'google-ai-studio', {}, {'enabled': False}),
    ('nova-lite-v1', 'amazon/nova-lite-v1', 'amazon-bedrock', dict(top_k=0), None),
    ('nova-pro-v1', 'amazon/nova-pro-v1', 'amazon-bedrock', dict(top_k=0), None),
    ('mistral-medium-3.1', 'mistralai/mistral-medium-3.1', 'mistral', dict(frequency_penalty=0, presence_penalty=0), None),
]
SEEDED = {'mistral', 'nebius/fp8', 'deepinfra/bf16', 'deepinfra/fp8', 'deepinfra/turbo', 'openai', 'google-ai-studio'}
lock = threading.Lock(); SUMMARY = {}


def call(body):
    data = json.dumps(body).encode()
    req = urllib.request.Request(URL, data=data, headers={'Content-Type': 'application/json',
                                                          'Authorization': 'Bearer ' + KEY})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def screen(name, slug, prov, extra, reasoning, temp):
    path = os.path.join(OUT, f'{name}.T{int(temp)}.jsonl')
    bad = infra = cost = rtok = 0; n = 0
    with open(path, 'w') as f:
        for i, p in enumerate(PROMPTS):
            body = dict(model=slug, messages=[{'role': 'user', 'content': p['text']}], max_tokens=8, temperature=temp,
                        top_p=1, provider={'order': [prov], 'allow_fallbacks': False, 'require_parameters': True},
                        usage={'include': True}, **extra)
            if prov in SEEDED:
                body['seed'] = int(hashlib.sha256(f'explore|{slug}|{temp}|{i}'.encode()).hexdigest()[:8], 16) % (2 ** 31)
            if reasoning is not None:
                body['reasoning'] = reasoning
            rep = None; err = None
            for a in range(4):
                try:
                    d = call(body)
                    if 'error' in d:
                        err = str(d['error'])[:200]; time.sleep(2 * (a + 1)); continue
                    ch = (d.get('choices') or [{}])[0]; rep = (ch.get('message') or {}).get('content')
                    u = d.get('usage') or {}; cost += float(u.get('cost') or 0)
                    rtok += int((u.get('completion_tokens_details') or {}).get('reasoning_tokens') or 0)
                    err = None; break
                except urllib.error.HTTPError as e:
                    err = f'HTTP {e.code}: ' + e.read().decode()[:200]; time.sleep(2 * (a + 1))
                except Exception as e:                                   # noqa: BLE001
                    err = type(e).__name__; time.sleep(2 * (a + 1))
            if err is not None and rep is None:
                infra += 1; f.write(json.dumps(dict(i=i, infra=err)) + '\n')
                if infra >= 20:
                    break
                continue
            idx, why = S.classify_reply(rep or '', len(p['options']))
            n += 1; bad += 1 if why else 0
            f.write(json.dumps(dict(i=i, reply=rep, index=idx, unusable=why)) + '\n')
            if bad > CUT:
                break
    res = dict(answered=n, unusable=bad, infra=infra, passed=(bad <= CUT and n + infra >= len(PROMPTS)),
               complete=(n + infra >= len(PROMPTS)), stopped_early=bad > CUT, cost_usd=round(cost, 5), reasoning_tokens=rtok)
    with lock:
        SUMMARY.setdefault(name, {})[f'T{int(temp)}'] = res
        json.dump(SUMMARY, open(os.path.join(HERE, 'summary.json'), 'w'), indent=1)
        print(name, f'T={temp}', json.dumps(res), flush=True)
    return res


def model(c):
    r1 = screen(*c, 1.0)
    if not r1['stopped_early'] and r1['infra'] < 20:
        screen(*c, 0.0)


if __name__ == '__main__':
    only = set(sys.argv[1:])
    todo = [c for c in CANDIDATES if not only or c[0] in only]
    with ThreadPoolExecutor(max_workers=len(todo)) as ex:
        list(ex.map(model, todo))
    print('done', flush=True)
