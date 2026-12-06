"""Recount outcomes from frozen rows without loading a simulator or neural network."""
import csv
import math
from pathlib import Path

HERE=Path(__file__).resolve().parent


def read(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def main():
    rows=read(HERE/'results/heldout.csv')
    assert len(rows)==300
    by={(r['field'],r['arm']):r for r in rows}
    assert len(by)==300
    policy_names={'spatial','spatial_fly','spatial_rewired','rssi_filtered'}
    fields={f'{layout}-{seed}' for layout in ('open','partial','office','two_walls','venue')
            for seed in range(81000,81015)}
    assert set(by)=={(f,a) for f in fields for a in policy_names}
    for row in rows:
        assert (float(row['final_dist_target'])<=.5)==bool(int(row['success']))
        assert float(row['time_s'])==.5*int(row['ticks'])<=180
        assert int(row['success']) or float(row['time_s'])==180
    signs=read(HERE/'results/field_signs.csv')
    assert len(signs)==75 and {r['field'] for r in signs}==fields
    for row in signs:
        for key,val in row.items():
            if key=='field':
                continue
            a,b=key.split('_minus_');f=row['field']
            assert int(val)==int(by[f,a]['success'])-int(by[f,b]['success'])
    prior=read(HERE.parents[2]/'flybrain/demos/fly-nose/results/pop/trials.csv')
    reference={(r['field_id'],float(r['hold']),float(r['gain'])):r for r in prior
               if r['split']=='train' and r['policy']=='rssi_filtered'}
    local=[r for r in read(HERE/'results/train.csv') if r['arm']=='rssi_filtered']
    assert len(local)==len(reference)==108
    for row in local:
        match=reference[row['field'],float(row['setting_a']),float(row['setting_b'])]
        for key in ('success','time_s','wrong_target','decoy_touched','collisions','stop_ticks'):
            assert row[key]==match[key]
        for key in ('distance_m','final_dist_target','final_dist_decoy'):
            assert math.isclose(float(row[key]),float(match[key]),rel_tol=0,abs_tol=1e-12)
    print('300 geometric outcomes, all 75 paired sign rows, 108 upstream filtered training results verified.')


if __name__=='__main__':
    main()
