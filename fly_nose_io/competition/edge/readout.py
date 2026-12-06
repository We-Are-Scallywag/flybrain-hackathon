"""Capture a finite read-only XIAO USB session, or audit an archived firmware JSONL.

The clock prefix on captured lines is the host's read time. The enclosed device row
keeps the firmware's scan-relative clock. The two clocks are never subtracted.
"""

import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
from statistics import median
import time

WINDOW_MS = 500
FIELDS = {
    "packet": {"ms", "role", "rssi_dbm"},
    "diagnostic": {"end_ms", "counts", "medians_dbm", "scores", "selected", "intent",
                   "compute_us", "heap_min", "usb_drops"},
    "fault": {"intent", "reason"},
}
FAULTS = {"scan_config", "scan_start", "scan_ended_or_discarded", "queue_overflow", "scan_stopped",
          "invalid_enrollment", "model_self_test", "ble_init", "scan_params", "missed_window",
          "inference_overrun"}
SELECTIONS = {"none", "teaching", "target", "decoy", "tie"}


def integer(value, lo=0, hi=0xFFFFFFFF):
    return type(value) is int and lo <= value <= hi


def real(value, lo, hi):
    return type(value) in (int, float) and math.isfinite(value) and lo <= value <= hi


def device_row(row):
    """Accept exactly the public firmware schema. Never log arbitrary console data."""
    if not isinstance(row, dict) or not isinstance(row.get("type"), str):
        return False
    kind = row["type"]
    if kind not in FIELDS or set(row) != FIELDS[kind] | {"type"}:
        return False
    if kind == "packet":
        return integer(row["ms"]) and integer(row["role"], 0, 1) and integer(row["rssi_dbm"], -127, 20)
    if kind == "fault":
        return row["intent"] == "stop" and isinstance(row["reason"], str) and row["reason"] in FAULTS
    if not all(isinstance(row[k], list) and len(row[k]) == 2 for k in ("counts", "medians_dbm", "scores")):
        return False
    return (integer(row["end_ms"], WINDOW_MS) and row["end_ms"] % WINDOW_MS == 0
            and all(integer(n, 0, 128) for n in row["counts"]) and sum(row["counts"]) <= 128
            and all(v is None or real(v, -127, 20) for v in row["medians_dbm"])
            and all(real(v, 0, 1) for v in row["scores"])
            and isinstance(row["selected"], str) and row["selected"] in SELECTIONS
            and row["intent"] in ("forward", "stop")
            and all(integer(row[k]) for k in ("compute_us", "heap_min", "usb_drops")))


def capture(port, seconds, emit, clock=time.monotonic_ns):
    """Read an already-open endpoint; no write, flush, DTR or RTS operations."""
    deadline = clock() + round(seconds * 1e9)
    buf = bytearray()
    oversized = False
    while clock() < deadline:
        chunk = port.read(min(4096, max(1, port.in_waiting)))
        if not chunk:
            continue
        stamp = clock()
        for byte in chunk:
            if byte != 10:
                if len(buf) < 1024:
                    buf.append(byte)
                else:
                    oversized = True
                continue
            try:
                row = None if oversized else json.loads(buf)
            except (ValueError, UnicodeError, RecursionError):
                row = None
            if device_row(row):
                emit({"host_monotonic_ns": stamp, "device": row})
            else:
                emit({"host_monotonic_ns": stamp, "type": "host_notice", "reason": "discarded_line"})
            buf.clear()
            oversized = False
    if buf or oversized:
        emit({"host_monotonic_ns": clock(), "type": "host_notice", "reason": "partial_final_line"})


def capture_file(args):
    import serial

    with args.output.open("x", encoding="utf-8", buffering=1) as out:
        def emit(row):
            out.write(json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n")

        emit({"type": "capture_start", "host_monotonic_ns": time.monotonic_ns(),
              "port": args.port, "baud": 115200, "seconds": args.seconds,
              "dtr_requested": False, "rts_requested": False})
        status = "interrupted"
        try:
            port = serial.Serial(port=None, baudrate=115200, timeout=.05, exclusive=True)
            port.dtr = port.rts = False
            port.port = args.port
            # The OS/driver controls electrical behavior during open. No reset or
            # line-state transition is issued by this code after opening.
            with port:
                capture(port, args.seconds, emit)
            status = "finished"
        finally:
            emit({"type": "capture_end", "host_monotonic_ns": time.monotonic_ns(), "status": status})


def audit(records):
    """Reconcile completed firmware half-open windows, retaining boundary uncertainty."""
    raw = defaultdict(lambda: [[], []])
    results, errors, gaps = [], [], []
    faults, notices = Counter(), Counter()
    times = defaultdict(list)
    end = first_drops = last_drops = heap = None
    host_time = None
    capture_end = None
    for line, item in enumerate(records, 1):
        stamp = item.get("host_monotonic_ns")
        if stamp is not None:
            if type(stamp) is not int or stamp < 0 or host_time is not None and stamp < host_time:
                raise ValueError(f"line {line}: host clock regressed or is invalid")
            host_time = stamp
        kind = item.get("type")
        if kind == "capture_start":
            continue
        if kind == "capture_end":
            capture_end = item.get("status")
            continue
        if kind == "host_notice":
            notices[item["reason"]] += 1
            continue
        row = item.get("device", item)
        if not device_row(row):
            raise ValueError(f"line {line}: unexpected firmware record")
        kind = row["type"]
        if kind == "fault":
            faults[row["reason"]] += 1
            continue
        if faults:
            raise ValueError(f"line {line}: data after latched firmware fault; separate the runs")
        if kind == "packet":
            boundary = (row["ms"] // WINDOW_MS + 1) * WINDOW_MS
            if end is not None and boundary <= end:
                raise ValueError(f"line {line}: packet after its diagnostic or board restart")
            raw[boundary][row["role"]].append(row["rssi_dbm"])
            continue
        boundary, drops = row["end_ms"], row["usb_drops"]
        if end is not None and (boundary <= end or drops < last_drops):
            raise ValueError(f"line {line}: counter regressed or board restarted")
        if end is not None and boundary > end + WINDOW_MS:
            gaps.append({"first_missing_end_ms": end + WINDOW_MS, "last_missing_end_ms": boundary - WINDOW_MS,
                         "count": (boundary - end) // WINDOW_MS - 1})
        values = raw.pop(boundary, [[], []])
        counts = [len(v) for v in values]
        medians = [median(v) if v else None for v in values]
        complete = counts == row["counts"]
        prior_errors = len(errors)
        for role, (seen, expected) in enumerate(zip(counts, row["counts"])):
            reported = row["medians_dbm"][role]
            if seen > expected or (expected == 0) != (reported is None) or (
                    seen == expected and medians[role] != reported):
                errors.append(f"window {boundary} role {role}: count, median or empty semantics disagree")
        verified = complete and len(errors) == prior_errors
        if complete:
            deficit = None
        elif end is None:
            deficit = "first_window_or_missing_output"
        elif drops > last_drops:
            deficit = "raw_incomplete_with_firmware_output_drops"
        else:
            deficit = "raw_incomplete_without_firmware_counter_increase"
        if row["intent"] != ("forward" if row["selected"] == "target" else "stop"):
            errors.append(f"window {boundary}: diagnostic intent disagrees with selection")
        if row["selected"] in ("target", "teaching", "tie") and not row["counts"][0]:
            errors.append(f"window {boundary}: selected absent target")
        if row["selected"] in ("decoy", "tie") and not row["counts"][1]:
            errors.append(f"window {boundary}: selected absent decoy")
        times[row["selected"]].append(row["compute_us"])
        heap = row["heap_min"] if heap is None else min(heap, row["heap_min"])
        results.append({"end_ms": boundary, "first_retained_diagnostic": end is None,
                        "reported_counts": row["counts"], "retained_counts": counts,
                        "retained_medians_dbm": medians, "raw_counts_complete": complete,
                        "raw_medians_verified": verified, "incomplete_raw_context": deficit,
                        "usb_drops_since_previous_retained": None if end is None else drops-last_drops})
        if end is None:
            first_drops = drops
        end, last_drops = boundary, drops

    first = results[0]["end_ms"] if results else None
    orphans = [{"end_ms": b, "retained_counts": [len(v) for v in raw[b]],
                "position": "no_diagnostic" if first is None else
                "before_first" if b < first else "after_last" if b > end else "internal_gap"}
               for b in sorted(raw)]
    retained_counts = [sum(r["retained_counts"][i] for r in results+orphans) for i in range(2)]
    return {
        "capture_end": capture_end, "window_ms": WINDOW_MS,
        "roles": ["enrolled_target", "enrolled_decoy"], "intent_scope": "on-device diagnostic LED only",
        "retained_diagnostics": len(results), "first_retained_end_ms": first, "last_retained_end_ms": end,
        "boundaries": "Opening may split the first window. Closing may hide an incomplete final window, even with no trailing rows.",
        "verified_raw_windows": sum(r["raw_medians_verified"] for r in results),
        "missing_internal_diagnostics": sum(g["count"] for g in gaps), "gaps": gaps,
        "raw_counts_complete_windows": sum(r["raw_counts_complete"] for r in results),
        "retained_packets_by_role": retained_counts,
        "firmware_packets_in_retained_diagnostics": [sum(r["reported_counts"][i] for r in results) for i in range(2)],
        "usb_drops_at_first": first_drops, "usb_drops_at_last": last_drops,
        "usb_drops_between_retained_diagnostics": None if end is None else last_drops-first_drops,
        "usb_drop_units": "Cumulative firmware output lines omitted, packet or diagnostic; distinct from missed radio reports.",
        "compute_us_by_selection": {k: {"n": len(v), "min": min(v), "median": median(v), "max": max(v)}
                                    for k, v in sorted(times.items())},
        "minimum_reported_internal_free_heap_bytes": heap, "faults": dict(faults),
        "host_notices": dict(notices), "consistency_errors": errors,
        "raw_without_diagnostic": orphans, "windows": results,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("capture")
    c.add_argument("--port", required=True)
    c.add_argument("--seconds", required=True, type=float)
    c.add_argument("--output", required=True, type=Path)
    a = sub.add_parser("audit")
    a.add_argument("input", type=Path)
    args = p.parse_args()
    if args.command == "capture":
        if not 0 < args.seconds <= 135:
            p.error("capture duration must be in (0, 135] seconds")
        capture_file(args)
        path = args.output
    else:
        path = args.input
    with path.open(encoding="utf-8") as f:
        result = audit(json.loads(line) for line in f)
    print(json.dumps(result, indent=2, allow_nan=False))
    return int(bool(result["consistency_errors"] or result["faults"] or not result["retained_diagnostics"]))


if __name__ == "__main__":
    raise SystemExit(main())
