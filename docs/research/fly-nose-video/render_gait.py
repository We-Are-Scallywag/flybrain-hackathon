"""Make the separate Bittle motion insert from the repository's lease experiment."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import mujoco
import numpy as np
from PIL import Image, ImageDraw

from render import BG, GOLD, LINE, MUTED, PAPER, ROOT, TEAL, bar, text

sys.path.insert(0, str(ROOT.parents[2]))
from fly_nose_io.dynamics.lease import run


def collect(source):
    """Observe the existing integrator after each normal step without changing the model."""
    original = mujoco.mj_step
    states = []
    def step(model, data, *args, **kwargs):
        original(model, data, *args, **kwargs)
        # First call settles for one second. The following calls advance 2 ms each.
        states.append(data.qpos.copy())
    with patch.object(mujoco, 'mj_step', step):
        record = run(source, 'lease')
    return np.asarray(states), record


def film(source):
    head = subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()
    if head != 'e00a6ab1495c421c0ed522cdf4eb1d3fc436c249':
        raise RuntimeError('The photographed rig requires pinned revision e00a6ab.')
    poses, record = collect(source)
    if mujoco.__version__ != '3.3.7' or len(poses) != 751:
        raise RuntimeError('Expected 751 samples from the MuJoCo 3.3.7 fixture')
    cutoff = record['cutoff_ms']
    split = cutoff//2
    xy_mm = poses[:,:2]*1000
    travel = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy_mm[split:],axis=0),axis=1))]
    excursion = np.linalg.norm(xy_mm[split:]-xy_mm[split],axis=1)
    assert round(float(travel[-1]),3) == record['post_cutoff_path_mm']
    assert round(float(excursion.max()),3) == record['post_cutoff_max_excursion_mm']
    assert record['reason_at_cutoff']=='lease_expired'
    (ROOT/'gait-measurement.json').write_text(json.dumps(record,indent=2)+'\n')

    model=mujoco.MjModel.from_xml_path(str(source/'bittle.xml'))
    model.vis.global_.offwidth=710
    model.vis.global_.offheight=405
    data=mujoco.MjData(model)
    camera=mujoco.MjvCamera();camera.azimuth=122;camera.elevation=-22
    camera.distance=0.315;camera.lookat[:]=[.016,0,.057]
    opt=mujoco.MjvOption()
    opt.geomgroup[1]=0  # Hide the collision proxies in this render; underlying physics is untouched.
    opt.sitegroup[:]=0

    opts=['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720',
          '-r','24','-i','-','-an','-c:v','libx264','-crf','18','-preset','veryfast',
          '-pix_fmt','yuv420p','-movflags','+faststart',str(ROOT/'bittle-gait-stop.mp4')]
    last_idx=None
    with mujoco.Renderer(model,405,710) as renderer, subprocess.Popen(opts,stdin=subprocess.PIPE) as enc:
        for frame in range(24*12):
            # Six seconds of screen time per simulated second, plus freeze frames for reading.
            idx=min(750,max(0, round((frame/24-1.25)/6*500)))
            if idx != last_idx:
                data.qpos[:]=poses[idx]
                mujoco.mj_forward(model,data)
                renderer.update_scene(data,camera=camera,scene_option=opt)
                shot=Image.fromarray(renderer.render())
                last_idx=idx
            im=Image.new('RGB',(1280,720),BG);d=ImageDraw.Draw(im)
            text(d,(45,36),'FLY NOSE    /    SEPARATE GAIT EXPERIMENT',17,TEAL,'mono')
            text(d,(992,36),'MUJOCO 3.3.7  /  V1',17,MUTED,'mono')
            text(d,(43,78),'When does a robot actually stop?',51,PAPER,'title')
            text(d,(45,147),'One forward command. No further host input.',24,MUTED)
            bar(d,45,190,1190,LINE)
            im.paste(shot,(45,211))
            color=TEAL if idx<split else GOLD
            command='FORWARD GAIT' if idx<split else 'POWERED STAND'
            text(d,(800,214),'RECEIVER COMMAND',16,MUTED,'mono')
            text(d,(798,245),command,39,color,'title')
            text(d,(800,308),f'{idx*2:4d} ms  /  simulation clock',21,PAPER,'mono')
            bar(d,800,356,427,LINE)
            text(d,(800,381),'BODY AFTER LEASE EXPIRY',17,MUTED,'mono')
            mm=0 if idx<split else travel[idx-split]
            peak=0 if idx<split else max(excursion[:idx-split+1])
            text(d,(799,421),f'{mm:5.2f} mm',38,PAPER,'title')
            text(d,(800,470),'Cumulative horizontal travel',21,MUTED)
            text(d,(799,529),f'{peak:5.2f} mm',38,PAPER,'title')
            text(d,(800,578),'Farthest distance from cutoff pose',21,MUTED)
            x0,x1=45,755; tick=x0+round((x1-x0)*cutoff/1500)
            y=645; d.line((x0,y,x1,y),LINE,5)
            now=x0+(x1-x0)*idx/750
            d.line((x0,y,min(tick,now),y),TEAL,5)
            if now>=tick: d.line((tick,y,now,y),GOLD,5)
            d.line((tick,y-9,tick,y+8),GOLD,2)
            text(d,(45,667),'0',15,MUTED,'mono')
            text(d,(tick-48,667),'500 ms / expiry',15,GOLD,'mono')
            text(d,(650,667),'1,500 ms',15,MUTED,'mono')
            text(d,(800,662),'Fixed camera  /  6× slower than simulation',18,MUTED)
            enc.stdin.write(im.tobytes())
        enc.stdin.close()
        if enc.wait(): raise RuntimeError('ffmpeg failed')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    film(parser.parse_args().source)
