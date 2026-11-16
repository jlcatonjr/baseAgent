"""Reproduce aggregate reporting inputs from unchanged Experiment 1 result records.

Lifecycle: retained entrypoint for the dated review-response package. No provider calls.
Run from any directory; paths resolve from this file's repository location.
"""
from pathlib import Path
import csv,gzip,hashlib,json,math
ROOT=Path(__file__).resolve().parents[4]
OUT=Path(__file__).resolve().parent
RESULTS=ROOT/'Projects/AgenticCapital/experiment1/results'
MODELS=['gpt-4o-mini','gemma-4-31b-it-deepinfra','gemini-3.1-flash-lite','jev-1.13','gpt-6-luna']
METRICS=['eff','price','abs_err','signed_err','rms_err','buyer_share','trades','extramarginal_share','resid_continuous','resid_feasible','exposure_share','realized_loss_share','zero_trade_share','take_rate','take_null']
inputs={}
def read(path):
 inputs[str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
 return json.loads(path.read_text())
def csvout(name,rows):
 assert rows,name
 with (OUT/name).open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
records=[];interactions=[];c6=[];c8=[];effects=[];reversed_rows=[];coverage=[];control_paths={}
def row(a,model,version,source):
 m=a['measures'];x={'model':model,'version':version,'parameterization':a.get('cell',''), 'phase':a.get('phase','control'),'policy':a['arm'],'world':a['world'],'grid_step':a.get('grid_step',5),'seed':a['seed']}
 x.update({k:m.get(k) for k in METRICS})
 x['within_run_price_sd']=None if m.get('rms_err') is None or m.get('signed_err') is None else math.sqrt(max(0,m['rms_err']**2-m['signed_err']**2))
 x['take_gap']=None if m.get('take_rate') is None or m.get('take_null') is None else m['take_rate']-m['take_null']
 # Decomposition in price units: lost gains minus remaining continuous feasible gains.
 # This is an accounting residual, not an identified causal mechanism.
 maxima={'symmetric':408,'steep':220,'lopsided':606}
 x['gains_shortfall']=maxima[a['world']]*(1-m['eff'])
 x['allocation_residual']=x['gains_shortfall']-m['resid_continuous']
 return x
for model in MODELS:
 base=RESULTS/'t51'/model;a=read(base/'ANALYSIS.json');state=read(base/'MODEL_STATE.json');plan=read(base/state['approved_plan']['path'])
 assert plan['plan_sha']==a['plan_sha'] and plan['cohort']==a['cohort']
 version=Path(a['final_comparator_block']['summary']).stem.replace('controls_final_','')
 c=a['final_comparator_block'];control_paths[version]=c
 runpath=base/'runs.jsonl';inputs[str(runpath.relative_to(ROOT))]=hashlib.sha256(runpath.read_bytes()).hexdigest()
 runs=[json.loads(l) for l in runpath.read_text().splitlines() if l.strip()]
 selected=[v for v in runs if v['cohort']==a['cohort'] and v['phase']=='confirmatory']
 assert len(selected)==sum(v['n'] for v in plan['cells'].values())
 for cell,pc in plan['cells'].items():
  cellruns=[v for v in selected if v['cell']==cell];assert {v['seed'] for v in cellruns}==set(pc['seeds']) and len(cellruns)==pc['n']
  for v in cellruns:
   assert v['replay']=='ok' and v['harness_verified'] and v['code_sha']==c['code_sha']
   records.append(row(v,model,version,runpath))
  coverage.append({'model':model,'parameterization':cell,'n':len(cellruns),'cohort':a['cohort'],'version':version})
 diagnostic=[v for v in runs if v['cohort']==a['cohort'] and v['cell']=='LL-B-g1' and v['phase']=='diagnostic']
 assert len(diagnostic)==30 and len({v['seed'] for v in diagnostic})==30
 for v in diagnostic:records.append(row(v,model,version,runpath))
 v=a['interaction'];interactions.append({'model':model,'estimate':v['estimate'],'lo95':v['ci95'][0],'hi95':v['ci95'][1],'scope':v['note']})
 for metric,v in a['contrasts']['C6']['rates'].items():c6.append({'model':model,'metric':metric,**v,'classification':a['contrasts']['C6']['classification']})
 for policy,v in a['contrasts']['C8']['per_control'].items():c8.append({'model':model,'control':policy,**v})
 for code in ['C1','C2','C3','C4','C5','C7']:
  v=a['contrasts'][code];effects.append({'model':model,'contrast':code,'estimate':v['diff'],'classification':v['classification'],'equivalence_lo':(v.get('equivalence_interval') or [None,None])[0],'equivalence_hi':(v.get('equivalence_interval') or [None,None])[1],'directional_lo':(v.get('directional_interval') or v.get('interval') or [None,None])[0],'directional_hi':(v.get('directional_interval') or v.get('interval') or [None,None])[1]})
 rev=read(next(base.glob('REVERSED_MENU_RESULT.c*.json')));assert rev['cohort']==a['cohort']
 for metric in ['price','consequence']:
  v=rev[metric];reversed_rows.append({'model':model,'metric':metric,'states':rev['states'],'usable_states':rev['usable_states_analysed'],'same_order':v['agreement_ascending_ascending'],'reversed_order':v['agreement_ascending_descending'],'difference':v['difference'],'p':v['exact_sign_test_p'],'flag':v['position_effect'],'lo95':v['interval95_any_distribution'][0],'hi95':v['interval95_any_distribution'][1]})
 assert not a['side_runs']['extensions']
for version,c in control_paths.items():
 path=ROOT/c['runs'];digest=hashlib.sha256(path.read_bytes()).hexdigest();assert digest==c['runs_sha256'];inputs[c['runs']]=digest
 summary=read(ROOT/c['summary']);assert inputs[c['summary']]==c['summary_sha256']
 groups={}
 with gzip.open(path,'rt') as f:
  for line in f:
   v=json.loads(line)
   if v['Q'] is not None or v['arm'] not in ['ZI-C','ZI-U','TAKE','GD']:continue
   if v.get('grid_step',5)!=5 and not (v['world']=='lopsided' and v['arm']=='ZI-C'):continue
   assert v['code_sha']==c['code_sha']
   groups.setdefault((v['world'],v['arm'],v.get('grid_step',5)),[]).append(v['seed'])
   records.append(row(v,'control',version,path))
 for key,seeds in groups.items():assert len(seeds)==1000 and set(seeds)==set(range(300001,301001)),(version,key)
# Historical v15 is a separate comparator-stability check, never substituted for matched blocks.
legacy=RESULTS/'final/controls_final_v15_runs.jsonl.gz'
inputs[str(legacy.relative_to(ROOT))]=hashlib.sha256(legacy.read_bytes()).hexdigest()
read(RESULTS/'final/controls_final_v15.json')
legacy_counts={}
with gzip.open(legacy,'rt') as f:
 for line in f:
  v=json.loads(line)
  if v['Q'] is not None or v['arm'] not in ['ZI-C','ZI-U','TAKE','GD'] or v.get('grid_step',5)!=5:continue
  legacy_counts.setdefault((v['world'],v['arm']),[]).append(v['seed'])
  records.append(row(v,'control','v15',legacy))
assert len(legacy_counts)==12 and all(len(seeds)==1000 for seeds in legacy_counts.values())
csvout('run_inputs.csv',records);csvout('coverage.csv',coverage);csvout('saved_interactions.csv',interactions);csvout('primary_c6.csv',c6);csvout('primary_c8.csv',c8);csvout('primary_effects.csv',effects);csvout('reversed_menu.csv',reversed_rows)
(OUT/'input_manifest.json').write_text(json.dumps({'inputs':inputs,'rows':len(records),'confirmatory_runs':sum(v['n'] for v in coverage),'scope':'post-data descriptive reporting; current cohorts and exact frozen-plan seeds; saved analyses unchanged'},indent=2)+'\n')
print('Prepared',len(records),'run inputs;',sum(v['n'] for v in coverage),'confirmatory LLM runs.')
