"""Compare one contact response with the two previously frozen navigators."""
import argparse
import hashlib
import json
import multiprocessing as mp
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.stats import binomtest
from fly_nose.interface import OBSERVATION_KEYS, validate_action
from fly_nose.sim import LAYOUTS, Sim, make_field
from ..matched_search.run import one, write_csv
from .recovery import ContactSearch

HERE=Path(__file__).resolve().parent
GRID=[(r,d) for r in (.20,.35,.50) for d in (.6,1.2)]
REFERENCES={'rssi_filtered':(8,1.),'spatial':(1.3,.5)}
METRICS=('success','collisions','wrong_target','decoy_touched')


def run_new(field,config):
    sim=Sim(field)
    p=ContactSearch(*config,sim.learning_adverts())
    o=sim.reset(); digest=hashlib.sha256()
    while not sim.done:
        a=validate_action(p.act({k:o[k] for k in OBSERVATION_KEYS}))
        if a['seq']!=sim.tick or a['duration_ms'] not in (0,500):
            raise RuntimeError('invalid action lease or sequence')
        digest.update(a['action'][0].encode());o=sim.step(a)
    result=sim.result()
    for k in ('success','wrong_target','decoy_touched'):
        result[k]=int(result[k])
    return dict(field=field.field_id,layout=field.layout,field_seed=field.seed,arm='contact_search',
                setting_a=config[0],setting_b=config[1],**result,ticks=sim.tick,heard=p.observed,
                rejected=p.rejected,action_sha256=digest.hexdigest(),remembered_avoids=p.remembered_avoids)


def run_field(args):
    layout,seed,configs=args
    field=make_field(layout,seed)
    prior=[dict(one(field,a,c),remembered_avoids='') for a,c in REFERENCES.items()]
    return prior + [run_new(field,c) for c in configs]


def tally(rows):
    return {k:sum(r[k] for r in rows) for k in (*METRICS,'time_s','distance_m','stop_ticks')}


def select(rows):
    budget=sum(r['collisions'] for r in rows if r['arm']=='rssi_filtered')
    candidates=[]
    for config in GRID:
        group=[r for r in rows if r['arm']=='contact_search' and (r['setting_a'],r['setting_b'])==config]
        candidates.append(dict(config=list(config),**tally(group)))
    feasible=[r for r in candidates if r['collisions']<=budget]
    if feasible:
        winner=min(feasible,key=lambda r:(-r['success'],r['collisions'],r['time_s']))
    else:
        winner=min(candidates,key=lambda r:(r['collisions'],-r['success'],r['time_s']))
    return dict(config=winner['config'],contact_budget=budget,feasible_settings=len(feasible),grid=candidates)


def report(rows,out):
    by={(r['field'],r['arm']):r for r in rows}
    fields=sorted({r['field'] for r in rows});arms=(*REFERENCES,'contact_search')
    if len(fields)!=75 or len(by)!=len(rows) or len(rows)!=225:
        raise ValueError('require 75 matched fields and three complete arms')
    totals={a:tally([by[f,a] for f in fields]) for a in arms}
    cf,base=totals['contact_search'],totals['rssi_filtered']
    paired={}
    signs=[{'field':f} for f in fields]
    for ref in REFERENCES:
        summaries={}
        for metric in METRICS:
            deltas=np.array([by[f,'contact_search'][metric]-by[f,ref][metric] for f in fields])
            for row,d in zip(signs,deltas):
                row[f'{ref}_{metric}_delta']=int(d)
            rng=np.random.default_rng(1029);boot=np.zeros(10000)
            for layout in LAYOUTS:
                vals=deltas[[by[f,ref]['layout']==layout for f in fields]]
                boot+=vals[rng.integers(len(vals),size=(10000,len(vals)))].sum(axis=1)
            greater,less=int((deltas>0).sum()),int((deltas<0).sum())
            statistic=dict(greater=greater,tied=int((deltas==0).sum()),less=less,
                delta_per_field=float(deltas.mean()),ci95_per_field=list(np.percentile(boot/len(fields),[2.5,97.5])))
            if metric=='success':
                statistic['exact_p']=float(binomtest(greater,greater+less).pvalue) if greater+less else 1.
            summaries[metric]=statistic
        paired[ref]=summaries
    layout_totals={a:{l:tally([by[f,a] for f in fields if by[f,a]['layout']==l]) for l in LAYOUTS} for a in arms}
    s=dict(primary_panel_pass=cf['success']>base['success'] and cf['collisions']<=base['collisions'],
           fields=len(fields),totals=totals,paired_differences=paired,by_layout=layout_totals)
    (out/'summary.json').write_text(json.dumps(s,indent=2)+'\n');write_csv(out/'field_deltas.csv',signs)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('split',choices=('train','heldout'))
    parser.add_argument('--workers',type=int,default=8)
    parser.add_argument('--output',type=Path,default=HERE/'results')
    args=parser.parse_args();out=args.output;out.mkdir(parents=True,exist_ok=True)
    if args.split=='train':
        layouts,seeds,configs=LAYOUTS[:3],range(100,106),GRID
    else:
        layouts,seeds,configs=LAYOUTS,range(91000,91015),[json.loads((out/'selected.json').read_text())['config']]
    jobs=[(l,s,configs) for l in layouts for s in seeds];t=perf_counter()
    with mp.get_context('fork').Pool(args.workers) as pool:
        rows=[r for chunk in pool.imap(run_field,jobs) for r in chunk]
    write_csv(out/f'{args.split}.csv',rows)
    if args.split=='train':
        (out/'selected.json').write_text(json.dumps(select(rows),indent=2)+'\n')
    else:
        report(rows,out)
    print(f'{args.split}: {len(rows)} runs in {perf_counter()-t:.2f} s')

if __name__=='__main__':
    main()
