"""Independent count and split checks using only saved CSV and JSON files."""
import csv
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent


def read_csv(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def main():
    results=HERE/'results'
    held=read_csv(results/'heldout.csv');training=read_csv(results/'train.csv')
    summary=json.loads((results/'summary.json').read_text());settings=json.loads((results/'selected.json').read_text())
    refs=('spatial','rssi_filtered');arms=(*refs,'contact_search')
    layouts=('open','partial','office','two_walls','venue')
    fields={f'{l}-{s}' for l in layouts for s in range(91000,91015)}
    by={(r['field'],r['arm']):r for r in held}
    assert len(by)==len(held)==225 and set(by)=={(f,a) for f in fields for a in arms}
    assert len(training)==144 and {r['field'] for r in training}=={f'{l}-{s}' for l in layouts[:3] for s in range(100,106)}
    for row in held:
        assert (float(row['final_dist_target'])<=.5)==bool(int(row['success']))
        assert float(row['time_s'])==int(row['ticks'])*.5<=180
        assert int(row['success']) or float(row['time_s'])==180
        if row['arm']=='contact_search':
            assert list(map(float,(row['setting_a'],row['setting_b'])))==settings['config']
    total={}
    for arm in arms:
        total[arm]={k:sum(int(r[k]) for r in held if r['arm']==arm) for k in ('success','collisions','wrong_target','decoy_touched')}
        assert all(summary['totals'][arm][k]==v for k,v in total[arm].items())
    new=total['contact_search'];base=total['rssi_filtered']
    assert (new['success']>base['success'] and new['collisions']<=base['collisions'])==summary['primary_panel_pass']
    deltas=read_csv(results/'field_deltas.csv')
    assert len(deltas)==75 and {r['field'] for r in deltas}==fields
    for r in deltas:
        for ref in refs:
            for key in new:
                assert int(r[ref+'_'+key+'_delta'])==int(by[r['field'],'contact_search'][key])-int(by[r['field'],ref][key])
    previous=read_csv(HERE.parent/'matched_search/results/train.csv')
    frozen={(r['field'],r['arm'],float(r['setting_a']),float(r['setting_b'])):r for r in previous}
    count=0
    for r in training:
        if r['arm'] in refs:
            key=(r['field'],r['arm'],float(r['setting_a']),float(r['setting_b']))
            assert all(r[c]==frozen[key][c] for c in ('success','collisions','wrong_target','decoy_touched','action_sha256'))
            count+=1
    assert count==36
    print('225 independently scored end poses, 75 paired field rows, 36 frozen control trajectories and joint criterion verified.')

if __name__=='__main__':
    main()
