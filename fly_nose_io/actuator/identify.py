"""Record pre-query boot bytes and one identity reply from an explicitly named BiBoard port."""
import argparse
import json
import time
from pathlib import Path


def record(port, out, *, startup_s=3.0, response_s=2.0):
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
    if port.write(b"?\n") != 2:
        raise ValueError("incomplete identity request")
    emit("tx", b"?\n")
    if not receive(response_s):
        raise ValueError("no reply within the identity query window")


def main():
    import serial
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="physically identified, supported robot on USB")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        with args.output.open("x") as out, serial.Serial(
                args.port, 115200, timeout=0.05, write_timeout=1, exclusive=True) as port:
            record(port, out)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"identity probe incomplete: {exc}\n")


if __name__ == "__main__":
    main()
