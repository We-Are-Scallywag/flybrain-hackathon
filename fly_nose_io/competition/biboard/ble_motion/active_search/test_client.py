"""Exercise the opt-in client through its GATT adapter with an in-memory receiver."""
import contextlib
import io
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
    async def run_client(self, receiver, clear=True, demo=False, cue=None):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(search.radio, "read_status", AsyncMock(return_value={"state": "idle"})))
            stack.enter_context(patch.object(search.radio, "read_power", AsyncMock(return_value={})))
            stack.enter_context(patch.object(search.radio, "signed_write", receiver.write))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            return await search.commission(receiver, bytes(32), confirmed_clear=clear, demo=demo, cue=cue)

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
        self.assertEqual(receiver.search_reads, [("rest", 6), ("done", 14)])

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
