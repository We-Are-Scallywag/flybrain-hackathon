"""Supervised, fail-closed Petoi serial transaction for the observed B10_260527.

The caller owns an exclusive, already-open port, external supervision, a physical stop,
field bounds and trial logging. No background poller or motion queue. This module
only confirms serial exchanges, never physical displacement or standing. Exact attribution
requires one exclusive writer and no independent commands on Bluetooth or another port. A lost
host/USB link also loses the host stop. The installed firmware has no transaction ID.

Pinned OpenCat 32dbb50c, src/reaction.h:1482–1538: straight arguments <200 are
CYCLE counts. Turns on an IMU build take ANGLES. Only timed forward is admitted.
The archived floor transcript used 1000 ms; 200–250 ms responses are fixture-tested.
"""

import math
import threading
import time
from collections import deque


class TransportError(RuntimeError):
    pass


class GuardedBittle:
    """One identified session; stop() and all protocol faults retire it permanently."""

    def __init__(
        self, port, *, supervised, clock=time.monotonic, max_commands=3, trial_s=12.0
    ):
        # Short real read/write timeouts bound returns to the supervision loop.
        for name, maximum in (("timeout", 0.05), ("write_timeout", 0.1)):
            value = getattr(port, name, None)
            if type(value) not in (int, float) or not 0 < value <= maximum:
                raise ValueError(
                    f"port {name} must be positive and <= {maximum} seconds"
                )
        if getattr(port, "exclusive", None) is not True:
            raise ValueError("an exclusively owned port is required")
        if type(max_commands) is not int or not 1 <= max_commands <= 3:
            raise ValueError("max_commands must be 1–3")
        if (
            type(trial_s) not in (int, float)
            or not 0 < trial_s <= 12
            or not callable(supervised)
        ):
            raise ValueError(
                "finite 0–12 second trial and a supervision callback required"
            )
        self.port = port
        self.supervised = supervised
        self.clock = clock
        self.max_commands = max_commands
        self.trial_s = trial_s
        self._trial_end = math.inf
        self._partial = bytearray()
        self._lines = deque()
        self._busy = threading.Lock()
        self._write_lock = threading.Lock()
        self._identified = self._armed = self._retired = False
        self._stop_sent = False
        self._unfinished_write = False
        self._count = 0
        self._last_seq = -1

    def _guard(self):
        if (
            self._retired
            or self.supervised() is not True
            or self.clock() >= self._trial_end
        ):
            raise TransportError(
                "transaction stopped, supervision lost or trial deadline reached"
            )

    def _write(self, data, *, dispatch_before=None):
        self._guard()
        with self._write_lock:
            if self._retired:
                raise TransportError("session retired")
            if self._lines or self._partial or self.port.in_waiting:
                raise TransportError("unconsumed input at transmission")
            started = self.clock()
            if dispatch_before is not None and started >= dispatch_before:
                raise TransportError("dispatch deadline reached before serial write")
            self._unfinished_write = True
            if self.port.write(data) != len(data):
                raise TransportError("incomplete serial write; robot state unknown")
            self._unfinished_write = False
        return started

    def stop(self):
        """Immediately latch the session and request powered standing once if identified.

        This override never waits for a motion acknowledgment. Its return reports that
        the bytes were accepted by the host port; the operator must observe the robot.
        """
        with self._write_lock:
            self._retired = True
            self._armed = False
            if self._identified and not self._stop_sent:
                self._stop_sent = True
                # Terminate a possibly truncated frame so it cannot absorb the stand.
                # A partial gait could already have been interpreted. Physical stop is essential.
                stand = b"\nkup\n" if self._unfinished_write else b"kup\n"
                if self.port.write(stand) != len(stand):
                    raise TransportError(
                        "powered stand write incomplete; use the physical stop"
                    )
                return True
        return False

    def _read(self):
        self._guard()
        # Read available bytes together, with one bounded blocking byte when silent.
        chunk = self.port.read(min(256, max(1, self.port.in_waiting)))
        arrived = self.clock()
        self._guard()
        if not chunk:
            return
        for byte in chunk:
            if byte == 10:
                self._lines.append((arrived, bytes(self._partial).removesuffix(b"\r")))
                self._partial.clear()
            else:
                self._partial.append(byte)
                if len(self._partial) > 1024:
                    raise TransportError("overlong serial line")

    def _expect(self, want, deadline, *, optional_gyro=False):
        while not self._lines:
            if self.clock() >= deadline:
                raise TransportError(f"missing response {want!r}")
            self._read()
        arrived, line = self._lines.popleft()
        if arrived >= deadline or self.clock() >= deadline:
            raise TransportError(f"late response {line[:100]!r}")
        if optional_gyro and line == b"G":
            return self._expect(want, deadline)
        if line != want:
            raise TransportError(f"expected {want!r}, received {line[:100]!r}")
        return arrived

    def _quiet(self, seconds):
        deadline = self.clock() + seconds
        while self.clock() < deadline:
            if self._lines or self._partial:
                raise TransportError("unsolicited bytes between commands")
            self._read()
        if self._lines or self._partial or self.port.in_waiting:
            raise TransportError("unclean command boundary")

    def _retire_after_error(self, original):
        try:
            self.stop()
        except (OSError, TransportError) as stop_error:
            raise TransportError(
                f"{original}; stop write also failed: {stop_error}"
            ) from original

    def identify_and_stand(self):
        """Listen through startup, issue a fresh identity query and confirm powered up."""
        if not self._busy.acquire(blocking=False):
            self.stop()
            raise TransportError("another transaction is active")
        try:
            self._guard()
            if self._armed:
                raise TransportError("session already initialized")
            end = self.clock() + 20
            boot_started = ready = False
            while self.clock() < end:
                self._read()
                while self._lines:
                    _, line = self._lines.popleft()
                    if b"?" in line or b"[y/n]" in line.lower():
                        raise TransportError("interactive or ambiguous startup")
                    if b"* Start *" in line:
                        boot_started, ready = True, False
                    elif line.strip() == b"Ready!":
                        ready = True
            if boot_started and not ready:
                raise TransportError("boot did not reach Ready!")
            self._quiet(0.05)
            start = self._write(b"?\n")
            self._expect(b"Bittle X", start + 1, optional_gyro=True)
            self._expect(b"B10_260527", start + 1)
            self._expect(b"?", start + 1)
            self._identified = True
            self._quiet(0.05)
            start = self._write(b"kup\n")
            self._expect(b"up", start + 1)
            self._expect(b"k", start + 1)
            self._quiet(0.05)
            self._guard()
            self._trial_end = self.clock() + self.trial_s
            self._armed = True
            return ("Bittle X", "B10_260527")
        except BaseException as exc:
            self._retire_after_error(exc)
            raise
        finally:
            self._busy.release()

    def forward(self, seq, duration_ms, *, dispatch_before=None):
        """Issue one fresh timed gait and await its complete ordered serial response."""
        if not self._busy.acquire(blocking=False):
            self.stop()
            raise TransportError("another transaction is active; no commands queued")
        try:
            self._guard()
            if not self._armed:
                raise TransportError(
                    "fresh identity and powered-stand exchange required"
                )
            if type(seq) is not int or not self._last_seq < seq <= 0xFFFFFFFF:
                raise TransportError("sequence must increase within uint32")
            if type(duration_ms) is not int or not 200 <= duration_ms <= 250:
                raise TransportError("forward supports a native 200–250 ms request")
            if dispatch_before is not None and (
                type(dispatch_before) not in (float, int)
                or not math.isfinite(dispatch_before)
            ):
                raise TransportError("dispatch_before must be finite monotonic seconds")
            if self._count >= self.max_commands:
                raise TransportError("command budget exhausted")
            self._quiet(0.05)
            # Reserve the complete acknowledgment envelope within the trial, including quiet time.
            if self.clock() + 1.25 > self._trial_end:
                raise TransportError(
                    "too little trial time left for a complete exchange"
                )
            self._count += 1
            self._last_seq = seq
            start = self._write(
                f"kwkF {duration_ms}\n".encode("ascii"), dispatch_before=dispatch_before
            )
            self._expect(b"wkF", start + 0.35, optional_gyro=True)
            # Match the observed formatting, including the serial-print tab before each value.
            mode = f"Time-based mode: \twkF for \t{duration_ms} ms".encode("ascii")
            self._expect(mode, start + 0.35)
            gait = self._expect(b"wkF", start + 0.4)
            up = self._expect(b"up", gait + duration_ms / 1000 + 0.2)
            if up < gait + duration_ms / 1000:
                raise TransportError("early up cannot establish timed gait completion")
            terminal = self._expect(b"k", min(up + 0.35, start + 1.15))
            self._quiet(0.05)
            self._guard()
            return {
                "seq": seq,
                "duration_ms": duration_ms,
                "sent_s": start,
                "gait_echo_s": gait,
                "up_echo_s": up,
                "terminal_k_s": terminal,
            }
        except BaseException as exc:
            self._retire_after_error(exc)
            raise
        finally:
            self._busy.release()
