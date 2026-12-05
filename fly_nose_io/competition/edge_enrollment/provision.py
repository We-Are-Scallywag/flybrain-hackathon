"""Provision a single volatile enrollment pair on a waiting USB-connected XIAO."""

import argparse
import time

from fly_nose_io.competition.edge.model_export import channels

PREFIX = b"FLYNOSE USB-ENROLL/1 "
READY = PREFIX + b"READY"
REJECTED = PREFIX + b"REJECTED"


def protocol(target, decoy):
    groups = [channels(role) for role in (target, decoy)]
    if set(groups[0]) == set(groups[1]):
        raise ValueError("target and decoy must have distinct channel sets")
    ids = f"{target} {decoy}".encode("ascii")
    channel_text = " ".join(",".join(map(str, group)) for group in groups).encode(
        "ascii"
    )
    return b"ENROLL " + ids + b"\n", PREFIX + b"ACCEPTED " + ids + b" " + channel_text


def provision(port, target, decoy, *, timeout_s=5.0):
    """Write once after READY, then require a full readback validated against Python."""
    frame, expected = protocol(target, decoy)
    deadline = time.monotonic() + timeout_s
    sent = False
    line = bytearray()
    overflow = False
    while time.monotonic() < deadline:
        byte = port.read(1)
        if not byte:
            continue
        if byte != b"\n":
            if len(line) < 180:
                line.extend(byte)
            else:
                overflow = True
            continue
        message = bytes(line).removesuffix(b"\r")
        line.clear()
        if overflow:
            overflow = False
            continue
        if message == READY and not sent:
            if port.write(frame) != len(frame):
                raise OSError("short USB enrollment write")
            sent = True
        elif sent and message == expected:
            return message.decode("ascii")
        elif sent and (message == REJECTED or message.startswith(PREFIX + b"ACCEPTED")):
            raise ValueError("device rejected the enrollment or its readback differed")
    stage = "readback" if sent else "READY"
    raise TimeoutError(f"timed out waiting for {stage}; verify the board state")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--port", required=True, help="explicit verified XIAO USB CDC path"
    )
    parser.add_argument("--target", required=True)
    parser.add_argument("--decoy", required=True)
    args = parser.parse_args()
    protocol(args.target, args.decoy)
    import serial

    port = serial.Serial(
        baudrate=115200, timeout=0.1, write_timeout=0.3, exclusive=True
    )
    port.dtr = False
    port.rts = False
    port.port = args.port
    with port:
        print(provision(port, args.target, args.decoy))


if __name__ == "__main__":
    main()
