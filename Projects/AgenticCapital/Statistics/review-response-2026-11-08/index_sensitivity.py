"""Hash-checked census and worst-case run-contamination sensitivity; no guessed reply corrections.

Lifecycle: retained optional diagnostic entrypoint. Streams the private archives in ../agtData.
All candidates are ambiguities, not demonstrated mistakes. Unaffected runs are held fixed; each
possibly affected run may have any no-loss efficiency in [0,1]. This gives descriptive mean bounds,
not a recalibrated registered test and not an estimate of intended behavior.
"""
from pathlib import Path
import collections,csv,hashlib,json,re,tarfile
ROOT=Path(__file__).resolve().parents[4];OUT=Path(__file__).resolve().parent
DATA=ROOT.parent/'agtData';EXP=ROOT/'Projects/AgenticCapital/experiment1'
manifest=json.loads((DATA/'MANIFEST.json').read_text());counts=[];runflags=[];bounds=[]
for item in manifest:
 model=item['model'];base=EXP/'results/t51'/model
 a=json.loads((base/'ANALYSIS.json').read_text());state=json.loads((base/'MODEL_STATE.json').read_text());plan=json.loads((base/state['approved_plan']['path']).read_text())
 rows=[json.loads(l) for l in (base/'runs.jsonl').read_text().splitlines() if l.strip()]
 rows=[r for r in rows if r['cohort']==a['cohort'] and r['phase']=='confirmatory']
 wanted={model+'/'+Path(r['journal']).name:r for r in rows}
 version=Path(a['final_comparator_block']['summary']).stem.replace('controls_final_v','')
 cfg=json.loads((EXP/f'config/experiment1_v{version}.json').read_text())
 archive=DATA/item['archive'];assert hashlib.file_digest(archive.open('rb'),'sha256').hexdigest()==item['archive_sha256']
 index={x['path']:x for x in item['files']};found=set();agg=collections.Counter()
 with tarfile.open(archive,'r|gz') as tf:
  for member in tf:
   if member.name not in wanted:continue
   r=wanted[member.name];raw=tf.extractfile(member).read();assert hashlib.sha256(raw).hexdigest()==r['journal_sha']==index[member.name]['sha256']
   world=cfg['worlds'][r['world']];grid=list(range(cfg['price_grid']['low'],cfg['price_grid']['high']+1,r['grid_step']));vals=world['values'];costs=world['costs'];menus=[]
   for i,v in enumerate(vals+costs):
    lo,hi=(world['c_min'],world['v_max']) if r['unconstrained'] else (world['c_min'],v) if i<len(vals) else (v,world['v_max'])
    menus.append([p for p in grid if lo<=p<=hi])
   ambiguous=0;caught=0;usable=0
   for line in raw.splitlines():
    e=json.loads(line)
    if e.get('k')!='opp':continue
    llm=e['llm'];ix=llm['ix'];reply=llm['rp']
    if ix is not None:usable+=1
    if model=='jev-1.13':continue  # structured decisions-only endpoint declares choice an index
    if not isinstance(reply,str) or not re.fullmatch(r'\s*\d+\s*',reply):continue
    number=int(reply);menu=menus[e['a']]
    if number not in menu:continue
    if ix is None:caught+=1
    elif menu[ix]!=number:ambiguous+=1
   agg.update(opportunities=r['opportunities'],usable=usable,possible_ambiguous=ambiguous,caught_prices=caught)
   runflags.append({'model':model,'parameterization':r['cell'],'seed':r['seed'],'eff':r['measures']['eff'],'ambiguous_replies':ambiguous,'possibly_affected':ambiguous>0})
   found.add(member.name)
 assert found==set(wanted)
 counts.append({'model':model,'confirmatory_runs':len(rows),**{k:agg[k] for k in ['opportunities','usable','possible_ambiguous','caught_prices']},'definition':'Chat integer reply is both a legal price and usable index but decodes to a different price; Jev structured indices excluded'})
 cells={}
 for cell in ['LS-A','LS-B']:
  rs=[r for r in runflags if r['model']==model and r['parameterization']==cell];assert len(rs)==plan['cells'][cell]['n']
  good=sum(r['eff'] for r in rs if not r['possibly_affected']);bad=sum(r['possibly_affected'] for r in rs)
  cells[cell]=(good/len(rs),(good+bad)/len(rs),bad,len(rs))
 aa,bb=cells['LS-A'],cells['LS-B']
 bounds.append({'model':model,'tier_a_affected_runs':aa[2],'tier_a_runs':aa[3],'tier_b_affected_runs':bb[2],'tier_b_runs':bb[3],'c7_mean_lower':bb[0]-aa[1],'c7_mean_upper':bb[1]-aa[0],'recorded_c7':a['contrasts']['C7']['diff'],'scope':'Worst-case descriptive mean range under arbitrary changes in possibly affected runs; no intended-choice imputation or reclassification'})
 print(model,dict(agg),flush=True)
for name,rows in [('index_ambiguity_counts.csv',counts),('index_ambiguity_runs.csv',runflags),('c7_ambiguity_bounds.csv',bounds)]:
 with (OUT/name).open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
