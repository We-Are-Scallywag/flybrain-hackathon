import json
from pathlib import Path
import unittest
from uuid import UUID

from .capture import reports
from fly_nose_io.replay import windows

TARGET = "97d2829f-b139-4319-a070-533b7772a921"
DECOY = "d2acc310-b4fd-488a-b536-ee361e1daab4"
SELECTORS = {UUID(value).bytes[::-1]: value for value in (TARGET, DECOY)}
EVIDENCE = Path(__file__).with_name("evidence")


def field(ids, typ=7):
    body = b"".join(UUID(s).bytes[::-1] for s in ids)
    return bytes([len(body) + 1, typ]) + body


def event(data, *, extended=False, flags=0, level=-63):
    if extended:
        header = bytearray(24)
        header[:2] = flags.to_bytes(2, "little")
        header[13] = level % 256
        header[23] = len(data)
        body = bytes([13, 1]) + header + data
    else:
        body = bytes([2, 1, flags]) + bytes(7) + bytes([len(data)]) + data + bytes([level % 256])
    return bytes([4, 62, len(body)]) + body


class CaptureTests(unittest.TestCase):
    def test_legacy_and_extended(self):
        for ext in [False, True]:
            for typ in [6, 7]:
                self.assertEqual(reports(event(field([TARGET], typ), extended=ext), SELECTORS), [(TARGET, -63)])
        self.assertEqual(reports(event(field([DECOY]), extended=True, flags=16), SELECTORS), [(DECOY, -63)])

    def test_fail_closed(self):
        for frame in [event(field([TARGET, DECOY])), event(field([TARGET], 255)),
                      event(field([TARGET]), flags=4), event(field([TARGET]), level=127),
                      event(field([TARGET]), extended=True, flags=8),
                      event(field([TARGET]), extended=True, flags=32),
                      event(field([TARGET]))[:-1], event(field([TARGET]) + b"\x08\x07")]:
            self.assertEqual(reports(frame, SELECTORS), [])

    def test_saved_switch(self):
        rows = [json.loads(line) for line in (EVIDENCE/"vhci-target-retired.jsonl").read_text().splitlines()]
        pairs = [list(windows(rows, service, [TARGET, DECOY])) for service in (TARGET, DECOY)]
        self.assertTrue(all(w["packet_count"] for w in pairs[0][:5]))
        self.assertTrue(all(w["median_rssi_dbm"] is None for w in pairs[0][-10:]))
        self.assertTrue(all(w["packet_count"] for w in pairs[1]))
        for row in rows:
            if row["type"] == "packet":
                self.assertEqual(set(row), {"type","timestamp_ms","session_id","rssi_dbm"})
