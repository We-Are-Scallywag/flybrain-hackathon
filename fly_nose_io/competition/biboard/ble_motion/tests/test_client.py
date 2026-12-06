import struct
import unittest
from unittest.mock import patch

from fly_nose_io.competition.biboard.ble_motion import client


class Peer:
    def __init__(self):
        self.is_connected = True
        self.ops = []
        self.phase = 0
        self.fail_opcode = None

    async def disconnect(self):
        self.is_connected = False

    async def read_gatt_char(self, uuid):
        self.assert_connected()
        if uuid == client.radio.STATUS:
            if self.phase == 0:
                return bytes([1, 0] + [0] * 18)
            e = (4500, 15, 10, 2, 2, 3, 8800, 300) if self.phase == 9 else (0,)*8
            return bytes([1, 7, self.phase, 7 if self.phase == 9 else 0]) + struct.pack("<IHHBBHHH", *e)
        if uuid == client.radio.POWER:
            return struct.pack("<BBHII", 1, 5, 7500, 0, 0)
        if uuid == client.radio.CHALLENGE:
            return bytes(16)
        raise AssertionError(uuid)

    def assert_connected(self):
        if not self.is_connected:
            raise AssertionError("operation on closed connection")

    async def write_gatt_char(self, char, packet, response):
        self.assert_connected()
        if not response or char != client.radio.COMMAND:
            raise AssertionError("expected confirmed command")
        op = packet[0]
        self.ops.append(op)
        self.phase = {2:0,3:2,4:4,5:6,7:9,11:9}[op]
        if op == self.fail_opcode:
            raise RuntimeError("ambiguous acknowledgement")


class ClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_terminal_reads(self):
        for mode, tail in (("stand-only",[2]), ("disconnect-at-stand",[]), ("target-forward",[11,2])):
            peer = Peer()
            with patch("builtins.print"):
                await client.commission(peer, bytes(32), mode)
            self.assertEqual(peer.ops, [3,4,5,*tail])

    async def test_uncertain_motion_is_never_retried(self):
        peer = Peer()
        peer.fail_opcode = 7
        with self.assertRaisesRegex(RuntimeError, "ambiguous"), patch("builtins.print"):
            await client.commission(peer, bytes(32), "forward")
        self.assertEqual(peer.ops, [3,4,5,7,2])
