"""Evaluate each arm with Brian's model, simulator and geometric scoring."""
import argparse
import csv
import hashlib
import json
import multiprocessing as mp
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.stats import binomtest
from fly_nose.interface import OBSERVATION_KEYS, TARGET_ID, validate_action
from fly_nose.policies import GRID, RssiFiltered
from fly_nose.sim import LAYOUTS, Sim, make_field
from .policy import Spatial, gate_bank

HERE = Path(__file__).resolve().parent
SPATIAL_GRID = [(spacing, novelty) for spacing in (.8, 1.3, 1.8) for novelty in (.5, 1.5)]
ARMS = ('rssi_filtered', 'spatial', 'spatial_fly', 'spatial_rewired')
COMPARISONS = [('spatial','rssi_filtered'), ('spatial_fly','spatial'), ('spatial_fly','spatial_rewired')]


def one(field, arm, config):
    sim = Sim(field)
    teaching = sim.learning_adverts()
    if arm == 'rssi_filtered':
        policy = RssiFiltered(*config, seed=0)
        policy.reset(teaching)
    else:
        variant = {'spatial':None, 'spatial_fly':'connectome', 'spatial_rewired':'rewired'}[arm]
        policy = Spatial(*config, variant, teaching)
    obs = sim.reset()
    digest = hashlib.sha256()
    while not sim.done:
        # The policy receives the port, never the simulator's unrestricted observation object.
        command = validate_action(policy.act({key:obs[key] for key in OBSERVATION_KEYS}))
        if command['seq'] != sim.tick or command['duration_ms'] not in (0,500):
            raise RuntimeError('unmatched action sequence or motion budget')
        digest.update(command['action'][0].encode())
        obs = sim.step(command)
    result = sim.result()
    for key in ('success','wrong_target','decoy_touched'):
        result[key] = int(result[key])
    return dict(field=field.field_id, layout=field.layout, field_seed=field.seed, arm=arm,
                setting_a=config[0], setting_b=config[1], **result, ticks=sim.tick,
                heard=getattr(policy,'observed',''), rejected=getattr(policy,'rejected',''),
                action_sha256=digest.hexdigest())


def work(args):
    layout, seed, methods = args
    field = make_field(layout,seed)
    return [one(field,arm,config) for arm,configs in methods.items() for config in configs]


def write_csv(path, rows):
    with path.open('w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def choose(rows, arm, grid):
    def score(pair):
        subset=[r for r in rows if r['arm']==arm and (r['setting_a'],r['setting_b'])==tuple(pair)]
        return sum(r['success'] for r in subset), -sum(r['time_s'] for r in subset)
    return max(grid,key=score)


def summarize(rows, out):
    by = {(r['field'],r['arm']):r for r in rows}
    fields = sorted({r['field'] for r in rows})
    if len(fields)!=75 or len(by)!=len(rows) or len(rows)!=300:
        raise ValueError('incomplete or repeated paired trial')
    result = {'fields':len(fields),'by_arm':{},'contrasts':{}}
    for arm in ARMS:
        arm_rows = [by[f,arm] for f in fields]
        result['by_arm'][arm] = {k:sum(r[k] for r in arm_rows) for k in ('success','wrong_target','decoy_touched','collisions','stop_ticks')}
        for name in ('rejected','heard'):
            result['by_arm'][arm][name] = (sum(r[name] for r in arm_rows)
                                           if all(r[name] != '' for r in arm_rows) else None)
        result['by_arm'][arm]['success_by_layout'] = {layout:sum(r['success'] for r in arm_rows if r['layout']==layout) for layout in LAYOUTS}
    signs = [{'field':f} for f in fields]
    for a,b in COMPARISONS:
        label=f'{a}_minus_{b}'
        diff=np.array([by[f,a]['success']-by[f,b]['success'] for f in fields])
        for r,v in zip(signs,diff):
            r[label]=int(v)
        rng=np.random.default_rng(1729)
        boot=np.zeros(10000)
        for layout in LAYOUTS:
            sample=diff[[by[f,a]['layout']==layout for f in fields]]
            boot+=sample[rng.integers(len(sample),size=(10000,len(sample)))].sum(axis=1)
        wins,losses=int((diff>0).sum()),int((diff<0).sum())
        result['contrasts'][label] = dict(wins=wins,ties=int((diff==0).sum()),losses=losses,
            difference_pp=float(100*diff.mean()),ci95_pp=list(np.percentile(100*boot/len(fields),[2.5,97.5])),
            exact_p=float(binomtest(wins,wins+losses).pvalue) if wins+losses else 1.,
            identical_commands=sum(by[f,a]['action_sha256']==by[f,b]['action_sha256'] for f in fields))
    write_csv(out/'field_signs.csv', signs)
    (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('split',choices=('train','heldout'))
    p.add_argument('--workers',type=int,default=8)
    p.add_argument('--output',type=Path,default=HERE/'results')
    args=p.parse_args(); out=args.output; out.mkdir(parents=True,exist_ok=True)
    started=perf_counter()
    if args.split=='train':
        layouts,seeds=LAYOUTS[:3],range(100,106)
        methods={arm:GRID if arm=='rssi_filtered' else SPATIAL_GRID for arm in ARMS}
    else:
        config=json.loads((out/'selected.json').read_text())
        layouts,seeds=LAYOUTS,range(81000,81015)
        methods={arm:[config[arm]] for arm in ARMS}
    for variant in ('connectome','rewired'):
        gate_bank(variant,TARGET_ID)  # immutable 81 x 81 public-model lookups inherited on fork
    tasks=[(layout,seed,methods) for layout in layouts for seed in seeds]
    with mp.get_context('fork').Pool(args.workers) as pool:
        rows=[r for batch in pool.imap(work,tasks) for r in batch]
    write_csv(out/f'{args.split}.csv',rows)
    if args.split=='train':
        winning=choose(rows,'spatial',SPATIAL_GRID)
        config={arm:winning for arm in ARMS};config['rssi_filtered']=(8,1.)
        config['recounted_filtered_train_winner']=choose(rows,'rssi_filtered',GRID)
        (out/'selected.json').write_text(json.dumps(config,indent=2)+'\n')
    else:
        summarize(rows,out)
    print(f'{args.split}: {len(rows)} trials, {len(tasks)} paired fields, {perf_counter()-started:.2f} s',flush=True)

if __name__=='__main__':
    main()
