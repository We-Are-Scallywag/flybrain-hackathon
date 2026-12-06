#!/usr/bin/env python3
"""Build shit-reel-v1.mp4.  Usage: work/venv/bin/python work/build.py [segs] [final]
segs  = render clean base segments into work/seg_*.mp4 (skips ones that exist)
final = concat segments, film look, labels/captions/subtitles, audio -> out/shit-reel-v1.mp4

To drop in real floor-walk footage later: replace work/seg_floorwalk.mp4 with a
1920x1080, 24 fps, 104-frame (4.33 s) clip, set FLOORWALK_IS_REAL = True, run `final`.
"""
import json, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

SR = "/Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-hackathon/video/shit-reel"
W, ST, CL = f"{SR}/work", f"{SR}/work/stills", f"{SR}/clips"
FPS = 24
NARR_OFFSET = 31.2
FLOORWALK_IS_REAL = False
BG = "0x1d2a2c"

# name, file, kind, end time (s), extra
# kinds: clip (AI clip), still (full-frame push-in), slate (picture window + caption area), chart
SEGS = [
    ("01_lab",       f"{CL}/lab.mp4",            "clip",  3.45, {}),
    ("02_title",     f"{ST}/title2.png",         "still", 9.85, {"z": 0.07}),
    ("03_fly",       f"{CL}/fly.mp4",            "clip",  13.1, {}),
    ("04_prewired",  f"{ST}/prewired2.png",      "still", 16.4, {"z": 0.08}),
    ("05_score",     f"{ST}/score.png",          "still", 22.45, {"z": 0.06}),
    ("06_phones",    f"{ST}/phones.png",         "still", 25.7, {"z": 0.05}),
    ("07_tag",       f"{ST}/tag.png",            "still", 30.9, {"z": 0.12}),
    ("08_flyschool", f"{CL}/flyschool.mp4",      "clip",  35.0, {}),
    ("09_flychart",  f"{ST}/fly.png",            "still", 37.9, {"z": 0.10, "fx": 0.72, "fy": 0.45}),
    ("10_prewired",  f"{ST}/prewired2.png",      "still", 41.5, {"z": 0.10, "fx": 0.8, "fy": 0.5}),
    ("11_computer",  f"{CL}/computer.mp4",       "clip",  47.1, {"slow": 1.12}),
    ("12_chart",     f"{W}/held-out-comparison.png", "chart", 60.5, {}),
    ("13_chip",      f"{CL}/chip.mp4",           "clip",  65.1, {}),
    ("14_phones",    f"{ST}/phones.png",         "slate", 75.65, {"z": 0.05}),
    ("floorwalk",    f"{ST}/lane.png",           "slate", 80.0, {"z": 0.0}),
    ("16_flyend",    f"{ST}/flyschool.png",      "still", 83.1, {"z": 0.10, "fx": 0.68, "fy": 0.4}),
    ("17_endcard",   f"{ST}/endcard.png",        "still", 87.5, {"z": 0.04}),
]
SLATE_KINDS = ("slate", "chart", "simslate")

# ---- v2: teammate's simulation footage (picture only) replaces the computer clip and the
# first 3.5 s of the chart hold. Timeline length and audio are unchanged.
TEAM = f"{W}/teamfilm/fly-nose-final-2m22.mp4"
OUTNAME = "shit-reel-v1.mp4"
if "v2" in sys.argv:
    OUTNAME = "shit-reel-v2.mp4"
    i = [s[0] for s in SEGS].index("11_computer")
    SEGS[i:i + 2] = [
        ("11_sim_walk", TEAM, "simslate", 47.1, {"ss": 23.4, "crop": "462:260:150:240"}),
        ("12a_sim_stop", TEAM, "simslate", 50.6, {"ss": 0.2, "crop": "648:364:580:88"}),
        ("12b_chart", f"{W}/held-out-comparison.png", "chart", 60.5, {}),
    ]

def frames():
    out, prev = [], 0
    for name, src, kind, end, ex in SEGS:
        e = round(end * FPS)
        out.append((name, src, kind, prev, e, ex))
        prev = e
    return out

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(" ".join(cmd)); print(r.stderr[-3000:]); sys.exit(1)

def zp(n, ex, size):
    z, fx, fy = ex.get("z", 0.06), ex.get("fx", 0.5), ex.get("fy", 0.5)
    return (f"zoompan=z='1+{z}*on/{n}':x='(iw-iw/zoom)*{fx}':y='(ih-ih/zoom)*{fy}'"
            f":d={n}:s={size}:fps={FPS}")

def build_segs():
    enc = ["-c:v", "libx264", "-crf", "14", "-preset", "medium", "-pix_fmt", "yuv420p", "-an"]
    for name, src, kind, s, e, ex in frames():
        n = e - s
        out = f"{W}/seg_{name}.mp4"
        if os.path.exists(out):
            continue
        if kind == "clip":
            slow = ex.get("slow", 1.0)
            vf = f"setpts={slow}*PTS,fps={FPS},scale=1920:1080:flags=lanczos,setsar=1"
            cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", vf, "-frames:v", str(n)] + enc + [out]
        elif kind == "still":
            vf = f"crop=2730:1536,scale=3840:2160:flags=lanczos,{zp(n, ex, '1920x1080')},setsar=1"
            cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", vf, "-frames:v", str(n)] + enc + [out]
        elif kind == "slate":
            fc = (f"[1:v]crop=2730:1536,scale=2688:1512:flags=lanczos,{zp(n, ex, '1344x756')},"
                  f"pad=1352:764:4:4:color=0xe8dcc0[p];[0:v][p]overlay=284:20,setsar=1[v]")
            cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={BG}:s=1920x1080:r={FPS}",
                   "-i", src, "-filter_complex", fc, "-map", "[v]", "-frames:v", str(n)] + enc + [out]
        elif kind == "simslate":
            fc = (f"[1:v]fps={FPS},crop={ex['crop']},scale=1344:756:flags=lanczos,"
                  f"pad=1352:764:4:4:color=0xe8dcc0[p];[0:v][p]overlay=284:20,setsar=1[v]")
            cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={BG}:s=1920x1080:r={FPS}",
                   "-ss", str(ex["ss"]), "-i", src, "-filter_complex", fc, "-map", "[v]", "-frames:v", str(n)] + enc + [out]
        elif kind == "chart":
            fc = (f"[1:v]scale=-2:756:flags=lanczos,pad=iw+8:764:4:4:color=0xe8dcc0[p];"
                  f"[0:v][p]overlay=(W-w)/2:20,setsar=1[v]")
            cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={BG}:s=1920x1080:r={FPS}",
                   "-loop", "1", "-i", src, "-filter_complex", fc, "-map", "[v]", "-frames:v", str(n)] + enc + [out]
        run(cmd)
        print("seg", name, n)

# ---------- overlays ----------
FUT = "/System/Library/Fonts/Supplemental/Futura.ttc"
ROCK = "/System/Library/Fonts/Supplemental/Rockwell.ttc"
F_LABEL = ImageFont.truetype(FUT, 30, index=2)
F_SUB = ImageFont.truetype(FUT, 44, index=0)
F_CAP = ImageFont.truetype(ROCK, 36, index=2)
F_CAP2 = ImageFont.truetype(ROCK, 32, index=0)

CUES = [  # narration text exactly as written, with the number of spoken words in the transcript
    ("So how does it work?", 5), ("A fruit fly never goes to school.", 7),
    ("It is born with a nose that is already wired:", 10),
    ("sensor cells of the same kind plug into the same relay.", 11),
    ("Scientists mapped those connections.", 4),
    ("We copied the map into a computer model, and trained nothing.", 11),
    ("In simulated smell tests, with sensor cells dropping out,", 9),
    ("the untrained fly wiring recognized ninety-four percent of new odors.", 9),
    ("A small neural network, trained from scratch, got eighty-six.", 9),
    ("The fly simply comes with the grouping built in.", 9),
    ("Then we swapped smells for Bluetooth,", 6),
    ("and put the circuit on a real robot dog's own chip.", 11),
    ("Shown one phone, once, it picked that phone", 8),
    ("in fifty-one of fifty-six one-second listens.", 6),
    ("It never chose the decoy,", 5), ("even when the decoy was louder.", 6),
    ("Then, on the floor, the real dog walked", 8), ("toward that phone by itself.", 5),
    ("That is the head start of an inborn brain.", 9),
]
CAPTIONS = {
    "12_chart": [("Simulated odor test: fly wiring 94.2%, trained network 86.4%,", F_CAP),
                 ("receptor-label average 98.6%", F_CAP)],
    "12b_chart": [("Simulated odor test: fly wiring 94.2%, trained network 86.4%,", F_CAP),
                  ("receptor-label average 98.6%", F_CAP)],
    "14_phones": [("REAL ROBOT, REAL PHONES: target chosen in 51 of 56 windows, decoy 0", F_CAP),
                  ("Sensing test only. The robot did not walk in this test.", F_CAP2)],
    "floorwalk": [("REAL FLOOR TEST: walked 5.3 seconds toward the target phone", F_CAP),
                  ("in a clear, pre-aligned lane.", F_CAP)],
}

def sub_cues():
    d = json.load(open(f"{SR}/narration/narration_stt.json"))
    ws = [w for w in d["words"] if w["type"] == "word"]
    assert len(ws) == sum(c for _, c in CUES), (len(ws), sum(c for _, c in CUES))
    out, i = [], 0
    for text, c in CUES:
        out.append([text, ws[i]["start"], ws[i + c - 1]["end"]]); i += c
    res = []
    for k, (text, s, e) in enumerate(out):
        nxt = out[k + 1][1] if k + 1 < len(out) else e + 0.5
        end = nxt - 0.02 if nxt - e < 0.7 else e + 0.35
        res.append((text, round((s - 0.06 + NARR_OFFSET) * FPS), round((end + NARR_OFFSET) * FPS)))
    return res

def label_for(name, kind):
    if kind == "chart":
        return "THE TEAM'S\nREAL CHART"
    if kind == "simslate":
        return "SIMULATION:\nTEAM FOOTAGE"
    if name == "floorwalk" and FLOORWALK_IS_REAL:
        return "REAL FOOTAGE"
    return "ILLUSTRATION"

def render_state(label, slate, cap, sub):
    im = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if label:
        bb = d.multiline_textbbox((0, 0), label, font=F_LABEL, spacing=6)
        w, h = bb[2] - bb[0], bb[3] - bb[1]
        x, y = 28, 28
        d.rectangle([x - 10, y - 8, x + w + 12, y + h + 16], fill=(20, 20, 20, 190))
        d.multiline_text((x, y), label, font=F_LABEL, fill=(255, 244, 214, 255), spacing=6)
    if cap:
        y = 800
        for text, font in cap:
            w = d.textlength(text, font=font)
            assert w < 1800, text
            d.text(((1920 - w) / 2, y), text, font=font, fill=(255, 236, 170, 255),
                   stroke_width=2, stroke_fill=(0, 0, 0, 255))
            y += 48
    if sub:
        w = d.textlength(sub, font=F_SUB)
        assert w < 1760, sub
        x, y = (1920 - w) / 2, 972
        d.rounded_rectangle([x - 26, y - 10, x + w + 26, y + 64], radius=10, fill=(0, 0, 0, 170))
        d.text((x, y), sub, font=F_SUB, fill=(255, 255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0, 255))
    return im.tobytes()

def final():
    segs = frames()
    total = segs[-1][4]
    cues = sub_cues()
    states = []
    for f in range(total):
        name, kind = next((n, k) for n, _, k, s, e, _ in segs if s <= f < e)
        sub = next((t for t, s, e in cues if s <= f < e), None)
        states.append((label_for(name, kind), kind in SLATE_KINDS, name if name in CAPTIONS else None, sub))
    ins = []
    for name, *_ in segs:
        ins += ["-i", f"{W}/seg_{name}.mp4"]
    n = len(segs)
    dur = total / FPS
    look = (
        f"concat=n={n}:v=1:a=0,scale=1960:1104:flags=bicubic,"
        "crop=1920:1080:x='20+4*sin(2*PI*t*1.1)+2*sin(2*PI*t*3.3)':y='12+3*sin(2*PI*t*0.7)+2*sin(2*PI*t*4.9)',"
        "eq=saturation=0.80:contrast=1.04:brightness='0.012*sin(2*PI*t*9.7)+0.010*sin(2*PI*t*3.1)':eval=frame,"
        "curves=r='0/0.04 1/0.98':g='0/0.035 1/0.95':b='0/0.03 1/0.86',"
        "noise=alls=11:allf=t+u,vignette=PI/5.5,"
        f"fade=t=in:st=0:d=0.4,fade=t=out:st={dur-0.7}:d=0.7[base]"
    )
    vin = "".join(f"[{i}:v]" for i in range(n))
    ov, ja = n, n + 1
    # audio is pre-mixed into work/mix.wav (jingle + narration at 31.2 s + quiet projector hum)
    fc = f"{vin}{look};[base][{ov}:v]overlay=0:0:format=auto:eof_action=pass,format=yuv420p[v]"
    out = f"{SR}/out/{OUTNAME}"
    cmd = ["ffmpeg", "-v", "error", "-y"] + ins + [
        "-f", "rawvideo", "-pix_fmt", "rgba", "-s", "1920x1080", "-r", str(FPS), "-i", "pipe:0",
        "-i", f"{W}/mix.wav",
        "-filter_complex", fc, "-map", "[v]", "-map", f"{ja}:a",
        "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{dur}", "-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    cache = {}
    for st in states:
        if st not in cache:
            label, slate, capname, sub = st
            cache[st] = render_state(label, slate, CAPTIONS.get(capname), sub)
        p.stdin.write(cache[st])
    p.stdin.close()
    rc = p.wait()
    print("final rc", rc, out, dur)

if __name__ == "__main__":
    a = sys.argv[1:] or ["segs", "final"]
    a = [x for x in a if x != "v2"] or ["segs", "final"]
    if "segs" in a: build_segs()
    if "final" in a: final()
