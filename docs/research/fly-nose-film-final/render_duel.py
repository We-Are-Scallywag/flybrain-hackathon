"""Render a preregistered dual-beacon comparison from the recorded decision poses."""
import bisect
import gzip
import json
import subprocess
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, ImageDraw

from make_film import HERE, ROOT, BG, WHITE, QUIET, GOLD, TEAL, FPS, put
from render_hero import obstacles, PACKAGE, PINK

DATA=ROOT/'fly_nose_io/competition/navigation/dual/results'
SECONDS=23


def select_run():
    j=json.loads((DATA/'heldout.json').read_text())
    c=next(c for c in j['cases'] if c['outcomes']['connectome']['outcome']=='target'
           and c['outcomes']['strongest_rssi']['outcome']=='decoy')
    keys=('connectome','strongest_rssi')
    streams={}
    with gzip.open(DATA/'heldout-traces.jsonl.gz','rt') as f:
        for line in f:
            r=json.loads(line)
            if r['seed']==c['seed'] and r['policy'] in keys:
                points=[(0,c['start'])]+[(d[0],d[1:3]) for d in r['decisions']]
                points.append((c['outcomes'][r['policy']]['end_ms'],r['end_xy']))
                streams[r['policy']]=points
    return j,c,streams


def main():
    import math
    j,c,streams=select_run()
    pts=[xy for rows in streams.values() for _,xy in rows]+[c['target'],c['decoy']]
    xmin,ymin=(min(x[i] for x in pts)-.38 for i in [0,1])
    xmax,ymax=(max(x[i] for x in pts)+.38 for i in [0,1])
    scale=min(620/(xmax-xmin),345/(ymax-ymin))
    def xy(x):
        return (round(360+(x[0]-(xmin+xmax)/2)*scale),round(218-(x[1]-(ymin+ymax)/2)*scale))
    base=Image.new('RGB',(710,436),'#183333');d=ImageDraw.Draw(base)
    # The displayed map is shared viewer geometry, never a policy observation.
    with ZipFile(PACKAGE) as z:plan=json.loads(z.read('plan.json'))
    for b in obstacles(plan,False):
        co,si=math.cos(b.angle_rad),math.sin(b.angle_rad)
        poly=[xy((b.cx+u*b.width/2*co-v*b.depth/2*si,
                 b.cy+u*b.width/2*si+v*b.depth/2*co)) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        d.polygon(poly,fill='#435956',outline='#748982')
    for k in range(math.floor(xmin*4),math.ceil(xmax*4)):
        x,_=xy((k/4,ymin));d.line((x,0,x,436),fill='#25413e')
    for k in range(math.floor(ymin*4),math.ceil(ymax*4)):
        _,y=xy((xmin,k/4));d.line((0,y,710,y),fill='#25413e')
    for key,col in [('target',TEAL),('decoy',PINK)]:
        x,y=xy(c[key]);d.ellipse((x-11,y-11,x+11,y+11),outline=col,width=3)
        put(d,x-34,y+16,key.title(),18,col,'bold')
    sx,sy=xy(c['start']);put(d,sx-20,sy-31,'Start',17,QUIET)
    opts=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720','-r',str(FPS),
          '-i','-','-an','-c:v','libx264','-threads','4','-crf','19','-pix_fmt','yuv420p',str(HERE/'two-phone-trials.mp4')]
    longest=max(a[-1][0] for a in streams.values())
    with subprocess.Popen(opts,stdin=subprocess.PIPE) as proc:
        for fi in range(SECONDS*FPS):
            t=min(longest,max(0,int((fi/FPS-1.5)*longest/17.5)))
            im=Image.new('RGB',(1280,720),BG);d=ImageDraw.Draw(im)
            put(d,47,29,'TWO ENROLLED PHONES   /   KINEMATIC ROOM SIMULATION',18,TEAL,'mono')
            put(d,43,76,'Which phone does the robot actually reach?',48,WHITE,'serif')
            m=base.copy();md=ImageDraw.Draw(m)
            for policy,color in [('strongest_rssi',PINK),('connectome',TEAL)]:
                points=streams[policy]
                # Mark only actual decision poses and terminal pose; no live-speed interpolation.
                count=bisect.bisect_right([s[0] for s in points],t)
                path=[xy(p[1]) for p in points[:max(1,count)]]
                if len(path)>1:md.line(path,fill=color,width=4,joint='curve')
                x,y=path[-1];md.ellipse((x-6,y-6,x+6,y+6),fill=color)
            im.paste(m,(46,154))
            put(d,779,165,'48 held-out fields',33,WHITE,'serif')
            put(d,779,223,'Selector',18,QUIET)
            put(d,1017,223,'Target',18,TEAL)
            put(d,1138,223,'Decoy',18,PINK)
            for i,(key,label) in enumerate([('connectome','Fly circuit'),('strongest_rssi','Strongest RSSI'),
                                             ('exact_uuid','Exact UUID'),('rewired','Rewired')]):
                y=271+i*63; s=j['summary'][key]['outcomes']
                put(d,779,y,label,25,WHITE)
                put(d,1032,y,str(s.get('target',0)),29,TEAL,'bold')
                put(d,1153,y,str(s.get('decoy',0)),29,PINK,'bold')
            put(d,779,542,'Other outcomes: timeout or obstacle.',19,QUIET)
            put(d,47,613,'● Fly circuit',24,TEAL,'bold');put(d,225,613,'● Strongest RSSI',24,PINK,'bold')
            put(d,507,613,f'{t/1000:.2f} s',24,WHITE,'mono')
            put(d,779,613,'Same spatial fit in all four arms.',22,GOLD)
            put(d,47,677,f"Seed {c['seed']}  ·  Decoy power advantage {c['decoy_power_advantage_db']} dB  ·  Ground-truth paths viewed together  ·  Synthetic radio and motion",18,QUIET)
            proc.stdin.write(im.tobytes())
        proc.stdin.close()
        if proc.wait():raise RuntimeError('encoder failed')
    print(f"seed={c['seed']} frames={SECONDS*FPS} longest_ms={longest}")

if __name__=='__main__':
    main()
