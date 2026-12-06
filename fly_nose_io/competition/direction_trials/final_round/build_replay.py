"""Embed scored records for a single-file, offline presentation. The browser never runs a motor."""

from pathlib import Path
import gzip
import json
import math
import statistics

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent / "four_site_firmware" / "results"


def build():
    with gzip.open(RESULTS / "trials.jsonl.gz", "rt") as source:
        trials = list(map(json.loads, source))
    records = []
    for trial in trials:
        yaw = trial["initial_heading"]
        bearing = yaw + math.radians(trial["bearing_deg"])
        start = [
            trial["target"][0] - 0.55 * math.cos(bearing),
            trial["target"][1] - 0.55 * math.sin(bearing),
        ]

        def relative(x, y):
            dx, dy = x - start[0], y - start[1]
            return [
                round(100 * (-math.sin(yaw) * dx + math.cos(yaw) * dy), 2),
                round(100 * (math.cos(yaw) * dx + math.sin(yaw) * dy), 2),
            ]

        trace = [[0, 0, 0, 0]]
        for t, x, y, orientation, action in trial["trace"]:
            trace.append([t, *relative(x, y), round(orientation - yaw, 4)])
        rounds = []
        for step in trial["rounds"]:
            levels = []
            for dwell in step["raw_enrolled_windows"]:
                valid = [sample[0] / 2 for sample in dwell if sample[0] != -32768]
                levels.append(statistics.median(valid) if valid else None)
            rounds.append(
                dict(
                    choice=step["choice"],
                    probes=[relative(x, y) for x, y, _ in step["measured_poses"]],
                    strengths=levels,
                )
            )
        records.append(
            dict(
                bearing=trial["bearing_deg"],
                field=trial["condition"],
                target=relative(*trial["target"]),
                decoy=relative(*trial["decoy"]),
                trace=trace,
                end=round(100 * trial["final_target_m"], 1),
                seconds=trial["simulated_s"],
                rounds=rounds,
            )
        )
    template = (HERE / "replay.template.html").read_text()
    assert template.count("@@RECORDS@@") == 1
    (HERE / "index.html").write_text(
        template.replace("@@RECORDS@@", json.dumps(records, separators=(",", ":")))
    )


if __name__ == "__main__":
    build()
