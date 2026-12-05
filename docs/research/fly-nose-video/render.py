"""Render an overhead cut from saved simulation records and the captured floor plan."""
from bisect import bisect_right
from functools import lru_cache
import gzip
import hashlib
import json
import math
from pathlib import Path
import subprocess
import zipfile

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parent
ROOM = ROOT.parents[2] / 'fly_nose_io/rooms/50x10kh6/openplan3d-project.zip'
CAPTURE = json.loads(zipfile.ZipFile(ROOM).read('plan.json'))
FPS = 24
BG, PAPER, MUTED = '#11191c', '#f1f2e7', '#afbfba'
TEAL, GOLD, PINK = '#79f3c6', '#ffce72', '#dc9bc3'
LINE, WALL, FURN = '#344649', '#90a5a0', '#354842'
NAMES = ('arrival', 'timeout', 'obstacle')
RUNS = {k: json.loads(gzip.decompress((ROOT / (k + '.json.gz')).read_bytes())) for k in NAMES}
for r in RUNS.values():
    assert r['synthetic'] and r['environment']['package_sha256'] == hashlib.sha256(ROOM.read_bytes()).hexdigest()
assert RUNS['arrival']['success'] and not RUNS['timeout']['success']
assert RUNS['obstacle']['interventions'][0]['reason'] == 'obstacle'


@lru_cache(None)
def font(size, style):
    name = {'title': 'LiberationSans-Bold', 'body': 'LiberationSans-Regular',
            'mono': 'LiberationMono-Regular'}[style]
    return ImageFont.truetype(name+'.ttf', size)


def text(draw, point, message, size, color=PAPER, style='body'):
    draw.text(point, message, fill=color, font=font(size, style), anchor='lt')


def floor(size, bounds):
    """Make a clipped layer so out-of-arena walls cannot overwrite the telemetry."""
    image = Image.new('RGB', size, '#1a2526')
    draw = ImageDraw.Draw(image)
    left, bottom, right, top = bounds
    scale = min((size[0]-24)/(right-left), (size[1]-24)/(top-bottom))
    def px(x, y):
        return (round((x-(right+left)/2)*scale + size[0]/2),
                round(((top+bottom)/2-y)*scale + size[1]/2))
    for k in range(-30, 31):
        draw.line([px(k,-30),px(k,30)], fill='#253333')
        draw.line([px(-30,k),px(30,k)], fill='#253333')
    for obj in CAPTURE['furniture']:
        angle = -obj['angle']
        x, y = obj['center']['x'], -obj['center']['y']
        corners = []
        for u, v in ((-1,-1),(1,-1),(1,1),(-1,1)):
            u, v = u*obj['width']/2, v*obj['depth']/2
            corners.append(px(x+u*math.cos(angle)-v*math.sin(angle), y+u*math.sin(angle)+v*math.cos(angle)))
        draw.polygon(corners, fill=FURN, outline='#697e71')
    for w in CAPTURE['walls']:
        draw.line([px(w[e]['x'], -w[e]['y']) for e in ('start', 'end')],
                  fill=WALL, width=max(1,round(w['thickness']*scale)))
    return image, px


def bar(draw, x, y, width, color):
    draw.line((x,y,x+width,y), fill=color, width=2)


def chip(draw, x, y, label, color):
    draw.ellipse((x,y+2,x+10,y+12), fill=color)
    text(draw,(x+18,y),label,17,color)


@lru_cache(None)
def intro():
    im = Image.new('RGB',(1280,720), BG)
    d = ImageDraw.Draw(im)
    text(d,(50,58),'FLY NOSE     /     FIELD REPLAY',19,TEAL,'mono')
    bar(d,50,106,1180,LINE)
    text(d,(48,158),'A fly circuit',81,PAPER,'title')
    text(d,(48,245),'in a virtual dog',81,PAPER,'title')
    text(d,(52,367),'Can it approach an enrolled phone',31,PAPER)
    text(d,(52,411),'from its Bluetooth readings?',31,PAPER)
    text(d,(52,544),'Real room capture',23,TEAL)
    text(d,(52,584),'Simulated radio, poses and motion',23,MUTED)
    pts=[(w[e]['x'],-w[e]['y']) for w in CAPTURE['walls'] for e in ('start','end')]
    xs,ys=zip(*pts)
    layer,px=floor((510,490),(min(xs),min(ys),max(xs),max(ys)))
    dl=ImageDraw.Draw(layer)
    left,bottom,right,top=RUNS['arrival']['environment']['arena_xyxy_m']
    dl.rectangle([px(left,top),px(right,bottom)],outline=GOLD,width=3)
    im.paste(layer,(720,140))
    text(d,(720,654),'OPENPLAN3D   /   TRIAL AREA IN GOLD',16,MUTED,'mono')
    return im


HEADLINES = {'arrival':'Target straight ahead','timeout':'A harder starting position','obstacle':'An independent stop'}
QUESTIONS = {'arrival':'The enrolled phone starts 1.00 m ahead.',
             'timeout':'Same circuit. The target starts 2.30 m away.',
             'obstacle':'A scripted probe keeps requesting forward.'}
DETAILS = {'arrival':'Circuit f48da07','timeout':'Circuit f48da07','obstacle':'Scripted forward probe'}


@lru_cache(None)
def canvas(name):
    r=RUNS[name]
    im=Image.new('RGB',(1280,720),BG)
    d=ImageDraw.Draw(im)
    text(d,(45,38),'FLY NOSE    /    LOGGED REPLAY',17,TEAL,'mono')
    text(d,(923,38),'SIMULATED RADIO + MOTION',17,MUTED,'mono')
    text(d,(43,83),HEADLINES[name],51,PAPER,'title')
    text(d,(45,151),QUESTIONS[name],23,MUTED)
    bar(d,45,194,1190,LINE)
    # Close-up includes both sources and a metre ruler. The intro shows the full plan.
    bounds = (-1,4.5,2.1,8.2) if name=='arrival' else (1.3,5.2,5,7.9)
    layer,px=floor((720,390),bounds)
    draw=ImageDraw.Draw(layer)
    for key, color in [('target_xy_m',GOLD),('decoy_xy_m',PINK)]:
        x,y=px(*r['environment'][key])
        draw.rounded_rectangle((x-6,y-11,x+6,y+11),radius=3,fill=BG,outline=color,width=2)
        draw.ellipse((x-1,y+5,x+1,y+7),fill=color)
        if key=='target_xy_m':
            rad=abs(px(r['success_radius_m'],0)[0]-px(0,0)[0])
            draw.ellipse((x-rad,y-rad,x+rad,y+rad),outline=color)
    scale=abs(px(1,0)[0]-px(0,0)[0])
    draw.line((18,366,18+scale,366),fill=PAPER,width=2)
    text(draw,(18,341),'1 m',16,PAPER,'mono')
    im.paste(layer,(45,216))
    chip(d,45,624,'Dog pose',TEAL);chip(d,190,624,'Enrolled phone',GOLD);chip(d,386,624,'Decoy phone',PINK)
    text(d,(45,677),'Captured geometry  /  Selected starting positions  /  Top-down view',17,MUTED)
    text(d,(805,220),DETAILS[name].upper(),18,TEAL,'mono')
    return im,px


def prior(rows, t):
    return bisect_right([row['timestamp_ms'] for row in rows],t)-1


def scene(name, t):
    r=RUNS[name]; base,px=canvas(name)
    im=base.copy();d=ImageDraw.Draw(im)
    idx=prior(r['trace'],t); loc=r['trace'][idx]
    path=[(45+px(*q['xy_m'])[0],216+px(*q['xy_m'])[1]) for q in r['trace'][:idx+1]]
    if len(path)>1: d.line(path, fill=TEAL,width=5)
    x,y=path[-1]; angle=loc['heading_rad']
    def rot(u,v):
        return (x+u*math.cos(angle)-v*math.sin(angle), y-u*math.sin(angle)-v*math.cos(angle))
    d.polygon([rot(12,0),rot(-8,8),rot(-5,0),rot(-8,-8)],fill=TEAL,outline=BG)
    text(d,(802,260),f"{t/1000:05.2f} s",54,PAPER,'title')
    text(d,(805,330),'SIMULATION CLOCK',16,MUTED,'mono')
    bar(d,805,369,419,LINE)
    obs_index=prior(r['observations'],t)
    obs=r['observations'][obs_index] if obs_index>=0 else None
    sig='Collecting…' if obs is None else f"{obs['median_rssi_dbm']} dBm  /  {obs['packet_count']} reports"
    text(d,(805,394),'TARGET WINDOW',16,MUTED,'mono')
    text(d,(805,423),sig,26,PAPER)
    idx_action=prior(r['actions'],t)
    last=r['actions'][idx_action] if idx_action>=0 else None
    cmd='Awaiting command' if last is None else f"{last['action'].upper()}  /  {last['duration_ms']} ms"
    text(d,(805,482),'LATEST REQUEST',16,MUTED,'mono')
    text(d,(805,511),cmd,26,PAPER)
    state=loc['motion'].upper()
    if name=='arrival' and t>=r['arrival_time_ms']: state='ARRIVED  /  0.93 m traveled'
    if name=='timeout' and t>=r['trace'][-1]['timestamp_ms']: state='TIMED OUT  /  0.15 m traveled'
    if name=='obstacle' and t>=r['interventions'][0]['timestamp_ms']: state='STOP at 2.20 s  /  1.02 m traveled'
    text(d,(805,571),'RECEIVER / OUTCOME',16,MUTED,'mono')
    text(d,(805,600),state,23,GOLD if 'STOP' in state or 'TIMED' in state else TEAL,'title')
    return im


def frames():
    for _ in range(3*FPS): yield intro()
    # Playback duration, simulated end, and final-frame hold for each experiment.
    for name,length,end,hold in [('arrival',5,4050,2),('timeout',6,15000,2),('obstacle',4,3000,3)]:
        for i in range(length*FPS):
            t=round(i*end/(length*FPS-1))
            yield scene(name,t)
        for _ in range(hold*FPS): yield scene(name,end)


if __name__=='__main__':
    out=ROOT/'fly-nose-replay.mp4'
    cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720',
         '-r',str(FPS),'-i','-','-an','-c:v','libx264','-preset','veryfast','-crf','19',
         '-pix_fmt','yuv420p','-movflags','+faststart',str(out)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as video:
        for image in frames():
            video.stdin.write(image.tobytes())
        video.stdin.close()
        if video.wait(): raise SystemExit('ffmpeg encoding failed')
