"""Render the exact aligned closed-loop body trajectories from the two saved trials."""

import argparse
import bisect
import gzip
import json
import math
import subprocess
import sys
from pathlib import Path

import mujoco
import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[2] / "docs/research/fly-nose-video"))
from render import BG, GOLD, MUTED, PAPER, TEAL, text


class Shot:
    def __init__(self, source, records):
        with gzip.open(records / "traces.jsonl.gz", "rt") as stream:
            self.trial = next(
                t
                for t in map(json.loads, stream)
                if t["case"] == "aligned" and t["method"] == "fly"
            )
        self.result = json.loads((records / "measurements.json").read_text())[
            "scenarios"
        ]["aligned"]["fly"]
        self.poses = self.trial["qpos_20ms"]
        self.times = [q[0] for q in self.poses]
        self.obs = self.trial["windows"]
        self.obstimes = [o["observation"]["timestamp_ms"] for o in self.obs]
        self.model = mujoco.MjModel.from_xml_path(str(source / "bittle.xml"))
        self.model.vis.global_.offwidth = 598
        self.model.vis.global_.offheight = 354
        self.data = mujoco.MjData(self.model)
        self.renderer = mujoco.Renderer(self.model, 354, 598)
        self.camera = mujoco.MjvCamera()
        self.camera.azimuth = 97
        self.camera.elevation = -54
        self.camera.distance = 0.59
        initial = self.poses[0][1:]
        w, x, y, z = initial[3:7]
        a = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
        self.target = np.array(
            [initial[0] + 0.24 * math.cos(a), initial[1] + 0.24 * math.sin(a)]
        )
        self.camera.lookat[:] = [initial[0] + 0.105, initial[1] + 0.09, 0.045]
        self.opt = mujoco.MjvOption()
        self.opt.geomgroup[1] = 0
        self.opt.sitegroup[:] = 0

    def sample(self, t):
        index = max(0, bisect.bisect_right(self.times, t) - 1)
        self.data.qpos[:] = self.poses[index][1:]
        mujoco.mj_forward(self.model, self.data)
        self.renderer.update_scene(self.data, camera=self.camera, scene_option=self.opt)
        scene = self.renderer.scene
        for angle in np.linspace(0, math.tau, 32, endpoint=False):
            ring_xy = self.target + 0.07 * np.array([math.cos(angle), math.sin(angle)])
            mujoco.mjv_initGeom(
                scene.geoms[scene.ngeom],
                mujoco.mjtGeom.mjGEOM_SPHERE,
                np.array([0.0025, 0.0025, 0.0025]),
                np.r_[ring_xy, 0.003],
                np.eye(3).ravel(),
                np.array([1.0, 0.64, 0.14, 1.0]),
            )
            scene.ngeom += 1
        image = Image.fromarray(self.renderer.render())
        obsidx = bisect.bisect_right(self.obstimes, t) - 1
        current = self.trial["pose_20ms"][index]
        dist = math.dist(current[1:3], self.result["source_xy_relative_m"])
        level = (
            "—"
            if obsidx < 0
            else f"{self.obs[obsidx]['observation']['median_rssi_dbm']:g}"
        )
        return image, current[-1], dist, level


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    args = p.parse_args()
    shots = [
        Shot(args.source, HERE / "results"),
        Shot(args.source, HERE / "results/phase"),
    ]
    target = HERE / "bittle-closed-loop.mp4"
    ff = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        "1280x720",
        "-r",
        "24",
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(target),
    ]
    try:
        with subprocess.Popen(ff, stdin=subprocess.PIPE) as proc:
            for i in range(24 * 15):
                t = min(12000, max(0, round((i / 24 - 1) * 1000)))
                im = Image.new("RGB", (1280, 720), BG)
                d = ImageDraw.Draw(im)
                text(d, (40, 32), "FLY NOSE  /  EMBODIED CLOSED LOOP", 17, TEAL, "mono")
                text(
                    d,
                    (40, 67),
                    "The same circuit. Two gait clocks.",
                    52,
                    PAPER,
                    "title",
                )
                text(
                    d,
                    (40, 137),
                    "The Bittle's simulated body changes the next radio reading. Each forward lease lasts 250 ms.",
                    24,
                    MUTED,
                )
                for j, shot in enumerate(shots):
                    ox = 36 + j * 610
                    picture, motion, dist, rssi = shot.sample(t)
                    im.paste(picture, (ox, 230))
                    text(
                        d,
                        (ox, 191),
                        ["Restart gait after standing", "Resume the saved gait frame"][
                            j
                        ],
                        26,
                        PAPER,
                        "title",
                    )
                    ended = t >= shot.result["trial_end_ms"]
                    state = shot.result["outcome"].upper() if ended else motion.upper()
                    text(
                        d,
                        (ox, 601),
                        f"{state}  ·  {dist * 100:.1f} cm to target",
                        23,
                        GOLD if ended else TEAL,
                        "title",
                    )
                    text(
                        d,
                        (ox, 640),
                        f"{min(t, shot.result['trial_end_ms']) / 1000:5.2f} s  |  latest target {rssi} dBm",
                        18,
                        PAPER,
                        "mono",
                    )
                text(
                    d,
                    (36, 688),
                    "Gold ring: 7 cm arrival radius   /   synthetic BLE, flat floor, V1 model   /   no physical robot",
                    17,
                    MUTED,
                )
                proc.stdin.write(im.tobytes())
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError("ffmpeg failed")
    finally:
        for shot in shots:
            shot.renderer.close()


if __name__ == "__main__":
    main()
