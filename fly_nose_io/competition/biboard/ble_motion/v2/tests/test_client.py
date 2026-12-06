import struct
import unittest
from unittest.mock import patch
from fly_nose_io.competition.biboard.ble_motion.v2 import client
from fly_nose_io.competition.biboard.ble_motion.tests.test_client import (
    Peer as BasePeer,
)


class Peer(BasePeer):
    def __init__(self, fail_walk=False):
        super().__init__()
        self.fail_walk = fail_walk

    async def read_gatt_char(self, uuid):
        if uuid == client.TRIP:
            return struct.pack("<BBBBI6H", 1, 5, 3, 0, 4500, 2626, 0, 0, 10, 50, 2626)
        if uuid == client.IMU:
            return struct.pack(
                "<BBBbIhh4H", 1, 0, 0, 0, 4500, 100, -200, 9810, 8, 1, 500
            )
        return await super().read_gatt_char(uuid)

    async def write_gatt_char(self, uuid, packet, response):
        if packet[0] not in (9, 10, 12, 13):
            return await super().write_gatt_char(uuid, packet, response)
        self.ops.append(packet[0])
        self.phase = {9: 9, 10: 9, 12: 9, 13: 6}[packet[0]]
        if self.fail_walk and packet[0] == 12:
            raise RuntimeError("ambiguous ATT write")


class ClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_sequences(self):
        for mode, ops in (
            ("soft-stand", [3, 4, 13, 2]),
            ("disconnect-at-stand", [3, 4, 13]),
            ("left", [3, 4, 13, 9, 2]),
            ("right", [3, 4, 13, 10, 2]),
            ("target-walk", [3, 4, 13, 12, 2]),
        ):
            peer = Peer()
            with patch("builtins.print"):
                await client.commission(peer, bytes(32), mode)
            self.assertEqual(peer.ops, ops)
        peer = Peer(True)
        with (
            patch("builtins.print"),
            self.assertRaisesRegex(RuntimeError, "ambiguous ATT"),
        ):
            await client.commission(peer, bytes(32), "target-walk")
        self.assertEqual(peer.ops, [3, 4, 13, 12, 2])

    async def test_frozen_trip(self):
        peer = Peer()
        core = await peer.read_gatt_char(client.TRIP)
        imu = await peer.read_gatt_char(client.IMU)
        info = client.decode_trip(core, imu)
        self.assertEqual(
            (
                info["estimated_rail_mV"],
                info["roll_deg"],
                info["qualification_samples"],
            ),
            (6999, -2.0, 500),
        )
        with self.assertRaisesRegex(ValueError, "unpaired"):
            client.decode_trip(core, imu[:4] + bytes(4) + imu[8:])
