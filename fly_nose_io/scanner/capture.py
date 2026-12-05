"""Capture one fresh, explicitly enrolled scanner boot to an exclusive JSONL file."""

import argparse
import json
import os
from pathlib import Path
import secrets
import time
from uuid import UUID


def canonical(value):
    result = str(UUID(value))
    if result != value:
        raise ValueError("use a lowercase, hyphenated UUID")
    return value


def capture(port, ids, duration_ms, out):
    if len(ids) != 2 or len(set(ids)) != 2 or not 1 <= duration_ms <= 3600000:
        raise ValueError("provide two distinct enrolled UUIDs and duration 1..3600000 ms")
    for service in ids:
        canonical(service)
    nonce = secrets.token_hex(8)
    request = f"ENROLL {ids[0]} {ids[1]} {nonce} {duration_ms}\n".encode("ascii")
    next_attempt = 0
    # Discard boot ROM text before the run-specific acknowledgement. Nothing
    # received before this boundary can become a sample or a log record.
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        if time.monotonic() >= next_attempt:
            port.write(request)
            next_attempt = time.monotonic() + 1
        try:
            ack = json.loads(port.read_until(b"\n", 256))
        except (UnicodeError, ValueError):
            continue
        if ack == {"type": "enrolled", "nonce": nonce}:
            break
    else:
        raise ValueError("enrollment timed out; reset the identified scanner for a new run")
    expected, previous, last_tick = 0, 0, 0
    deadline = time.monotonic() + 8
    while True:
        line = port.read_until(b"\n", 256)
        if time.monotonic() > deadline:
            raise ValueError("scanner stream timed out")
        if not line:
            continue
        if not line.endswith(b"\n"):
            raise ValueError("incomplete serial line")
        row = json.loads(line)
        if not isinstance(row, dict):
            raise ValueError("unexpected stream record")
        if row.get("type") == "fault":
            raise ValueError("scanner reported a capture fault")
        seq = row.pop("seq", None)
        if type(seq) is not int or seq != expected:
            raise ValueError("serial sequence gap or scanner restart")
        t = row.get("timestamp_ms")
        if type(t) is not int or t < previous or t - last_tick > 1500:
            raise ValueError("invalid scan clock")
        if expected == 0 and row != {"type": "tick", "timestamp_ms": 0}:
            raise ValueError("missing scan start")
        if row["type"] == "packet":
            if set(row) != {"type", "timestamp_ms", "session_id", "rssi_dbm"}:
                raise ValueError("unexpected packet fields")
            rssi = row["rssi_dbm"]
            if row["session_id"] not in ids or type(rssi) is not int or not -127 <= rssi <= 20:
                raise ValueError("invalid enrolled report")
        elif row["type"] != "tick" or set(row) != {"type", "timestamp_ms"}:
            raise ValueError("unexpected scanner record")
        if expected and row["type"] == "tick" and t <= last_tick:
            raise ValueError("duplicate heartbeat")
        out.write(json.dumps(row, separators=(",", ":")) + "\n")
        out.flush()
        if row["type"] == "tick":
            last_tick = t
            if t >= duration_ms:
                return
            deadline = time.monotonic() + 2
        expected += 1
        previous = t


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    parser.add_argument("--target", required=True, type=canonical)
    parser.add_argument("--decoy", required=True, type=canonical)
    parser.add_argument("--duration-ms", type=int, default=60000)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    import serial

    partial = args.output.with_suffix(args.output.suffix + ".partial")
    if args.output.exists():
        parser.error("output file already exists")
    try:
        with partial.open("x") as out, serial.Serial(
            args.port, 115200, timeout=0.25, write_timeout=2, exclusive=True
        ) as port:
            capture(port, [args.target, args.decoy], args.duration_ms, out)
            os.fsync(out.fileno())
        os.link(partial, args.output)  # Publish only complete runs, never overwrite.
        partial.unlink()
    except (OSError, ValueError, KeyError) as err:
        parser.exit(1, f"capture incomplete: {err}\n")


if __name__ == "__main__":
    main()
