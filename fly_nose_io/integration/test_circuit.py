import json
from pathlib import Path
import unittest

from fly_nose.model import FlyNose, load_variant
from fly_nose_io.integration.circuit import CircuitPolicy, replay
from fly_nose_io.simulation.room import Room, TARGET, DECOY, run_trial


ROOT = Path(__file__).resolve().parents[1]


class CircuitSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = FlyNose(load_variant("connectome"), seed=0)

    def test_replay(self):
        for path, target, decoy, counts in (
            ("fixtures/synthetic.raw.jsonl", TARGET, DECOY, [0, 2, 0]),
            ("evidence/emulated_ble.jsonl", "97d2829f-b139-4319-a070-533b7772a921",
             "d2acc310-b4fd-488a-b536-ee361e1daab4", [8, 0, 0]),
        ):
            with self.subTest(path=path), (ROOT / path).open() as stream:
                rows = list(replay(map(json.loads, stream), target, decoy, self.model))
                self.assertEqual([r["observation"]["packet_count"] for r in rows], counts)
                taught = rows[next(i for i, n in enumerate(counts) if n)]
                self.assertAlmostEqual(taught["approach"], 1.0, places=5)
                self.assertIsNone(taught["request"])
                self.assertTrue(all(r["motion"] == "stop" for r in rows))
                self.assertEqual(rows[-1]["safety"], "signal_loss")
                self.assertEqual(rows[-1]["approach"], 0.0)

    def test_room_safety_overrides_circuit(self):
        for room, expected in ((Room(name="wall", wall_x_m=0.79), "obstacle"),
                               (Room(name="loss", target_off_ms=1000), "signal_loss")):
            with self.subTest(room=room.name):
                trial = run_trial(room, CircuitPolicy(self.model, TARGET),
                                  controller_name="FlyNose", controller_version="f48da07")
                self.assertTrue(any(r["motion"] == "forward" for r in trial["actions"]))
                override = next(e for e in trial["interventions"] if e["reason"] == expected)
                self.assertTrue(all(r["motion"] == "stop" for r in trial["trace"]
                                    if r["timestamp_ms"] >= override["timestamp_ms"]))
