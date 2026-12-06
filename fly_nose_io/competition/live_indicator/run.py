"""Sensor-only, synchronous enrolled HCI window indicator on Linux. No actuator API."""
import argparse
import asyncio
import hashlib
import json
import os
import time
from pathlib import Path

from fly_nose_io.competition.linux_ble.capture import capture
from fly_nose_io.competition.linux_ble.discriminate import score_capture
from fly_nose_io.replay import canonical, windows


def winner(values, threshold):
    candidates=[(v,role) for v,role in zip(values,('target','decoy')) if v is not None and v>=threshold]
    if not candidates:
        return 'abstain'
    if len(candidates)==2 and candidates[0][0]==candidates[1][0]:
        return 'tie'
    return max(candidates)[1]


class Indicator:
    def __init__(self, ids, model, sink, verbose=False):
        self.ids=tuple(map(canonical,ids))
        if not 1 <= len(self.ids) <= 2 or len(set(self.ids)) != len(self.ids):
            raise ValueError('enroll one target and optionally a distinct decoy')
        self.model,self.sink,self.verbose=model,sink,verbose
        self.epoch=None
        self.previous=-1
        self.end=500
        self.packets=[]
        self.last=[None] * len(self.ids)
        self.teaching_end=None

    def receive(self,row):
        began=time.monotonic_ns()
        now=row['timestamp_ms']
        if self.epoch is None:
            if row!={'type':'tick','timestamp_ms':0}:
                raise ValueError('capture must begin with zero tick')
            self.epoch=began
        if type(now) is not int or now<self.previous:
            raise ValueError('invalid capture clock')
        self.previous=now
        if row['type']=='packet' and row['session_id'] not in self.ids:
            raise ValueError('capture emitted an unenrolled row')
        if row['type'] not in ('tick','packet'):
            raise ValueError('unexpected record')
        # Close [start,end) before appending a packet at exactly end.
        while now>=self.end:
            self._close(now,began)
            self.end+=500
            self.packets=[]
        if row['type']=='packet':
            self.packets.append(dict(row,timestamp_ms=now-(self.end-500)))
            self.last[self.ids.index(row['session_id'])]=now

    def _close(self,closing_row,callback_ns):
        from fly_nose.encoder import Advert
        rows=[{'type':'tick','timestamp_ms':0},*self.packets,{'type':'tick','timestamp_ms':500}]
        observations=[next(windows(rows,s,self.ids)) for s in self.ids]
        counts=[r['packet_count'] for r in observations]
        levels=[r['median_rssi_dbm'] for r in observations]
        adverts=[[Advert(('uuid:'+s,),v)] if v is not None else [] for s,v in zip(self.ids,levels)]
        inference_begin=time.monotonic_ns()
        if self.teaching_end is None and adverts[0]:
            self.model.learn(adverts[0])
            if self.model.pattern.any():
                self.teaching_end=self.end
        values=[None] * len(self.ids)
        indices=[i for i,a in enumerate(adverts) if a and self.teaching_end is not None]
        if indices:
            smells=self.model.sniff_many([adverts[i] for i in indices])
            for i,s in zip(indices,smells,strict=True):
                values[i]=float(s.approach)
        result=dict(end_ms=self.end,counts=counts,median_rssi_dbm=levels,fly_similarity=values,
                    scored=self.teaching_end is not None and self.end>self.teaching_end,
                    selected={'fly':winner(values,.5),'strongest':winner(levels,-127),
                              'exact':'target' if counts[0] else 'abstain'})
        ready=time.monotonic_ns()
        record=dict(**result,last_packet_age_ms=[self.end-t if t is not None else None for t in self.last],
                    teaching_end_ms=self.teaching_end,closing_row_ms=closing_row,
                    callback_monotonic_ns=callback_ns,decision_monotonic_ns=ready,
                    decision_utc_ns=time.time_ns(),callback_to_decision_ms=(ready-callback_ns)/1e6,
                    end_to_decision_ms=(ready-self.epoch)/1e6-self.end,
                    scoring_ms=(ready-inference_begin)/1e6)
        self.sink.write(json.dumps(record,separators=(',',':'),allow_nan=False)+'\n');self.sink.flush()
        if self.verbose:
            print(f"{self.end:6} ms  n={counts} dBm={levels} similarity={values}  {result['selected']['fly']}",flush=True)


def audit(directory,model_factory):
    import numpy as np
    meta=json.loads((directory/'capture.json').read_text());raw=(directory/'enrolled.jsonl').read_bytes()
    rows=list(map(json.loads,raw.splitlines()))
    ids=meta['enrollments']
    decoy=ids[1] if len(ids)==2 else None
    replay=score_capture(rows,ids[0],decoy,model_factory())
    online=list(map(json.loads,(directory/'decisions.jsonl').read_text().splitlines()))
    if len(online)!=len(replay['windows']) or len(online)!=meta['duration_ms']//500:
        raise ValueError('incomplete decision record')
    contacts=[]
    last_seen=[None] * len(ids)
    for row in rows:
        if row['type']=='packet':
            contacts.append((row['timestamp_ms'],meta['enrollments'].index(row['session_id'])))
    previous_callback=previous_ready=0
    pending=iter(contacts);next_packet=next(pending,None)
    max_error=0.
    for r,oracle in zip(online,replay['windows'],strict=True):
        while next_packet is not None and next_packet[0]<r['end_ms']:
            at,which=next_packet;last_seen[which]=at;next_packet=next(pending,None)
        ages=[r['end_ms']-v if v is not None else None for v in last_seen]
        callback,ready=r['callback_monotonic_ns'],r['decision_monotonic_ns']
        if (r['last_packet_age_ms']!=ages or callback<previous_callback or ready<previous_ready
                or not callback<=ready<=meta['capture_return_monotonic_ns']):
            raise ValueError('invalid online packet age or decision clock')
        previous_callback,previous_ready=callback,ready
        for key in ('counts','median_rssi_dbm','selected','scored','end_ms'):
            if r[key]!=oracle[key]:
                raise ValueError(f'online/replay mismatch at {r["end_ms"]} in {key}')
        for a,b in zip(r['fly_similarity'],oracle['fly_similarity'],strict=True):
            if (a is None)!=(b is None):
                raise ValueError('online/replay missing-score mismatch')
            if a is not None:
                max_error=max(abs(a-b),max_error)
    if max_error>1e-6 or online[-1]['teaching_end_ms']!=replay['teaching_end_ms']:
        raise ValueError('online/replay teaching or numerical disagreement')
    def stats(key, records):
        vals=[r[key] for r in records]
        return dict(n=len(vals),p50=float(np.median(vals)),p95=float(np.percentile(vals,95)),maximum=max(vals)) if vals else None
    active=[r for r in online if any(v is not None for v in r['fly_similarity'])]
    return dict(windows=len(online),raw_sha256=hashlib.sha256(raw).hexdigest(),identity='operator-enrolled service UUIDs',
                enrolled_reports=[sum(r['counts'][i] for r in online) for i in range(len(ids))],
                empty_windows=[sum(r['counts'][i]==0 for r in online) for i in range(len(ids))],
                teaching_end_ms=replay['teaching_end_ms'],selected_after_teaching=replay['summary'],
                online_replay_max_abs_score_error=max_error,
                computed_before_capture_return=sum(r['decision_monotonic_ns']<=meta['capture_return_monotonic_ns'] for r in online),
                callback_to_decision_ms=stats('callback_to_decision_ms',online),
                signal_present_callback_to_decision_ms=stats('callback_to_decision_ms',active),
                nominal_window_end_to_decision_ms=stats('end_to_decision_ms',online))


def factory():
    from fly_nose.model import FlyNose,load_variant
    return FlyNose(load_variant('connectome'),seed=0)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path)
    p.add_argument('--target',type=canonical,required=True);p.add_argument('--decoy',type=canonical)
    p.add_argument('--duration-ms',type=int,default=20000);p.add_argument('--adapter',type=int,default=0)
    p.add_argument('--sudo-filter',action='store_true');p.add_argument('--verbose',action='store_true')
    a=p.parse_args();ids=[a.target] if a.decoy is None else [a.target,a.decoy]
    if a.target==a.decoy or not 500<=a.duration_ms<=3_600_000 or a.duration_ms%500 or not 0<=a.adapter<=65534:
        p.error('invalid or duplicate enrollment, adapter, or duration (must be whole 500 ms windows)')
    partial=a.output.with_name(a.output.name+'.partial')
    if a.output.exists():p.error('output already exists')
    partial.mkdir(parents=True,exist_ok=False)
    model=factory()
    with (partial/'enrolled.jsonl').open('x') as out,(partial/'decisions.jsonl').open('x') as decisions:
        indicator=Indicator(ids,model,decisions,a.verbose)
        started=time.time_ns()
        asyncio.run(capture(a.adapter,ids,a.duration_ms,out,a.sudo_filter,on_row=indicator.receive))
        returned=time.monotonic_ns()
    from fly_nose.build import pack_file
    meta=dict(source='physical-linux-hci',adapter=a.adapter,duration_ms=a.duration_ms,enrollments=ids,
              capture_call_utc_ns=started,capture_return_monotonic_ns=returned,network_seed=0,
              model_pack_sha256=hashlib.sha256(pack_file().read_bytes()).hexdigest())
    (partial/'capture.json').write_text(json.dumps(meta,indent=2)+'\n')
    result=audit(partial,factory)
    (partial/'audit.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    os.rename(partial,a.output)
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=='__main__':
    main()
