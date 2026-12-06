"""Render the first held-out RSSI-probe failure recovered by the frozen active estimator."""
import argparse
from bisect import bisect_right
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

os.environ.setdefault('MUJOCO_GL','egl')
import mujoco
import numpy as np
from PIL import Image, ImageDraw

from make_film import HERE, ROOT, FPS, BG, TEAL, GOLD, WHITE, QUIET, put

sys.path.insert(0,str(ROOT))
from fly_nose_io.simulation.openplan import obstacles


RESULTS = ROOT / 'fly_nose_io/competition/navigation/results'
PACKAGE = ROOT / 'fly_nose_io/rooms/50x10kh6/openplan3d-project.zip'
FIT, PROBE, HYBRID = 'fit_l1', 'probe_m0', 'flyfit_l1_g0.2'
SOURCE_SHA = 'e00a6ab1495c421c0ed522cdf4eb1d3fc436c249'
ROOM_SHA = '39470a19fb278872989d1e1610e43b60c34d971011261e48b7e6f074c78b2db7'
ARENA = (-1.39,3.61,5.02,9.60)
SECONDS = 24
PINK = '#efa9ca'


def select():
    records = json.loads((RESULTS/'heldout.json').read_text())
    case = next(c for c in records['cases']
                if c['policies'][PROBE]['outcome']!='arrival' and c['policies'][FIT]['outcome']=='arrival')
    traces = {}
    with gzip.open(RESULTS/'heldout-traces.jsonl.gz','rt') as f:
        for line in f:
            tr=json.loads(line)
            if tr['seed']==case['seed']:
                traces[tr['policy']]=tr
    # The recorded comparison really did take identical steps in both estimator arms for this case.
    assert traces[FIT]['windows']==traces[HYBRID]['windows'] and traces[FIT]['end_xy']==traces[HYBRID]['end_xy']
    return case, traces[HYBRID]


def advance(case,xy,h,motion,request,elapsed_ms):
    dt=min(elapsed_ms,(request or {}).get('duration_ms',0))/1000
    if motion=='forward':
        xy=np.asarray(xy)+dt*case['actual_forward_m_s']*np.asarray((math.cos(h),math.sin(h)))
    elif motion in ('left','right'):
        h=math.remainder(h+dt*math.pi*(1 if motion=='left' else -1),math.tau)
    return np.asarray(xy),h


def verify(case,tr):
    rows=tr['windows']
    end=case['policies'][HYBRID]['end_ms']
    for i,(obs,action,motion,_,xy) in enumerate(rows):
        row=rows[i+1] if i+1<len(rows) else None
        when=row[0]['timestamp_ms'] if row else end
        expected_xy=row[4] if row else tr['end_xy']
        expected_h=row[0]['heading_rad'] if row else tr['end_heading']
        p,h=advance(case,xy,obs['heading_rad'],motion,action,when-obs['timestamp_ms'])
        if np.linalg.norm(p-expected_xy)>1e-7 or abs(math.remainder(h-expected_h,math.tau))>1e-7:
            raise ValueError(f"lease interpolation diverged at t={when} ms")
    return end


def sample(case,tr,times,when,end):
    i=bisect_right(times,when)-1
    if i<0:return np.asarray(case['start']),case['start_heading'],None,'STOP'
    obs,act,motion,_,xy=tr['windows'][i]
    now=when-obs['timestamp_ms']
    p,h=advance(case,xy,obs['heading_rad'],motion,act,now)
    label=motion.upper() if act and now<act['duration_ms'] else 'STOP'
    if when>=end: label='ARRIVED'
    return p,h,obs,label


def static_model(src,case,plan):
    xml=ET.parse(src/'bittle.xml').getroot()
    mesh_dir=(src/xml.find('compiler').attrib['meshdir']).resolve()
    xml.find('compiler').set('meshdir',str(mesh_dir))
    xml.find('asset/texture[@name="grid"]').attrib.update(rgb1='0.52 0.61 0.57',rgb2='0.46 0.55 0.51')
    xml.find('asset/material[@name="grid"]').attrib.update(texrepeat='4 4',reflectance='0.02')
    world=xml.find('worldbody')
    world.find("geom[@name='floor']").set('pos','0 0 -0.008')
    for light in world.findall('light'):world.remove(light)
    ET.SubElement(world,'light',pos='3 3 4',dir='-.3 .3 -1',directional='true',
                  diffuse='.78 .78 .72',ambient='.22 .22 .22',castshadow='false')
    # Bodies are visual objects only. Walls are cut away to 45 cm for the replay camera.
    boxes=obstacles(plan,doors_open=False)
    n_furniture=len(plan['furniture'])
    for i,b in enumerate(boxes):
        if not(ARENA[0]-4<b.cx<ARENA[2]+4 and ARENA[1]-4<b.cy<ARENA[3]+4):continue
        furn=i>=len(boxes)-n_furniture
        h=plan['furniture'][i-len(boxes)+n_furniture]['height'] if furn else .45
        color='.40 .44 .40 1' if furn else '.65 .70 .67 1'
        add_box(world,(b.cx,b.cy,h/2),(b.width/2,b.depth/2,h/2),b.angle_rad,color)
    # Illustrative floor markers, not sensed by the controller.
    for xy,color in [(case['target'],'.09 .78 .54 1'),(case['decoy'],'.74 .36 .57 1')]:
        add_box(world,(*xy,.007),(.044,.081,.007),0,'.08 .11 .10 1')
        add_box(world,(*xy,.015),(.037,.068,.002),0,color)
    ET.SubElement(xml,'statistic',extent='4',center='1.8 5.7 0')
    model=mujoco.MjModel.from_xml_string(ET.tostring(xml,encoding='unicode'))
    model.vis.global_.offwidth=850;model.vis.global_.offheight=470
    model.vis.map.znear=.001;model.vis.map.zfar=18
    return model,boxes


def add_box(world,xyz,size,angle,color):
    ET.SubElement(world,'geom',type='box',pos=' '.join(map(str,xyz)),
                  size=' '.join(map(str,size)),euler=f'0 0 {angle}',
                  rgba=color,contype='0',conaffinity='0',group='0')


def map_panel(boxes,case):
    im=Image.new('RGB',(334,278),'#183333')
    d=ImageDraw.Draw(im)
    k=40.0
    def point(xy):
        return (int(167+(xy[0]-(ARENA[0]+ARENA[2])/2)*k),int(139-(xy[1]-(ARENA[1]+ARENA[3])/2)*k))
    d.rectangle((point((ARENA[0],ARENA[3])),point((ARENA[2],ARENA[1]))),outline='#688279',width=1)
    for b in boxes:
        cs,sn=math.cos(b.angle_rad),math.sin(b.angle_rad)
        corners=[point((b.cx+u*b.width/2*cs-v*b.depth/2*sn,b.cy+u*b.width/2*sn+v*b.depth/2*cs))
                 for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        d.polygon(corners,fill='#4c6059',outline='#788980')
    for name,color in [('target',TEAL),('decoy',PINK)]:
        x,y=point(case[name]);d.ellipse((x-5,y-5,x+5,y+5),fill=color);put(d,x+9,y-8,name,15,color)
    return im,point


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source',type=Path);ap.add_argument('--frame',type=int,help='produce one inspection PNG')
    args=ap.parse_args();src=args.source
    if subprocess.check_output(['git','-C',str(src),'rev-parse','HEAD'],text=True).strip()!=SOURCE_SHA:
        raise ValueError('unexpected MJCF source revision')
    if hashlib.sha256(PACKAGE.read_bytes()).hexdigest()!=ROOM_SHA:
        raise ValueError('unexpected scan archive')
    case,tr=select();end=verify(case,tr)
    with ZipFile(PACKAGE) as z:plan=json.loads(z.read('plan.json'))
    model,boxes=static_model(src,case,plan)
    times=[r[0]['timestamp_ms'] for r in tr['windows']]
    data=mujoco.MjData(model)
    mujoco.mj_resetDataKeyframe(model,data,model.key('stand').id)
    camera=mujoco.MjvCamera();camera.azimuth=114
    opt=mujoco.MjvOption();opt.geomgroup[1]=0;opt.sitegroup[:]=0
    base,point=map_panel(boxes,case)
    opts=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720','-r',str(FPS),
          '-i','-','-an','-c:v','libx264','-threads','4','-crf','19','-preset','veryfast',
          '-pix_fmt','yuv420p','-movflags','+faststart',str(HERE/'heldout-3d.mp4')]
    enc=None if args.frame is not None else subprocess.Popen(opts,stdin=subprocess.PIPE)
    frames=range(SECONDS*FPS) if args.frame is None else [args.frame]
    with mujoco.Renderer(model,470,850) as renderer:
        for frame in frames:
            s=frame/FPS
            when=min(end,max(0,round((s-2)*end/19)))
            pose,h,obs,state=sample(case,tr,times,when,end)
            data.qpos[:2]=pose; data.qpos[3:7]=[math.cos(h/2),0,0,math.sin(h/2)]
            mujoco.mj_forward(model,data)
            # Gradually pull back from the rig to reveal the target's floor marker.
            progress=when/end
            camera.lookat[:]=[pose[0]+.05,pose[1],.04]
            zoom=max(0.,min(1.,(3.-s)/2.5))
            zoom=zoom**2*(3-2*zoom)
            camera.lookat[:2]+=zoom*(np.asarray((1.8,6.0))-camera.lookat[:2])
            camera.elevation=-22-16*progress-37*zoom;camera.distance=.49+.27*progress+5.8*zoom
            renderer.update_scene(data,camera=camera,scene_option=opt)
            renderer.scene.flags[mujoco.mjtRndFlag.mjRND_REFLECTION]=0
            shot=Image.fromarray(renderer.render())
            im=Image.new('RGB',(1280,720),BG);d=ImageDraw.Draw(im)
            put(d,48,28,'FLY NOSE   /   HELD-OUT SEARCH',18,TEAL,'mono')
            put(d,45,65,'Finding the phone from an off-axis start',46,WHITE,'serif')
            im.paste(shot,(46,144))
            m=base.copy();md=ImageDraw.Draw(m)
            trace=[point(case['start'])]+[point(r[4]) for r in tr['windows'] if r[0]['timestamp_ms']<=when]+[point(pose)]
            md.line(trace,fill=GOLD,width=3)
            px,py=point(pose)
            md.ellipse((px-4,py-4,px+4,py+4),fill='#fff4c4')
            im.paste(m,(920,173))
            put(d,922,143,'Map  /  viewer ground truth',19,TEAL)
            put(d,922,468,'Controller observation',20,QUIET)
            level='Waiting for a window' if obs is None else f"{obs['median_rssi_dbm']:g} dBm   ·   {obs['packet_count']} reports" if obs['median_rssi_dbm'] is not None else 'Missing signal'
            put(d,922,501,level,24,WHITE,'bold')
            put(d,922,547,state,31,GOLD,'bold')
            put(d,922,593,f'{when/1000:05.2f} s  /  virtual clock',18,QUIET,'mono')
            put(d,47,636,f"Seed {case['seed']}   ·   Simulated radio and motion   ·   Captured room footprints",23,WHITE)
            put(d,47,680,'Logged poses, fixed standing V1 mesh. Camera, colored phones and path are viewer annotations.',18,QUIET)
            if enc:enc.stdin.write(im.tobytes())
            else:im.save(f'/tmp/flynose-hero-{frame}.jpg')
    if enc:
        enc.stdin.close()
        if enc.wait():raise RuntimeError('ffmpeg failed')
        print(f"Seed {case['seed']}, {len(times)} windows, arrival {end/1000:.2f} s, 24 s × 24 fps")

if __name__=='__main__':
    main()
