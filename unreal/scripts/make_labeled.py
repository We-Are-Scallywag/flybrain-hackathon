"""Call ffmpeg to label the per-controller venue-5014 clips with the exact caption
required by the orchestrator. Emits one labeled MP4 per controller.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FFMPEG = r"C:\Users\brian\ffmpeg\ffmpeg-master-latest-win64-gpl-shared\bin\ffmpeg.exe"
RENDERS = REPO / "unreal" / "renders"
LABELED = RENDERS / "labeled"
LABELED.mkdir(parents=True, exist_ok=True)
FONT_FILE = r"C\:/Windows/Fonts/arial.ttf"  # ffmpeg drawtext needs an explicit font on Windows

LABELS = {
    "connectome": "Fly circuit (real wiring)",
    "baseline": "Filtered-signal baseline",
    "shuffled": "Shuffled wiring",
    "random": "Random wiring",
}

FIXED_SUFFIX = (
    "Simulated. One randomly drawn test room. "
    "Across 75 test rooms: baseline 25 percent, fly circuit 18 percent."
)


def esc(s: str) -> str:
    """Escape for drawtext text=... Avoid %% entirely by spelling out 'percent'."""
    return (
        s.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace(",", "\\,")
    )


def main() -> None:
    prefix = sys.argv[1] if len(sys.argv) > 1 else "venue-5014"
    for key, label in LABELS.items():
        src = RENDERS / f"{prefix}_{key}.mp4"
        dst = LABELED / f"{prefix}_{key}.mp4"
        if not src.exists():
            print(f"SKIP missing {src}")
            continue
        caption = esc(f"{label}: {FIXED_SUFFIX}")
        vf = (
            f"drawtext=fontfile='{FONT_FILE}':text='{caption}':"
            f"fontcolor=white:fontsize=22:box=1:boxcolor=black@0.78:boxborderw=8:x=20:y=h-50"
        )
        cmd = [
            FFMPEG, "-y", "-i", str(src), "-vf", vf,
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "veryfast",
            str(dst),
        ]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stderr[-1500:])
            raise SystemExit(f"ffmpeg failed for {key}")
        print(f"wrote {dst}")


main()
