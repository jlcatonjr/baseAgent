#!/usr/bin/env python3
"""Offline computation checks; retain with the private journal-analysis package.

Corrupt a real journal in memory, updating its trace digest so semantic checks
must detect the corruption independently of the top-level hash check.
"""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import statistics
import tarfile
import csv

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('decision_analysis',HERE/'analyze_journal_decisions.py')
d = importlib.util.module_from_spec(spec); spec.loader.exec_module(d)
checks = {}
folder = d.EXP/'results/t51/gpt-4o-mini'
row = next(json.loads(s) for s in (folder/'runs.jsonl').open() if json.loads(s)['cell']=='LL-B')
with tarfile.open(d.DATA/'exp1_journals_gpt-4o-mini.tar.gz','r|gz') as tf:
    for member in tf:
        if member.name == 'gpt-4o-mini/'+row['journal']:
            records=[json.loads(s) for s in tf.extractfile(member)]; break
cfg=json.loads((d.EXP/'config/experiment1_v16.json').read_text())
for case in ['control','activation_order','quote_choice','wealth','receipt_reply','book_state']:
    recs=copy.deepcopy(records); rr=copy.deepcopy(row)
    if case=='activation_order':
        e=next(e for e in recs if e.get('k')=='turn')
        e['order'][0],e['order'][1]=e['order'][1],e['order'][0]
    elif case=='quote_choice':
        e=next(e for e in recs if e.get('k')=='opp' and e['d'] is not None); e['d']+=5
    elif case=='wealth':
        e=next(e for e in recs if e.get('k')=='end'); e['wealth'][0]+=1; rr['wealth']=e['wealth'][:]
    elif case=='receipt_reply':
        e=next(e for e in recs if e.get('j')=='recv' and 'reply' in e); e['reply']='-999'
    elif case=='book_state':
        e=next(e for e in recs if e.get('k')=='opp'); e['bk'][0]=110
    rr['trace_sha']=hashlib.sha256(d.canon([e for e in recs if 'k' in e]).encode()).hexdigest()
    raw=('\n'.join(d.canon(e) for e in recs)+'\n').encode()
    rejected=None
    try:
        d.validate_and_measure(raw,rr,cfg,'gpt-4o-mini')
    except Exception as exc:
        rejected=str(exc)
    assert (rejected is None)==(case=='control'), (case,rejected)
    checks[case]='accepted as expected' if case=='control' else 'rejected: '+rejected

for n in range(1,22):
    menu=[10+5*i for i in range(n)]; mu=sum(menu)/n
    uniform_pair=sum(abs(x-y) for x in menu for y in menu)/n**2
    assert abs(uniform_pair-5*(n*n-1)/(3*n))<1e-12
    absolute=sum(abs(x-mu) for x in menu)/n
    assert abs(sum(abs(x-mu)-absolute for x in menu)/n)<1e-12
    assert abs(sum(mu-x for x in menu)/n)<1e-12
checks['uniform_baseline']='63 exact-expectation/formula checks passed'

for pre in ([None,None,None,None],[40,0,70,15],[70,0,75,15]):
    for buyer in [True,False]:
        for price in [10,40,70,75,110]:
            kind,xp,cp,post=d.transition(buyer,price,1 if buyer else 16,list(pre))
            other=pre[2 if buyer else 0]
            crossing=other is not None and (price>=other if buyer else price<=other)
            assert (kind=='trade')==crossing
            if crossing: assert xp==other and post==[None]*4
checks['transition_cases']='30 resting-price/crossing checks passed'

if (HERE/'cell_summaries.csv').exists():
    runs=list(csv.DictReader((HERE/'run_summaries.csv').open()))
    cells=list(csv.DictReader((HERE/'cell_summaries.csv').open()))
    for r in cells:
        group=[x for x in runs if all(x[k]==r[k] for k in ['model','cell','role'])]
        values=[float(x[r['metric']]) for x in group if x[r['metric']]!='']
        assert len(group)==int(r['runs_total']) and len(values)==int(r['runs_defined'])
        if values:
            assert abs(statistics.mean(values)-float(r['mean']))<1e-10
        if len(values)>1:
            assert min(values)-1e-10<=float(r['lo95'])<=float(r['hi95'])<=max(values)+1e-10
    checks['R_summary_crosscheck']=f'{len(cells)} means/denominators/interval bounds cross-checked in Python'

(HERE/'computation_checks.json').write_text(json.dumps(checks,indent=2)+'\n')
print(json.dumps(checks,indent=2))
