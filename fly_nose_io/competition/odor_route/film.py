"""Render the first two registered FlyWire rollouts at 2× simulated time, plus a final still."""

import gzip
import json
import math
import subprocess
import sys
from pathlib import Path

import mujoco
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .motor import START, setup
from .run import GOALS, HERE, RADIUS

BG = "#102821"
WHITE = "#fcf6df"
MUTED = "#bcccbf"
COLORS = {"A": "#edc86e", "B": "#8ee5be"}
RGB = {"A": [0.98, 0.72, 0.21, 1.0], "B": [0.27, 0.90, 0.66, 1.0]}


def text(d, xy, value, size, fill=WHITE, bold=False):
    font = ImageFont.truetype(
        "LiberationSans-" + ("Bold" if bold else "Regular") + ".ttf", size
    )
    d.text(xy, value, font=font, fill=fill, anchor="lt")


def main(root):
    data = HERE / "results"
    tracks = json.loads(gzip.decompress((data / "trajectories.json.gz").read_bytes()))
    panels = json.loads(gzip.decompress((data / "trials.json.gz").read_bytes()))[
        "connectome"
    ][:2]
    assert [(r["episode"], r["target_present"], r["match_route"]) for r in panels] == [
        (618700, True, "A"),
        (618701, False, "A"),
    ]
    (model, _, _), _ = setup(root)
    state = mujoco.MjData(model)
    model.vis.global_.offwidth = 610
    model.vis.global_.offheight = 335
    opt = mujoco.MjvOption()
    opt.geomgroup[1] = 0
    opt.sitegroup[:] = 0
    cam = mujoco.MjvCamera()
    cam.azimuth = 92
    cam.elevation = -56
    cam.distance = 0.56
    renderer = mujoco.Renderer(model, 330, 600)
    path = HERE / "odor-route.mp4"
    proc = subprocess.Popen(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "1280x720",
            "-r",
            "25",
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "21",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(path),
        ],
        stdin=subprocess.PIPE,
    )
    try:
        for frame in range(188):
            ms = min(frame * 80, 13000)
            canvas = Image.new("RGB", (1280, 720), BG)
            d = ImageDraw.Draw(canvas)
            text(d, (33, 27), "An odor cue changes the Bittle’s route", 44, bold=True)
            text(
                d,
                (35, 81),
                "MuJoCo replay in the scanned room  •  First two DEV episodes  •  2× simulated time",
                23,
                MUTED,
            )
            for i, row in enumerate(panels):
                x = 32 + 616 * i
                trace = tracks[row["trajectory"]]
                idx = ms // 20
                sample = trace[idx]
                init = trace[0][5:]
                w, a, b, c = init[3:7]
                yaw = math.atan2(2 * (w * c + a * b), 1 - 2 * (b * b + c * c))

                def native(dx, dy, init=init, yaw=yaw):
                    return np.array(
                        [
                            init[0] + math.cos(yaw) * dx - math.sin(yaw) * dy,
                            init[1] + math.sin(yaw) * dx + math.cos(yaw) * dy,
                            0.003,
                        ]
                    )

                cam.lookat[:] = native(0.095, 0.04)
                cam.lookat[2] = 0.045
                state.qpos[:] = sample[5:]
                mujoco.mj_forward(model, state)
                renderer.update_scene(state, camera=cam, scene_option=opt)
                for route, (gx, gy) in GOALS.items():
                    for angle in np.linspace(0, math.tau, 40, endpoint=False):
                        mx, my = (
                            gx - START[0] + RADIUS * math.cos(angle),
                            gy - START[1] + RADIUS * math.sin(angle),
                        )
                        sc = renderer.scene
                        mujoco.mjv_initGeom(
                            sc.geoms[sc.ngeom],
                            mujoco.mjtGeom.mjGEOM_SPHERE,
                            np.array([0.0018] * 3),
                            native(mx, my),
                            np.eye(3).ravel(),
                            np.array(RGB[route]),
                        )
                        sc.ngeom += 1
                canvas.paste(Image.fromarray(renderer.render()), (x, 174))
                route = row["issued_route"]
                text(
                    d,
                    (x, 129),
                    "Target odor presented"
                    if row["target_present"]
                    else "Distractor odor presented",
                    27,
                    bold=True,
                )
                text(
                    d,
                    (x, 510),
                    f"Route {route}   "
                    + ("Walk, then turn" if route == "A" else "Turn, then walk"),
                    25,
                    COLORS[route],
                    True,
                )

                def mapxy(xx, yy, x=x):
                    return (x + 85 + xx * 750, 658 - (yy - 7) * 750)

                for k, (gx, gy) in GOALS.items():
                    cx, cy = mapxy(gx, gy)
                    d.ellipse(
                        (cx - 26, cy - 26, cx + 26, cy + 26), outline=COLORS[k], width=2
                    )
                xy = [mapxy(t[1], t[2]) for t in trace[: idx + 1]]
                if len(xy) > 1:
                    d.line(xy, fill=WHITE, width=3)
                px, py = xy[-1]
                d.ellipse((px - 4, py - 4, px + 4, py + 4), fill=WHITE)
                text(d, (x + 343, 590), f"{ms / 1000:.1f} s", 22, MUTED)
                stage = (
                    "Standing"
                    if ms >= 12000
                    else (
                        "Walking"
                        if row["commands"][ms // 250] == "forward"
                        else "Turning"
                    )
                )
                text(d, (x + 343, 624), stage, 23)
            text(
                d,
                (33, 682),
                "Virtual odor at the start  •  White traces follow simulated torso position  •  Goal rings mark the registered endpoint regions",
                19,
                MUTED,
            )
            proc.stdin.write(canvas.tobytes())
        canvas.save(HERE / "odor-route.png")
    finally:
        proc.stdin.close()
        renderer.close()
    if proc.wait() != 0:
        raise RuntimeError("video encode failed")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
