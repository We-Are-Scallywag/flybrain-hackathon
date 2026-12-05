"""Make all card PNGs for the video. Run: uv run --with pillow python video/make_cards.py"""
import json, glob, os
from PIL import Image, ImageDraw, ImageFont

V = os.path.dirname(os.path.abspath(__file__))
W, H = 1920, 1080
BG, FG, DIM, ACC, GOOD = (14, 17, 24), (245, 247, 250), (160, 170, 185), (255, 190, 60), (110, 220, 150)
FONT = "/System/Library/Fonts/Helvetica.ttc"

def f(size, bold=False):
    return ImageFont.truetype(FONT, size, index=1 if bold else 0)

def new():
    im = Image.new("RGB", (W, H), BG)
    return im, ImageDraw.Draw(im)

def wrap(d, text, font, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= maxw:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

def para(d, text, x, y, font, fill, maxw, gap=1.3):
    for ln in wrap(d, text, font, maxw):
        d.text((x, y), ln, font=font, fill=fill)
        y += int(font.size * gap)
    return y

def center(d, text, y, font, fill):
    d.text(((W - d.textlength(text, font=font)) / 2, y), text, font=font, fill=fill)

def save(im, name):
    im.save(os.path.join(V, "work", name)); print("made", name)

# ---- 1. idea cards (two cards, 12.5 s each) ----
im, d = new()
d.text((120, 150), "Fly Nose", font=f(150, True), fill=ACC)
para(d, "A robot dog that finds one phone by its radio signal.", 120, 380, f(72), FG, 1680)
para(d, "It steers with a real fruit-fly smell circuit: 4,337 neurons from the FlyWire connectome (the fly's real brain wiring map).", 120, 600, f(52), DIM, 1680)
save(im, "idea1.png")
im, d = new()
d.text((120, 150), "The key idea", font=f(90, True), fill=ACC)
para(d, "The dog learns the phone's signal in one shot, then follows it to the phone.", 120, 340, f(72), FG, 1680)
para(d, "We tested it in simulation, and we report the results straight, including where it did not win.", 120, 620, f(52), DIM, 1680)
save(im, "idea2.png")

# ---- 2. recognition table (driven by data/recognition.json) ----
def table(d, cols, rows, x, y, widths, rowh=92, fs=44, hl=None):
    d.text((x, y), "", font=f(fs))
    cx = x
    for c, w in zip(cols, widths):
        d.text((cx, y), c, font=f(fs - 8, True), fill=DIM); cx += w
    y += rowh - 14
    d.line((x, y, x + sum(widths), y), fill=DIM, width=2); y += 14
    for i, r in enumerate(rows):
        cx = x
        col = ACC if hl is not None and i in hl else FG
        for j, (c, w) in enumerate(zip(r, widths)):
            d.text((cx, y), c, font=f(fs, j > 0), fill=col); cx += w
        y += rowh
    return y

rec = json.load(open(os.path.join(V, "data", "recognition.json")))
im, d = new()
d.text((120, 80), rec["title"], font=f(80, True), fill=ACC)
if rec.get("pending"):
    center(d, rec["pending_text"], 460, f(80, True), FG)
else:
    table(d, rec["columns"], rec["rows"], 120, 260, [1000, 700], rowh=110, fs=56)
    if rec.get("note_show"): para(d, rec["note_show"], 120, 800, f(40), DIM, 1680)
save(im, "recognition.png")

# ---- 3. baseline table. Numbers: results/RESULTS-CARD.md and results/pop/summary.md (both under flybrain/demos/fly-nose/) ----
cols = ["Method", "Found the phone", "Went to wrong phone"]
rows = [
    # success: pop/summary.md "Held-out, per policy" table; wrong-target: same table
    ["Fly circuit (real wiring)",   "18.2%", "41.8%"],  # pop/summary.md nose_connectome; RESULTS-CARD.md item 1
    ["Fly circuit, scrambled wiring", "18.7%", "42.7%"],  # pop/summary.md nose_rewired; RESULTS-CARD.md item 2
    ["Fly circuit, random wiring",  "17.8%", "38.7%"],  # pop/summary.md nose_random; RESULTS-CARD.md item 2
    ["Fly circuit, learning off",   "5.3%",  "56.9%"],  # pop/summary.md nose_nolearn
    ["Filtered-signal baseline",    "25.3%", "37.3%"],  # pop/summary.md rssi_filtered; RESULTS-CARD.md item 1
    ["Naive strongest-signal",      "10.7%", "69.3%"],  # pop/summary.md rssi_naive
]
LINE = "One-shot learning is the real effect: +12.9 points (95% CI +6.7 to +20.0)"  # RESULTS-CARD.md item 3; pop/summary.md paired table nose_connectome - nose_nolearn
SUB = "75 unseen simulated rooms, 180 s limit, success = within 0.5 m"  # pop/summary.md header
for name, widths, fs, tw in (("baseline_full.png", [720, 480, 480], 46, 1700), ("baseline_narrow.png", [540, 330, 330], 36, 1200)):
    im, d = new()
    d.text((80, 50), "Against a simple baseline, told straight", font=f(72 if tw > 1500 else 56, True), fill=ACC)
    d.text((80, 150), SUB, font=f(34), fill=DIM)
    y = table(d, cols, rows, 80, 230, widths, rowh=88 if tw > 1500 else 78, fs=fs, hl={0})
    para(d, LINE, 80, y + 40, f(50 if tw > 1500 else 40, True), GOOD, tw)
    save(im, name)

# ---- 4. robot footage slot ----
im, d = new()
center(d, "Robot footage: Brett's Bittle runs (pending)", 470, f(76, True), FG)
save(im, "dog_pending.png")
caps = []
cf = os.path.join(V, "in", "dog_captions.txt")
if os.path.exists(cf):
    caps = [l.strip() for l in open(cf) if l.strip()]
clips = sorted(glob.glob(os.path.join(V, "in", "dog_*.mp4")) + glob.glob(os.path.join(V, "in", "dog_*.mov")))
for i, c in enumerate(clips):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    cap = caps[i] if i < len(caps) else ""
    if cap:
        font = f(48, True)
        tw = d.textlength(cap, font=font)
        d.rectangle((60, 900, 60 + tw + 80, 900 + 100), fill=(0, 0, 0, 200))
        d.text((100, 920), cap, font=font, fill=(255, 255, 255, 255))
    im.save(os.path.join(V, "work", f"cap_{i}.png")); print("made cap", i)

# ---- 5. close ----
im, d = new()
d.text((120, 140), "What's next", font=f(110, True), fill=ACC)
para(d, "Run the circuit on the dog's own chip.", 120, 340, f(72), FG, 1680)
para(d, "The overflow-safety proof is already done.", 120, 470, f(60), DIM, 1680)
d.text((120, 760), "github.com/We-Are-Scallywag/flybrain-hackathon", font=f(56, True), fill=GOOD)
d.text((120, 840), "https://github.com/We-Are-Scallywag/flybrain-hackathon", font=f(36), fill=DIM)
save(im, "close.png")
