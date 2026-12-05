"""Render the frozen first episode from measured-room MuJoCo generalized coordinates."""

import argparse
import gzip
import json
import math
from pathlib import Path
import subprocess
import mujoco
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from fly_nose_io.competition.venue_body.run import load_solids, load_source, room_body

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DOG = ROOT / "fly_nose_io/competition/odor_dog/results"
W, H, FPS = 1280, 720, 25
BG = "#102821"
WHITE = "#fbf4df"
GREEN = "#93e7aa"
GOLD = "#f9c964"
MUTED = "#b5c8b7"
LINE = "#466653"


def label(d, x, y, s, n=25, color=WHITE, style="regular"):
    path = {
        "regular": "LiberationSans-Regular.ttf",
        "bold": "LiberationSans-Bold.ttf",
        "serif": "LiberationSerif-Regular.ttf",
        "mono": "LiberationMono-Regular.ttf",
    }[style]
    d.text((x, y), s, font=ImageFont.truetype(path, n), fill=color, anchor="lt")


def evidence():
    world = json.loads((DOG / "worlds.json").read_text())["618200"]
    trials = {}
    for method in ("connectome", "rewired", "random", "class_mean"):
        with gzip.open(DOG / (method + ".jsonl.gz"), "rt") as f:
            rows = [json.loads(next(f)), json.loads(next(f))]
        for j, row in enumerate(rows):
            if (row["episode"], row["method"], row["condition"], row["target_station"]) != (
                618200,
                method,
                "nominal",
                j,
            ):
                raise ValueError("first two frozen records changed")
            if (
                not row["qpos_trace"]
                or row["qpos_trace"][0][0] != 0
                or row["qpos_trace"][-1][0] != row["cutoff_ms"] + 1000
                or not np.allclose(row["qpos_trace"][-1][5:], row["final_qpos"], rtol=0, atol=1e-11)
            ):
                raise ValueError("trace lacks verified terminal pose")
            trials[method, j] = row
    return world, trials


class Photographer:
    def __init__(self, path, world):
        self.world = world
        self.solids = load_solids()
        self.body = room_body(path, load_source(path), (0.0, 7.0), self.solids)
        self.model = self.body.model
        self.model.vis.global_.offwidth = 752
        self.model.vis.global_.offheight = 420
        self.renderer = mujoco.Renderer(self.model, 360, 660)
        self.opt = mujoco.MjvOption()
        self.opt.geomgroup[1] = 0
        self.opt.sitegroup[:] = 0
        for solid in self.solids:
            self.model.geom(solid.identifier).rgba[:] = [0.42, 0.52, 0.47, 1]
        self.cam = mujoco.MjvCamera()
        self.cam.azimuth = 91
        self.cam.elevation = -43
        self.cam.distance = 0.52
        self.cam.lookat[:] = [0.127, 0.005, 0.048]

    def draw(self, row, t):
        trace = row["qpos_trace"]
        index = min(t // 20, len(trace) - 1)
        if trace[index][0] > t or t - trace[index][0] >= 20 and index != len(trace) - 1:
            raise ValueError("incompatible qpos sample clock")
        q = trace[index]
        self.body.data.qpos[:] = q[5:]
        mujoco.mj_forward(self.model, self.body.data)
        registration = row["map_registration"]
        x, y, angle = registration["native_settled_xyyaw"]
        if not np.allclose(self.body.initial, [x, y, angle], atol=1e-8, rtol=0):
            raise ValueError("room registration")
        self.renderer.update_scene(self.body.data, camera=self.cam, scene_option=self.opt)
        scene = self.renderer.scene
        for s, (sx, sy) in enumerate(self.world["centers"]):
            col = [0.95, 0.72, 0.20, 1] if s == row["target_station"] else [0.48, 0.85, 0.95, 1]
            dx, dy = sx, sy - 7
            ctr = np.array(
                [
                    x + dx * math.cos(angle) - dy * math.sin(angle),
                    y + dx * math.sin(angle) + dy * math.cos(angle),
                    0.003,
                ]
            )
            for a in np.linspace(0, math.tau, 32, endpoint=False):
                mark = ctr + [0.025 * math.cos(a), 0.025 * math.sin(a), 0]
                mujoco.mjv_initGeom(
                    scene.geoms[scene.ngeom],
                    mujoco.mjtGeom.mjGEOM_SPHERE,
                    np.array([0.0018] * 3),
                    mark,
                    np.eye(3).ravel(),
                    np.array(col),
                )
                scene.ngeom += 1
        return Image.fromarray(self.renderer.render()), q[0]


def clip(path, nframes, get):
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{W}x{H}",
        "-r",
        str(FPS),
        "-i",
        "pipe:0",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-threads",
        "3",
        "-crf",
        "17",
        "-pix_fmt",
        "yuv420p",
        str(path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for i in range(nframes):
            proc.stdin.write(np.asarray(get(i), dtype=np.uint8).tobytes())
    finally:
        proc.stdin.close()
    if proc.wait():
        raise RuntimeError("motion encoding failed")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    world, trials = evidence()
    cam = Photographer(args.model, world)
    total = json.loads((DOG / "summary.json").read_text())
    assert total["worlds"] == 48 and total["model_pin"] == "e00a6ab1495c421c0ed522cdf4eb1d3fc436c249"
    native, rewired = trials["connectome", 1], trials["rewired", 1]
    assert (native["cutoff_ms"], native["outcome"], rewired["cutoff_ms"], rewired["outcome"]) == (
        6560,
        "correct_target_stop",
        9500,
        "timeout",
    )
    assert (trials["connectome", 0]["cutoff_ms"], trials["connectome", 0]["outcome"]) == (
        2300,
        "correct_target_stop",
    )
    expected = [468, 25, 37, 480]
    heldout = json.loads((DOG.parent / "confirm/summary.json").read_text())
    assert (heldout["nominal_trajectories"], heldout["episode_count"], len(heldout["networks"])) == (
        1920,
        40,
        6,
    )
    counts = [heldout["methods"][m]["correct"] for m in ("connectome", "rewired", "random", "class_mean")]
    if any(heldout["methods"][m]["n"] != 480 for m in heldout["methods"]):
        raise ValueError("holdout denominator")
    if counts != expected:
        raise ValueError("review the updated outcome narration")
    # Floor-plan overview uses the exact collision footprints for room registration.
    polygons = []
    for solid in cam.solids:
        b = solid.box
        c, s = math.cos(b.angle_rad), math.sin(b.angle_rad)
        polygons.append(
            [
                (b.cx + c * x - s * y, b.cy + s * x + c * y)
                for x, y in [
                    (-b.width / 2, -b.depth / 2),
                    (b.width / 2, -b.depth / 2),
                    (b.width / 2, b.depth / 2),
                    (-b.width / 2, b.depth / 2),
                ]
            ]
        )
    pts = np.array([v for polygon in polygons for v in polygon])
    lo, hi = pts.min(0), pts.max(0)
    scale = min(256 / (hi - lo)[0], 119 / (hi - lo)[1])

    def mapxy(p):
        return (50 + (p[0] - lo[0]) * scale, 538 - (p[1] - lo[1]) * scale)

    inset = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(inset)
    for polygon in polygons:
        draw.polygon([mapxy(p) for p in polygon], fill="#597667")
    x, y = mapxy((0, 7))
    draw.ellipse((x - 5, y - 5, x + 5, y + 5), fill=GOLD, outline=WHITE, width=1)
    first = trials["connectome", 0]

    def opening(i):
        t = min(3300, i * 40)
        photo, used = cam.draw(first, t)
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        label(d, 44, 40, "FLY NOSE     /     EMBODIED OLFACTION", 18, GREEN, "mono")
        label(d, 40, 96, "A dog with", 72, WHITE, "serif")
        label(d, 40, 182, "a fly’s nose", 80, WHITE, "serif")
        label(d, 44, 304, "A chemical identity becomes", 27, MUTED)
        label(d, 44, 346, "a decision to stop.", 27, MUTED)
        img.paste(inset.crop((42, 400, 312, 544)), (42, 400))
        label(d, 288, 448, "Scanned room", 19, WHITE, "bold")
        label(d, 288, 483, "●  Trial aisle", 18, GOLD)
        img.paste(photo.resize((687, 375)), (562, 82))
        label(d, 564, 476, "GOLD  Ethyl decanoate", 20, GOLD, "bold")
        label(d, 825, 476, "BLUE  Methanol", 20, "#91d9e8", "bold")
        label(
            d, 564, 518, f"First DEV run  ·  target near  ·  simulated t = {used / 1000:.2f} s", 20, MUTED
        )
        d.line((44, 562, 1216, 562), fill=LINE)
        label(
            d,
            44,
            582,
            "Recorded joint poses  ·  Petoi Bittle V1 proxy  ·  captured OpenPlan3D room",
            22,
            MUTED,
        )
        return img

    def split(i):
        t = i * 40
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        label(
            d,
            37,
            28,
            "FIRST DEVELOPMENT EPISODE 618200     /     SAME GAIT, SENSORS AND ROOM",
            17,
            GREEN,
            "mono",
        )
        label(d, 34, 65, "Move the target to the far station", 49, WHITE, "serif")
        for j, (name, row) in enumerate((("Native fly wiring", native), ("Shuffled wiring", rewired))):
            x = 37 + j * 624
            phase = "Walking"
            if t >= row["cutoff_ms"]:
                phase = "Target stop" if row["outcome"] == "correct_target_stop" else "Time limit"
            elif any(e["t"] <= t for e in row["events"]):
                phase = "Continuing"
            label(d, x, 143, name, 26, WHITE, "bold")
            pic, used = cam.draw(row, t)
            img.paste(pic.resize((581, 317)), (x, 188))
            d.rounded_rectangle((x + 12, 200, x + 239, 235), radius=5, fill=BG)
            label(
                d,
                x + 21,
                208,
                f"{used / 1000:.2f} s  ·  {phase}",
                17,
                GOLD if phase == "Target stop" else WHITE,
                "mono",
            )
        d.line((37, 530, 1240, 530), fill=LINE)
        label(d, 37, 549, "Held-out stops / 480 runs", 22, MUTED)
        label(d, 37, 585, "40 episodes × 2 orders × 6 seeds", 17, MUTED, "mono")
        for j, (word, value) in enumerate(zip(("Native", "Shuffled", "Random", "Class means"), counts)):
            x = 422 + j * 208
            label(d, x, 548, str(value), 45, GREEN if j in (0, 3) else WHITE, "serif")
            label(d, x, 603, word, 19, MUTED)
        return img

    try:
        clip(args.out / "open.mp4", 84, opening)
        clip(args.out / "body.mp4", 264, split)
    finally:
        cam.renderer.close()


if __name__ == "__main__":
    main()
