"""In-memory BLE tests. No discovery, pairing, adapter, serial port or robot is opened."""

import asyncio
import json
import signal
import sys
import tempfile
import time
import unittest
from contextlib import ExitStack, asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from . import ble_search as ble
from . import identity


class Gatt:
    """One virtual peer, with arbitrary notification fragmentation and timing."""

    def __init__(
        self, *, gait="valid", firmware=identity.FIRMWARE, service=True, rx_write=True
    ):
        self.is_connected = True
        self.rx = SimpleNamespace(
            handle=7, properties=["write"] if rx_write else ["write-without-response"]
        )
        self.tx = SimpleNamespace(handle=10, properties=["notify"])
        chars = {identity.TX: self.tx, identity.RX: self.rx}
        profile = SimpleNamespace(get_characteristic=chars.get)
        self.services = SimpleNamespace(
            get_service=lambda key: (
                profile if key == identity.SERVICE and service else None
            )
        )
        self.gait = gait
        self.firmware = firmware
        self.writes = []
        self.scheduled = []

    async def start_notify(self, char, fn):
        self.notify = fn
        fn(char, b"Petoi Bittle X")
        fn(char, b"Bittle X\r\nB10_260527\r\n?\r\n")  # stale pre-query identity

    async def write_gatt_char(self, char, payload, response):
        if char is not self.rx or not response:
            raise AssertionError("wrong RX characteristic or no ATT write response")
        self.writes.append(payload)
        if payload == identity.QUERY:
            text = b"Bittle X\r\n" + self.firmware.encode() + b"\r\n?\r\n"
            fragments = [
                (0.001, text[:4]),
                (0.002, text[4:13]),
                (0.003, text[13:17]),
                (0.004, text[17:]),
            ]
        elif payload == ble.STAND:
            fragments = [(0.001, b"u"), (0.002, b"p\r\nk\r"), (0.003, b"\n")]
        elif payload == ble.FORWARD:
            if self.gait == "valid":
                fragments = [
                    (0.001, b"wk"),
                    (0.003, b"F\r\nw"),
                    (0.006, b"kF\r\n"),
                    (0.27, b"u"),
                    (0.272, b"p\r\nk\r"),
                    (0.274, b"\n"),
                ]
            elif self.gait == "early":
                fragments = [(0.001, b"wkF\r\nwkF\r\nup\r\nk\r\n")]
            elif self.gait == "early_up_fragment":
                fragments = [
                    (0.001, b"wkF\r\nwkF\r\n"),
                    (0.05, b"up"),
                    (0.28, b"\r\nk\r\n"),
                ]
            elif self.gait == "only_k":
                fragments = [(0.27, b"k\r\n")]
            elif self.gait == "no_terminal":
                fragments = [(0.001, b"wkF\r\nwkF\r\n"), (0.27, b"up\r\n")]
            elif self.gait == "usb_prints":
                fragments = [(0.001, b"wkF\r\nTime-based mode: \twkF for \t250 ms\r\n")]
            else:
                raise AssertionError("unknown fixture")
        else:
            raise AssertionError("out-of-contract command")
        for t, chunk in fragments:
            self.scheduled.append(
                asyncio.get_running_loop().call_later(t, self.notify, self.tx, chunk)
            )

    def cleanup(self):
        for job in self.scheduled:
            job.cancel()


class BLESearchTests(unittest.IsolatedAsyncioTestCase):
    async def ready(self, **options):
        client = Gatt(**options)
        self.addCleanup(client.cleanup)
        board = ble.GattBoard(client, asyncio.Event(), settle_s=0)
        self.assertEqual(
            await board.identify_and_stand(), (identity.MODEL, identity.FIRMWARE)
        )
        return board, client

    async def test_fragmented_positive_and_one_pulse(self):
        board, client = await self.ready()
        out = await board.forward(0, 250, dispatch_before=time.monotonic() + 0.25)
        self.assertGreaterEqual(out["up_echo_s"] - out["gait_echo_s"], 0.25)
        self.assertFalse(out["duration_echo_observed"])
        self.assertIsNone(out["physical_stop_observed"])
        with self.assertRaises(ble.LinkError):
            await board.forward(1, 250, dispatch_before=time.monotonic() + 0.25)
        self.assertFalse(await board.stop())
        self.assertEqual(
            client.writes, [identity.QUERY, ble.STAND, ble.FORWARD, ble.STAND]
        )

    async def test_ambiguous_completion_retires_stands_and_never_retries(self):
        for fault in (
            "early",
            "early_up_fragment",
            "only_k",
            "no_terminal",
            "usb_prints",
        ):
            with self.subTest(fault=fault):
                board, client = await self.ready(gait=fault)
                with self.assertRaises(ble.LinkError):
                    await board.forward(0, 250, dispatch_before=time.monotonic() + 0.25)
                self.assertTrue(board.retired)
                self.assertEqual(client.writes.count(ble.FORWARD), 1)
                self.assertEqual(client.writes[-1], ble.STAND)

    async def test_physical_bench_245ms_notification_gap_remains_unqualified(self):
        # Replay only the recorded relative timing. Schedule delivery on the loop,
        # retaining original capture times even under test-host scheduling jitter.
        board, client = await self.ready()
        write = client.write_gatt_char

        async def bench(char, data, response):
            if data != ble.FORWARD:
                return await write(char, data, response)
            client.writes.append(data)
            origin = time.monotonic()
            for offset, chunk in (
                (0.010, b"wkF\r\n"),
                (0.050, b"wkF\r\n"),
                (0.2952, b"up\r\n"),
                (0.335, b"k\r\n"),
            ):
                stamp = origin + offset

                def deliver(stamp=stamp, chunk=chunk):
                    board.input.extend((stamp, byte) for byte in chunk)
                    board.ready_event.set()

                client.scheduled.append(
                    asyncio.get_running_loop().call_later(offset, deliver)
                )

        client.write_gatt_char = bench
        with self.assertRaisesRegex(ble.LinkError, "early up"):
            await board.forward(0, 250, dispatch_before=time.monotonic() + 0.25)
        self.assertTrue(board.retired)
        self.assertFalse(await board.stop())
        self.assertEqual(
            client.writes, [identity.QUERY, ble.STAND, ble.FORWARD, ble.STAND]
        )

    async def test_wrong_identity_stale_reply_service_and_properties(self):
        for options in ({"firmware": "Wrong"}, {"service": False}, {"rx_write": False}):
            client = Gatt(**options)
            self.addCleanup(client.cleanup)
            board = ble.GattBoard(client, asyncio.Event(), settle_s=0)
            with self.assertRaises(ble.LinkError):
                await board.identify_and_stand()
            self.assertFalse(board.ready)
            self.assertNotIn(ble.STAND, client.writes)
            self.assertNotIn(ble.FORWARD, client.writes)

    async def test_expired_dispatch_stale_data_and_wrong_duration(self):
        for mode in ("expired", "stale", "duration"):
            board, client = await self.ready()
            if mode == "stale":
                board._notify(client.tx, b"k\r\n")
            with self.assertRaises(ble.LinkError):
                await board.forward(
                    0,
                    200 if mode == "duration" else 250,
                    dispatch_before=time.monotonic()
                    + (0.01 if mode == "expired" else 0.25),
                )
            self.assertNotIn(ble.FORWARD, client.writes)
            self.assertEqual(client.writes[-1], ble.STAND)

    async def test_disconnect_or_operator_stop_does_not_reconnect(self):
        for disconnect in (True, False):
            board, client = await self.ready()
            move = asyncio.create_task(
                board.forward(0, 250, dispatch_before=time.monotonic() + 0.25)
            )
            await asyncio.sleep(0.09)
            if disconnect:
                client.is_connected = False
            else:
                board.stopped.set()
            with self.assertRaises(ble.LinkError):
                await move
            self.assertEqual(client.writes.count(ble.FORWARD), 1)
            self.assertEqual(client.writes.count(ble.STAND), 1 if disconnect else 2)

    async def test_enrollment_and_same_connection_no_pairing(self):
        client = Gatt()
        client.is_connected = False
        self.addCleanup(client.cleanup)

        async def connect():
            client.is_connected = True

        async def disconnect():
            client.is_connected = False

        client.connect = connect
        client.disconnect = disconnect
        seen = []
        device = SimpleNamespace(address="only fixture")

        async def discover(enrolled, scanner, seconds, adapter):
            self.assertEqual(enrolled.names, {"Robot_BLE", "Robot_SSP"})
            self.assertEqual(adapter, "hci0")
            return device

        def factory(chosen, *, pair, timeout, disconnected_callback):
            self.assertTrue(callable(disconnected_callback))
            self.assertIs(chosen, device)
            self.assertIs(pair, False)
            seen.append(chosen)
            return client

        startup = b"BLE:\tRobot_BLE\r\nSSP:\tRobot_SSP\r\nBLE Server mode activated\r\nReady!\r\n"
        frames = [
            ("rx", startup),
            ("tx", identity.QUERY),
            ("rx", b"Bittle X\r\nB10_260527\r\n?\r\n"),
        ]
        with tempfile.TemporaryDirectory() as td, ExitStack() as stack:
            path = Path(td) / "wired.jsonl"
            path.write_text(
                "".join(
                    json.dumps({"direction": typ, "hex": p.hex()}) + "\n"
                    for typ, p in frames
                )
            )
            stack.enter_context(
                patch.dict(
                    sys.modules,
                    {
                        "bleak": SimpleNamespace(
                            BleakClient=factory, BleakScanner=object
                        )
                    },
                )
            )
            stack.enter_context(patch.object(identity, "discover", discover))
            args = SimpleNamespace(boot_log=path)
            async with ble.board_session(args, asyncio.Event()) as board:
                board.settle_s = 0
                with self.assertRaises(ble.LinkError):
                    async with ble.board_session(args, asyncio.Event()):
                        self.fail("duplicate enrollment ownership")
                await board.identify_and_stand()
                await board.forward(0, 250, dispatch_before=time.monotonic() + 0.25)
        self.assertEqual(len(seen), 1)
        self.assertFalse(client.is_connected)
        self.assertEqual(
            client.writes, [identity.QUERY, ble.STAND, ble.FORWARD, ble.STAND]
        )

    async def test_complete_online_fixture_waits_for_native_completion(self):
        from fly_nose import model as model_module

        from fly_nose_io.competition.live_search import run
        from fly_nose_io.competition.live_search.test_controller import DECOY, TARGET
        from fly_nose_io.competition.live_search.test_runner import Circuit, FakeRadio

        client = Gatt()
        self.addCleanup(client.cleanup)

        @asynccontextmanager
        async def session(args, stopped):
            robot = ble.GattBoard(client, stopped, settle_s=0)
            try:
                yield robot
            finally:
                await robot.stop()

        loop = asyncio.get_running_loop()
        handlers = {}
        radio = FakeRadio(True, "live", lambda: handlers[signal.SIGINT]())
        with tempfile.TemporaryDirectory() as td, ExitStack() as stack:
            output = Path(td) / "fixture"
            args = SimpleNamespace(
                target=TARGET,
                decoy=DECOY,
                listen_ms=2000,
                output=output,
                max_commands=1,
                supervised_clear_lane=True,
                receiver_travels_with_robot=True,
            )
            stack.enter_context(
                patch.object(
                    loop,
                    "add_signal_handler",
                    side_effect=lambda s, f: handlers.update({s: f}),
                )
            )
            stack.enter_context(
                patch.object(loop, "remove_signal_handler", return_value=True)
            )
            stack.enter_context(patch.object(run, "capture", radio))
            stack.enter_context(
                patch.object(model_module, "FlyNose", return_value=Circuit(0))
            )
            stack.enter_context(
                patch.object(model_module, "load_variant", return_value=object())
            )
            await asyncio.wait_for(run.trial(args, board_session=session), 5)
            journal = [
                json.loads(line)
                for line in (output / "trial.jsonl").read_text().splitlines()
            ]
        self.assertEqual(
            client.writes, [identity.QUERY, ble.STAND, ble.FORWARD, ble.STAND]
        )
        self.assertEqual(journal[-1]["confirmed_native_completions"], 1)
        self.assertIsNone(journal[-1]["arrival"])
        replies = [e["reply"] for e in journal if e["event"] == "native_timed_reply"]
        self.assertEqual(replies[0]["receipt"], "stock_gatt_skill_notifications")
