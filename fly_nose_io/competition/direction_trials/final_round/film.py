"""Render the archived unknown-heading demonstration. No robotics I/O.

MUJOCO_GL=egl uv run --python 3.12 --with mujoco==3.3.7 --with pillow --with numpy \
  python film.py --model /path/to/pinned/bittle-mujoco --out showcase.mp4 [--waves /path/to/piper-lines]
With --voice-script PATH, write the local Piper voice.py input instead of rendering.
"""

import argparse
import gzip
import json
import math
import statistics
import subprocess
import tempfile
import wave
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path

import mujoco
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
SUITE = HERE.parent / "four_site_firmware/results"
BENCH = HERE.parents[1] / "biboard/evidence/usb-replacement-sniff"
BG, PANEL, TEXT, SOFT = "#101f28", "#1c303c", "#fff5db", "#aac0c7"
GOLD, PINK, MINT, GRID = "#ffce63", "#fa999f", "#8ee8c0", "#3a5159"
SIDES = ["FRONT", "LEFT", "BACK", "RIGHT"]
FPS, SEC = 12, 47.5
LINES = [
    ("opening", 0.12, "The louder phone is a decoy. The enrolled iPhone starts behind the dog."),
    (
        "survey",
        4.85,
        "A simulated Bittle walks to four places. The fly circuit on the host identifies the enrolled signal. An emulated ESP thirty-two compares its strength across the four sites.",
    ),
    ("back", 17.87, "The chip chooses back. The dog turns and takes a step."),
    (
        "again",
        26.65,
        "After a second survey, it chooses forward. It finishes twelve point six centimeters from the target.",
    ),
    (
        "stats",
        35.1,
        "Eight layouts. Eight correct first directions. Four finishes within fifteen centimeters.",
    ),
    (
        "real",
        41.38,
        "Separately, a physical Bittle started aligned. The operator saw its nose touch the enrolled phone.",
    ),
]


@lru_cache(maxsize=64)
def font(size, style):
    family = {
        "bold": "LiberationSans-Bold",
        "serif": "LiberationSerif-Regular",
        "mono": "LiberationMono-Regular",
        "normal": "LiberationSans-Regular",
    }[style]
    return ImageFont.truetype(family + ".ttf", size)


def txt(d, p, s, size, color=TEXT, style="normal", anchor="lt"):
    d.text(p, s, font=font(size, style), fill=color, anchor=anchor)


def rows(p):
    with gzip.open(p, "rt") if p.suffix == ".gz" else p.open() as fp:
        return list(map(json.loads, fp))


def source():
    table = rows(HERE / "assets/behind.jsonl.gz")
    meta = table[0]
    assert meta["condition"] == "clear" and meta["bearing_deg"] == 180 and meta["seed"] == 92102
    assert (
        meta["full_archive_record_matched"] and meta["guest_receipts_matched"] and meta["choices"] == [2, 0]
    )
    poses = sorted((r for r in table if r["type"] in {"pose", "pose_detail"}), key=lambda p: p["t"])
    events = [r for r in table if r["type"] == "event"]
    assert poses[0]["t"] == 0 and poses[-1]["t"] == meta["simulated_s"]
    assert (HERE / "assets/behind.jsonl.gz").is_file()
    selected = next(
        r for r in rows(SUITE / "trials.jsonl.gz") if r["condition"] == "clear" and r["seed"] == 92102
    )
    receipts = [
        r for r in rows(SUITE / "guest-receipts.jsonl") if r["condition"] == "clear" and r["seed"] == 92102
    ]
    choices = [r for r in events if r["event"] == "choice"]
    for receipt, event in zip(receipts, choices, strict=True):
        assert (
            receipt["direction"] == event["choice"]
            and receipt["matrix_sha256"] == event["guest"]["matrix_sha256"]
        )
    summary = json.loads((SUITE / "summary.json").read_text())["conditions"]
    for k in ("clear", "noisy"):
        assert (
            summary[k]["correct_first_quadrant"],
            summary[k]["final_within_15cm"],
            summary[k]["median_final_target_m"],
        ) == (8, 4, 0.1574)
    ob = json.loads((BENCH / "floor-contact02-operator.json").read_text())
    assert ob["contact_observed"] and "lifted" in ob["intervention"] and ob["target"] == "iPhone 17 Pro Max"
    return meta, poses, events, selected


def yaw(q):
    w, x, y, z = q[3:7]
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


class Camera:
    def __init__(self, root, meta):
        assert (
            subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True).strip()
            == meta["model_revision"]
        )
        assert mujoco.__version__ == meta["mujoco_version"]
        self.model = mujoco.MjModel.from_xml_path(str(root / "bittle.xml"))
        self.model.vis.global_.offwidth = 600
        self.model.vis.global_.offheight = 340
        self.data = mujoco.MjData(self.model)
        self.r = mujoco.Renderer(self.model, 340, 600)
        self.cam = mujoco.MjvCamera()
        self.cam.azimuth = math.degrees(meta["initial_heading"]) + 85
        self.cam.elevation = -28
        self.cam.distance = 0.47
        self.opt = mujoco.MjvOption()
        self.opt.geomgroup[1] = 0
        self.opt.sitegroup[:] = 0
        self.meta = meta

    def draw(self, q):
        self.data.qpos[:] = q
        mujoco.mj_forward(self.model, self.data)
        self.cam.lookat[:] = [q[0], q[1], 0.051]
        self.r.update_scene(self.data, camera=self.cam, scene_option=self.opt)
        scene = self.r.scene
        scene.flags[mujoco.mjtRndFlag.mjRND_SHADOW] = False
        # These colored plates are viewer-only emitter markers; they never collide.
        for role, color in (("target", [0.93, 0.66, 0.16, 1]), ("decoy", [0.94, 0.38, 0.48, 1])):
            x, y = self.meta[role]
            for half, z, rgba in [
                ([0.035, 0.065, 0.002], 0.002, color),
                ([0.029, 0.053, 0.001], 0.005, [0.06, 0.13, 0.17, 1]),
            ]:
                mujoco.mjv_initGeom(
                    scene.geoms[scene.ngeom],
                    mujoco.mjtGeom.mjGEOM_BOX,
                    np.array(half),
                    np.array([x, y, z]),
                    np.eye(3).ravel(),
                    np.array(rgba),
                )
                scene.ngeom += 1
        return Image.fromarray(self.r.render()).resize((701, 394), Image.Resampling.BILINEAR)


def map_px(xy, heading):
    x, y = xy
    c, s = math.cos(heading), math.sin(heading)
    return (round(1039 + 338 * (x * c + y * s)), round(334 - 338 * (y * c - x * s)))


def phone(d, cx, cy, color, name, below):
    d.rounded_rectangle((cx - 10, cy - 16, cx + 10, cy + 16), radius=4, fill=BG, outline=color, width=3)
    d.line((cx - 3, cy - 10, cx + 3, cy - 10), fill=color, width=2)
    txt(d, (cx, cy + 24 if below else cy - 35), name, 18, color, "bold", "mt")


def map_draw(d, meta, poses, i, events, nround):
    head = meta["initial_heading"]
    q = poses[i]["qpos"]
    t = poses[i]["t"]
    d.rounded_rectangle((759, 135, 1240, 529), radius=12, fill=PANEL)
    txt(d, (780, 157), "OVERHEAD  /  ROBOT PATH", 17, SOFT, "mono")
    for x in range(-6, 6):
        px = 1039 + 34 * x
        if 780 < px < 1220:
            d.line((px, 215, px, 449), fill="#233943")
    for y in range(-3, 4):
        py = 334 + y * 34
        d.line((785, py, 1220, py), fill="#233943")
    line = [map_px(p["qpos"][:2], head) for p in poses[: i + 1 : 3]]
    if len(line) > 1:
        d.line(line, fill="#83b2ad", width=2)
    for e in events:
        if e["event"] == "dwell_end" and e["round"] == nround and e["t"] <= t:
            x, y = map_px(e["xy"], head)
            d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=GOLD)
    phone(d, *map_px(meta["target"], head), GOLD, "17  TARGET", False)
    phone(d, *map_px(meta["decoy"], head), PINK, "16  DECOY", True)
    x, y = map_px(q[:2], head)
    bearing = yaw(q) - head
    points = [
        (x + size * math.cos(bearing + offset), y - size * math.sin(bearing + offset))
        for size, offset in ((13, 0), (9, 2.45), (9, -2.45))
    ]
    d.polygon(points, fill=MINT, outline=BG, width=2)
    d.line((783, 473, 817, 473), fill=TEXT, width=3)
    txt(d, (824, 465), "10 cm", 17, SOFT)
    txt(d, (1142, 465), "pose trace", 16, SOFT)
    txt(d, (783, 498), "Synthetic BLE   ·   Decoy transmits 7 dB louder", 19, TEXT)


def title(d, kicker, title):
    txt(d, (42, 24), kicker, 18, MINT, "mono")
    txt(d, (40, 62), title, 53, TEXT, "serif")


def timeline(v, events, meta):
    times = {(r["event"], r["round"]): r["t"] for r in events}
    cuts = [
        (0, 0),
        (4.75, 0),
        (17.75, times["choice", 1]),
        (22.75, times["survey_start", 2]),
        (29.75, times["choice", 2]),
        (33.9, meta["simulated_s"]),
        (SEC, meta["simulated_s"]),
    ]
    return float(np.interp(v, [p[0] for p in cuts], [p[1] for p in cuts]))


def panel_stats(d, physical):
    if physical:
        title(d, "PHYSICAL TRIAL   /   SEPARATE PREALIGNED START", "The operator saw the nose touch the 17")
        txt(d, (44, 191), "“Yes, I saw the nose touch the 17”", 68, GOLD, "serif")
        txt(d, (46, 309), "The operator lifted and stopped the real Bittle at first contact.", 34, TEXT)
        d.line((46, 392, 1237, 392), fill=GRID, width=2)
        txt(d, (47, 441), "6 of 6", 64, MINT, "bold")
        txt(d, (47, 539), "post-teaching choices selected the enrolled 17", 26, TEXT)
        txt(d, (760, 441), "0", 64, PINK, "bold")
        txt(d, (760, 539), "decoy choices, with both phones heard", 24, TEXT)
        txt(
            d, (46, 654), "FLOOR-CONTACT02   /   OPERATOR OBSERVATION + ONBOARD RADIO LOG", 18, SOFT, "mono"
        )
    else:
        title(
            d,
            "SIMULATION RESULTS   /   PAIRED OPEN-FLOOR LAYOUTS",
            "Eight starting layouts, two radio conditions",
        )
        txt(
            d,
            (45, 171),
            "Each layout ran once in a clear field and once with simulated ripple, noise and packet loss.",
            26,
            SOFT,
        )
        for i, (number, desc) in enumerate(
            [
                ("8 / 8", "first directions correct"),
                ("4 / 8", "finished within 15 cm"),
                ("15.7 cm", "median final distance"),
            ]
        ):
            x = 45 + 406 * i
            d.line((x, 283, x + 352, 283), fill=MINT if i != 1 else GOLD, width=3)
            txt(d, (x, 321), number, 65, MINT if i != 1 else GOLD, "bold")
            txt(d, (x, 426), desc, 27, TEXT)
        txt(
            d,
            (45, 550),
            "Same outcomes in both conditions. External pose feedback guided the sampling walks.",
            26,
            SOFT,
        )
        txt(
            d,
            (46, 654),
            "MUJOCO 3.3.7   /   EMULATED XTENSA ESP32   /   PETOI GAITS + BITTLE V1 MODEL",
            18,
            SOFT,
            "mono",
        )


def sound(path, waves):
    rate = 22050
    audio = np.zeros(round(SEC * rate), np.int16)
    for scene, start, _ in LINES:
        with wave.open(str(waves / f"{scene}-0.wav"), "rb") as w:
            assert w.getparams()[:3] == (1, 2, rate)
            samples = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
        i = round(rate * start)
        if i + len(samples) > len(audio) or audio[i : i + len(samples)].any():
            raise ValueError(scene)
        audio[i : i + len(samples)] = samples
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        w.writeframes(audio.tobytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--waves", type=Path)
    parser.add_argument("--voice-script", type=Path)
    args = parser.parse_args()
    if args.voice_script:
        args.voice_script.write_text(
            json.dumps([{"id": k, "lines": [line]} for k, _, line in LINES], indent=2)
        )
        return
    meta, poses, events, trial = source()
    times = [p["t"] for p in poses]
    cam = Camera(args.model, meta)
    choice_times = {e["round"]: e["t"] for e in events if e["event"] == "choice"}
    sample_times = {(e["round"], e["side"]): e["t"] for e in events if e["event"] == "dwell_end"}

    @lru_cache(maxsize=4)
    def camera_frame(i):
        return cam.draw(poses[i]["qpos"])

    with tempfile.TemporaryDirectory() as temp:
        cmd = [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-video_size",
            "1280x720",
            "-framerate",
            str(FPS),
            "-i",
            "pipe:0",
        ]
        if args.waves:
            pcm = Path(temp) / "narration.wav"
            sound(pcm, args.waves)
            cmd.extend(
                ["-i", str(pcm), "-c:a", "aac", "-ar", "48000", "-af", "loudnorm=I=-16:TP=-1.5:LRA=7"]
            )
        cmd.extend(
            [
                "-r",
                "24",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-threads",
                "4",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                "19",
                "-movflags",
                "+faststart",
                str(args.out),
            ]
        )
        enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for n in range(round(SEC * FPS)):
            play = n / FPS
            t = timeline(play, events, meta)
            i = max(0, bisect_right(times, t + 1e-8) - 1)
            p = poses[i]
            im = Image.new("RGB", (1280, 720), BG)
            d = ImageDraw.Draw(im)
            if play >= 35:
                panel_stats(d, play >= 41.25)
            else:
                rnd = 2 if play >= 22.75 else 1
                choice = t >= choice_times[rnd] - 1e-6
                if play < 4.75:
                    title(d, "FLY NOSE   /   UNKNOWN STARTING HEADING", "The target is behind the dog")
                elif not choice:
                    title(
                        d,
                        f"SPATIAL SAMPLING   /   ROUND {rnd} OF 2",
                        "Which side hears the enrolled phone best?",
                    )
                else:
                    title(
                        d,
                        f"QEMU ESP32 GUEST REPLY   /   ROUND {rnd} OF 2",
                        "Turn back toward the target" if rnd == 1 else "Move forward toward the target",
                    )
                im.paste(camera_frame(i), (39, 135))
                d.rounded_rectangle((51, 147, 360, 180), radius=5, fill=BG)
                txt(d, (62, 155), f"MUJOCO   {p['t']:6.1f} s   /   491.2 s", 15, TEXT, "mono")
                txt(
                    d,
                    (47, 542),
                    "Bittle V1 articulated model  ·  recorded poses  ·  accelerated replay",
                    17,
                    SOFT,
                )
                map_draw(d, meta, poses, i, events, rnd)
                sub = (
                    "START   ·   Target 55 cm away, initial bearing 180°"
                    if play < 4.75
                    else f"ESP32 DECISION   /   {SIDES[trial['rounds'][rnd - 1]['choice']]}  ·  {100 * math.dist(p['qpos'][:2], meta['target']):.1f} cm to target"
                    if choice
                    else f"SURVEY {rnd}   /   Enrolled target median at each site"
                )
                txt(d, (43, 586), sub, 28, GOLD if choice else TEXT, "bold")
                for j, side in enumerate(SIDES):
                    x = 46 + j * 211
                    read = t >= sample_times[rnd, j]
                    value = (
                        statistics.median(v[0] for v in trial["rounds"][rnd - 1]["raw_enrolled_windows"][j])
                        / 2
                    )
                    txt(d, (x, 650), side, 17, SOFT, "mono")
                    txt(d, (x, 676), f"{value:g} dBm" if read else "—", 22, GOLD if read else SOFT, "bold")
                txt(d, (885, 646), "Host  ·  FlyWire recognition", 19, SOFT)
                txt(d, (885, 677), "QEMU  ·  ESP32 direction choice", 19, MINT)
            enc.stdin.write(im.tobytes())
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError("FFmpeg export failed")
        cam.r.close()


if __name__ == "__main__":
    main()
