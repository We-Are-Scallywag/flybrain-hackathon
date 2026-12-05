"""Record pre-query boot bytes and one identity reply from an explicitly named BiBoard port."""
import argparse
import json
import re
import time
from pathlib import Path


def record(port, out, *, startup_s=20.0, response_s=3.0):
    start = time.monotonic()

    def emit(direction, data):
        print(json.dumps({"elapsed_ms": round(1000 * (time.monotonic() - start)),
                          "direction": direction, "hex": data.hex()}), file=out, flush=True)

    def receive(seconds):
        deadline = time.monotonic() + seconds
        received = bytearray()
        while time.monotonic() < deadline:
            data = port.read(256)
            if data:
                received.extend(data)
                emit("rx", data)
        return received

    boot = receive(startup_s)
    if b"?" in boot or b"[y/n]" in boot.lower():
        raise ValueError("possible interactive boot prompt; inspect the captured bytes")
    if b"* Start *" in boot and b"Ready!" not in boot:
        raise ValueError("startup still in progress; identity query withheld")
    if port.write(b"?\n") != 2:
        raise ValueError("incomplete identity request")
    emit("tx", b"?\n")
    response = receive(response_s)
    # The upstream query prints the model and firmware on adjacent lines. Startup
    # chatter, an echoed token or an unsolicited IMU report cannot verify a reply.
    lines = [line.strip() for line in response.splitlines()]
    for model, version in zip(lines, lines[1:]):
        if (re.fullmatch(rb"(?:Bittle|Nybble)[A-Za-z0-9 +_-]{0,20}|DoF16", model)
                and re.fullmatch(rb"[A-Za-z0-9.]+_[0-9]{6}", version)):
            return model.decode("ascii"), version.decode("ascii")
    raise ValueError("identity reply missing model and firmware fields")


def main():
    import serial
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="physically identified, supported robot on USB")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        with args.output.open("x") as out:
            port = serial.Serial(port=None, baudrate=115200, timeout=0.05, write_timeout=1,
                                 exclusive=True)
            port.dtr = False
            port.rts = False
            port.port = args.port
            with port:
                model, version = record(port, out)
                print(model, version)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"identity probe incomplete: {exc}\n")


if __name__ == "__main__":
    main()
