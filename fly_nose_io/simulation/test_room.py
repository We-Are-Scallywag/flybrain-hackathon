import math
import unittest

from fly_nose_io.simulation.room import DECOY, Room, demo_trials, run_trial


class SyntheticRoomTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trials = {trial["environment"]["name"]: trial for trial in demo_trials()}

    def test_arrival_uses_coordinates_and_motion_changes_observations(self):
        trial = self.trials["arrival"]
        self.assertTrue(trial["success"])
        trace = trial["trace"]
        distances = [math.dist(row["xy_m"], trial["target_xy_m"]) for row in trace]
        self.assertTrue(all(d > trial["success_radius_m"] for d in distances[:-1]))
        self.assertLessEqual(distances[-1], trial["success_radius_m"])
        self.assertEqual(trial["arrival_time_ms"], trace[-1]["timestamp_ms"])
        self.assertEqual(trace[-1]["motion"], "stop")
        observations = trial["observations"]
        self.assertGreater(observations[-1]["median_rssi_dbm"], observations[0]["median_rssi_dbm"])

    def test_wall_interrupts_active_lease_with_live_target(self):
        trial = self.trials["obstacle"]
        self.assertFalse(trial["success"])
        intervention, = trial["interventions"]
        self.assertEqual(intervention["reason"], "obstacle")
        first = trial["actions"][0]
        t = intervention["timestamp_ms"]
        self.assertLess(first["timestamp_ms"], t)
        self.assertLess(t, first["timestamp_ms"] + first["duration_ms"])
        self.assertTrue(all(obs["packet_count"] > 0 for obs in trial["observations"]))
        halted = [row for row in trial["trace"] if row["timestamp_ms"] >= t]
        self.assertLess(halted[0]["xy_m"][0], trial["environment"]["wall_x_m"])
        self.assertTrue(all(r["motion"] == "stop" and r["xy_m"] == halted[0]["xy_m"] for r in halted))

    def test_loss_ignores_strong_decoy_and_rejects_forward(self):
        trial = self.trials["loss"]
        self.assertFalse(trial["success"])
        self.assertEqual(trial["wrong_target_locks"], 0)
        observed, *lost = trial["observations"]
        for obs in lost:
            end = obs["timestamp_ms"]
            packets = [row for row in trial["raw_rows"] if row["type"] == "packet"
                       and end - obs["window_ms"] <= row["timestamp_ms"] < end]
            self.assertTrue(packets)
            self.assertTrue(all(p["session_id"] == DECOY and p["rssi_dbm"] > observed["median_rssi_dbm"]
                                for p in packets))
            self.assertIsNone(obs["median_rssi_dbm"])
            self.assertEqual(obs["packet_count"], 0)
        self.assertEqual(trial["interventions"], [{"timestamp_ms": 1000, "reason": "signal_loss"}])
        self.assertTrue(all(a["action"] == "forward" and a["motion"] == "stop"
                            for a in trial["actions"][1:]))
        self.assertAlmostEqual(trial["path_length_m"], 0.3)

    def test_receiver_stops_without_a_second_command(self):
        trial = self.trials["lease"]
        cmd, = trial["actions"]
        self.assertEqual(cmd["motion"], "forward")
        self.assertAlmostEqual(trial["path_length_m"], 0.175 * 0.6)
        deadline = cmd["timestamp_ms"] + cmd["duration_ms"]
        halted = [r for r in trial["trace"] if r["timestamp_ms"] >= deadline]
        self.assertEqual(halted[0]["reason"], "lease_expired")
        self.assertTrue(all(r["motion"] == "stop" and r["xy_m"] == halted[0]["xy_m"] for r in halted))

    def test_hook_receives_heading_after_turn(self):
        def turn_then_move(obs):
            action = "left" if obs["heading_rad"] == 0 else "forward"
            return {"action": action, "duration_ms": 500}

        trial = run_trial(Room(horizon_ms=1500), turn_then_move, controller_name="test", controller_version="1")
        self.assertAlmostEqual(trial["observations"][1]["heading_rad"], math.pi / 2)
        x, y = trial["trace"][-1]["xy_m"]
        self.assertAlmostEqual(x, 0.5)
        self.assertAlmostEqual(y, 1.3)

    def test_trials_repeat_exactly(self):
        self.assertEqual(list(demo_trials()), list(self.trials.values()))


if __name__ == "__main__":
    unittest.main()
