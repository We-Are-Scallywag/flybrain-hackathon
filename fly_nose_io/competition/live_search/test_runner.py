"""Entirely in-process orchestration tests. All radios and serial bytes are fixtures."""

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

from . import run, transport
from .test_controller import DECOY, TARGET
from .test_transport import READY, Port, floor_exchange, forward_fixture


class BoardPort(Port):
    """A pyserial-shaped endpoint with the tested Bittle boot and synthetic gait replies."""

    def __init__(self):
        super().__init__()
        self.responses[b"?\n"] = [(0.051, bytes.fromhex(READY[-1]["hex"]))]
        self.responses[b"kup\n"] = floor_exchange(b"kup\n")
        self.responses[b"kwkF 250\n"] = forward_fixture()
        self.enqueue([(10.950, bytes.fromhex(READY[0]["hex"]))])
        self.gait_written = False
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.closed = True

    def write(self, data):
        self.gait_written |= data.startswith(b"kwkF")
        return super().write(data)

    def read(self, size):
        previous = self.t
        record = super().read(size)
        # Pace the gait response; up and final k arrive after nominal pulse expiry.
        if self.gait_written and self.t > previous:
            time.sleep(self.t - previous)
        return record


class Circuit:
    """Only neural scores are scripted here. Test_controller exercises the real circuit."""

    def __init__(self, delay):
        self.pattern = None
        self.delay = delay

    def sniff(self, adverts):
        if self.pattern and self.delay:
            time.sleep(self.delay)
            self.delay = 0.0
        return SimpleNamespace(
            kc_active=SimpleNamespace(any=lambda: True),
            approach=1.0 if adverts[0].tokens == ("uuid:" + TARGET,) else 0.04,
        )

    def learn(self, _):
        self.pattern = SimpleNamespace(any=lambda: True)


class FakeRadio:
    def __init__(self, preflight, mode, operator_stop):
        self.preflight = preflight
        self.mode = mode
        self.operator_stop = operator_stop
        self.calls = 0

    async def __call__(self, adapter, ids, duration, out, sudo_filter, *, on_row):
        self.calls += 1

        def emit(row):
            out.write(json.dumps(row) + "\n")
            on_row(row)

        def tick(t):
            emit({"type": "tick", "timestamp_ms": t})

        def packet(t, service):
            emit(
                {
                    "type": "packet",
                    "timestamp_ms": t,
                    "session_id": service,
                    "rssi_dbm": -60 if service == ids[0] else -40,
                }
            )

        tick(0)
        if self.calls == 1:
            if self.mode == "malformed":
                tick(1601)
                return
            for t in range(100, duration + 1, 100):
                if self.preflight:
                    packet(t - 20, ids[0])
                packet(t - 10, ids[1])
                tick(t)
            return

        # Physical production is represented by delivery delays measured on the trial clock.
        # An immediate batch with future timestamps exercises the backlog guard separately.
        began = time.monotonic()
        t = 0
        while t < duration:
            t += 100
            if self.mode != "burst":
                await asyncio.sleep(max(0, began + t / 1000 - time.monotonic()))
            if (self.mode, t) in (("stop", 900), ("stop_inflight", 1100)):
                self.operator_stop()
            if self.mode != "loss" or t <= 500:
                packet(t - 20, ids[0])
            packet(t - 10, ids[1])
            tick(t)
            if self.mode == "burst" and t >= 1500:
                break
        # Keep the test producer alive after its last radio message until canceled.
        await asyncio.Event().wait()


class RunnerTests(unittest.IsolatedAsyncioTestCase):
    async def exercise(
        self,
        *,
        preflight=True,
        mode="live",
        delay=0.0,
        max_commands=1,
        expect_error=None,
        board_session=None,
    ):
        from fly_nose import model as model_module

        loop = asyncio.get_running_loop()
        loop.slow_callback_duration = (
            1.0  # one case deliberately stalls inference for 320 ms
        )
        signal_handlers = {}
        port = BoardPort()
        opens = []
        capture = FakeRadio(preflight, mode, lambda: signal_handlers[signal.SIGINT]())

        def serial(**kwargs):
            self.assertIsNone(kwargs["port"])
            self.assertIs(kwargs["exclusive"], True)
            opens.append(kwargs)
            return port

        class FixtureGuard(transport.GuardedBittle):
            def __init__(self, port, **options):
                super().__init__(port, clock=lambda: port.t, **options)

            def forward(self, seq, duration, *, dispatch_before=None):
                # The guard checks deadlines in its own monotonic epoch. Accelerate
                # its 20 s boot listen only; preserve the real dispatch time remaining.
                remaining = dispatch_before - time.monotonic()
                return super().forward(
                    seq, duration, dispatch_before=self.clock() + remaining
                )

        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            output = Path(directory) / "unit-fixture"
            args = SimpleNamespace(
                target=TARGET,
                decoy=DECOY,
                output=output,
                listen_ms=2000,
                max_commands=max_commands,
                port="in-memory-only",
                supervised_clear_lane=True,
                receiver_travels_with_robot=True,
            )
            stack.enter_context(
                patch.object(
                    loop,
                    "add_signal_handler",
                    side_effect=lambda k, f: signal_handlers.update({k: f}),
                )
            )
            stack.enter_context(
                patch.object(loop, "remove_signal_handler", return_value=True)
            )
            stack.enter_context(
                patch.dict(sys.modules, {"serial": None if board_session else SimpleNamespace(Serial=serial)})
            )
            stack.enter_context(patch.object(run, "capture", capture))
            stack.enter_context(patch.object(transport, "GuardedBittle", FixtureGuard))
            stack.enter_context(
                patch.object(model_module, "load_variant", return_value=object())
            )
            stack.enter_context(
                patch.object(model_module, "FlyNose", return_value=Circuit(delay))
            )
            kwargs = {"board_session": board_session} if board_session else {}
            if expect_error is None:
                await asyncio.wait_for(run.trial(args, **kwargs), timeout=5)
            else:
                with self.assertRaises(expect_error):
                    await asyncio.wait_for(run.trial(args, **kwargs), timeout=5)
            journal = [
                json.loads(line)
                for line in (output / "trial.jsonl").read_text().splitlines()
            ]
        self.assertEqual(sum(r["event"] == "end" for r in journal), 1)
        self.assertIsNone(journal[-1]["arrival"])
        self.assertFalse(
            any(r.get("success") is True or r.get("arrival") is True for r in journal)
        )
        if opens:
            self.assertTrue(port.closed)
        return journal, port, opens

    async def test_no_teachable_target_never_opens_serial(self):
        rows, port, opens = await self.exercise(preflight=False)
        self.assertFalse(opens)
        self.assertFalse(port.writes)
        self.assertEqual(rows[0]["transport"], "usb_serial")
        self.assertEqual(rows[-1]["reason"], "no_recent_teachable_target")
        self.assertEqual(rows[-1]["accepted_motion_commands"], 0)

    async def test_positive_inflight_native_stop_not_duplicated(self):
        rows, port, _ = await self.exercise()
        self.assertEqual(port.writes.count(b"kwkF 250\n"), 1)
        self.assertEqual(port.writes[-1], b"kup\n")
        events = [r["event"] for r in rows]
        self.assertLess(events.index("board_ready"), events.index("dispatch"))
        self.assertEqual(events.count("dispatch"), 1)
        self.assertEqual(events.count("native_timed_reply"), 1)
        self.assertEqual(rows[-1]["confirmed_native_completions"], 1)
        self.assertEqual(rows[-1]["reason"], "command_budget")
        outcomes = [r["controller"] for r in rows if r["event"] == "decision"]
        self.assertEqual(outcomes[0]["reason"], "taught")
        sent = next(
            d for d in outcomes if (d.get("action") or {}).get("action") == "forward"
        )
        self.assertEqual((sent["selected"], sent["strongest"]), ("target", "decoy"))

    async def test_empty_live_target_stops_before_any_motion(self):
        rows, port, _ = await self.exercise(mode="loss")
        self.assertEqual(rows[-1]["reason"], "target_missing")
        self.assertFalse(any(w.startswith(b"kwkF") for w in port.writes))

    async def test_operator_interrupt_has_no_delayed_motion(self):
        rows, port, _ = await self.exercise(mode="stop")
        self.assertEqual(rows[-1]["reason"], "operator_stop")
        self.assertFalse(any(w.startswith(b"kwkF") for w in port.writes))

    async def test_stale_inference_never_reaches_serial(self):
        rows, port, _ = await self.exercise(delay=0.32)
        self.assertEqual(rows[-1]["reason"], "stale_dispatch")
        self.assertFalse(any(w.startswith(b"kwkF") for w in port.writes))

    async def test_timestamp_burst_cannot_promote_backlogged_rows(self):
        rows, port, _ = await self.exercise(mode="burst")
        self.assertTrue(
            rows[-1]["reason"]
            in ("window_clock_fault", "window_stream_stale", "stale_dispatch")
        )
        self.assertFalse(any(w.startswith(b"kwkF") for w in port.writes))

    async def test_two_pulses_require_separate_native_completions(self):
        rows, port, _ = await self.exercise(max_commands=2)
        self.assertEqual(port.writes.count(b"kwkF 250\n"), 2)
        events = [
            r["event"] for r in rows if r["event"] in ("dispatch", "native_timed_reply")
        ]
        self.assertEqual(events, ["dispatch", "native_timed_reply"] * 2)
        dispatched = [r["action"]["seq"] for r in rows if r["event"] == "dispatch"]
        self.assertLess(dispatched[0], dispatched[1])
        self.assertEqual(rows[-1]["confirmed_native_completions"], 2)

    async def test_operator_stop_interrupts_inflight_board(self):
        rows, port, _ = await self.exercise(mode="stop_inflight", max_commands=3)
        self.assertEqual(rows[-1]["reason"], "operator_stop")
        self.assertEqual(port.writes[-2:], [b"kwkF 250\n", b"kup\n"])
        self.assertEqual(rows[-1]["confirmed_native_completions"], 0)
        self.assertTrue(
            any(r["event"] == "pending_transaction_at_cutoff" for r in rows)
        )

    async def test_malformed_preflight_keeps_terminal_no_motion_record(self):
        rows, port, opens = await self.exercise(
            mode="malformed", expect_error=ValueError
        )
        self.assertFalse(opens)
        self.assertFalse(port.writes)
        self.assertEqual(rows[-1]["reason"], "preflight_error")

    async def test_injected_async_transport_session(self):
        for fault in (None, "identify", "receipt"):
            with self.subTest(fault=fault):
                events = []

                @asynccontextmanager
                async def session(args, stopped):
                    case = self
                    class Board:
                        async def identify_and_stand(self):
                            events.append("identify")
                            if fault == "identify":
                                raise ValueError("fixture identification fault")
                            return ["Bittle X", "B10_260527"]

                        async def forward(self, seq, duration, *, dispatch_before):
                            events.append("forward")
                            case.assertFalse(stopped.is_set())
                            case.assertLess(time.monotonic(), dispatch_before)
                            case.assertEqual(duration, 250)
                            return {"seq": seq + int(fault == "receipt"), "duration_ms": duration,
                                    "terminal_k_s": time.monotonic()}

                        async def stop(self):
                            case.assertTrue(stopped.is_set())
                            events.append("stop")

                    try:
                        yield Board()
                    finally:
                        events.append("close")

                rows, _, opens = await self.exercise(
                    board_session=session, expect_error=ValueError if fault else None
                )
                self.assertFalse(opens)
                self.assertEqual(rows[0]["transport"], "session")
                self.assertEqual(events, ["identify"] + ([] if fault == "identify" else ["forward"])
                                 + ["stop", "close"])
                if fault == "identify":
                    self.assertEqual(rows[-1]["reason"], "serial_setup_error")
                else:
                    self.assertEqual(rows[-1]["confirmed_native_completions"], int(fault is None))
                    self.assertEqual(rows[-1]["reason"], "live_acquisition_or_transport_error"
                                     if fault else "command_budget")
