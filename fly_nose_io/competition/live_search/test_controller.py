"""Controller contract tests. All observations here are software fixtures, zero hardware writes."""

import unittest
from types import SimpleNamespace

from fly_nose_io.competition.live_search.controller import LiveSearch

TARGET = "8ba1fbb9-557f-49fe-996e-217e88df5cb7"
DECOY = "bc7e53e2-96ae-4fc0-8ed5-33a8b805dea7"
TAG = "fixture:one"
SOURCE = "physical-linux"


class Model:
    def __init__(self):
        self.learning = True
        self.score = {TARGET: 0.9, DECOY: 0.2}

    def learn(self, adverts):
        self.pattern = SimpleNamespace(any=lambda: self.learning)

    def sniff(self, adverts):
        identity = adverts[0].tokens[0][5:]
        return SimpleNamespace(approach=self.score[identity])


def session(**kwargs):
    opts = {
        "trial_tag": TAG,
        "source": SOURCE,
        "forward_verified": True,
        "receiver_with_robot": True,
    }
    return LiveSearch(TARGET, DECOY, Model(), **(opts | kwargs))


def row(identity, end, level):
    return {
        "target_id": identity,
        "timestamp_ms": end,
        "window_ms": 500,
        "packet_count": 3 if level is not None else 0,
        "median_rssi_dbm": level,
        "last_packet_age_ms": 20 if level is not None else None,
        "stop": False,
        "obstacle": False,
    }


def step(c, end, level=-60, decoy=-40, **overrides):
    options = {"operator_clear": True, "source": SOURCE, "trial_tag": TAG} | overrides
    return c.step(end, row(TARGET, end, level), row(DECOY, end, decoy), **options)


class LiveSearchTests(unittest.TestCase):
    def test_teach_then_score_both_and_compare_same_windows(self):
        c = session()
        self.assertEqual(step(c, 500, None)["reason"], "waiting_for_target")
        c.model.learning = False
        self.assertEqual(step(c, 1000)["reason"], "teaching_inactive")
        c.model.learning = True
        self.assertIsNone(step(c, 1500)["action"])
        out = step(c, 2000)
        self.assertEqual(
            (out["selected"], out["strongest"], out["exact"]),
            ("target", "decoy", "target"),
        )
        self.assertEqual(
            out["action"], {"action": "forward", "duration_ms": 250, "seq": 0}
        )
        self.assertEqual(out["lease_deadline_ms"], 2250)

    def test_real_fly_model_on_unit_fixture(self):
        # Inputs are fixtures; this exercises live-adapter decision logic without a transport.
        from fly_nose.model import FlyNose, load_variant

        c = session()
        c.model = FlyNose(load_variant("connectome"), seed=0)
        self.assertEqual(step(c, 500)["reason"], "taught")
        result = step(c, 1000)
        self.assertEqual((result["selected"], result["strongest"]), ("target", "decoy"))
        self.assertGreater(result["similarities"][0], result["similarities"][1])
        self.assertEqual(result["evidence"], "controller_intent_only")

    def test_deadline_ack_and_command_cap(self):
        c = session(max_commands=1)
        step(c, 500)
        a = step(c, 1000)["action"]
        self.assertIsNone(c.poll(1249, operator_clear=True)["action"])
        self.assertEqual(c.poll(1250, operator_clear=True)["action"]["action"], "stop")
        self.assertIsNone(c.poll(1251, operator_clear=True)["action"])
        # Even a fresh, selected target cannot issue a second outstanding lease.
        self.assertIsNone(step(c, 1500)["action"])
        final = c.acknowledge_stop(a["seq"], 1510)
        self.assertEqual(final["reason"], "command_budget")
        self.assertTrue(final["terminal"])
        self.assertIsNone(step(c, 2000)["action"])

    def test_first_empty_after_teaching_and_no_restart(self):
        c = session()
        step(c, 500)
        step(c, 1000)
        out = step(c, 1500, level=None)
        self.assertEqual(
            (out["reason"], out["strongest"], out["action"]["action"]),
            ("target_missing", "decoy", "stop"),
        )
        self.assertIsNone(step(c, 2000)["action"])

    def test_cannot_move_on_wrong_model_score_tie_abstain_or_failure(self):
        for t, d, expected in (
            (0.4, 0.9, "decoy"),
            (0.6, 0.6, "tie"),
            (0.3, 0.2, "abstain"),
        ):
            c = session()
            step(c, 500)
            c.model.score = {TARGET: t, DECOY: d}
            x = step(c, 1000)
            self.assertEqual(
                (x["selected"], x["action"]["action"], x["terminal"]),
                (expected, "stop", True),
            )
        c = session()
        step(c, 500)
        c.model.score.clear()
        self.assertEqual(step(c, 1000)["reason"], "circuit_error")

    def test_trend_and_operator_interrupt(self):
        c = session()
        step(c, 500)
        seq = step(c, 1000)["action"]["seq"]
        c.acknowledge_stop(seq, 1320)
        self.assertEqual(step(c, 1500, level=-64)["reason"], "target_trend_falling")
        c = session()
        step(c, 500)
        step(c, 1000)
        x = c.poll(1010, operator_clear=False)
        self.assertEqual(
            (x["reason"], x["action"]["action"]), ("operator_stop", "stop")
        )

    def test_provenance_capability_missing_stream_and_budget(self):
        for source in ("virtual-hci", "synthetic", "physical-file", "replay"):
            with self.assertRaises(ValueError):
                session(source=source)
        for opts, reason in (
            ({"source": "virtual-hci"}, "provenance_mismatch"),
            ({"trial_tag": "other"}, "provenance_mismatch"),
        ):
            self.assertEqual(step(session(), 500, **opts)["reason"], reason)
        for opts, reason in (
            ({"forward_verified": False}, "forward_unverified"),
            ({"receiver_with_robot": False}, "receiver_not_travelling"),
        ):
            self.assertEqual(step(session(**opts), 500)["reason"], reason)
        c = session()
        step(c, 500)
        self.assertEqual(
            c.poll(1251, operator_clear=True)["reason"], "window_stream_stale"
        )
        c = session(max_trial_ms=1100)
        step(c, 500)
        self.assertEqual(step(c, 1000)["reason"], "command_or_time_budget")
        with self.assertRaises(ValueError):
            session(max_commands=4)

    def test_status_safety_and_stale_packet_data(self):
        for key, value, reason in (
            ("last_packet_age_ms", 501, "invalid_window"),
            ("packet_count", 0, "invalid_window"),
            ("window_ms", 160, "invalid_window"),
            ("timestamp_ms", 0, "invalid_window"),
            ("target_id", DECOY, "invalid_window"),
            ("source", "synthetic", "invalid_window"),
            ("simulated", True, "invalid_window"),
            ("obstacle", None, "obstacle_or_unknown_clearance"),
            ("stop", True, "obstacle_or_unknown_clearance"),
        ):
            c = session()
            obs = row(TARGET, 500, -60) | {key: value}
            result = c.step(
                500,
                obs,
                row(DECOY, 500, -40),
                operator_clear=True,
                source=SOURCE,
                trial_tag=TAG,
            )
            self.assertEqual(result["reason"], reason)
            self.assertTrue(result["terminal"])
        c = session()
        obs = row(TARGET, 500, -60) | {"last_packet_age_ms": 490}
        self.assertEqual(
            c.step(
                515,
                obs,
                row(DECOY, 500, -40),
                operator_clear=True,
                source=SOURCE,
                trial_tag=TAG,
            )["reason"],
            "target_stale",
        )
        c = session()
        self.assertEqual(step(c, 500)["reason"], "taught")
        self.assertEqual(
            c.acknowledge_stop(2, 501)["reason"], "unmatched_stop_confirmation"
        )

    def test_bounded_listen_and_unacknowledged_pulse(self):
        c = session()
        for end in range(500, 4000, 500):
            self.assertEqual(step(c, end, None)["reason"], "waiting_for_target")
        self.assertEqual(step(c, 4000, None)["reason"], "teaching_timeout")
        c = session()
        step(c, 500)
        step(c, 1000)
        step(c, 1500)
        step(c, 2000)
        self.assertEqual(
            c.poll(2250, operator_clear=True)["reason"], "stop_unconfirmed"
        )


if __name__ == "__main__":
    unittest.main()
