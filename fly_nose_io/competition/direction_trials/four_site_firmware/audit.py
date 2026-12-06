"""Recount body ranges, first direction choices, and the virtual ESP32's UART matrix receipts."""

import collections
import gzip
import hashlib
import json
import math
from pathlib import Path
import statistics
import struct

HERE = Path(__file__).parent


def summarize(records, receipts):
    groups = collections.defaultdict(list)
    guest_hashes = set()
    for r in records:
        groups[r["condition"]].append(r)
        assert abs(math.dist(r["target"], r["final_xy"]) - r["final_target_m"]) < 1e-7
        assert abs(math.dist(r["decoy"], r["final_xy"]) - r["final_decoy_m"]) < 1e-7
        for j, step in enumerate(r["rounds"]):
            receipt = receipts.pop((r["condition"], r["seed"], j))
            levels = [
                pair[0] for dwell in step["raw_enrolled_windows"] for pair in dwell
            ]
            assert (
                receipt["matrix_sha256"]
                == hashlib.sha256(struct.pack("<48h", *levels)).hexdigest()
            )
            assert receipt["direction"] == step["choice"]
            guest_hashes.add(receipt["flash_sha256"])
    assert not receipts and len(guest_hashes) == 1
    out = {}
    for name, rows in groups.items():
        correct = abstain = query_count = closer = 0
        for r in rows:
            query_count += len(r["rounds"])
            if not r["rounds"]:
                assert r["moving_ticks"] == 0
                continue
            first = r["rounds"][0]
            answer = first["choice"]
            if answer == -1:
                abstain += 1
                continue
            offset = [t - c for t, c in zip(r["target"], first["centre"])]
            true_angle = math.atan2(offset[1], offset[0]) - first["reference_yaw"]
            correct += (
                abs(math.remainder(true_angle - answer * math.pi / 2, math.tau))
                <= math.pi / 4
            )
            closer += r["final_target_m"] < 0.55
        out[name] = dict(
            trials=len(rows),
            guest_queries=query_count,
            correct_first_quadrant=correct,
            abstained_after_survey=abstain,
            zero_motion_trials=sum(r["moving_ticks"] == 0 for r in rows),
            nearer_after_chosen_step=closer,
            final_within_15cm=sum(r["final_target_m"] <= 0.15 for r in rows),
            final_within_15cm_of_decoy=sum(r["final_decoy_m"] <= 0.15 for r in rows),
            median_final_target_m=round(
                statistics.median(r["final_target_m"] for r in rows), 4
            ),
            median_simulated_seconds=round(
                statistics.median(r["simulated_s"] for r in rows), 2
            ),
        )
    return dict(guest_flash_sha256=next(iter(guest_hashes)), conditions=out)


def read_summary(root):
    with gzip.open(root / "trials.jsonl.gz", "rt") as fh:
        trials = list(map(json.loads, fh))
    receipts = {}
    for row in map(
        json.loads, (root / "guest-receipts.jsonl").read_text().splitlines()
    ):
        key = (row["condition"], row["seed"], row["round"])
        assert key not in receipts
        receipts[key] = row
    return summarize(trials, receipts)


if __name__ == "__main__":
    root = HERE / "results"
    report = read_summary(root)
    assert report == json.loads((root / "summary.json").read_text())
    print(json.dumps(report, indent=2))
