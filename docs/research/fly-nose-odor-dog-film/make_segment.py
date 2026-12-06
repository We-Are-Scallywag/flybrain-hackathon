"""Assemble captioned, narrated evidence, using the pre-rendered fixed trace pairs."""

import argparse
import csv
import gzip
import json
import math
import subprocess
import tempfile
import textwrap
import wave
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
COMP = ROOT / "fly_nose_io/competition"
W, H, FPS = 1280, 720, 25
BG, WHITE, GREEN, GOLD, MUTED, LINE = "#102821", "#fbf4df", "#93e7aa", "#f9c964", "#b5c8b7", "#466653"


def label(d, x, y, s, n=25, color=WHITE, style="regular"):
    path = {
        "regular": "LiberationSans-Regular.ttf",
        "bold": "LiberationSans-Bold.ttf",
        "serif": "LiberationSerif-Regular.ttf",
        "mono": "LiberationMono-Regular.ttf",
    }[style]
    d.text((x, y), s, font=ImageFont.truetype(path, n), fill=color, anchor="lt")


def top(tag, title):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    label(d, 49, 38, tag, 18, GREEN, "mono")
    label(d, 45, 88, title, 58, WHITE, "serif")
    return im, d


def holdout():
    r = {}
    with gzip.open(COMP / "olfactory_reliability/confirm/predictions.csv.gz", "rt") as f:
        for row in csv.DictReader(f):
            c = r.setdefault(row["representation"], Counter())
            c["n"] += 1
            c["win"] += int(row["correct"])
    im, d = top(
        "PREREGISTERED CHEMICAL HOLDOUT    /    55 UNSEEN MOLECULES", "Which of twelve odors came back?"
    )
    label(
        d,
        49,
        184,
        "Same noisy presentations  ·  1,200 queries  ·  10 wiring / calibration seeds",
        22,
        MUTED,
    )
    names = [
        ("connectome", "Fly wiring", GREEN),
        ("rewired", "Shuffled wiring", MUTED),
        ("random", "Random wiring", MUTED),
        ("class_mean", "Class means", GOLD),
    ]
    for i, (key, word, color) in enumerate(names):
        y = 251 + i * 71
        a = r[key]
        assert a["n"] == 12000
        rate = a["win"] / a["n"]
        label(d, 50, y, word, 29, WHITE, "bold" if i in (0, 3) else "regular")
        d.rounded_rectangle((342, y + 5, 930, y + 28), radius=5, fill="#29433a")
        d.rounded_rectangle((342, y + 5, 342 + round(588 * rate), y + 28), radius=5, fill=color)
        label(d, 970, y - 6, f"{100 * rate:.2f}%", 36, color, "bold")
    d.line((49, 551, 1214, 551), fill=LINE)
    label(
        d,
        49,
        576,
        "4,337 simulated neurons   ·   344 PN outputs   ·   Receptor responses from Hallem & Carlson",
        22,
        MUTED,
    )
    return im


def gpu():
    results = json.loads((COMP / "olfactory_gpu/dev/audit.json").read_text())["dev_descriptive"]
    im, d = top("CUDA DEVELOPMENT ASSAY    /    ONE ORN-TO-PN LAYER", "Which wiring details mattered?")
    label(d, 49, 185, "Keep both glomerular labels on every rewired connection.", 26, MUTED)
    for i, (name, word, col) in enumerate(
        [
            ("native", "Native wiring", WHITE),
            ("glomerular_shuffle", "Within-channel shuffle", GREEN),
            ("positive_mean", "Positive-ORN mean", GOLD),
        ]
    ):
        x = 49 + i * 398
        d.line((x, 269, x + 352, 269), fill=col, width=3)
        rate = results[name]["saturating"]["accuracy_pc"]
        label(d, x, 301, f"{rate:.2f}%", 64, col, "serif")
        label(d, x, 402, word, 27, col, "bold")
    delta = results["glomerular_shuffle"]["saturating"]
    lo, hi = delta["paired_exploratory_interval_pp"]
    label(
        d,
        49,
        498,
        f"Native minus within-channel shuffle  {delta['native_minus_pp']:+.2f} points   ·   95% interval {lo:.2f} to {hi:+.2f}",
        24,
        WHITE,
    )
    label(
        d,
        49,
        568,
        "Twelve synthetic noise conditions  ·  100 paired episodes  ·  saturating readout  ·  RTX Spark N1X",
        21,
        MUTED,
    )
    return im


def chip():
    archive = ROOT / "fly_nose_io/evidence/xiao-sense/xiao-16-positive-fp32"
    audit = json.loads((archive / "audit.json").read_text())
    replay = json.loads((archive / "python-replay.json").read_text())
    with (archive / "readout.jsonl").open() as f:
        rows = [v["device"] for item in f if "device" in (v := json.loads(item))]
    windows = [r for r in rows if r["type"] == "diagnostic"]
    counts = [r["counts"][0] for r in windows]
    assert (len(windows), sum(counts), audit["retained_packets_by_role"], replay["selection_counts"]) == (
        60,
        490,
        [490, 0],
        {"teaching": 1, "target": 59},
    )
    assert replay["status"] == "match" and replay["checked_windows"] == 60
    im, d = top(
        "PHYSICAL RADIO + ONBOARD CIRCUIT    /    SEPARATE BENCH TEST", "The fly circuit ran on the XIAO"
    )
    label(d, 49, 182, "Signed iPhone 16 Pro  →  ESP32-S3 scanner  →  LED intent", 27, MUTED)
    label(d, 49, 258, "Enrolled reports per half-second", 23, WHITE, "bold")
    base = 425
    for i, n in enumerate(counts):
        x = 50 + i * 19
        d.rectangle(
            (x, base - round(n / max(counts) * 112), x + 12, base),
            fill=GOLD if windows[i]["selected"] == "teaching" else GREEN,
        )
    d.line((49, base + 3, 1185, base + 3), fill=LINE)
    label(d, 49, 446, "0 s · teach", 18, GOLD, "mono")
    label(d, 1003, 446, "30 s · end", 18, MUTED, "mono")
    label(d, 49, 500, "490 target reports   ·   59 target intents   ·   0 decoy reports", 31, WHITE, "bold")
    label(
        d,
        49,
        570,
        "Scallywag / Fly Nose   ·   FlyWire · DoOR · Neuraffica · Petoi / Bittle MuJoCo · OpenPlan3D",
        19,
        MUTED,
    )
    return im


def ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


def stamp(x):
    m = round(x * 1000)
    secs, ms = divmod(m, 1000)
    mins, s = divmod(secs, 60)
    return f"00:{mins:02}:{s:02},{ms:03}"


def arguments():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--waves", type=Path, required=True)
    a.add_argument("--shots", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    return a.parse_args()


def default_captions(line):
    parts = textwrap.wrap(line, 48, break_long_words=False, break_on_hyphens=False)
    return ["\n".join(parts[i : i + 2]) for i in range(0, len(parts), 2)]


def assemble(
    args,
    *,
    script,
    cards,
    captions_name,
    chapters_name,
    video_name,
    limits,
    split_captions=default_captions,
):
    args.out.mkdir(parents=True, exist_ok=True)
    records = json.loads(script.read_text())
    cues = []
    chapters = []
    nframes = 0
    rate = 22050
    clips = []
    with tempfile.TemporaryDirectory() as name:
        tmp = Path(name)
        pcm = tmp / "voice.wav"
        with wave.open(str(pcm), "wb") as voice:
            voice.setparams((1, 2, rate, 0, "NONE", "not compressed"))
            for rec in records:
                scene = rec["id"]
                start = nframes / FPS
                audio = bytearray(bytes(2 * round(0.26 * rate)))
                for i, line in enumerate(rec["lines"]):
                    with wave.open(str(args.waves / f"{scene}-{i}.wav")) as piece:
                        if piece.getparams()[:3] != (1, 2, rate):
                            raise ValueError(piece.getparams())
                        block = piece.readframes(piece.getnframes())
                        length = len(block) / 2 / rate
                    begun = start + len(audio) / 2 / rate
                    words = line.split()
                    used = 0
                    for fragment in split_captions(line):
                        end = used + len(fragment.split())
                        cues.append(
                            f"{len(cues) + 1}\n{stamp(begun + length * used / len(words))} --> {stamp(begun + length * end / len(words))}\n{fragment}\n"
                        )
                        used = end
                    audio.extend(block)
                    audio.extend(bytes(2 * round(0.16 * rate)))
                frames = math.ceil((len(audio) / 2 / rate + 0.25) * FPS)
                final = round((nframes + frames) * rate / FPS) - round(nframes * rate / FPS)
                audio.extend(bytes(final * 2 - len(audio)))
                voice.writeframes(audio)
                chapter = tmp / (scene + ".mp4")
                clips.append(chapter)
                if scene in ("open", "body"):
                    src = ["-i", args.shots / (scene + ".mp4")]
                    filt = f"tpad=stop_mode=clone:stop_duration={frames / FPS:.5f}"
                else:
                    picture = tmp / (scene + ".png")
                    cards[scene]().save(picture)
                    src = ["-loop", 1, "-framerate", FPS, "-i", picture]
                    filt = "null"
                ff(
                    *src,
                    "-vf",
                    filt,
                    "-frames:v",
                    frames,
                    "-an",
                    "-c:v",
                    "libx264",
                    "-threads",
                    3,
                    "-preset",
                    "veryfast",
                    "-crf",
                    18,
                    "-pix_fmt",
                    "yuv420p",
                    chapter,
                )
                nframes += frames
                chapters.append({"scene": scene, "start_s": start, "end_s": nframes / FPS})
        srt = args.out / captions_name
        srt.write_text("\n".join(cues), encoding="utf8")
        (args.out / chapters_name).write_text(json.dumps(chapters, indent=2) + "\n")
        manifest = tmp / "chapters.txt"
        manifest.write_text("".join(f"file '{p}'\n" for p in clips))
        track = args.out / video_name
        style = "FontName=Liberation Sans,FontSize=16,Outline=0,Shadow=0,MarginV=8,PrimaryColour=&H00EBF4F9,Alignment=2"
        ff(
            "-f",
            "concat",
            "-safe",
            0,
            "-i",
            manifest,
            "-i",
            pcm,
            "-vf",
            f"subtitles=filename='{srt.resolve()}':force_style='{style}'",
            "-af",
            "loudnorm=I=-16:TP=-1.5:LRA=7",
            "-c:v",
            "libx264",
            "-threads",
            4,
            "-preset",
            "fast",
            "-crf",
            18,
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-ar",
            48000,
            "-b:a",
            "112k",
            "-movflags",
            "+faststart",
            track,
        )
        seconds = float(
            subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", track],
                text=True,
            )
        )
        if not limits[0] <= seconds <= limits[1]:
            raise ValueError(f"cut outside segment limit {seconds}")
        print(f"{seconds:.3f} s; {nframes} frames; {len(cues)} captions")


if __name__ == "__main__":
    assemble(
        arguments(),
        script=HERE / "narration.json",
        cards={"holdout": holdout, "gpu": gpu, "chip": chip},
        captions_name="odor-dog.en.srt",
        chapters_name="chapters.json",
        video_name="odor-dog-evidence.mp4",
        limits=(40, 65),
    )
