"""Check archived receiver outputs against independent MuJoCo coordinates and cut reasons."""

import json
import math
from pathlib import Path
import sys


def check(path):
    rows = [json.loads(s) for s in path.read_text().splitlines()]
    indexed = {r["name"]: r for r in rows}
    assert len(rows) == len(indexed) == 30
    for r in rows:
        assert (
            abs(math.dist(r["cutoff_xy_m"], r["target_xy_m"]) - r["range_end_m"]) < 2e-5
        )
        assert (
            abs(math.dist(r["start_xy_m"], r["target_xy_m"]) - r["range_start_m"])
            < 2e-5
        )
        assert r["arrival_ms"] is None and r["minimum_target_range_m"] > 0.08
        assert r["minimum_decoy_range_m"] > 0.08
    for k in (
        "normal-forward",
        "normal-away",
        "normal-cross",
        "imu-phase-2",
        "imu-phase-4",
        "imu-phase-6",
        "gentler-probe",
    ):
        r = indexed[k]
        assert r["outcome"] == "imu" and r["imu_trip"]["flags"] == 4
        assert not 7.5 <= r["imu_trip"]["accel_m_s2"] <= 12.5
        assert 0 < r["leg_writes"] <= 6 and r["path_m"] < 0.001
    assert indexed["authority-left"]["motion"][0]["yaw_delta_deg"] > 2
    assert indexed["authority-right"]["motion"][0]["yaw_delta_deg"] < -2
    assert 3 < indexed["authority-forward"]["motion"][0]["body_forward_mm"] < 5
    for k in ("isolate-room", "isolate-flat", *(f"noisy-{i}" for i in range(8))):
        assert indexed[k]["reason"] == "ambiguous" and indexed[k]["moves"] == 1
    assert indexed["isolate-silence"]["outcome"] == "radio"
    assert indexed["isolate-host-silence"]["outcome"] == "heartbeat"
    assert indexed["inversion"]["leg_writes"] == 0
    print(
        f"{len(rows)} independently scored trials, 0 arrivals; guard, actual joint authority and RF abstention checks passed"
    )


if __name__ == "__main__":
    check(
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(__file__).with_name("results.jsonl")
    )
