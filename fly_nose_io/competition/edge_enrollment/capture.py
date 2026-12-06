"""Provision an already-flashed XIAO and capture the same scan without reopening USB."""

import argparse
import json
from pathlib import Path
import time

from fly_nose_io.competition.edge import readout
from fly_nose_io.competition.edge_enrollment.provision import protocol, provision


def main():
    import serial

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--decoy", required=True)
    parser.add_argument("--seconds", type=float, required=True)
    parser.add_argument("--output", type=Path, required=True, help="new trial directory")
    args = parser.parse_args()
    if not 0 < args.seconds <= 120:
        parser.error("seconds must be in (0, 120]")
    protocol(args.target, args.decoy)
    args.output.mkdir(parents=True, exist_ok=False)
    port = serial.Serial(port=None, baudrate=115200, timeout=.05, write_timeout=.3, exclusive=True)
    port.dtr = port.rts = False
    port.port = args.port
    with port:
        receipt = provision(port, args.target, args.decoy, timeout_s=12)
        (args.output / "enrollment.json").write_text(json.dumps({
            "target": args.target, "decoy": args.decoy, "verified_device_reply": receipt,
            "role_order": ["target", "decoy"], "intent_output": "XIAO LED",
        }, indent=2) + "\n")
        with (args.output / "readout.jsonl").open("x", buffering=1) as out:
            def emit(row):
                out.write(json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n")
            emit({"type": "capture_start", "host_monotonic_ns": time.monotonic_ns(),
                  "baud": 115200, "seconds": args.seconds,
                  "dtr_requested": False, "rts_requested": False})
            status = "interrupted"
            try:
                readout.capture(port, args.seconds, emit)
                status = "finished"
            finally:
                emit({"type": "capture_end", "host_monotonic_ns": time.monotonic_ns(),
                      "status": status})
    with (args.output / "readout.jsonl").open() as f:
        audit = readout.audit(json.loads(line) for line in f)
    (args.output / "audit.json").write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n")
    for key in ("verified_raw_windows", "retained_packets_by_role", "compute_us_by_selection",
                "minimum_reported_internal_free_heap_bytes", "faults", "consistency_errors"):
        print(key, audit[key])
    return int(bool(audit["faults"] or audit["consistency_errors"] or not audit["retained_diagnostics"]))


if __name__ == "__main__":
    raise SystemExit(main())
