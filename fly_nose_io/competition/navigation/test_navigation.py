import math
import unittest

from fly_nose.encoder import Advert

from fly_nose_io.replay import windows
from fly_nose_io.simulation.room import DECOY, TARGET

from .experiment import observation, paired, trial
from .field import Arena, Field
from .policies import ActiveProbe, CachedFly, Fit, request


class SearchTest(unittest.TestCase):
    def test_reducer_agrees_with_stream_and_remembers_age(self):
        packet = {
            "type": "packet",
            "timestamp_ms": 50,
            "session_id": TARGET,
            "rssi_dbm": -61,
        }
        decoy = {**packet, "timestamp_ms": 620, "session_id": DECOY, "rssi_dbm": -20}
        rows = [
            {"type": "tick", "timestamp_ms": 0},
            packet,
            {"type": "tick", "timestamp_ms": 500},
            decoy,
            {"type": "tick", "timestamp_ms": 1000},
        ]
        expected = list(windows(rows, TARGET, [DECOY, TARGET]))
        one, last = observation([packet], 500, None, 0.0)
        two, _ = observation([decoy], 1000, last, 0.0)
        for got, ref in zip((one, two), expected, strict=True):
            for k in (
                "timestamp_ms",
                "window_ms",
                "packet_count",
                "median_rssi_dbm",
                "last_packet_age_ms",
            ):
                self.assertEqual(got[k], ref[k])

    def test_inference_cache_matches_reference_after_reteach(self):
        cache = CachedFly()
        for teach, level in ((-63.0, -78.0), (-74.0, -54.0), (-60.0, None)):
            cache.learn([Advert((f"uuid:{TARGET}",), teach)])
            sample = [] if level is None else [Advert((f"uuid:{TARGET}",), level)]
            cached = cache.sniff(sample)
            reference = cache.model.sniff(sample)
            self.assertEqual(cached.approach, reference.approach)
            self.assertTrue((cached.kc_active == reference.kc_active).all())

    def test_single_receiver_fit_ignores_constant_power_offset(self):
        goal = (0.8, -0.4)
        for power in (-64.0, -76.0):
            fit = Fit()
            for x, y in [
                (0.0, 0.0),
                (0.0, 0.3),
                (0.15, 0.45),
                (0.3, 0.45),
                (0.45, 0.3),
            ]:
                fit.add(
                    x,
                    y,
                    power - 20 * math.log10(math.hypot(x - goal[0], y - goal[1], 0.12)),
                )
            self.assertLess(math.dist(fit.estimate(), goal), 0.001)

    def test_decoy_only_cannot_move_even_with_forward_requests(self):
        arena = Arena()
        f = Field(arena, 100)
        f.events = {k: v for k, v in f.events.items() if k[1] == DECOY}
        summary, log = trial(arena, f, lambda obs: request("forward"))
        self.assertEqual(summary["path_m"], 0.0)
        self.assertTrue(
            all(r[2] == "stop" and r[0]["packet_count"] == 0 for r in log["windows"])
        )

    def test_missing_input_or_invalid_heading_halts_active_survey(self):
        policy = ActiveProbe(1)
        obs = {
            "timestamp_ms": 500,
            "median_rssi_dbm": -60,
            "heading_rad": 0.0,
            "heading_valid": True,
        }
        self.assertIsNone(policy(obs))
        self.assertEqual(policy(obs)["action"], "forward")
        for unsafe_observation in (
            {**obs, "median_rssi_dbm": None},
            {**obs, "heading_valid": False, "heading_rad": None},
        ):
            self.assertEqual(
                policy(unsafe_observation), {"action": "stop", "duration_ms": 0}
            )

    def test_timeouts_and_paired_sign_test(self):
        a, b = {"outcome": "arrival"}, {"outcome": "timeout"}
        result = paired([{"a": a, "b": b}] * 5 + [{"a": a, "b": a}], "a", "b")
        self.assertEqual((result["wins"], result["losses"], result["ties"]), (5, 0, 1))
        self.assertEqual(result["exact_sign_p_two_sided"], 0.0625)
