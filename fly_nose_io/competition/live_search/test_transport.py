"""A virtual USB clock and fresh/mutated bench transcripts. No hardware port opens."""

import importlib.util
import json
import os
import select
import threading
import time
import unittest
from collections import deque
from pathlib import Path

from .transport import GuardedBittle, TransportError

BENCH = Path(__file__).resolve().parents[2] / "actuator/bench_2026_12_05"


def records(path):
    return [json.loads(line) for line in (BENCH / path).read_text().splitlines()]


FLOOR = records("link/floor-walk-jg27pc5z.jsonl")
READY = records("repeat/ready-identity-excerpt.jsonl")
INTERRUPTED = records("link/interrupted-before-test.jsonl")


def floor_exchange(command):
    """Stop the receive epoch at the very next host transmit, even if a k arrives later."""
    start = next(
        i
        for i, r in enumerate(FLOOR)
        if r["kind"] == "tx" and bytes.fromhex(r["hex"]) == command
    )
    origin = FLOOR[start]["ms"]
    rx = []
    for r in FLOOR[start + 1 :]:
        if r["kind"] == "tx":
            break
        rx.append(((r["ms"] - origin) / 1000, bytes.fromhex(r["hex"])))
    return rx


def forward_fixture(ms=250, *, terminal=True):
    """Scale the native mode argument and duration only; the trailing k is synthetic."""
    out = []
    for t, data in floor_exchange(b"kwkF 1000\n"):
        if data == b"up\r\n":
            t -= (1000 - ms) / 1000
        out.append((t, data.replace(b"1000 ms", f"{ms} ms".encode())))
    if terminal:
        out.append((out[-1][0] + 0.030, b"k\r\n"))
    return out


class Port:
    exclusive = True
    timeout = 0.010
    write_timeout = 0.05

    def __init__(self, *, chunk=256):
        self.t = 0.0
        self.chunk = chunk
        self.rx = deque()
        self.writes = []
        self.responses = {}
        self.after_read = lambda: None
        self.short = None

    def enqueue(self, schedule):
        for dt, data in schedule:
            self.rx.append((self.t + dt, data))

    @property
    def in_waiting(self):
        return len(self.rx[0][1]) if self.rx and self.rx[0][0] <= self.t else 0

    def read(self, size):
        if not self.in_waiting:
            self.t = (
                min(self.t + self.timeout, self.rx[0][0])
                if self.rx
                else self.t + self.timeout
            )
        if not self.in_waiting:
            self.after_read()
            return b""
        at, data = self.rx.popleft()
        n = min(self.chunk, size, len(data))
        if n < len(data):
            self.rx.appendleft((at, data[n:]))
        self.after_read()
        return data[:n]

    def write(self, data):
        self.writes.append(data)
        self.enqueue(self.responses.get(data, []))
        return (
            self.short
            if data.startswith(b"kwkF") and self.short is not None
            else len(data)
        )


class TransportTests(unittest.TestCase):
    def new(self, *, chunk=256, supervised=lambda: True, **options):
        port = Port(chunk=chunk)
        port.enqueue([(10.950, bytes.fromhex(READY[0]["hex"]))])
        port.responses[b"?\n"] = [(0.051, bytes.fromhex(READY[-1]["hex"]))]
        port.responses[b"kup\n"] = floor_exchange(b"kup\n")
        link = GuardedBittle(
            port, clock=lambda: port.t, supervised=supervised, **options
        )
        return port, link

    def opened(self, **kwargs):
        port, link = self.new(**kwargs)
        self.assertEqual(link.identify_and_stand(), ("Bittle X", "B10_260527"))
        return port, link

    def test_byte_fragmentation_and_native_duration_bounds(self):
        for chunk in (1, 2, 9, 256):
            port, link = self.opened(chunk=chunk)
            for seq, ms in enumerate((200, 225, 250)):
                port.responses[f"kwkF {ms}\n".encode()] = forward_fixture(ms)
                reply = link.forward(seq, ms)
                self.assertEqual((reply["seq"], reply["duration_ms"]), (seq, ms))
                self.assertGreaterEqual(
                    reply["up_echo_s"] - reply["gait_echo_s"], ms / 1000
                )
            self.assertTrue(link.stop())
            self.assertFalse(link.stop())
            self.assertEqual(
                port.writes,
                [
                    b"?\n",
                    b"kup\n",
                    b"kwkF 200\n",
                    b"kwkF 225\n",
                    b"kwkF 250\n",
                    b"kup\n",
                ],
            )
            with self.assertRaises(TransportError):
                link.forward(4, 250)

    def test_prequery_data_or_wrong_identity_cannot_arm(self):
        for response in (
            [],
            [(0.01, b"Bittle X\r\nB10_260527\r\n")],
            [(0.01, b"Bittle X\r\nB10_260526\r\n?\r\n")],
            [(0.01, b"Bittle X V2\r\nB10_260527\r\n?\r\n")],
        ):
            port, link = self.new()
            port.enqueue([(11.0, b"Bittle X\r\nB10_260527\r\n")])
            port.responses[b"?\n"] = response
            with self.assertRaises(TransportError):
                link.identify_and_stand()
            self.assertEqual(port.writes, [b"?\n"])
            with self.assertRaises(TransportError):
                link.forward(0, 250)

    def test_interactive_and_incomplete_startup(self):
        for prompt in (b"Calibrate [Y/N]?\r\n", b"* Start *\r\n", b"incomplete"):
            port, link = self.new()
            port.rx.clear()
            port.enqueue([(0.2, prompt)])
            with self.assertRaises(TransportError):
                link.identify_and_stand()
            self.assertEqual(port.writes, [])

    def test_missing_or_ambiguous_completion_stops_once(self):
        valid = forward_fixture()
        interrupt = [
            (0.050, bytes.fromhex(r["data"]))
            for r in INTERRUPTED
            if r["kind"] == "rx" and r["ms"] > 14028
        ]
        cases = {
            "unaltered floor epoch missing its own k": forward_fixture(terminal=False),
            "up alone": [(0.24, b"up\r\n")],
            "historical interruption": interrupt,
            "early up": valid[:3] + [(0.18, b"up\r\n"), (0.19, b"k\r\n")],
            "late up": valid[:3] + [(0.90, b"up\r\n"), (0.91, b"k\r\n")],
            "late k": valid[:-1] + [(1.05, b"k\r\n")],
            "wrong mode": [valid[0], (0.16, b"Cycle counting mode: 3\r\n")],
            "wrong duration": [
                valid[0],
                (0.16, b"Time-based mode: \twkF for \t500 ms\r\n"),
            ],
            "missing replay echo": valid[:2] + valid[3:],
            "residual line": valid + [(valid[-1][0] + 0.01, b"up\r\n")],
            "partial junk": valid + [(valid[-1][0] + 0.02, b"u")],
            "coalesced stale terminal": [(0.36, b"".join(data for _, data in valid))],
        }
        for label, rx in cases.items():
            with self.subTest(label=label):
                port, link = self.opened()
                port.responses[b"kwkF 250\n"] = rx
                with self.assertRaises(TransportError):
                    link.forward(1, 250)
                self.assertEqual(port.writes[-2:], [b"kwkF 250\n", b"kup\n"])
                with self.assertRaises(TransportError):
                    link.forward(2, 250)
                self.assertEqual(port.writes.count(b"kwkF 250\n"), 1)
                self.assertNotIn(b"d\n", port.writes)

    def test_dirty_boundary_and_bad_requests_never_transmit_gait(self):
        for n in (-1, 0, 1, 199, 251, 1000, 201.5, True):
            port, link = self.opened()
            with self.assertRaises(TransportError):
                link.forward(1, n)
            self.assertEqual(port.writes, [b"?\n", b"kup\n", b"kup\n"])
        port, link = self.opened()
        port.enqueue([(0.005, b"up\r\nk\r\n")])
        with self.assertRaisesRegex(TransportError, "unsolicited"):
            link.forward(1, 250)
        self.assertNotIn(b"kwkF 250\n", port.writes)

    def test_deadlines_budgets_sequences_and_partial_write(self):
        for opts in ({"max_commands": 1}, {"trial_s": 2}, {}):
            port, link = self.opened(**opts)
            port.responses[b"kwkF 250\n"] = forward_fixture()
            link.forward(17, 250)
            if "trial_s" in opts:
                port.t += 1
            seq = 17 if not opts else 18
            with self.assertRaises(TransportError):
                link.forward(seq, 250)
            self.assertEqual(port.writes.count(b"kwkF 250\n"), 1)
        port, link = self.opened()
        port.short = 3
        with self.assertRaisesRegex(TransportError, "incomplete"):
            link.forward(1, 250)
        self.assertEqual(port.writes[-1], b"\nkup\n")

    def test_dispatch_deadline_includes_quiet_window_and_lock_wait(self):
        for delta in (0, 0.03):
            port, link = self.opened()
            with self.assertRaisesRegex(TransportError, "dispatch deadline"):
                link.forward(1, 250, dispatch_before=port.t + delta)
            self.assertEqual(port.writes, [b"?\n", b"kup\n", b"kup\n"])
        port, link = self.opened()
        deadline = port.t + 1.0
        lock = threading.Lock()

        class DelayedWriteLock:
            def __enter__(self):
                lock.acquire()
                port.t = deadline

            def __exit__(self, *args):
                lock.release()

        link._write_lock = DelayedWriteLock()
        with self.assertRaisesRegex(TransportError, "dispatch deadline"):
            link.forward(1, 250, dispatch_before=deadline)
        self.assertNotIn(b"kwkF 250\n", port.writes)
        for deadline in (float("nan"), float("inf"), True):
            port, link = self.opened()
            with self.assertRaisesRegex(TransportError, "finite monotonic"):
                link.forward(1, 250, dispatch_before=deadline)
            self.assertNotIn(b"kwkF 250\n", port.writes)
        port, link = self.opened()
        port.responses[b"kwkF 250\n"] = forward_fixture()
        deadline = port.t + 0.2
        reply = link.forward(1, 250, dispatch_before=deadline)
        self.assertLess(reply["sent_s"], deadline)
        self.assertGreater(reply["terminal_k_s"], deadline)

    def test_stop_or_loss_of_supervision_during_read(self):
        def exercise(manual):
            supervised = [True]
            port, link = self.opened(supervised=lambda: supervised[0])

            def interrupt():
                if b"kwkF 250\n" in port.writes:
                    if manual:
                        link.stop()
                    else:
                        supervised[0] = False

            port.after_read = interrupt
            with self.assertRaises(TransportError):
                link.forward(1, 250)
            self.assertEqual(port.writes[-2:], [b"kwkF 250\n", b"kup\n"])

        exercise(False)
        exercise(True)

    def test_concurrent_request_retires_inflight_without_queue(self):
        port, link = self.opened()
        entered, release = threading.Event(), threading.Event()

        def held_read():
            if b"kwkF 250\n" in port.writes:
                entered.set()
                release.wait(1)

        port.after_read = held_read
        failures = []

        def first():
            try:
                link.forward(1, 250)
            except TransportError as exc:
                failures.append(str(exc))

        thread = threading.Thread(target=first)
        thread.start()
        try:
            self.assertTrue(entered.wait(1))
            with self.assertRaisesRegex(TransportError, "no commands queued"):
                link.forward(2, 250)
        finally:
            release.set()
            thread.join(1)
        self.assertFalse(thread.is_alive())
        self.assertEqual(len(failures), 1)
        self.assertEqual(port.writes, [b"?\n", b"kup\n", b"kwkF 250\n", b"kup\n"])

    @unittest.skipUnless(
        os.name == "posix" and importlib.util.find_spec("serial"),
        "requires pyserial on POSIX",
    )
    def test_exclusive_pseudoterminal(self):
        import pty

        import serial

        master, slave = pty.openpty()
        seen = []
        errors = []
        # Accelerate the initial silent boot-listening interval only. All serial
        # deadlines and the 250 ms pulse use the ordinary monotonic clock thereafter.
        began = time.monotonic()

        def bench_clock():
            elapsed = time.monotonic() - began
            return elapsed + min(elapsed * 100, 20)

        halt = threading.Event()
        replies = {
            b"?\n": [(0, b"Bittle X\r\nB10_260527\r\n?\r\n")],
            b"kup\n": floor_exchange(b"kup\n"),
            b"kwkF 250\n": forward_fixture(),
        }

        def firmware():
            try:
                pending = bytearray()
                while not halt.is_set():
                    if not select.select([master], [], [], 0.02)[0]:
                        continue
                    pending.extend(os.read(master, 256))
                    while b"\n" in pending:
                        line, _, rest = pending.partition(b"\n")
                        pending[:] = rest
                        command = bytes(line) + b"\n"
                        seen.append(command)
                        due = time.monotonic()
                        for delay, data in replies[command]:
                            if halt.wait(max(0, due + delay - time.monotonic())):
                                return
                            os.write(master, data)
            except (OSError, KeyError) as exc:
                errors.append(exc)

        try:
            with serial.Serial(
                os.ttyname(slave),
                baudrate=115200,
                timeout=0.01,
                write_timeout=0.05,
                exclusive=True,
            ) as port:
                worker = threading.Thread(target=firmware)
                worker.start()
                try:
                    link = GuardedBittle(
                        port, clock=bench_clock, supervised=lambda: True
                    )
                    link.identify_and_stand()
                    self.assertEqual(link.forward(1, 250)["seq"], 1)
                    self.assertTrue(link.stop())
                    until = time.monotonic() + 0.2
                    while len(seen) < 4 and time.monotonic() < until:
                        time.sleep(0.002)
                finally:
                    halt.set()
                    worker.join(1)
                self.assertEqual(errors, [])
                self.assertEqual(seen, [b"?\n", b"kup\n", b"kwkF 250\n", b"kup\n"])
        finally:
            os.close(master)
            os.close(slave)


if __name__ == "__main__":
    unittest.main()
