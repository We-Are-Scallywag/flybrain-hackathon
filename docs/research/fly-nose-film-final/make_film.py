"""Assemble the evidence cut using recorded clips, saved results and line-aligned audio."""
import argparse
import json
import math
import subprocess
import tempfile
import textwrap
import wave
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
ROOT = HERE.parents[2]
SOURCE = RESEARCH / 'fly-nose-video'
FPS = 24
W, H = 1280, 720
TOP = 612
BG, WHITE, INK = '#0e2626', '#f2f1db', '#142f2d'
TEAL, GOLD, QUIET = '#80debf', '#f4c86c', '#b6c7bd'
PAPER, RULE = '#e6e8d7', '#59736a'
CLIPS = {'room1':('fly-nose-replay.mp4',0,10),'room2':('fly-nose-replay.mp4',10,8),
         'room3':('fly-nose-replay.mp4',18,7),'gait':('bittle-gait-stop.mp4',0,12), 'hero':('heldout-3d.mp4',0,24), 'duel':('two-phone-trials.mp4',0,23)}

@lru_cache(None)
def font(size, family='sans'):
    files = {'sans':'LiberationSans-Regular.ttf', 'bold':'LiberationSans-Bold.ttf',
             'serif':'LiberationSerif-Regular.ttf', 'mono':'LiberationMono-Regular.ttf'}
    return ImageFont.truetype(files[family],size)


def put(d, x, y, message, size=28, color=WHITE, family='sans'):
    d.text((x,y), message, fill=color, font=font(size,family), anchor='lt')


def frame(scene):
    img=Image.new('RGB',(W,H),BG)
    d=ImageDraw.Draw(img)
    if scene == 'open':
        robot=Image.open(ROOT/'fly_nose_io/models/bittle_x_v2/preview.png').convert('RGB')
        robot=ImageOps.fit(robot,(545,438))
        img.paste(robot,(676,63))
        put(d,62,80,'FLY NOSE   /   BIOCOMPUTE',21,TEAL,'mono')
        put(d,57,171,'Borrowing a',82,WHITE,'serif')
        put(d,57,268,'fly’s nose',102,WHITE,'serif')
        put(d,64,428,'BLE recognition and robot search',29,QUIET)
        put(d,679,519,'Bittle X V2   /   photo-based model',21,QUIET)
        return img
    if scene == 'cells':
        source=Image.open(SOURCE/'kenyon-replay.png').convert('RGB')
        panel=ImageOps.contain(source,(W,TOP))
        img.paste(panel,((W-panel.width)//2,0))
        return img
    heads={'circuit':('Circuit extraction','Right-hemisphere fly wiring'),
           'controls':('Recognition experiment','Does connectivity change the score?'),
           'navigation':('Held-out navigation','Which controller finds the phone?'),
           'compute':('On-site ARM CPU','Same circuit, sparse computation'),
           'phone':('Portable replay','A circuit small enough to carry'),
           'close':('Fly Nose','One circuit, two different jobs')}
    tag,title=heads[scene]
    put(d,62,53,tag.upper(),21,TEAL,'mono')
    put(d,59,107,title,59,WHITE,'serif')
    d.line((62,202,1218,202),fill=RULE,width=1)
    if scene=='circuit':
        r=json.loads((RESEARCH/'fly-nose-device/results.json').read_text())
        for x,num,label in [(62,f"{r['neurons']:,}",'selected neurons'),(460,f"{r['pairs']:,}",'signed neuron pairs'),(871,f"{r['synapses']:,}",'counted synapses')]:
            put(d,x,246,num,67,WHITE,'serif'); put(d,x,326,label,23,QUIET)
        put(d,62,430,'Receptor input  →  Antennal lobe  →  Mushroom body',33,GOLD)
        put(d,62,492,'FlyWire v783  ·  Pair threshold ≥ 5 synapses  ·  16 rate updates',24,QUIET)
    elif scene=='controls':
        put(d,62,241,'Mean target / decoy score',28,QUIET)
        put(d,688,241,'Held-out rank accuracy',28,QUIET)
        for i,(name,value) in enumerate([('Fly',4.66),('Rewired',2.38),('Random',3.98)]):
            y=305+i*63
            put(d,62,y,name,26,WHITE)
            d.rectangle((199,y+3,199+int(225*value/5),y+20),fill=TEAL if i==0 else RULE)
            put(d,453,y,f'{value:.2f}×',28,WHITE,'bold')
        for i,(name,value) in enumerate([('Fly',82.1),('Token template',100.0)]):
            y=305+i*72
            put(d,688,y,name,26,WHITE)
            put(d,1000,y-4,f'{value:g}%',35,GOLD,'bold')
        put(d,62,525,'Teaching stimulus included; 3 wiring seeds.',21,QUIET)
        put(d,688,525,'64 held-out pairs × 4 identifiable conditions.',21,QUIET)
    elif scene=='navigation':
        r=json.loads((ROOT/'fly_nose_io/competition/navigation/results/heldout.json').read_text())
        methods=[('Stock fly','stock_fly'),('RSSI probe','probe_m0'),('Spatial fit','fit_l1'),('Spatial fit + fly gate','flyfit_l1_g0.2')]
        for i,(name,key) in enumerate(methods):
            y=236+i*67
            put(d,62,y,name,27,WHITE)
            for k,trial in enumerate(r['cases']):
                arrived=trial['policies'][key]['outcome']=='arrival'
                x=355+14*(k%24); row=y+16*(k//24)
                d.rectangle((x,row,x+10,row+10),fill=GOLD if arrived else '#344f4b')
            stat=r['summary'][key]
            put(d,739,y,f"{stat['arrivals']:2} / {stat['n']}",28,WHITE,'mono')
        put(d,62,515,'Gold = arrival within 7 cm in ≤45 simulated seconds. Each tile is one field.',23,GOLD)
        put(d,62,556,'Severe transfer: unchanged fit 0 / 48 on fresh synthetic distortions.',22,QUIET)
    elif scene=='compute':
        r=json.loads((RESEARCH/'fly-nose-device/results.json').read_text())
        for x,key in [(62,'dense'),(661,'csr')]:
            put(d,x,240,{'dense':'Dense weights','csr':'Sparse weights'}[key],29,QUIET)
            put(d,x,302,f"{r['time_ms'][key]['p50']:.2f} ms",83,WHITE,'serif')
            put(d,x,418,f"{r[key+'_weight_bytes']/1e6:.2f} MB of weight arrays",24,TEAL)
        put(d,62,519,'Warm single-window call  ·  112 calls per representation  ·  RTX Spark N1X CPU',22,QUIET)
    elif scene=='phone':
        put(d,62,240,'490 KB',81,WHITE,'serif'); put(d,62,335,'Standalone HTML, fixed packets',25,QUIET)
        put(d,665,240,'15,582 / 15,582',58,TEAL,'serif'); put(d,667,335,'Kenyon-cell bits matched Python',25,QUIET)
        put(d,62,437,'Node.js + WebKitGTK JavaScriptCore  /  ARM64 Linux',29,WHITE)
        put(d,62,502,'Physical iPhone run remains to be filmed.',25,GOLD)
    elif scene=='close':
        put(d,62,247,'Recognize the enrolled signal.',45,WHITE,'serif')
        put(d,62,314,'Move to collect new evidence.',45,TEAL,'serif')
        put(d,62,418,'Scallywag  /  Fly Nose     ·     Berkeley, December 2026',25,GOLD)
        put(d,62,473,'FlyWire Consortium · Neuraffica starter kit · Petoi · Bittle MuJoCo model',22,QUIET)
        put(d,62,520,'Venue geometry from OpenPlan3D. Packet inputs and robot movement simulated.',21,QUIET)
    return img


def ffmpeg(*args):
    subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y',*map(str,args)],check=True)


def stamp(seconds):
    ms=round(seconds*1000); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000)
    return f'{h:02}:{m:02}:{s:02},{ms:03}'


def caption_parts(line):
    # Keep two text lines inside the dedicated footer, even on the longer spoken cues.
    lines=textwrap.wrap(line,width=46,break_long_words=False,break_on_hyphens=False)
    return ['\n'.join(lines[i:i+2]) for i in range(0,len(lines),2)]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('waves',type=Path);p.add_argument('--out',type=Path,default=HERE)
    p.add_argument('--phone-footage', type=Path, help='Real device capture. Plays at normal speed in the phone chapter.')
    p.add_argument('--script', type=Path, default=HERE/'narration.json')
    args=p.parse_args();out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    scenes=json.loads(args.script.read_text())
    titles=[];timing=[];segments=[]; timeline=0
    with tempfile.TemporaryDirectory(prefix='fly-nose-film-') as td:
        temp=Path(td);audio_path=temp/'narration.wav'
        with wave.open(str(audio_path),'wb') as sound:
            rate=22050
            sound.setparams((1,2,rate,0,'NONE','not compressed'))
            for scene in scenes:
                key=scene['id']; start=timeline; n_samples=0
                head=round(.18*rate);sound.writeframesraw(bytes(head*2));n_samples+=head
                for i,line in enumerate(scene['lines']):
                    with wave.open(str(args.waves/f'{key}-{i}.wav'),'rb') as voice:
                        if voice.getparams()[:3] != (1,2,rate):raise ValueError(voice.getparams())
                        count=voice.getnframes();chunk=voice.readframes(count)
                    a=start/FPS+n_samples/rate
                    used=0
                    for caption in caption_parts(line):
                        begin=a+count/rate*used/len(line.split())
                        used+=len(caption.split())
                        finish=a+count/rate*used/len(line.split())
                        titles.append(f'{len(titles)+1}\n{stamp(begin)} --> {stamp(finish)}\n{caption}\n')
                    sound.writeframesraw(chunk);n_samples+=count
                    gap=round(.12*rate); sound.writeframesraw(bytes(2*gap));n_samples+=gap
                n=math.ceil((n_samples/rate+.22)*FPS)
                # Fractional samples at frame boundaries are rounded against the full timeline.
                total=round((start+n)*rate/FPS)-round(start*rate/FPS)
                sound.writeframesraw(bytes((total-n_samples)*2))
                timeline+=n
                timing.append({'scene':key,'start_s':start/FPS,'end_s':timeline/FPS})
                seg=temp/f'{key}.mp4';segments.append(seg)
                duration=n/FPS
                if key == 'phone' and args.phone_footage:
                    input_args=['-i',args.phone_footage]
                    filt=(f'fps={FPS},scale=1280:612:force_original_aspect_ratio=decrease,'
                          f'pad={W}:{H}:(ow-iw)/2:(612-ih)/2:color=0x0e2626,tpad=stop_mode=clone:stop_duration={duration:.4f}')
                elif key in CLIPS:
                    name,ss,span=CLIPS[key]
                    input_args=['-ss',ss,'-t',span,'-i',(HERE if key in ('hero','duel') else SOURCE)/name]
                    filt=f'setpts={duration/span:.9f}*PTS,fps={FPS},scale=1088:612,pad={W}:{H}:96:0:color=0x0e2626,tpad=stop_mode=clone:stop_duration=1'
                else:
                    img=temp/f'{key}.png';frame(key).save(img)
                    input_args=['-loop',1,'-framerate',FPS,'-i',img];filt='null'
                ffmpeg(*input_args,'-vf',filt,'-frames:v',n,'-an','-c:v','libx264','-threads',4,'-preset','veryfast','-crf',19,'-pix_fmt','yuv420p',seg)
        chapters=out/'chapters.json';chapters.write_text(json.dumps(timing,indent=2)+'\n')
        srt=out/'fly-nose.en.srt';srt.write_text('\n'.join(titles),encoding='utf-8')
        manifest=temp/'clips.txt';manifest.write_text(''.join(f"file '{s}'\n" for s in segments))
        style="FontName=Liberation Sans,FontSize=16,Outline=0,Shadow=0,MarginV=8,PrimaryColour=&H00F5F3EC,Alignment=2"
        ffmpeg('-f','concat','-safe',0,'-i',manifest,'-i',audio_path,
               '-vf',f"subtitles=filename='{srt}':force_style='{style}'",'-af','loudnorm=I=-16:TP=-1.5:LRA=7',
               '-c:v','libx264','-threads','4','-preset','fast','-crf','19','-pix_fmt','yuv420p',
               '-c:a','aac','-ar',48000,'-b:a','112k','-movflags','+faststart',out/'fly-nose-judging-cut.mp4')
        print(f'{timeline/FPS:.3f} s; {len(titles)} captions; {len(segments)} chapters')

if __name__=='__main__':
    main()
