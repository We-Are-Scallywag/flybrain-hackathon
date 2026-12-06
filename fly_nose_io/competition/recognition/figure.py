"""Render the secondary recognition result as a video-ready 1600x900 figure."""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent


def main():
    groups = json.loads((ROOT/"results/iteration2.json").read_text())
    groups.pop("shared_only")
    values = {method: sum(regime[method]["half_tie_accuracy"] for regime in groups.values()) / len(groups)
              for method in next(iter(groups.values()))}
    image = Image.new("RGB", (1600, 900), "#102625")
    draw = ImageDraw.Draw(image)

    def label(x, y, text, size, color="#edf6e9"):
        draw.text((x,y), text, fill=color, font=ImageFont.truetype("LiberationSans-Regular.ttf", size))

    label(80, 68, "FLY NOSE   /   SYNTHETIC RECOGNITION", 27, "#9bc7b5")
    label(80, 135, "Signal strength can distract the identity model", 56)
    label(80, 230, "One-shot target ranking on 32 fresh enrollment pairs", 36)
    rows = [("Fly circuit, original RSSI", "connectome/raw", "#59999a"),
            ("Fly circuit, normalized input", "connectome/normalized", "#efd08c"),
            ("Rewired, normalized input", "rewired/normalized", "#acc4bf"),
            ("Random, normalized input", "random/normalized", "#acc4bf"),
            ("Direct token template", "template_jaccard/raw", "#7ed8c2")]
    for index, (name,key,color) in enumerate(rows):
        y = 330 + 78 * index
        x, length = 560, 715
        label(80,y-4,name,31)
        draw.rounded_rectangle((x,y+4,x+length,y+30),radius=7,fill="#2d4641")
        draw.rounded_rectangle((x,y+4,x+length*values[key],y+30),radius=7,fill=color)
        label(1310,y-9, f"{values[key]:.1%}",37)
    label(80, 768, "Four identifiable conditions • three wiring seeds • direct template needs no calibration", 26, "#bad0c5")
    label(80, 817, "Clamping present signals to teaching strength raised fly accuracy by 8.6 points (paired 95% interval 3.6–13.8).", 25, "#bad0c5")
    image.save(ROOT/"recognition.png")


if __name__ == "__main__":
    main()
