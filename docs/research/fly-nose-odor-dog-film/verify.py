"""Verify decoded deliverable and recompute first-episode map registration and terminal distances."""

import argparse
import gzip
import hashlib
import itertools
import json
import math
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOG = HERE.parents[2] / "fly_nose_io/competition/odor_dog/results"


def stamp(text):
    h, m, s = text.replace(",", ".").split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("directory", type=Path)
    a.add_argument("--submission", action="store_true", help="verify the full alternate cut")
    args = a.parse_args()
    if args.submission:
        video_file, captions_file, chapters_file, script_file = (
            "fly-nose-odor-dog-submission.mp4",
            "submission.en.srt",
            "submission.chapters.json",
            "submission-narration.json",
        )
        lo, hi = 100, 140
    else:
        video_file, captions_file, chapters_file, script_file = (
            "odor-dog-evidence.mp4",
            "odor-dog.en.srt",
            "chapters.json",
            "narration.json",
        )
        lo, hi = 40, 65
    p = args.directory / video_file
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(p), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True,
        check=True,
        text=True,
    )
    output = result.stderr
    frames = int(re.findall(r"frame=\s*(\d+)", output)[-1])
    audio = output.split("Summary:")[-1]
    probe = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(p)]
        )
    )
    video, sound = probe["streams"]
    duration = float(probe["format"]["duration"])
    assert (
        frames == int(video["nb_frames"])
        and video["codec_name"] == "h264"
        and video["r_frame_rate"] == "25/1"
    )
    assert sound["codec_name"] == "aac" and sound["sample_rate"] == "48000" and lo <= duration <= hi
    srt = (args.directory / captions_file).read_text()
    times = [(stamp(x), stamp(y)) for x, y in re.findall(r"(\d+:\d+:\d+,\d+) --> (\d+:\d+:\d+,\d+)", srt)]
    assert all(0 <= x < y <= duration for x, y in times) and all(
        b <= c for (_, b), (c, _) in itertools.pairwise(times)
    )
    chapters = json.loads((args.directory / chapters_file).read_text())
    assert math.isclose(chapters[-1]["end_s"], frames / 25) and all(
        left["end_s"] == right["start_s"] for left, right in itertools.pairwise(chapters)
    )
    script = json.loads((HERE / script_file).read_text())
    assert [section["id"] for section in script] == [chapter["scene"] for chapter in chapters]
    narrative = " ".join(line for section in script for line in section["lines"]).split()
    cues = [block.strip().splitlines()[2:] for block in srt.strip().split("\n\n")]
    assert narrative == " ".join(" ".join(lines) for lines in cues).split()
    if args.submission:
        from collections import Counter

        from submission import heldout_rows

        episodes, _ = heldout_rows()
        print(
            "Independent episodes by count of correct paired trials:", dict(Counter(n for _, n in episodes))
        )
        print("Failed independent episode:", [episode for episode, n in episodes if not n])
    world = json.loads((DOG / "worlds.json").read_text())["618200"]
    largest = 0.0
    total = 0
    for method in ("connectome", "rewired", "random", "class_mean"):
        with gzip.open(DOG / (method + ".jsonl.gz"), "rt") as f:
            records = [json.loads(next(f)), json.loads(next(f))]
        for station, row in enumerate(records):
            assert (
                row["condition"] == "nominal"
                and row["episode"] == 618200
                and row["target_station"] == station
            )
            reg = row["map_registration"]
            ox, oy, angle = reg["native_settled_xyyaw"]
            sx, sy = reg["map_start"]
            c, s = math.cos(angle), math.sin(angle)
            prev = -20
            for pose in row["qpos_trace"]:
                t, x, y, z, _, nx, ny, nz = pose[:8]
                assert t == prev + 20 and z == nz
                dx, dy = nx - ox, ny - oy
                largest = max(largest, math.hypot(x - (sx + c * dx + s * dy), y - (sy - s * dx + c * dy)))
                total += 1
                prev = t
            last = row["qpos_trace"][-1]
            distance = math.dist(last[1:3], world["centers"][station])
            assert math.isclose(distance, row["target_distance_after_standing_m"], abs_tol=1e-9)
            assert row["outcome"] != "correct_target_stop" or (
                distance <= 0.05 and row["cause"] == "recognizer"
            )
    assert largest < 1e-8
    tallies = {}
    for method in ("connectome", "rewired", "random", "class_mean"):
        n = correct = 0
        for seed in range(63093, 63099):
            with gzip.open(DOG.parent / "confirm" / str(seed) / (method + ".jsonl.gz"), "rt") as stream:
                for row in map(json.loads, stream):
                    if row["condition"] == "nominal":
                        n += 1
                        correct += (
                            row["cause"] == "recognizer" and row["target_distance_after_standing_m"] <= 0.05
                        )
        if n != 480:
            raise ValueError("held-out count mismatch")
        tallies[method] = correct
    assert tallies == {"connectome": 468, "rewired": 25, "random": 37, "class_mean": 480}
    print(
        json.dumps(
            {
                "duration": duration,
                "decoded_frames": frames,
                "captions": len(times),
                "last_caption_s": times[-1][1],
                "registered_poses": total,
                "max_map_xy_error_m": largest,
                "heldout_stops_per_480": tallies,
                "integrated_lufs": float(re.search(r"I:\s*([-\d.]+) LUFS", audio).group(1)),
                "true_peak_dbtp": float(re.search(r"Peak:\s*([-\d.]+) dBFS", audio).group(1)),
                "caption_sha256": hashlib.sha256(srt.encode("utf-8")).hexdigest(),
                "bytes": p.stat().st_size,
                "sha256": hashlib.file_digest(p.open("rb"), "sha256").hexdigest(),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
