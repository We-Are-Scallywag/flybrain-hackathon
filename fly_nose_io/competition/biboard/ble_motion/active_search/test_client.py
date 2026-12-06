"""Exercise the opt-in client through its GATT adapter with an in-memory receiver."""
import contextlib
import io
import json
import struct
import unittest
from unittest.mock import AsyncMock, patch

from . import client as search


class Receiver:
    is_connected = True

    def __init__(self, fault=False, search_page=True):
        self.phase = "off"
        self.ops = []
        self.fault = fault
        self.search_page = search_page
        self.search_reads = []

    async def read_gatt_char(self, uuid):
        if uuid == search.radio.STATUS:
            why = "power" if self.phase == "fault" else "none"
            return struct.pack("<4BI2H2B3H", 1, 7, search.PHASE.index(self.phase),
                               search.OUTCOME.index(why), 4500, 9, 7, 2, 2, 3, 0, 0)
        if uuid == search.SEARCH:
            self.search_reads.append((self.phase, self.ops[-1]))
            if not self.search_page:
                raise RuntimeError("characteristic unavailable")
            step = search.STEPS.index("done" if self.phase == "done" else "idle")
            return struct.pack("<9B4h", 1, step, 1, 1, 0, 6, 7, 8, 9, -130, -135, 4, -7)
        if uuid in (search.TRIP, search.IMU):
            return bytes([1]) + bytes(19)
        raise ValueError(uuid)

    async def write(self, client, key, op):
        self.ops.append(op)
        if op == 6:
            return
        self.phase = {3: "rest", 4: "qualified", 15: "qualified", 13: "ready", 14: "fault" if self.fault else "done", 2: "off"}[op]


class ClientTest(unittest.IsolatedAsyncioTestCase):
    async def run_client(self, receiver, clear=True, demo=False, cue=None, bench=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(search.radio, "read_status", AsyncMock(return_value={"state": "idle"})))
            stack.enter_context(patch.object(search.radio, "read_power", AsyncMock(return_value={})))
            stack.enter_context(patch.object(search.radio, "signed_write", receiver.write))
            self.output = stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            return await search.commission(receiver, bytes(32), confirmed_clear=clear, demo=demo,
                                           cue=cue, supported_bench=bench)

    def rows(self):
        return [json.loads(line) for line in self.output.getvalue().splitlines()]

    async def test_consent_precedes_all_commands(self):
        receiver = Receiver()
        with self.assertRaises(PermissionError):
            await self.run_client(receiver, clear=False)
        self.assertEqual(receiver.ops, [])

    async def test_report_and_stop(self):
        receiver = Receiver()
        result = await self.run_client(receiver)
        self.assertEqual(receiver.ops, [3, 6, 4, 6, 13, 6, 14, 2])
        self.assertEqual(result["last_target_dBm"], [-65.0, -67.5])
        self.assertEqual(result["last_difference_dB"], [2.0, -3.5])
        self.assertEqual(result["reason"], "ambiguous")
        self.assertEqual(receiver.search_reads, [("rest", 6), ("done", 14), ("off", 2)])
        self.assertEqual(self.rows()[0]["setup"], "attended_clear_open_floor")
        self.assertNotIn("completed_forward_frames", self.rows()[-1]["final_search"])

    async def test_demo_prepares_sensing_before_stand(self):
        receiver = Receiver()
        await self.run_client(receiver, demo=True)
        self.assertEqual(receiver.ops, [3, 6, 15, 6, 13, 6, 14, 2])

    async def test_expired_cue_stops_before_search(self):
        receiver = Receiver()
        async def timeout(keep_ready):
            await keep_ready()
            raise TimeoutError
        with self.assertRaises(TimeoutError):
            await self.run_client(receiver, demo=True, cue=timeout)
        self.assertNotIn(14, receiver.ops)
        self.assertEqual(receiver.ops[-1], 2)

    async def test_unknown_profile_stops_before_posture(self):
        receiver = Receiver(search_page=False)
        with self.assertRaisesRegex(RuntimeError, "unavailable"):
            await self.run_client(receiver)
        self.assertEqual(receiver.ops, [3, 6, 2])

    async def test_runtime_trip_stops(self):
        receiver = Receiver(fault=True)
        with self.assertRaisesRegex(RuntimeError, "power"):
            await self.run_client(receiver)
        self.assertEqual(receiver.ops, [3, 6, 4, 6, 13, 6, 14, 2])

    async def test_v2_near_and_supported_bench(self):
        class WalkReceiver(Receiver):
            async def read_gatt_char(self, uuid):
                base = await super().read_gatt_char(uuid)
                if uuid != search.SEARCH:
                    return base
                return bytes([2, base[1], 7]) + base[3:] + struct.pack("<H", 300)
        result = await self.run_client(WalkReceiver(), clear=False, demo=True, bench=True)
        self.assertEqual(result["reason"], "near")
        self.assertEqual(result["completed_forward_frames"], 300)
        self.assertEqual(self.rows()[0]["setup"], "supported_bench")
        self.assertEqual(self.rows()[-1]["final_search"]["completed_forward_frames"], 300)

    async def test_heartbeat_race_records_fault_when_final_page_is_unavailable(self):
        class RacingReceiver(Receiver):
            async def write(self, client, key, op):
                if op == 6 and self.phase == "pulse":
                    self.phase = "fault"
                    raise RuntimeError("ATT heartbeat refused")
                await super().write(client, key, op)
                if op == 14:
                    self.phase = "pulse"
            async def read_gatt_char(self, uuid):
                if uuid == search.SEARCH and self.phase == "off":
                    raise RuntimeError("no final page")
                return await super().read_gatt_char(uuid)
        receiver = RacingReceiver()
        with self.assertRaisesRegex(RuntimeError, "heartbeat refused.*power"):
            await self.run_client(receiver)
        rows = self.rows()
        fault = next(row for row in rows if row.get("phase") == "fault")
        self.assertEqual(fault["issued_moves"], 1)
        self.assertEqual(rows[-1]["after_stop"]["state"], "idle")
        self.assertEqual(rows[-1]["final_search_error"], "no final page")

    def test_cli_setup_choice(self):
        args = ["--address", "address", "--key", "key"]
        with contextlib.redirect_stderr(io.StringIO()):
            for extra in ([], ["--supported-bench"],
                          ["--demo", "--attended-clear-open-floor", "--supported-bench"]):
                with self.assertRaises(SystemExit):
                    search.parse_args(args + extra)
        self.assertTrue(search.parse_args(args + ["--demo", "--supported-bench"]).supported_bench)

    def test_version_length_reason(self):
        for page in (b"", bytes([1]) + bytes(18), bytes([2]) + bytes(16),
                     bytes([2]) + bytes(19), bytes([3]) + bytes(18), bytes([3]) + bytes(20),
                     bytes([1, 0, 7]) + bytes(14), bytes([2, 0, 8]) + bytes(16)):
            with self.subTest(page=page), self.assertRaises(ValueError):
                search.decode_search(page)

    def test_v3_entry_writes_and_forward_frames(self):
        v2 = struct.pack("<9B4hH", 2, 2, 0, 1, 0, 3, 4, 2, 2, -140, -144, -2, 4, 381)
        earlier = search.decode_search(v2)
        self.assertNotIn("entry_joint_writes", earlier)
        self.assertEqual(earlier["completed_forward_frames"], 381)
        for writes in (0, 1, 254, 255):
            with self.subTest(writes=writes):
                page = bytes([3]) + v2[1:] + bytes([writes])
                self.assertEqual(search.decode_search(page), dict(earlier, entry_joint_writes=writes))
