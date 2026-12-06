"""Supervised one-pulse Bittle X trial over stock GATT. Phone homing is unverified.

Use the live_search environment with bleak==3.1.0 and dbus-fast; invoke this module
with --help. The enrolled receiver must move with the dog. Supervise the battery
switch locally. A dropped GATT connection cannot deliver a stop and never reconnects.

Firmware source: https://github.com/PetoiCamp/OpenCatEsp32-Quadruped-Robot/tree/85f9eb78e81f24a8c19aa9ae1d4b5a34552b629b/src
skill.h (lookUp broadcasts skill names);
src/reaction.h lines 1468–1476 and 1550–1558 (queued up and deferred terminal k);
src/tools.h (PTH prints only to Serial); src/io.h (CRLF and ten-byte BLE fragments).
The BLE receipt requires ordered wkF, wkF, a delayed up and terminal k.
The 250 ms minimum between received gait and up is a conservative local criterion.
A supervised physical bench pulse cycled the feet, then stood still. Its 245.2 ms
inter-notification gap and the terminal k after a separate stand leave that
native receipt unconfirmed. Radio jitter can shorten a received interval.
It reports observed notifications under an exclusive single-writer assumption.
There is no transmitted duration echo on GATT, transaction ID or position feedback.
The source queues a gait and a stand. Earlier physical cessation upon an override,
including on radio loss, has not been established on this board.
"""

import argparse
import asyncio
import fcntl
import logging
import math
import re
import sys
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path

from fly_nose_io.competition.untethered import identity
from fly_nose_io.replay import canonical

STAND = b"kup\n"
FORWARD = b"kwkF 250\n"


class LinkError(RuntimeError):
    """Sanitized transport diagnostics, without nearby device identities."""


async def _gatt(operation, timeout, description):
    try:
        return await asyncio.wait_for(operation, timeout)
    except (identity.ProbeError, LinkError):
        raise
    except Exception as exc:  # noqa: BLE001 -- sanitize network backend errors at boundary
        # BlueZ/Bleak errors may contain unrelated device names or addresses.
        raise LinkError(f"{description} failed ({type(exc).__name__})") from None


class GattBoard:
    """An already-connected enrolled GATT client used by a single event loop."""

    def __init__(self, client, stopped, *, settle_s=3.0):
        self.client = client
        self.stopped = stopped
        self.settle_s = settle_s
        self.rx = None
        self.tx = None
        self.identified = False
        self.ready = False
        self.busy = False
        self.used = False
        self.retired = False
        self.stop_sent = False
        self.input = deque()
        self.ready_event = asyncio.Event()
        self.write_lock = asyncio.Lock()
        self.listening = False
        self.overflow = False
        self.expires = math.inf

    def _guard(self):
        if (
            self.retired
            or self.stopped.is_set()
            or not self.client.is_connected
            or self.overflow
            or time.monotonic() >= self.expires
        ):
            raise LinkError("session stopped, disconnected, overflowed or expired")

    def _notify(self, characteristic, chunk):
        if not self.listening:
            return
        if (
            characteristic.handle != self.tx.handle
            or len(self.input) + len(chunk) > 512
        ):
            self.overflow = True
        else:
            arrived = time.monotonic()
            self.input.extend((arrived, byte) for byte in chunk)
        self.ready_event.set()

    async def _byte(self, deadline):
        while True:
            self._guard()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise LinkError("missing or delayed GATT notification")
            if self.input:
                return self.input.popleft()
            self.ready_event.clear()
            try:
                await asyncio.wait_for(self.ready_event.wait(), min(remaining, 0.025))
            except TimeoutError:
                pass

    async def _quiet(self, duration, *, allow_identity_terminator=False):
        end = time.monotonic() + duration
        while True:
            self._guard()
            while self.input:
                _, byte = self.input.popleft()
                if not allow_identity_terminator or byte not in (10, 13):
                    raise LinkError("unexpected data between GATT commands")
            if time.monotonic() >= end:
                return
            await asyncio.sleep(min(0.01, max(0, end - time.monotonic())))

    async def _send(self, payload, *, dispatch_before=None):
        if payload not in (identity.QUERY, STAND, FORWARD):
            raise LinkError("unsupported command")
        async with self.write_lock:
            self._guard()
            now = time.monotonic()
            if dispatch_before is not None and now >= dispatch_before:
                raise LinkError("expired unsent gait")
            if self.input:
                raise LinkError("unclean response boundary")
            # All commands fit in one ATT write, even with a 23-byte MTU.
            await _gatt(
                self.client.write_gatt_char(self.rx, payload, response=True),
                0.30,
                "GATT command write",
            )
            self._guard()
            return now

    async def _expect(self, want, deadline, *, optional_gyro=False):
        line = bytearray()
        first = None
        while True:
            arrived, byte = await self._byte(deadline)
            if first is None:
                first = arrived
            if byte == 10:
                value = bytes(line).removesuffix(b"\r")
                if optional_gyro and value == b"G":
                    optional_gyro = False
                    line.clear()
                    first = None
                    continue
                if value != want:
                    raise LinkError("unexpected GATT response in command exchange")
                return first, arrived
            line.append(byte)
            if len(line) > 64:
                raise LinkError("unterminated GATT response")

    async def identify_and_stand(self):
        if self.busy or self.identified or self.retired:
            raise LinkError("fresh session required")
        self.busy = True
        try:
            self._guard()
            service = self.client.services.get_service(identity.SERVICE)
            self.rx = service.get_characteristic(identity.RX) if service else None
            self.tx = service.get_characteristic(identity.TX) if service else None
            if (
                not self.rx
                or not self.tx
                or "write" not in self.rx.properties
                or "notify" not in self.tx.properties
            ):
                raise LinkError(
                    "enrolled peer lacks required UART write and notification characteristics"
                )
            await _gatt(
                self.client.start_notify(self.tx, self._notify), 2.0, "GATT subscribe"
            )
            # Stock firmware waits 1.5 s, greets, selects rest, and sends p on connect.
            await self._quiet(self.settle_s)
            self.listening = True
            await self._quiet(0.05)
            sent = await self._send(identity.QUERY)
            raw = bytearray()
            while len(raw) < 160:
                _, byte = await self._byte(sent + 2.0)
                raw.append(byte)
                if byte == ord("?"):
                    break
            if not identity.identity_reply(raw) or not re.fullmatch(
                rb"(?:[Gp][\r\n]*)*Bittle X[\r\n]*B10_260527[\r\n]*\?", raw
            ):
                raise LinkError(
                    "fresh identity query did not match the enrolled model and firmware"
                )
            self.identified = True
            await self._quiet(0.05, allow_identity_terminator=True)
            sent = await self._send(STAND)
            await self._expect(b"up", sent + 1.0, optional_gyro=True)
            await self._expect(b"k", sent + 1.5)
            await self._quiet(0.05)
            self.ready = True
            self.expires = time.monotonic() + 10.0
            return (identity.MODEL, identity.FIRMWARE)
        except BaseException:
            await self.stop()
            raise
        finally:
            self.busy = False

    async def forward(self, seq, duration_ms, *, dispatch_before):
        # One pulse per connection and no queued retries or turns.
        if self.busy:
            await self.stop()
            raise LinkError("overlapping transaction")
        self.busy = True
        try:
            self._guard()
            if (
                not self.ready
                or self.used
                or type(seq) is not int
                or not 0 <= seq <= 0xFFFFFFFF
                or type(duration_ms) is not int
                or duration_ms != 250
                or type(dispatch_before) not in (int, float)
                or not math.isfinite(dispatch_before)
            ):
                raise LinkError("forward request outside the one-pulse contract")
            self.used = True
            await self._quiet(0.05)
            if time.monotonic() + 1.25 >= self.expires:
                raise LinkError("insufficient trial time for bounded completion")
            start = await self._send(FORWARD, dispatch_before=dispatch_before)
            await self._expect(b"wkF", start + 0.35, optional_gyro=True)
            _, gait = await self._expect(b"wkF", start + 0.40)
            up, _ = await self._expect(b"up", gait + 0.45)
            if up - gait < duration_ms / 1000:
                raise LinkError("early up cannot confirm a timed forward")
            _, terminal = await self._expect(b"k", min(up + 0.35, start + 1.15))
            await self._quiet(0.05)
            return {
                "seq": seq,
                "duration_ms": duration_ms,
                "sent_s": start,
                "gait_echo_s": gait,
                "up_echo_s": up,
                "terminal_k_s": terminal,
                "receipt": "stock_gatt_skill_notifications",
                "duration_echo_observed": False,
                "physical_stop_observed": None,
            }
        except BaseException:
            await self.stop()
            raise
        finally:
            self.busy = False

    async def stop(self):
        self.retired = True
        self.ready = False
        self.ready_event.set()
        if not self.identified or self.stop_sent:
            return False
        self.stop_sent = True
        if not self.client.is_connected:
            raise LinkError(
                "link lost; stand delivery unknown; operator physical stop required"
            )
        try:
            async with asyncio.timeout(0.65):
                async with self.write_lock:
                    await self.client.write_gatt_char(self.rx, STAND, response=True)
        except Exception as exc:
            raise LinkError(
                "stand delivery unconfirmed; operator physical stop required"
            ) from exc
        return True


@asynccontextmanager
async def board_session(args, stopped):
    from bleak import BleakClient, BleakScanner

    # An advisory lock prevents a second copy of this runner from sharing the
    # same enrollment transcript. External controllers must still be absent.
    with args.boot_log.open("rb") as ownership:
        try:
            fcntl.flock(ownership, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise LinkError("another local trial owns this enrollment") from None
        enrolled = identity.enroll(args.boot_log)
        device = await _gatt(
            identity.discover(enrolled, BleakScanner, 6.0, "hci0"),
            10.0,
            "enrolled robot discovery",
        )
        if device is None or stopped.is_set():
            raise LinkError(
                "enrolled robot absent or operator stopped before connection"
            )
        # Pass the exact freshly discovered BLEDevice; do not rediscover by cached address.
        client = BleakClient(
            device,
            pair=False,
            timeout=8.0,
            disconnected_callback=lambda _: stopped.set(),
        )
        try:
            await _gatt(client.connect(), 9.0, "GATT connection")
            board = GattBoard(client, stopped)
            try:
                yield board
            finally:
                await board.stop()
        finally:
            if client.is_connected:
                await _gatt(client.disconnect(), 3.0, "GATT disconnect")


board_session.transport_name = "stock_ble_gatt"


def main():
    from fly_nose_io.competition.live_search.run import trial

    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--target", type=canonical, required=True)
    parser.add_argument("--decoy", type=canonical, required=True)
    parser.add_argument(
        "--boot-log",
        type=Path,
        required=True,
        help="private enrolled USB identity transcript",
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--listen-ms",
        type=int,
        default=5000,
        choices=range(2000, 60001),
        metavar="2000..60000",
    )
    parser.add_argument("--supervised-clear-lane", action="store_true", required=True)
    parser.add_argument(
        "--receiver-travels-with-robot", action="store_true", required=True
    )
    args = parser.parse_args()
    args.max_commands = 1
    logging.disable(logging.CRITICAL)
    try:
        asyncio.run(trial(args, board_session=board_session))
    except (LinkError, identity.ProbeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
