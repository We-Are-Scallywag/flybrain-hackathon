"""Summarize a completed fixed-position capture using the shared observation reducer."""

import argparse
import itertools
import json
from pathlib import Path
import sys
from statistics import median

# Permit direct invocation from a checkout without installing Fly Nose.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from fly_nose_io.replay import windows


def summarize(path, service_id, both_ids, window_ms):
    with path.open() as capture:
        observations = list(windows(map(json.loads, capture), service_id, both_ids, window_ms))
    if not observations:
        raise ValueError("no complete observation windows")
    counts = [obs["packet_count"] for obs in observations]
    elapsed = len(counts) * window_ms
    empty_streaks = [
        len(list(streak)) for empty, streak in itertools.groupby(counts, key=lambda n: n == 0)
        if empty
    ]
    with path.open() as capture:
        # Match the exact half-open period spanned by the completed windows.
        rssi = [row["rssi_dbm"] for row in map(json.loads, capture)
                if row["type"] == "packet" and row["session_id"] == service_id
                and row["timestamp_ms"] < elapsed]
    return {
        "session_id": service_id, "window_ms": window_ms, "observed_ms": elapsed,
        "reports": sum(counts), "reports_per_second": sum(counts) * 1000 / elapsed,
        "empty_windows": counts.count(0), "total_windows": len(counts),
        "longest_empty_run_ms": max(empty_streaks, default=0) * window_ms,
        "rssi_min_dbm": min(rssi) if rssi else None,
        "rssi_median_dbm": median(rssi) if rssi else None,
        "rssi_max_dbm": max(rssi) if rssi else None,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--target", required=True)
    parser.add_argument("--decoy", help="second enrolled emitter, if present in the capture")
    parser.add_argument("--window-ms", type=int, default=500)
    args = parser.parse_args()
    if args.capture.suffix == ".partial" or args.target == args.decoy:
        parser.error("need a complete capture and distinct session identifiers")
    ids = [args.target] if args.decoy is None else [args.target, args.decoy]
    try:
        for service in ids:
            print(json.dumps(summarize(args.capture, service, ids, args.window_ms)))
    except (ValueError, OSError) as exc:
        parser.exit(1, f"invalid capture: {exc}\n")
