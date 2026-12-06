import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest.mock import AsyncMock, MagicMock

from .identity import Enrollment, ProbeError, QUERY, RX, SERVICE, TX, discover, enroll, identify, identity_reply


class EnrollmentTests(unittest.TestCase):
    def test_only_successful_wired_query_and_full_labels_enroll(self):
        boot = b'BLE:\tTestDog_BLE\r\nSSP:\tTestDog_SSP\r\nBLE Server mode activated\r\nReady!\r\n'
        reply = b'G\r\nBittle X\r\nB10_260527\r\n?\r\n'
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'private.jsonl'
            for banner, response, ok in [(boot, reply, True), (boot, reply[:-3], False),
                                         (boot.replace(b'TestDog_SSP', b'Other_SSP'), reply, False)]:
                path.write_text('\n'.join(json.dumps({'hex': val.hex(), 'direction': direction})
                                          for direction, val in [('rx', banner), ('tx', QUERY), ('rx', response)]))
                if ok:
                    self.assertEqual(enroll(path).names, {'TestDog_BLE', 'TestDog_SSP'})
                else:
                    with self.assertRaises(ProbeError):
                        enroll(path)

    def test_parser_rejects_wrong_identity_and_connect_banner(self):
        for text in [b'Petoi Bittle X', b'Petoi Bittle XB10_260527?', b'Bittle X+ArmB10_260527?',
                     b'Bittle XB10_260528?', b'Bittle XB10_260527']:
            self.assertFalse(identity_reply(text))
        self.assertTrue(identity_reply(b'Bittle XB10_260527?'))


class RadioFixture(unittest.IsolatedAsyncioTestCase):
    async def scan(self, sightings):
        class Scan:
            def __init__(self, detection_callback, **_):
                self.callback = detection_callback

            async def __aenter__(self):
                for address, name in sightings:
                    self.callback(Obj(address=address, name='TestDog_BLE'), Obj(local_name=name))

            async def __aexit__(self, *args):
                pass

        return await discover(Enrollment(frozenset({'TestDog_BLE', 'TestDog_SSP'})), Scan, 0, 'hci0')

    async def test_name_match_is_exact_and_duplicate_addresses_abort(self):
        self.assertIsNone(await self.scan([('fake-1', None), ('fake-2', 'TestDog_BLE_2')]))
        found = await self.scan([('fake-1', 'TestDog_SSP'), ('fake-1', 'TestDog_BLE')])
        self.assertEqual(found.address, 'fake-1')
        with self.assertRaises(ProbeError):
            await self.scan([('fake-1', 'TestDog_SSP'), ('fake-2', 'TestDog_BLE')])

    @staticmethod
    def client(chunks, has_uart=True):
        rx, tx = Obj(properties=['write']), Obj(properties=['notify'])
        service = Obj(get_characteristic={RX: rx, TX: tx}.get)
        client = AsyncMock()
        client.services = Obj(get_service=lambda uuid: service if uuid == SERVICE and has_uart else None)
        client.__aenter__.return_value = client
        def start(_char, callback):
            client.deliver = callback
            callback(tx, b'Bittle X\r\nB10_260527\r\n?\r\n')  # pre-query stale reply

        def write(_char, data, response):
            for chunk in chunks:
                client.deliver(tx, chunk)

        client.start_notify.side_effect = start
        client.write_gatt_char.side_effect = write
        return client, rx

    async def test_single_query_without_pairing_joins_split_notifications(self):
        client, rx = self.client([b'G\r\nBitt', b'le X\r\nB1', b'0_260527\r', b'\n?', b'\r\n'])
        factory = MagicMock(return_value=client)
        self.assertTrue((await identify('mock', factory, 0, .1))['matching_reply'])
        factory.assert_called_once_with('mock', pair=False, timeout=10)
        client.write_gatt_char.assert_awaited_once_with(rx, b'?\n', response=True)
        client.__aexit__.assert_awaited_once()

    async def test_stale_receipt_and_missing_service_fail(self):
        for has_uart in [True, False]:
            client, _ = self.client([], has_uart=has_uart)
            with self.assertRaises(ProbeError):
                await identify('mock', MagicMock(return_value=client), 0, .01)
            self.assertEqual(client.write_gatt_char.await_count, int(has_uart))
            client.__aexit__.assert_awaited_once()


if __name__ == '__main__':
    unittest.main()
