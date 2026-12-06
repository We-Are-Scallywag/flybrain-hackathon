"""Control the Fly Nose bench firmware over the replacement Bittle's USB connection."""
import argparse
import json
import math
from pathlib import Path
import re
import sys
from statistics import median
import time

PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5AA9026346-if00"


def session(port, log, mode):
    start = time.monotonic()
    signal_reports = [[], []]

    def record(direction, value):
        stamp = round((time.monotonic() - start) * 1000)
        log.write(json.dumps({"elapsed_ms": stamp, direction: value}) + "\n")
        log.flush()
        packet = re.fullmatch(r"FN packet=\d+,([01]),(-?\d+)", value)
        if direction == "rx" and packet:
            signal_reports[int(packet[1])].append(int(packet[2]))
        if direction == "rx" and value.startswith("FN window="):
            levels = [median(reports) if reports else None for reports in signal_reports]
            signal_reports[0].clear()
            signal_reports[1].clear()
            print(f"{stamp / 1000:6.2f}  RSSI  target={levels[0]} decoy={levels[1]} dBm", flush=True)
        if direction == "tx" or ("FN packet=" not in value and not value.startswith("ICM:")):
            print(f"{stamp / 1000:6.2f}  {direction}  {value}", flush=True)

    def verify_level():
        send("?level\n")
        expect("FN level start", 5)
        samples = []
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            row = expect(r"FN level (?:ms=|end ).*", max(.01, deadline - time.monotonic()))
            fields = dict(part.split("=", 1) for part in row.split() if "=" in part)
            if "samples" in fields:
                if fields.get("pass", "1") != "1" or int(fields["drops"]) or int(fields["samples"]) != len(samples):
                    raise RuntimeError("Incomplete posture samples")
                break
            samples.append(fields)
        else:
            raise RuntimeError("Posture acquisition did not finish")
        if len(samples) < 8 or int(samples[-1]["ms"]) - int(samples[0]["ms"]) < 3000:
            raise RuntimeError("Insufficient live posture data")
        for sample in samples:
            gravity = math.sqrt(sum(float(sample[k]) ** 2 for k in ("ax", "ay", "az")))
            if (int(sample["imu"]) or not 8.0 <= gravity <= 12.0 or
                    not all(abs(float(sample[k])) <= 12 for k in ("pitch", "roll"))):
                raise RuntimeError("Posture check did not pass; movement inhibited")
        record("state", "level verified")

    def send(command):
        frame = command.encode("ascii")
        label = command.rstrip("\n")
        try:
            if port.write(frame) != len(frame):
                raise OSError("Incomplete serial write")
            port.flush()
        except OSError as exc:
            record("tx_unconfirmed", f"{label}: {exc}")
            raise
        record("tx", label)

    def expect(pattern, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            data = port.readline()
            if data:
                line = data.decode("ascii", "backslashreplace").strip()
                if line:
                    record("rx", line)
                    if re.fullmatch(pattern, line):
                        return line
        raise RuntimeError(f"Timed out waiting for {pattern}")

    # A USB open can reset the robot. Wait for boot before claiming the serial link.
    time.sleep(4)
    port.reset_input_buffer()
    send("?\n")
    expect("Bittle X", 5)
    expect("B10_250717", 2)
    send("P~")
    reading = expect(r"Voltage: [\d.]+ V", 4)
    if mode == "status":
        return
    if mode in {"head", "trail", "follow", "contact"} and float(reading.split()[1]) < 7.0:
        raise RuntimeError("Motor session requires a charged Petoi battery")
    if mode == "rest":
        send("d\n")
        expect("d", 6)
        return
    try:
        send("?bench\n")
        expect(r"FN bench (?:accepted|active).*", 5)
        send("d\n")
        expect("d", 6)
        if mode in {"level", "follow", "contact"}:
            time.sleep(2)  # Let the rest movement settle before the stationary measurement.
            verify_level()
            if mode == "level":
                return
        if mode in {"trail", "follow", "contact"}:
            send("kup\n")
            expect("up", 5)
            expect("k", 5)
        command = {"sniff": "sniff", "head": "nose", "trail": "trail", "follow": "follow", "contact": "contact"}[mode]
        send(f"?{command}\n")
        ack = expect(rf"FN {command} (?:accepted|denied).*", 5)
        if "denied" in ack:
            raise RuntimeError(ack)
        expect(r"FN (?:ended=|trail ended=|follow ended=|contact ended=).*", 70)
    finally:
        previous_failure = sys.exc_info()[1]
        try:
            send("d\n")
            if mode != "sniff":
                expect("d", 6)
        except (OSError, RuntimeError) as exc:
            if previous_failure is None:
                raise
            record("state", f"Rest unconfirmed after interruption: {exc}")


def main():
    import serial
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["status", "rest", "level", "sniff", "head", "trail", "follow", "contact"])
    parser.add_argument("--port", default=PORT)
    parser.add_argument("--log", type=Path, help="new file for timestamped USB messages")
    args = parser.parse_args()
    log = args.log or Path(time.strftime("fly-nose-%Y%m%d-%H%M%S-") + args.mode + ".jsonl")
    with log.open("x") as out:
        device = serial.Serial(None, 115200, timeout=.10, write_timeout=.4, exclusive=True)
        device.dtr = device.rts = False
        device.port = args.port
        with device:
            session(device, out, args.mode)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, OSError, RuntimeError) as error:
        sys.exit(str(error) or "Interrupted")
