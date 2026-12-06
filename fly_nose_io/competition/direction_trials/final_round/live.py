"""Replay measured MuJoCo sensor windows through the ESP32 and reveal the scorer afterward."""

import argparse
import gzip
import hashlib
import json
import math
import os
import shutil
import statistics
import struct
import subprocess
import sys
import tempfile
from contextlib import contextmanager, nullcontext
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent / "four_site_firmware/results"
EMULATOR = HERE.parent / "xtensa_emulator"
LOCAL = Path("/tmp/flynose-qemu-lx6")
BEARINGS = (0, 35, 90, 125, 180, -145, -90, -55)
DIRECTIONS = {-1: "ABSTAIN", 0: "FORWARD", 1: "LEFT", 2: "BACK", 3: "RIGHT"}
PINS = {
    "trials.jsonl.gz": "f9fd5aa2e04bd8ef8690c5848d1726dab65f27a875fd59cc9675fb65ae232261",
    "guest-receipts.jsonl": "3bae3786d98452098dfdf936392be0b0312a8cd5fa8573f107aa496fb8d43478",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_case(condition, bearing, results=RESULTS):
    files = {}
    for name, pin in PINS.items():
        data = (results / name).read_bytes()
        if digest(data) != pin:
            raise ValueError(f"archive SHA-256 mismatch for {name}")
        files[name] = data
    trials = map(json.loads, gzip.decompress(files["trials.jsonl.gz"]).splitlines())
    matches = [
        r for r in trials if (r["condition"], r["bearing_deg"]) == (condition, bearing)
    ]
    if len(matches) != 1:
        raise ValueError("expected exactly one archived trial")
    trial = matches[0]
    receipts = [
        r
        for r in map(json.loads, files["guest-receipts.jsonl"].splitlines())
        if (r["condition"], r["seed"]) == (condition, trial["seed"])
    ]
    if [r["round"] for r in receipts] != list(range(len(trial["rounds"]))):
        raise ValueError("archived round and receipt counts differ")
    return trial, receipts


def matrix_from_windows(windows):
    if len(windows) != 4 or any(len(row) != 12 for row in windows):
        raise ValueError("expected four sites and twelve archived windows per site")
    return [[pair[0] for pair in row] for row in windows]


def show_basis(matrix):
    def median(row):
        heard = [v / 2 for v in row if v != -32768]
        return f"{statistics.median(heard):g}" if heard else "missing"

    return "   ".join(
        f"{DIRECTIONS[i].lower()} {median(row[:6])}/{median(row[6:])}"
        for i, row in enumerate(matrix)
    )


def checked_reply(matrix, choice, live_receipt, archived):
    if (
        digest(struct.pack("<48h", *(v for row in matrix for v in row)))
        != archived["matrix_sha256"]
    ):
        raise ValueError("input matrix differs from the archived receipt")
    if choice != archived["direction"]:
        raise ValueError("direction differs from the archived receipt")
    if live_receipt is not None:
        for field in (
            "direction",
            "matrix_sha256",
            "uart_request_sha256",
            "uart_response_sha256",
        ):
            if live_receipt[field] != archived[field]:
                raise ValueError(f"live {field} differs from the archived receipt")


@contextmanager
def guest(qemu, build):
    if not qemu or not Path(qemu).is_file() or not os.access(qemu, os.X_OK):
        raise ValueError(
            "QEMU executable missing; supply --qemu PATH or use --check for archived replay"
        )
    if not (build / "flash.bin").is_file():
        raise ValueError(
            "ESP32 flash.bin missing; supply --build DIR or use --check for archived replay"
        )
    with tempfile.TemporaryDirectory(prefix="fly-nose-demo-") as td:
        audit = Path(td) / "uart.jsonl"
        with tempfile.TemporaryFile() as err:
            proc = subprocess.Popen(
                [
                    sys.executable,
                    EMULATOR / "bridge.py",
                    "--qemu",
                    qemu,
                    "--build",
                    build,
                    "--audit",
                    audit,
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=err,
                text=True,
                bufsize=1,
            )

            def error():
                err.seek(0)
                return err.read().decode(errors="replace").strip().splitlines()[-1:]

            def ask(matrix):
                proc.stdin.write(json.dumps(matrix, separators=(",", ":")) + "\n")
                proc.stdin.flush()
                line = proc.stdout.readline()
                if not line:
                    raise ValueError(f"virtual ESP32 returned no decision: {error()}")
                receipt = json.loads(audit.read_text().splitlines()[-1])
                return int(line), receipt

            try:
                yield ask
            finally:
                proc.stdin.close()
                try:
                    status = proc.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                    raise ValueError("virtual ESP32 bridge did not close")
                finally:
                    proc.stdout.close()
                if status and sys.exc_info()[0] is None:
                    raise ValueError(f"virtual ESP32 bridge exited {status}: {error()}")


def run(args):
    trial, receipts = load_case(args.condition, args.bearing)
    archive = bool(args.check)
    print(
        "ARCHIVED REPLAY | no emulator is executing"
        if archive
        else "LIVE ESP32 UART | replaying sensor windows from an archived MuJoCo run",
        flush=True,
    )
    print(
        f"Synthetic enrolled-phone radio | {args.condition}. Physics and pose guidance were recorded in MuJoCo."
    )
    print(
        "The archived FlyWire gate selects target windows. Each query contains 4 × 12 RSSI readings.\nDirection codes | 0 forward, 1 left, 2 back, 3 right, -1 abstain.",
        flush=True,
    )
    context = nullcontext(None) if archive else guest(args.qemu, args.build)
    with context as ask:
        for i, (step, receipt) in enumerate(
            zip(trial["rounds"], receipts, strict=True), start=1
        ):
            matrix = matrix_from_windows(step["raw_enrolled_windows"])
            print(
                f"Survey {i} | target RSSI, first/second half-median (dBm)", flush=True
            )
            print("  " + show_basis(matrix), flush=True)
            if archive:
                choice, live_receipt = receipt["direction"], None
            else:
                choice, live_receipt = ask(matrix)
            checked_reply(matrix, choice, live_receipt, receipt)
            if choice != step["choice"]:
                raise ValueError("trajectory branch disagrees with verified reply")
            print(
                f"  {'Archived' if archive else 'Live'} ESP32 reply {choice} = {DIRECTIONS[choice]}",
                flush=True,
            )
            if live_receipt:
                same_image = live_receipt["flash_sha256"] == receipt["flash_sha256"]
                print(
                    "  UART request/reply SHA-256 match | "
                    + (
                        "original flash matches."
                        if same_image
                        else "rebuilt flash differs: " + live_receipt["flash_sha256"]
                    )
                )
            print(f"  Archived UART reply SHA-256 {receipt['uart_response_sha256']}")
    if not trial["rounds"]:
        if trial["condition"] != "silent" or trial["moving_ticks"] or receipts:
            raise ValueError("inconsistent silent control")
        print(
            "Initial recognition gate stayed closed. Zero direction queries and zero recorded motion ticks."
        )
    start = trial["trace"][0][1:3]
    start_range = math.dist(start, trial["target"])
    final_range = math.dist(trial["final_xy"], trial["target"])
    if not math.isclose(final_range, trial["final_target_m"], abs_tol=1e-7):
        raise ValueError("endpoint distance disagrees with archived coordinates")
    offset = [t - s for s, t in zip(start, trial["target"], strict=True)]
    angle = math.remainder(
        math.atan2(offset[1], offset[0]) - trial["initial_heading"], math.tau
    )
    direction = round(angle / (math.pi / 2)) % 4
    print(
        f"Scorer reveal | target {args.bearing}° ({DIRECTIONS[direction]}) at the start."
    )
    ranges = [start_range] + [
        s["post_step_target_range_m"]
        for s in trial["rounds"]
        if "post_step_target_range_m" in s
    ]
    if len(ranges) == 1 or not math.isclose(ranges[-1], final_range, abs_tol=1e-7):
        ranges.append(final_range)
    print(
        "  Recorded torso-to-target range: "
        + " → ".join(f"{r * 100:.1f}" for r in ranges)
        + " cm."
    )
    print(
        f"  Recorded travel {trial['path_m']:.2f} m in {trial['simulated_s']:.1f} simulated seconds."
    )
    print("Pinned trajectory archive SHA-256 matches: " + PINS["trials.jsonl.gz"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bearing", type=int, choices=BEARINGS, default=180)
    p.add_argument(
        "--condition", choices=("noisy", "clear", "flat", "silent"), default="noisy"
    )
    p.add_argument(
        "--check",
        action="store_true",
        help="explicitly replay and verify archived receipts without running a guest",
    )
    local_qemu = LOCAL / "qemu/bin/qemu-system-xtensa"
    p.add_argument(
        "--qemu",
        type=Path,
        default=local_qemu
        if local_qemu.is_file()
        else shutil.which("qemu-system-xtensa"),
    )
    p.add_argument(
        "--build",
        type=Path,
        default=LOCAL / "guest-final",
        help="directory containing the ESP32 flash.bin",
    )
    args = p.parse_args()
    try:
        run(args)
    except (OSError, ValueError, EOFError) as e:
        p.exit(2, f"Demo stopped: {e}\n")


if __name__ == "__main__":
    main()
