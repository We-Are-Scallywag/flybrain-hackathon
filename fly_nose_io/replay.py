"""Reduce one scanner capture to version 1 target observations."""
import argparse
import json
from statistics import median
from uuid import UUID


def canonical(value):
    if type(value) is not str or str(UUID(value)) != value:
        raise ValueError("session_id must be a lowercase canonical UUID")
    return value


def windows(rows, target_id, enrolled_ids, window_ms=500):
    """Yield completed [start, end) windows. Time is scanner-local milliseconds."""
    enrolled = {canonical(value) for value in enrolled_ids}
    if canonical(target_id) not in enrolled:
        raise ValueError("target must be enrolled")
    if type(window_ms) is not int or not 1 <= window_ms <= 60_000:
        raise ValueError("window_ms must be 1..60000")
    it = iter(rows)
    first = next(it, None)
    if first != {"type": "tick", "timestamp_ms": 0} or type(first["timestamp_ms"]) is not int:
        raise ValueError("expected initial tick at zero")
    end = window_ms
    samples = []
    last = None
    previous = last_tick = 0
    for row in it:
        if type(row) is not dict:
            raise ValueError("expected a scanner row")
        now = row.get("timestamp_ms")
        if type(now) is not int or now < previous or now - last_tick > 1500:
            raise ValueError("clock regression or missing scanner heartbeat")
        previous = now
        kind = row.get("type")
        if kind == "tick" and set(row) == {"type", "timestamp_ms"}:
            if now <= last_tick:
                raise ValueError("duplicate tick or scanner restart")
            last_tick = now
        elif kind == "packet" and set(row) == {"type", "timestamp_ms", "session_id", "rssi_dbm"}:
            if canonical(row["session_id"]) not in enrolled:
                raise ValueError("unexpected unenrolled packet")
            if type(row["rssi_dbm"]) is not int or not -127 <= row["rssi_dbm"] <= 20:
                raise ValueError("invalid BLE RSSI")
        else:
            raise ValueError("unknown scanner row or fields")

        while end <= now:
            yield {
                "timestamp_ms": end, "target_id": target_id,
                "median_rssi_dbm": median(samples) if samples else None,
                "packet_count": len(samples), "window_ms": window_ms,
                "last_packet_age_ms": end - last if last is not None else None,
                "heading_rad": None, "heading_valid": False,
                "obstacle": None, "stop": None,
            }
            samples.clear()
            end += window_ms
        if kind == "packet" and row["session_id"] == target_id:
            samples.append(row["rssi_dbm"])
            last = now


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=argparse.FileType("r"))
    parser.add_argument("--target", required=True)
    parser.add_argument("--also-enrolled", action="append", default=[])
    parser.add_argument("--window-ms", type=int, default=500)
    args = parser.parse_args()
    if args.capture.name.endswith(".partial"):
        parser.error("incomplete scanner capture; keep for diagnosis only")
    try:
        # Validate the full offline capture before publishing observations.
        rows = list(map(json.loads, args.capture))
        if not rows or type(rows[-1]) is not dict or rows[-1].get("type") != "tick":
            raise ValueError("capture must end with a scanner heartbeat")
        complete = list(windows(rows, args.target, [args.target, *args.also_enrolled], args.window_ms))
        for observation in complete:
            print(json.dumps(observation, allow_nan=False))
    except ValueError as exc:
        parser.exit(2, f"invalid capture: {exc}\n")


if __name__ == "__main__":
    main()
