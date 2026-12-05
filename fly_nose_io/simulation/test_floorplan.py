import json
import math
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fly_nose_io.simulation.floorplan import load_room
from fly_nose_io.simulation.room import obstacle_at, run_trial, scripted_probe


EXAMPLE = Path(__file__).with_name("example_floorplan.json")


class FloorplanTests(unittest.TestCase):
    def test_table_interrupts_motion_with_live_target(self):
        room = load_room(EXAMPLE)
        blocked, clear = [run_trial(r, scripted_probe, controller_name="probe", controller_version="1")
                          for r in (room, replace(room, obstacles_xyxy_m=()))]
        self.assertTrue(clear["success"])
        self.assertFalse(blocked["success"])
        self.assertEqual([i["reason"] for i in blocked["interventions"]], ["obstacle"])
        self.assertTrue(all(obs["packet_count"] > 0 for obs in blocked["observations"]))
        self.assertLess(max(r["xy_m"][0] for r in blocked["trace"]), room.obstacles_xyxy_m[0][0])

    def test_heading_and_rounded_furniture_clearance(self):
        room = replace(load_room(EXAMPLE), start_heading_rad=math.pi / 2)
        trial = run_trial(room, scripted_probe, controller_name="probe", controller_version="1")
        self.assertAlmostEqual(trial["trace"][-1]["xy_m"][0], room.start_xy_m[0])
        self.assertGreater(trial["trace"][-1]["xy_m"][1], room.start_xy_m[1])
        self.assertFalse(obstacle_at(room, (1.05, .60)))
        self.assertTrue(obstacle_at(room, (1.10, .65)))

    def test_rejects_invalid_layouts(self):
        original = json.loads(EXAMPLE.read_text())
        cases = ({"target_xy_m": [5, 1]}, {"size_xy_m": [0, 3]},
                 {"start_xy_m": [1.2, 1]}, {"obstacles_xyxy_m": [[2, 1, 1, 2]]},
                 {"start_heading_rad": float("nan")}, {"decoy_xy_m": [False, 1]})
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "room.json"
            for changes in cases:
                with self.subTest(changes=changes):
                    path.write_text(json.dumps(original | changes))
                    with self.assertRaises(ValueError):
                        load_room(path)


if __name__ == "__main__":
    unittest.main()
