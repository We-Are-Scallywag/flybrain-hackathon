import io
import json
import unittest

from fly_nose_io.actuator.check_model import explore
from fly_nose_io.actuator.mock import MAX_SEQ, MockActuator, run


def movement(seq=0, duration=100):
    return {"seq": seq, "action": "forward", "duration_ms": duration}


def clear(robot, now):
    return robot.update_safety(now, obstacle=False, stop=False, signal_ok=True)


class GuardTests(unittest.TestCase):
    def new_armed(self):
        robot = MockActuator()
        clear(robot, 0)
        robot.arm(0)
        return robot

    def test_all_reachable_abstract_edges_match(self):
        self.assertEqual(explore(compare=True), (160, 4480))

    def test_every_supported_duration_and_boundary(self):
        robot = self.new_armed()
        now = 0
        for duration in range(1, 501):
            clear(robot, now)
            accepted = robot.command(now, movement(duration, duration))
            self.assertEqual(accepted["deadline_ms"], now + duration)
            self.assertEqual(robot.tick(now + duration - 1)["motion"], "forward")
            now += duration
            self.assertEqual(robot.tick(now)["motion"], "stop")

    def test_invalid_action_disarms_while_moving(self):
        for bad in [movement(duration=v) for v in [False, 0, -3, 501, 1.5, float("nan")]] + [
            movement(seq=True), movement(seq=-1), movement(seq=MAX_SEQ + 1),
            {}, [], dict(movement(), speed=1), dict(movement(), action="back"),
            dict(movement(), action="stop", duration_ms=10)]:
            with self.subTest(action=bad):
                robot = self.new_armed()
                robot.command(0, movement())
                result = robot.command(1, bad)
                self.assertEqual((result["motion"], result["armed"]), ("stop", False))

    def test_clock_jump_roll_back_and_bad_samples(self):
        robot = self.new_armed()
        self.assertEqual(robot.tick(1499)["armed"], True)
        robot.command(1499, movement())
        self.assertEqual(robot.tick(1500)["reason"], "stale_safety")
        clear(robot, 1550)
        self.assertFalse(robot.tick(1550)["armed"])
        robot.arm(1550)
        robot.command(1550, movement(seq=1))
        with self.assertRaises(ValueError):
            robot.tick(1549)
        status = robot.tick(1550)
        self.assertEqual((status["reason"], status["motion"]), ("clock_fault", "stop"))
        self.assertIsNone(status["safe_until_ms"])

    def test_unknown_safety_fails_closed(self):
        for field in ["obstacle", "stop", "signal_ok"]:
            for value in [None, 0, 1, "false"]:
                with self.subTest(field=field, value=value):
                    robot = self.new_armed()
                    robot.command(0, movement())
                    sample = dict(obstacle=False, stop=False, signal_ok=True)
                    sample[field] = value
                    result = robot.update_safety(1, **sample)
                    self.assertEqual((result["motion"], result["armed"]), ("stop", False))

    def test_busy_sequence_cannot_extend_or_replay(self):
        robot = self.new_armed()
        robot.command(5, movement(2))
        self.assertEqual(robot.command(100, movement(3, 500))["deadline_ms"], 105)
        self.assertEqual(robot.command(105, movement(3, 500))["motion"], "stop")
        self.assertEqual(robot.command(106, movement(2, 200))["motion"], "stop")
        robot.command(107, movement(4))
        stopped = robot.command(108, {"action": "stop", "seq": 0, "duration_ms": 0})
        self.assertEqual((stopped["motion"], stopped["last_seq"]), ("stop", 4))

    def test_stdin_and_line_error(self):
        result = io.StringIO()
        run(io.StringIO('{"now_ms":0,"event":"tick"}\n'), result)
        self.assertEqual(json.loads(result.getvalue())["reason"], "startup")
        with self.assertRaisesRegex(ValueError, "line 2"):
            run(io.StringIO('{"now_ms":0,"event":"tick"}\n{}\n'), result)


if __name__ == "__main__":
    unittest.main()
