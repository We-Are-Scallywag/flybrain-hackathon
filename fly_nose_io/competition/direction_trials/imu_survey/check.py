"""Check QEMU receipts, quadrant decisions and independent robot coordinates."""

import hashlib
import json
import math
from pathlib import Path
import struct


def main():
    rows = [
        json.loads(l)
        for l in Path(__file__).with_name("results.jsonl").read_text().splitlines()
    ][1:]
    normal = [
        r
        for r in rows
        if r["condition"] == "clear"
        and not r["gyro_bias_deg_s"]
        and r["return_timing_scale"] == 1
    ]
    assert len(rows) == 13 and len(normal) == 8
    for r in rows:
        t = r["truth"]
        assert (
            abs(math.dist(t["final_xy_m"], t["target_xy_m"]) - t["final_target_m"])
            < 1e-9
        )
        assert t["final_target_m"] > 0.15 and t["final_decoy_m"] > 0.15
        if "guest" in r:
            m = r["matrix_half_dbm"]
            assert (
                hashlib.sha256(
                    struct.pack("<48h", *(v for row in m for v in row))
                ).hexdigest()
                == r["guest"]["matrix_sha256"]
            )
            assert r["choice"] == r["guest"]["direction"]
    assert all(r["correct"] and r["chosen_step_progress_m"] > 0 for r in normal)
    assert (
        next(r for r in rows if r["condition"] == "silent")["truth"]["commanded_ticks"]
        == 0
    )
    assert next(r for r in rows if r["condition"] == "flat")["choice"] == -1
    assert next(r for r in rows if r["gyro_bias_deg_s"] > 0)["correct"] is False
    assert sum("guest" in r for r in rows) == 12
    print(
        "8/8 unbiased clear quadrant choices; 12 verified guest receipts; biased wrong choice and negative controls confirmed"
    )


if __name__ == "__main__":
    main()
