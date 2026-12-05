# Caption overlays for the venue-5014 Unreal clips. Source: unreal/trajectories/venue-5014_*.json (28c85f0),
# drawn from the 75 held-out rooms by flybrain/demos/fly-nose/results/video-example/CHOICE.md (6992605).
from PIL import Image, ImageDraw, ImageFont
F = lambda s, b=False: ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", s, index=1 if b else 0)
NAMES = {"connectome": "Fly circuit (real wiring)", "shuffled": "Shuffled wiring",
         "random": "Random wiring", "baseline": "Filtered-signal baseline"}
RESULT = {"connectome": "did not find the phone in 180 s", "shuffled": "found the phone in 147.5 s",
          "random": "did not find the phone in 180 s", "baseline": "did not find the phone in 180 s"}
KEY = [("Fly circuit", (255, 242, 77)), ("Shuffled", (230, 77, 255)), ("Random", (77, 255, 153)),
       ("Baseline", (255, 89, 77)), ("Target phone", (60, 220, 120)), ("Decoy phones", (230, 60, 90))]
for c, name in NAMES.items():
    im = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 1920, 150), fill=(10, 12, 18, 215))
    d.text((40, 22), f"{name}: {RESULT[c]}", font=F(52, True), fill=(255, 255, 255))
    d.text((40, 90), "Simulated. One randomly drawn test room. Across 75 test rooms: baseline 25%, fly circuit 18%.",
           font=F(34), fill=(200, 205, 215))
    d.rectangle((0, 1000, 1920, 1080), fill=(10, 12, 18, 215))
    x = 40
    d.text((x, 1020), "Trails:", font=F(32, True), fill=(220, 220, 220)); x += 130
    for label, col in KEY:
        d.ellipse((x, 1027, x + 26, 1053), fill=col); x += 36
        d.text((x, 1020), label, font=F(32), fill=(220, 220, 220)); x += d.textlength(label, font=F(32)) + 40
    im.save(f"video/out5014/cap_{c}.png")
