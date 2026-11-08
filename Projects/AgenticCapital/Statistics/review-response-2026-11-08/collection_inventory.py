"""Reproducible inventory of exploratory, production and cohort screens; no reply text exported."""
from pathlib import Path
import json,csv,hashlib
ROOT=Path(__file__).resolve().parents[4];OUT=Path(__file__).resolve().parent;R=ROOT/'Projects/AgenticCapital/experiment1/results'
rows=[];sources={}
def read(p):sources[str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest();return json.loads(p.read_text())
def add(stage,model,condition,cohort,n,bad,status,infra,source):rows.append(dict(stage=stage,model=model,condition=condition,cohort=cohort,prompts=n,unusable=bad,status=status,infrastructure_failures=infra,source=str(source.relative_to(ROOT))))
p=R/'screens_20261002/exploratory/summary.json'
for model,conditions in read(p).items():
 for condition,v in conditions.items():add('Exploratory 2 Oct',model,condition,'',v['answered'],v['unusable'],'passed' if v['passed'] else 'stopped/not passed',v.get('infra',0),p)
for p in sorted(R.glob('screens*/summary.json')):
 a=read(p)
 for model,entry in a.get('models',{}).items():
  for condition in ['core','t0']:
   v=entry.get(condition)
   if isinstance(v,dict):add(p.parent.name,model,condition,1,v.get('answered',v.get('prompts')),v.get('unusable'),v.get('status'),v.get('infrastructure_failures'),p)
for base in sorted((R/'t51').iterdir()):
 if not base.is_dir():continue
 for p in sorted(base.rglob('SCREEN_RESULT*.json')):
  if 'labels' in p.name:continue
  a=read(p)
  if 'passed' not in a:continue
  add('T5-1 cohort record',base.name,a['condition'],a['cohort'],a['prompts'],a['unusable'],'passed' if a['passed'] else 'not passed','',p)
with (OUT/'screen_inventory.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
(OUT/'screen_inventory_manifest.json').write_text(json.dumps(sources,indent=2)+'\n')
print('Screen records:',len(rows),'distinct models:',len({r['model'] for r in rows}))
