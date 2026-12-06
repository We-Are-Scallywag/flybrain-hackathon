"""Keep one ESP32 guest running. Read one 4x12 JSON array per line; print its integer decision."""

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

from verify import OUT, Process, command


class FourSiteGuest:
    def __init__(self, qemu, build):
        flash = Path(build).resolve() / "flash.bin"
        self.flash_sha256 = hashlib.sha256(flash.read_bytes()).hexdigest()
        self.guest = Process(
            [
                str(qemu),
                "-M",
                "esp32",
                "-nographic",
                "-monitor",
                "none",
                "-nic",
                "none",
                "-serial",
                "stdio",
                "-drive",
                f"file={flash},format=raw,if=mtd,snapshot=on",
            ]
        )

    def __enter__(self):
        self.guest.__enter__()
        return self

    def __exit__(self, *args):
        return self.guest.__exit__(*args)

    def choose(self, levels):
        if (
            not isinstance(levels, list)
            or len(levels) != 4
            or any(not isinstance(row, list) or len(row) != 12 for row in levels)
        ):
            raise ValueError(
                "expected four ordered dwell rows with twelve half-dBm windows per row"
            )
        frames = [command("Z")]
        for i, row in enumerate(levels):
            for j, level in enumerate(row):
                if type(level) is not int or not (
                    level == -32768 or -252 <= level <= -1
                ):
                    raise ValueError(
                        "half-dBm value outside sensor range or missing sentinel"
                    )
                frames.append(command("F", j, i, level))
        frames.append(command("C"))
        actual = self.guest.run(frames)
        result = OUT.unpack(actual[-OUT.size :])[-1]
        if result not in (-1, 0, 1, 2, 3):
            raise RuntimeError("invalid UART decision")
        self.query = {
            "matrix_sha256": hashlib.sha256(
                struct.pack("<48h", *(v for row in levels for v in row))
            ).hexdigest(),
            "uart_request_sha256": hashlib.sha256(b"".join(frames)).hexdigest(),
            "uart_response_sha256": hashlib.sha256(actual).hexdigest(),
            "direction": result,
            "flash_sha256": self.flash_sha256,
        }
        return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--build", type=Path, required=True)
    p.add_argument("--qemu", type=Path, required=True)
    p.add_argument("--audit", type=Path)
    a = p.parse_args()
    audit = a.audit.open("x") if a.audit else None
    try:
        with FourSiteGuest(a.qemu, a.build) as guest:
            for line in sys.stdin:
                choice = guest.choose(json.loads(line))
                if audit:
                    audit.write(json.dumps(guest.query, sort_keys=True) + "\n")
                    audit.flush()
                print(choice, flush=True)
    finally:
        if audit:
            audit.close()


if __name__ == "__main__":
    main()
