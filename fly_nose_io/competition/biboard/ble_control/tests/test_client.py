import hashlib
import hmac
import struct
import unittest
from fly_nose_io.competition.biboard.ble_control import client


class Fake:
    key = bytes(range(32))
    def __init__(self):
        self.challenge = bytes(range(16))
        self.accepted = []
        self.state = "idle"

    async def read_gatt_char(self, char):
        if char == client.CHALLENGE:
            return self.challenge
        if char == client.STATUS:
            return struct.pack("<BBBBIHHHHhh", 1, 1, 2, 0, 3000, 4, 0, 8000, 0, -129, -32768)
        if char == client.POWER:
            return struct.pack("<BBHII", 1, 7, 2271, 3, 175)

    async def write_gatt_char(self, char, packet, response):
        assert char == client.COMMAND and response
        want = hmac.new(self.key, b"FlyNoseBLE1"+self.challenge+packet[:1], hashlib.sha256).digest()[:16]
        if not hmac.compare_digest(want, packet[1:]):
            raise PermissionError("invalid challenge response")
        self.accepted.append(packet)
        self.challenge = bytes((v+1)%256 for v in self.challenge)


class ProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def test_fresh_signed_write_and_replay(self):
        dev = Fake()
        await client.signed_write(dev, dev.key, 1)
        self.assertEqual(dev.accepted[0].hex(), "01eac51932e06f3954eebf86fde6efedc1")
        with self.assertRaises(PermissionError):
            await dev.write_gatt_char(client.COMMAND, dev.accepted[0], True)
        with self.assertRaises(PermissionError):
            await client.signed_write(dev, bytes(32), 2)
        await client.signed_write(dev, dev.key, 2)
        self.assertEqual([p[0] for p in dev.accepted], [1, 2])

    async def test_window(self):
        summary = await client.read_status(Fake())
        self.assertEqual(summary["median_rssi_dbm"], [-64.5, None])
        self.assertEqual(summary["counts"], [4, 0])
        self.assertEqual(summary["window_end_ms"], 3000)

    async def test_power(self):
        self.assertEqual(await client.read_power(Fake()), {"rail_mV":2271,"rail_age_ms":3,
            "stock_low_battery":True,"stock_flag_age_ms":175})

    async def test_malformed(self):
        with self.assertRaises(ValueError): client.signed_packet(bytes(32),bytes(15),1)
        with self.assertRaises(ValueError): client.signed_packet(bytes(30),bytes(16),1)
        with self.assertRaises(ValueError): client.signed_packet(bytes(32),bytes(16),0)
