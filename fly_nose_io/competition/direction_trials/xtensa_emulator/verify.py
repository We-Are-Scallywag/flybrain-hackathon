"""Exercise identical controller sources through native stdio and a ROM-booted ESP32 UART."""

import argparse
import gzip
import hashlib
import json
import os
import random
import re
import select
import struct
import subprocess
import time
from contextlib import ExitStack
from pathlib import Path

HERE = Path(__file__).resolve().parent
IN = struct.Struct("<BBhI")
OUT = struct.Struct("<BBBBhhb")
FIELDS = [
    "ms",
    "role_reports",
    "search_start",
    "stand_restored",
    "step",
    "reason",
    "moves",
    "terminal",
]
BANNER = b"FLYNOSE-LX6-1\n"


def command(op, t=0, role=0, rssi=0):
    return IN.pack(ord(op), role, rssi, t & 0xFFFFFFFF)


class Process:
    def __init__(self, argv):
        self.p = subprocess.Popen(
            argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=None, bufsize=0
        )

    def __enter__(self):
        try:
            self.boot = bytearray()
            deadline = time.monotonic() + 15
            while not self.boot.endswith(BANNER):
                self.boot += self.read(1, deadline)
                if len(self.boot) > 12000:
                    raise RuntimeError("UART boot marker absent")
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def read(self, n, deadline):
        data = bytearray()
        while len(data) < n:
            timeout = deadline - time.monotonic()
            if timeout <= 0 or not select.select([self.p.stdout], [], [], timeout)[0]:
                raise TimeoutError("emulated controller UART timed out")
            new = os.read(self.p.stdout.fileno(), n - len(data))
            if not new:
                raise EOFError(f"UART exited during read, status {self.p.poll()}")
            data.extend(new)
        return bytes(data)

    def run(self, frames):
        all_bytes = bytearray()
        for i in range(0, len(frames), 8):
            batch = frames[i : i + 8]
            self.p.stdin.write(bytes([len(batch)]) + b"".join(batch))
            all_bytes.extend(self.read(OUT.size * len(batch), time.monotonic() + 4))
        return bytes(all_bytes)

    def __exit__(self, *_):
        self.p.terminate()
        try:
            self.p.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.p.kill()
            self.p.wait()
        self.p.stdin.close()
        self.p.stdout.close()


class Case:
    def __init__(self, name):
        self.name = name
        self.frames = []
        self.expected = {}

    def put(self, op, t=0, role=0, rssi=0, **expect):
        self.frames.append(command(op, t, role, rssi))
        if expect:
            self.expected[len(self.frames) - 1] = expect


def search_case(name, profile=None, mode=None, t0=0):
    c = Case(name)
    c.put("S", t0, step=1, moves=0)
    entry = t0
    for i, (left, right) in enumerate([(-70, -70)] + (profile or [])):
        for j, d in enumerate([250, 340, 720, 840]):
            if mode != "missing_target":
                c.put("P", entry + d, 0, left if j < 2 else right)
            if mode != "missing_decoy":
                c.put("P", entry + d, 1, -94 if j % 2 else -40)
        if mode == "overflow":
            for _ in range(31):
                c.put("P", entry + 850, 0, -70)
        if mode == "bad_rssi":
            c.put("P", entry + 850, 0, 0)
        if mode == "bad_role":
            c.put("P", entry + 850, 2, -70)
        errors = {
            "missing_target": 2,
            "missing_decoy": 2,
            "overflow": 3,
            "bad_rssi": 6,
            "bad_role": 6,
            "stale": 4,
            "total": 4,
        }
        if mode in errors:
            elapsed = 8500 if mode == "total" else 1200 if mode == "stale" else 1100
            c.put("T", entry + elapsed, step=7, reason=errors[mode])
            break
        exp = (2, 0)
        if name == "turn-schedule":
            exp = [(2, 0), (3, 0), (2, 0), (4, 0)][i]
        if name == "ambiguous-halves" and i == 1:
            exp = (6, 1)
        if name == "flat" and i == 1:
            exp = (6, 1)
        if name == "move-limit" and i == 4:
            exp = (6, 5)
        c.put(
            "T",
            entry + 1100,
            step=exp[0],
            reason=exp[1],
            moves=min(i + 1, 4) if exp[0] != 6 else i,
        )
        if exp[0] == 6:
            break
        c.put("T", entry + 1419, step=exp[0])
        c.put("T", entry + 1420, step=5)
        if mode == "restore-deadline":
            c.put("A", entry + 3220, step=5)
            c.put("T", entry + 3220, step=7, reason=4)
            break
        entry += 1500
        c.put("A", entry, step=1)
    return c


def site_case(name, mat, choice):
    c = Case(name)
    c.put("Z")
    for i, row in enumerate(mat):
        for j, value in enumerate(row):
            c.put("F", j, i, value)
    c.put("C", choice=choice)
    return c


def vectors():
    c = Case("uart-challenge")
    for word in [0, 0xA43CF17B, 0xFFFFFFFF]:
        c.put(
            "H",
            word,
            delta0=struct.unpack("<h", struct.pack("<H", word & 65535))[0],
            delta1=struct.unpack("<h", struct.pack("<H", word >> 16))[0],
        )
    yield c
    for mode in [
        "missing_target",
        "missing_decoy",
        "overflow",
        "bad_role",
        "bad_rssi",
        "stale",
        "total",
        "restore-deadline",
    ]:
        yield search_case(mode, mode=mode)
    # Both medians gain 3 dB, but the displaced samples overlap in both halves.
    # This rejects the signal with the current conservative controller.
    noisy = Case("positive-medians-overlapping-quartiles")
    noisy.put("S", 0)
    for start, readings in [(0, [-74, -66]), (1500, [-71, -63])]:
        for half in [200, 650]:
            for offset, reading in enumerate(readings, start=1):
                noisy.put("P", start + half + offset, 0, reading)
                noisy.put("P", start + half + offset, 1, -64)
        if start == 0:
            noisy.put("T", 1100, step=2, moves=1)
            noisy.put("T", 1420, step=5)
            noisy.put("A", 1500, step=1)
        else:
            noisy.put("T", 2600, step=6, reason=1, moves=1, delta0=6, delta1=6)
    yield noisy
    yield search_case("increasing", [(-66, -65)])
    yield search_case("flat", [(-70, -70)])
    yield search_case("ambiguous-halves", [(-65, -76)])
    yield search_case("turn-schedule", [(-74, -75), (-70, -70), (-75, -74)])
    yield search_case("move-limit", [(-67, -67), (-64, -64), (-61, -61), (-58, -58)])
    yield search_case("wrapping-clock", [(-63, -65)], t0=0xFFFFFF00)
    for direction in range(4):
        m = [[-120] * 12 for _ in range(4)]
        m[direction] = [-100] * 12
        yield site_case(f"site-{direction}", m, direction)
    yield site_case("empty", [[-32768] * 12 for _ in range(4)], -1)
    yield site_case("uniform", [[-120] * 12 for _ in range(4)], -1)
    yield site_case("axis-tie", [[-100] * 12, [-100] * 12, [-120] * 12, [-120] * 12], 0)
    yield site_case(
        "opposed-halves",
        [[-100] * 6 + [-140] * 6] + [[-120] * 12 for _ in range(3)],
        -1,
    )
    yield site_case(
        "underfilled-half",
        [[-100] * 6 + [-32768] * 4 + [-100] * 2] + [[-120] * 12 for _ in range(3)],
        -1,
    )
    rng = random.Random(69832)
    for k in range(24):
        strongest = rng.randrange(4)
        # Even after bounded jitter the planted axis clears both independent 3 dB margins.
        m = [
            [
                (-97 if i == strongest else -124) + rng.randrange(-3, 4)
                for _ in range(12)
            ]
            for i in range(4)
        ]
        for row in m:
            for start in [0, 6]:
                row[start + rng.randrange(6)] = -32768
        yield site_case(f"noisy-{k:02}", m, strongest)


def readlines(path):
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt") as f:
        return [json.loads(s) for s in f]


def room_case(path):
    rows = readlines(path)
    c = Case(path.name)
    active = False
    steps = []
    for r in rows:
        t = r["ms"]
        if r["search_start"]:
            c.put("S", t)
            active = True
        if not active:
            continue
        for role, val in r["role_reports"]:
            c.put("P", t, role, val)
        c.put("T", t)
        if r["stand_restored"]:
            c.put("A", t)
        c.expected[len(c.frames) - 1] = {k: r[k] for k in ["step", "reason", "moves"]}
        if not steps or steps[-1][1] != r["step"]:
            steps.append([t, r["step"]])
    if not active:
        raise ValueError(f"{path} contains no independently armed plan")
    return c, {
        "ticks_after_arm": len(c.expected),
        "all_source_ticks": len(rows),
        "steps": steps,
        "terminal": rows[-1]["terminal"],
        "end_ms": rows[-1]["ms"],
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def symbols(build):
    tool = (
        Path(os.getenv("PLATFORMIO_CORE_DIR", Path.home() / ".platformio"))
        / "packages/toolchain-xtensa-esp32/bin/xtensa-esp32-elf-nm"
    )
    out = subprocess.check_output(
        [tool, "-S", "-C", build / "pio/.pio/build/emulated/firmware.elf"], text=True
    )
    found = {}
    for row in out.splitlines():
        m = re.match(
            r"^(\w+) (\w+) \w (tickPlan|selectFourSite|four_site::choose|four_site::median4)(?:\(|$)",
            row,
        )
        if m:
            addr, size, name = m.groups()
            found[name] = (int(addr, 16), int(size, 16))
    assert set(found) == {
        "tickPlan",
        "selectFourSite",
        "four_site::choose",
        "four_site::median4",
    }
    return found


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--build", type=Path, required=True)
    p.add_argument("--qemu", type=Path, required=True)
    p.add_argument("--room", type=Path, action="append")
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    build = args.build.resolve()
    qemu = args.qemu.resolve()
    log = build / "translated.log"
    syms = symbols(build)
    guest = [
        qemu,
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
        f"file={build / 'flash.bin'},format=raw,if=mtd,snapshot=on",
        "-d",
        "in_asm",
        "-D",
        log,
        "-dfilter",
        ",".join(f"0x{a:x}..0x{a + n - 1:x}" for a, n in syms.values()),
    ]
    report = {
        "build": json.loads((build / "build.json").read_text()),
        "qemu_version": subprocess.check_output(
            [qemu, "--version"], text=True
        ).splitlines()[0],
        "qemu_binary_sha256": hashlib.sha256(qemu.read_bytes()).hexdigest(),
        "cases": {},
        "rooms": {},
    }
    work = list(vectors())
    for path in args.room or sorted((HERE / "fixtures").glob("*.jsonl.gz")):
        c, summary = room_case(path)
        work.append(c)
        report["rooms"][c.name] = summary
    with ExitStack() as stack:
        native = stack.enter_context(Process([build / "native"]))
        emu = stack.enter_context(Process(guest))
        report["boot"] = emu.boot.decode("ascii", errors="replace").splitlines()
        assert b"SPI_FAST_FLASH_BOOT" in emu.boot, "missing ESP32 ROM boot"
        for c in work:
            ref = native.run(c.frames)
            actual = emu.run(c.frames)
            if actual != ref:
                raise AssertionError(f"native/Xtensa byte mismatch in {c.name}")
            schema = [
                "step",
                "reason",
                "moves",
                "tumbles",
                "delta0",
                "delta1",
                "choice",
            ]
            rows = list(OUT.iter_unpack(actual))
            for i, expect in c.expected.items():
                row = dict(zip(schema, rows[i]))
                assert all(row[k] == v for k, v in expect.items()), (
                    c.name,
                    i,
                    row,
                    expect,
                )
            report["cases"][c.name] = {
                "frames": len(c.frames),
                "checked_states": len(c.expected),
                "sha256_input": hashlib.sha256(b"".join(c.frames)).hexdigest(),
                "sha256_output": hashlib.sha256(actual).hexdigest(),
            }
    ins = log.read_text(errors="replace").splitlines()
    report["xtensa_translated_instructions"] = {}
    for name, (a, n) in syms.items():
        sample = [
            line.strip()
            for line in ins
            if (m := re.match(r"^0x([a-fA-F\d]+):", line))
            and a <= int(m[1], 16) < a + n
        ]
        assert sample, (name, "no translated instructions", log)
        report["xtensa_translated_instructions"][name] = {
            "elf_address": hex(a),
            "count_in_tcg_log": len(sample),
            "sample": sample[:4],
        }
    result = json.dumps(report, indent=2) + "\n"
    if args.out:
        args.out.write_text(result)
    print(
        f"{len(work)} cases, {sum(len(c.frames) for c in work)} frames, "
        f"{sum(len(c.expected) for c in work)} specified outputs, {len(syms)} translated functions"
    )
    print(json.dumps(report["rooms"], indent=2))


if __name__ == "__main__":
    main()
