"""Compare the executable reducer to a history-based oracle on all six-event words."""
import itertools
import json
from pathlib import Path
from statistics import median
import unittest

from fly_nose_io.replay import windows


TARGET = "00000000-0000-4000-8000-000000000001"
DECOY = "00000000-0000-4000-8000-000000000002"
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def tick(t):
    return {"type": "tick", "timestamp_ms": t}


def packet(t, device, strength=-75):
    return {"type": "packet", "timestamp_ms": t, "session_id": device, "rssi_dbm": strength}


def reduce(rows, size=500):
    return list(windows(rows, TARGET, [TARGET, DECOY], size))


class TestReplay(unittest.TestCase):
    def test_exhaustive_histories(self):
        for events in itertools.product((TARGET, DECOY, "close"), repeat=6):
            rows = [tick(0)]
            t = 0
            for event in events:
                if event == "close":
                    t = (t // 10 + 1) * 10
                    rows.append(tick(t))
                else:
                    rows.append(packet(t, event, -60 - len(rows)))
                    t += 1
            rows.append(tick((t // 10 + 1) * 10))
            actual = reduce(rows, 10)
            self.assertEqual([r["timestamp_ms"] for r in actual],
                             list(range(10, rows[-1]["timestamp_ms"] + 1, 10)))
            for obs in actual:
                end = obs["timestamp_ms"]
                seen = [r for r in rows if r.get("session_id") == TARGET and r["timestamp_ms"] < end]
                strengths = [r["rssi_dbm"] for r in seen if r["timestamp_ms"] >= end - 10]
                self.assertEqual(obs["packet_count"], len(strengths))
                self.assertEqual(obs["median_rssi_dbm"], median(strengths) if strengths else None)
                self.assertEqual(obs["last_packet_age_ms"], end - seen[-1]["timestamp_ms"] if seen else None)

    def test_sample_and_unconnected_sensors(self):
        rows = map(json.loads, (FIXTURES / "synthetic.raw.jsonl").read_text().splitlines())
        expected = list(map(json.loads, (FIXTURES / "synthetic.observations.jsonl").read_text().splitlines()))
        self.assertEqual(reduce(rows), expected)
        for obs in expected:
            self.assertIsNone(obs["obstacle"])
            self.assertIsNone(obs["stop"])
            self.assertIsNone(obs["heading_rad"])
            self.assertFalse(obs["heading_valid"])

    def test_bad_streams(self):
        unknown = "00000000-0000-4000-8000-000000000003"
        for rows in ([], [tick(False)], [tick(0), tick(0)], [tick(0), tick(1600)],
                     [tick(0), packet(4, unknown)], [tick(0), packet(4, TARGET, 127)],
                     [tick(0), tick(7), packet(6, TARGET)], [tick(0), {"type":"fault"}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                reduce(rows)

    def test_ends_midwindow(self):
        self.assertEqual(reduce([tick(0), packet(100, TARGET)]), [])
