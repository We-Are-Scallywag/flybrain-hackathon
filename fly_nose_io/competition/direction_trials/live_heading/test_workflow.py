"""Drive the actual interactive capture orchestration over four fresh simulated GATT connections."""

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from . import probe
from .test_probe import POWER, sample


class OperatorWorkflow(unittest.IsolatedAsyncioTestCase):
    async def test_collect_four_boots_save_then_replay_no_hardware(self):
        order = iter(probe.ORDERS[2])
        origin = [1.0, 1.0, 0.12, -37.0]
        measurements = [origin]
        for station in probe.ORDERS[2]:
            measurements.extend([probe.position(origin, station)] * 2)
        measurements.append(origin)
        now = 0
        links = []

        class MockLink:
            def __init__(self, device, timeout):
                self.station = next(order)
                self.is_connected = True
                self.state = "idle"
                self.at = 0
                self.writes = []

            async def __aenter__(self):
                links.append(self)
                return self

            async def __aexit__(self, *exc):
                self.is_connected = False

        async def sleep(seconds):
            nonlocal now
            now += round(seconds * 1e9)

        async def status(link):
            nonlocal now
            if link.state != "running":
                return {"state": link.state}
            link.at += 1500
            now += 1_500_000_000
            return sample(link.at, -58 if link.station == 2 else -76, None)

        async def write(link, key, opcode):
            link.writes.append(opcode)
            link.state = {1: "running", 2: "stopped"}[opcode]

        with tempfile.TemporaryDirectory() as temp:
            opts = SimpleNamespace(
                trial_no=3,
                out=Path(temp) / "run",
                key=Path(temp) / "key",
                address="test-device",
                target="12345678-1234-1234-1234-123456789abc",
                decoy="87654321-1234-1234-1234-123456789abc",
            )
            opts.key.write_bytes(b"x" * 32)
            opts.key.chmod(0o600)
            enroll = AsyncMock()
            with (
                patch.dict(
                    sys.modules, {"bleak": SimpleNamespace(BleakClient=MockLink)}
                ),
                patch.object(probe.control, "discover", AsyncMock()),
                patch.object(probe.control, "read_status", status),
                patch.object(
                    probe.control, "read_power", AsyncMock(return_value=POWER)
                ),
                patch.object(probe.control, "signed_write", write),
                patch.object(probe, "configure", enroll),
                patch.object(probe, "operator_pose", side_effect=measurements),
                patch.object(probe.asyncio, "sleep", sleep),
                patch.object(probe.time, "monotonic_ns", lambda: now),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                result = await probe.live(opts)
            records = probe.load_rows(opts.out / "capture.jsonl")
            self.assertEqual(result, probe.assess(records))
            self.assertEqual(result["body_relative"], "back")
            self.assertEqual([link.writes for link in links], [[1, 2]] * 4)
            self.assertEqual(enroll.await_count, 4)
            self.assertEqual(
                [r["station"] for r in records if r["event"] == "placed"],
                list(probe.ORDERS[2]),
            )
            raw = (opts.out / "capture.jsonl").read_text()
            self.assertNotIn(opts.address, raw)
            self.assertNotIn(opts.target, raw)
            self.assertNotIn(opts.decoy, raw)


if __name__ == "__main__":
    unittest.main()
