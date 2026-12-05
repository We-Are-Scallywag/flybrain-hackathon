"""Assemble the evidence cut using recorded clips, saved results and line-aligned audio."""
import argparse
import csv
import gzip
import json
import math
import shutil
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
EMBODIED = ROOT / 'fly_nose_io/competition/embodied'
FPS = 24
W, H = 1280, 720
TOP = 612
BG, WHITE, INK = '#0e2626', '#f2f1db', '#142f2d'
TEAL, GOLD, QUIET = '#80debf', '#f4c86c', '#b6c7bd'
PAPER, RULE = '#e6e8d7', '#59736a'
CLIPS = {'hero':('heldout-3d.mp4',0,24), 'duel':('two-phone-trials.mp4',0,23)}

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
    if scene == 'venue_wall':
        venue = ROOT/'fly_nose_io/competition/venue_body'
        summary = json.loads((venue/'results/summary.json').read_text())['results']['wall']['fly']
        with gzip.open(venue/'results/traces.jsonl.gz','rt') as raw:
            trial = next(row for row in map(json.loads,raw) if row['scene']=='wall' and row['method']=='fly')
        target = summary['last_observed_target']['target_id']
        last = {p['session_id']:p for p in trial['radio'] if p['type']=='packet'}
        decoy, = (sid for sid in last if sid != target)
        # The source's right panel is the recorded cutoff. Preserve its gold dimension line.
        with Image.open(venue/'venue-cutoffs.png') as still:
            wall = still.crop((646,172,1266,533)).resize((682,397), Image.Resampling.LANCZOS)
        put(d,46,32,'ROOM SCAN   /   MUJOCO CONTACT DYNAMICS',19,TEAL,'mono')
        put(d,44,74,'A scanned wall stops the walk',55,WHITE,'serif')
        img.paste(wall,(46,159))
        put(d,47,575,f"Gold = clearance at cutoff  ·  torso moved another {100*summary['tail_max_excursion_m']:.2f} cm",19,QUIET)
        put(d,766,173,'Torso to wall',25,QUIET)
        put(d,763,212,f"{100*summary['cutoff_clearance_m']:.2f} cm",64,GOLD,'serif')
        put(d,766,302,f"Stop at {summary['end_ms']/1000:.3f} simulated seconds",23,WHITE)
        d.line((766,358,1216,358),fill=RULE)
        put(d,766,383,'Last synthetic packets',23,QUIET)
        put(d,766,425,f"Target {last[target]['rssi_dbm']} dBm   ·   Decoy {last[decoy]['rssi_dbm']} dBm",23,WHITE)
        put(d,766,490,'Same pose with wall removed',22,QUIET)
        put(d,766,533,'RSSI probe keeps moving',27,TEAL,'bold')
        return img
    if scene == 'cells':
        source=Image.open(SOURCE/'kenyon-replay.png').convert('RGB')
        panel=ImageOps.contain(source,(W,TOP))
        img.paste(panel,((W-panel.width)//2,0))
        return img
    heads={'circuit':('Circuit extraction','Right-hemisphere fly wiring'),
           'team_benchmark':('Target identity supplied  /  75 simulated fields','Can the fly steer using the target’s signal?'),
           'recognition':('Preregistered  /  one-shot recognition','Which of ten adverts is the target?'),
           'matched':('New matched steering trial  /  75 simulated fields','Moving to sample the signal'),
           'phone':('Physical Bittle and iPhone  /  bench records','What did the operator see?'),
           'close':('Fly Nose','What the wiring contributed')}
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
    elif scene=='team_benchmark':
        with (ROOT/'flybrain/demos/fly-nose/results/pop/trials.csv').open(newline='') as f:
            runs=[r for r in csv.DictReader(f) if r['split']=='heldout']
        nfields=len({r['field_id'] for r in runs})
        for i,(name,key) in enumerate([('Fly circuit','nose_connectome'),('Rewired','nose_rewired'),
                                       ('Filtered RSSI','rssi_filtered')]):
            rows=[r for r in runs if r['policy']==key]
            wins=sum(int(r['success']) for r in rows)
            rate=wins/len(rows)
            y=242+i*63
            put(d,62,y,name,28,WHITE)
            d.rectangle((354,y+5,354+int(1270*rate),y+24),fill=TEAL if i==0 else GOLD if i==2 else RULE)
            put(d,735,y-3,f'{100*rate:.1f}%',33,WHITE,'bold')
            put(d,960,y,f'{wins} / {len(rows)}',25,QUIET,'mono')
        put(d,62,473,f'Arrival within 0.5 m in 180 s   ·   {nfields} unseen fields   ·   3 neural seeds',23,QUIET)
        put(d,62,535,'Unrelated-odor control leaves the value of one-shot learning unresolved.',24,GOLD)
    elif scene=='matched':
        base=ROOT/'fly_nose_io/competition/matched_search/results'
        with (base/'heldout.csv').open(newline='') as f:
            arms={}
            for r in csv.DictReader(f):
                arms.setdefault(r['arm'],{})[r['field']]=r
        spatial,filtered=arms['spatial'],arms['rssi_filtered']
        matched=sorted(spatial)
        signs=[int(spatial[k]['success'])-int(filtered[k]['success']) for k in matched]
        if any(spatial[k]['action_sha256']!=arms[arm][k]['action_sha256']
               for arm in ('spatial_fly','spatial_rewired') for k in matched):
            raise ValueError('Some commands changed with the circuit gate. Review the narration.')
        wins,losses,ties=(signs.count(s) for s in (1,-1,0))
        n=wins+losses
        exact=2*sum(math.comb(n,i) for i in range(min(wins,losses)+1))/2**n
        put(d,62,224,'Method',20,QUIET)
        put(d,645,224,'Targets reached',20,QUIET)
        put(d,952,224,'Wall-contact ticks',20,QUIET)
        for i,(name,rows,color) in enumerate([('Spatial search',spatial,TEAL),
                                               ('Filtered signal strength',filtered,GOLD)]):
            y=270+i*65
            put(d,62,y,name,34,color,'bold')
            put(d,645,y,f"{sum(int(r['success']) for r in rows.values())} / {len(rows)}",34,WHITE,'bold')
            put(d,952,y,f"{sum(int(r['collisions']) for r in rows.values()):,}",34,WHITE,'bold')
        d.line((62,407,1218,407),fill=RULE)
        put(d,62,435,f'{wins} field wins   ·   {losses} losses   ·   {ties} ties   ·   paired exact p = {exact:.3f}',26,WHITE)
        put(d,62,500,'Spatial alone, with fly gate, or with shuffled gate:',26,QUIET)
        put(d,62,544,f'identical motion commands in all {len(matched)} fields.',30,TEAL,'bold')
    elif scene=='recognition':
        source=ROOT/'flybrain/demos/fly-nose/results/recognition/trials.csv'
        with source.open(newline='') as f:
            trials=list(csv.DictReader(f))
        for i,(key,label,color) in enumerate([('connectome','Fly wiring',TEAL),('rewired','Shuffled wiring',RULE),
                                              ('jaccard','Field overlap (Jaccard)',GOLD)]):
            rows=[r for r in trials if r['method']==key]
            correct=sum(int(r['correct']) for r in rows)
            rate=correct/len(rows); y=250+83*i
            put(d,62,y,label,29,WHITE)
            d.rectangle((418,y+1,418+int(735*rate),y+29),fill=color)
            put(d,920,y-3,f'{100*rate:.1f}%',34,WHITE,'bold')
            put(d,1066,y+1,f'{correct}/{len(rows)}',23,QUIET,'mono')
        put(d,62,512,'One noisy teaching advert  ·  Nine louder decoys  ·  Synthetic inputs',25,QUIET)
        put(d,62,560,'Fly minus shuffled: −9.7 percentage points  (paired 95% CI  −12.9 to −6.4)',23,GOLD)
    elif scene=='phone':
        evidence=ROOT/'fly_nose_io/competition/untethered/evidence'
        observations=json.loads((evidence/'observations.json').read_text())
        observed=observations['battery-supported-pulse']
        with (evidence/'battery-supported-pulse.jsonl').open() as f:
            supported=list(map(json.loads,f))
        if (supported[0]['duration_ms']!=250 or observed['physical_stopping_latency_ms'] is not None
                or observed['verbatim']!='Feet cycled briefly, then stayed still'
                or not any(r.get('reason')=='early up cannot confirm a timed forward' for r in supported)):
            raise ValueError('Review changed supported-pulse evidence.')
        for stem,ms in [('battery-floor-circle',1000),('battery-floor-circle-3s',3000)]:
            with (evidence/(stem+'.jsonl')).open() as f:
                floor=list(map(json.loads,f))
            cmd=f'kwkF {ms}\n'.encode().hex()
            sent=next(i for i,r in enumerate(floor) if r.get('event')=='tx' and r['hex']==cmd)
            replies=[bytes.fromhex(r['hex']).strip() for r in floor[sent+1:] if r.get('event')=='rx']
            if floor[0]['duration_ms']!=ms or replies[:4]!=[b'wkF',b'wkF',b'up',b'k']:
                raise ValueError('Review changed floor command receipts.')
            if ms==3000:
                stand=next(r for r in floor[sent+1:] if r.get('event')=='tx' and r['hex']==b'kup\n'.hex())
                stand_delay=(stand['elapsed_ms']-floor[sent]['elapsed_ms'])/1000
        floor_report=observations['battery-floor-circle-3s']
        if (floor_report['verbatim']!='Center entered the circle and dog stopped upright'
                or floor_report['circle_entry'] is not True or floor_report['upright_stop'] is not True):
            raise ValueError('Review changed floor observation.')
        radio=ROOT/'fly_nose_io/competition/linux_ble/evidence/physical-signed-iphone16-b277.jsonl'
        with radio.open() as f:
            reports=list(map(json.loads,f))
        heard=sum(r['type']=='packet' and r['session_id']=='69f6aee6-9264-4773-b277-e8c8d79f6db5' for r in reports)
        duration=reports[-1]['timestamp_ms']/1000
        if heard!=28 or duration!=25:
            raise ValueError('Review changed correct-session iPhone listen.')
        scored=json.loads(radio.with_name(radio.stem+'-scores.json').read_text())['summary']
        selections=scored['fly']
        if (any(x!=selections for x in scored.values()) or selections['target_selections']!=26
                or selections['abstentions']!=23 or sum(r['type']=='packet' for r in reports)!=heard):
            raise ValueError('Review changed signed-iPhone replay selections or decoy reports.')
        put(d,62,225,'3 s manual wireless floor command',30,TEAL,'bold')
        put(d,62,276,'“'+floor_report['verbatim']+'”',39,WHITE,'serif')
        put(d,62,337,f'Host requested stand at +{stand_delay:.4f} s. Physical stop latency unknown.',23,QUIET)
        d.line((62,391,1218,391),fill=RULE)
        put(d,62,414,'Supported 250 ms trial: feet cycled briefly, then remained still.',26,WHITE)
        put(d,62,463,'Early reply triggered a backup stand. The 1 s floor outcome was unobserved.',22,QUIET)
        put(d,62,515,f'Signed iPhone 16 Pro  ·  {heard} target reports in {duration:g} s  ·  0 decoy',25,GOLD,'bold')
        put(d,62,558,f'Replay: fly, strongest signal and exact UUID each chose target {selections["target_selections"]} times, abstained {selections["abstentions"]}.',22,WHITE)
    elif scene=='close':
        put(d,62,247,'Field overlap won recognition.',45,WHITE,'serif')
        put(d,62,314,'Fly wiring showed no steering advantage.',45,TEAL,'serif')
        put(d,62,418,'Scallywag  /  Fly Nose     ·     Berkeley, December 2026',25,GOLD)
        put(d,62,473,'FlyWire Consortium · Neuraffica starter kit · Petoi · Bittle MuJoCo model',22,QUIET)
        put(d,62,520,'OpenPlan3D venue geometry  ·  All robot motion shown is simulated.',21,QUIET)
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
    p.add_argument('--phone-footage', type=Path, help='Observed physical-device clip for the evidence chapter. Plays at normal speed.')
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
                if key == 'embodied':
                    n=max(n,15*FPS)  # Keep the original one-second lead and full 12 s physics clock.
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
                elif key == 'embodied':
                    input_args=['-i',EMBODIED/'bittle-closed-loop.mp4']
                    filt=(f'fps={FPS},scale=1088:612,pad={W}:{H}:96:0:color=0x0e2626,'
                          f'tpad=stop_mode=clone:stop_duration={duration:.4f}')
                elif key in CLIPS:
                    name,ss,span=CLIPS[key]
                    input_args=['-ss',ss,'-t',span,'-i',(HERE if key in ('hero','duel') else SOURCE)/name]
                    filt=f'setpts={duration/span:.9f}*PTS,fps={FPS},scale=1088:612,pad={W}:{H}:96:0:color=0x0e2626,tpad=stop_mode=clone:stop_duration=1'
                else:
                    img=temp/f'{key}.png';frame(key).save(img)
                    input_args=['-loop',1,'-framerate',FPS,'-i',img];filt='null'
                ffmpeg(*input_args,'-vf',filt,'-frames:v',n,'-an','-c:v','libx264','-threads',4,'-preset','veryfast','-crf',19,'-pix_fmt','yuv420p',seg)
        if timeline > 180*FPS:
            raise ValueError(f'Judging cut exceeds the three-minute limit: {timeline/FPS:.3f} s')
        chapters=out/'chapters.json';chapters.write_text(json.dumps(timing,indent=2)+'\n')
        srt=out/'fly-nose.en.srt';srt.write_text('\n'.join(titles),encoding='utf-8')
        manifest=temp/'clips.txt';manifest.write_text(''.join(f"file '{s}'\n" for s in segments))
        style="FontName=Liberation Sans,FontSize=16,Outline=0,Shadow=0,MarginV=8,PrimaryColour=&H00F5F3EC,Alignment=2"
        rendered=temp/'judging-cut.mp4'
        ffmpeg('-f','concat','-safe',0,'-i',manifest,'-i',audio_path,
               '-vf',f"subtitles=filename='{srt}':force_style='{style}'",'-af','loudnorm=I=-16:TP=-1.5:LRA=7',
               '-c:v','libx264','-threads','4','-preset','fast','-crf','19','-pix_fmt','yuv420p',
               '-c:a','aac','-ar',48000,'-b:a','112k','-movflags','+faststart',rendered)
        duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration',
                                                '-of','default=nw=1:nk=1',rendered],text=True))
        if not 0 < duration <= 180:
            raise ValueError(f'Encoded container exceeds the three-minute limit: {duration:.3f} s')
        # Copy across filesystems when the build directory lives outside /tmp.
        shutil.copyfile(rendered,out/'fly-nose-judging-cut.mp4')
        print(f'{timeline/FPS:.3f} s; {len(titles)} captions; {len(segments)} chapters')

if __name__=='__main__':
    main()
