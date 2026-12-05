"""Byte fixtures for the diagnostic decoder; these never enter the hardware record."""

import unittest
from types import SimpleNamespace
from uuid import UUID

from .diagnose import ad_types, bluez_observation, decode

SESSION = "69f6aee6-9264-4773-b277-e8c8d79f6db5"
WIRE = UUID(SESSION).bytes[::-1]


def event(reports, extended=False):
    body = bytes((13 if extended else 2, len(reports))) + b"".join(reports)
    return b"\x04\x3e" + bytes([len(body)]) + body


def report(data, typ, extended=False, rssi=196):
    if extended:
        return (
            typ.to_bytes(2, "little")
            + bytes(7)
            + bytes([1, 0, 255, 127, rssi])
            + bytes(9)
            + bytes([len(data)])
            + data
        )
    return bytes([typ]) + bytes(7) + bytes([len(data)]) + data + bytes([rssi])


class Reports(unittest.TestCase):
    def test_legacy_primary_and_scan_response_require_valid_service_list(self):
        for typ, expected in (
            (0, "non_scan_response"),
            (3, "non_scan_response"),
            (4, "scan_response"),
        ):
            with self.subTest(typ=typ):
                rows, state = decode(event([report(b"\x11\x07" + WIRE, typ)]), WIRE)
                self.assertEqual(
                    (rows, state), ([("legacy", expected, [7], -60)], "valid")
                )
        self.assertEqual(ad_types(b"\x11\x06" + WIRE + b"\x00\x00", WIRE), [6])
        for ad in (
            b"\x11\xff" + WIRE,
            b"\x11\x09" + WIRE,
            b"\x11\x21" + WIRE,
            b"\x11\x07" + UUID(SESSION).bytes,
        ):
            self.assertEqual(ad_types(ad, WIRE), [])

    def test_incorrectly_transcribed_selector_rejects_actual_uuid(self):
        wrong = UUID("69f6aee6-9264-4773-b227-e8c8d79f6db5").bytes[::-1]
        payload = b"\x11\x07" + WIRE
        self.assertEqual(ad_types(payload, wrong), [])
        self.assertEqual(ad_types(payload, WIRE), [7])

    def test_extended_fragments_flags_and_rssi_unavailable(self):
        for typ, channel, matches in (
            (0x13, "non_scan_response", [7]),
            (0x1B, "scan_response", [7]),
            (0x28, "incomplete_or_reserved", []),
            (0x48, "incomplete_or_reserved", []),
        ):
            rows, state = decode(
                event([report(b"\x11\x07" + WIRE, typ, True, 127)], True), WIRE
            )
            self.assertEqual(
                (rows, state), ([("extended", channel, matches, None)], "valid")
            )

    def test_malformed_second_report_cannot_leak_first_match(self):
        good = report(b"\x11\x07" + WIRE, 4)
        for frame in (
            event([good, good[:-2]]),
            event([good]) + b"\x00",
            event([good])[:-1],
        ):
            self.assertEqual(decode(frame, WIRE), ([], "malformed"))
        for payload in (
            b"\x12\x07" + WIRE,
            b"\x10\x07" + WIRE[:-1],
            b"\x00\x04\x05",
            b"\x11\x07" + WIRE + b"\x03\x09",
        ):
            self.assertIsNone(ad_types(payload, WIRE))

    def test_merged_observations_need_explicit_service_and_keep_no_device_fields(self):
        props = {
            "Address": "not logged",
            "Name": "not logged",
            "RSSI": -55,
            "ServicesResolved": False,
        }
        adv = SimpleNamespace(
            service_uuids=[],
            service_data={SESSION: b"present"},
            platform_data=("never logged", props),
        )
        self.assertIsNone(bluez_observation(adv, SESSION))
        adv.service_uuids = [SESSION.upper()]
        result = bluez_observation(adv, SESSION)
        self.assertEqual((result["kind"], result["rssi_dbm"]), ("bluez_merged", -55))
        self.assertNotIn("Address", result)
        self.assertNotIn("Name", result)


if __name__ == "__main__":
    unittest.main()
