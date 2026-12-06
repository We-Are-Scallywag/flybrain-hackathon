"""Scripted input checks. All poses and radio windows here are synthetic."""

import math
import unittest
from .coordinator import AXES, GRID, Search, wrap


class Trace:
    def __init__(self, case, edges):
        self.s = Search("beacon-a", "beacon-b")
        case.addCleanup(self.s.close)
        self.t = 100
        self.edges = edges
        self.base = 1.23
        self.step("center")

    def step(self, event, x=0, y=0, angle=0, **extras):
        self.t += 50
        co, si = math.cos(self.base), math.sin(self.base)
        t = self.t
        clear = [[list(a), list(b)] for a, b, status in self.edges if status == "clear"]
        row = dict(
            event=event,
            now_ms=t,
            frame_id="calibration-A",
            pose_valid=True,
            compass_valid=True,
            pose_ms=t,
            compass_ms=t,
            x_m=4 + x * co - y * si,
            y_m=3 + x * si + y * co,
            yaw_rad=wrap(angle + self.base),
            compass_rad=wrap(angle + self.base),
            guard=dict(
                at_ms=t,
                path="clear",
                rotation_clear=True,
                clear_edges=clear,
                power_posture_ok=True,
                operator_enabled=True,
                target_live=True,
                link_live=True,
            ),
            edge_updates=[
                dict(a=list(a), b=list(b), status=status, at_ms=t)
                for a, b, status in self.edges
            ],
        )
        row.update(extras)
        return self.s.step(row)

    def dwells(self, levels, decoys, missing_index=None):
        for i, (dx, dy) in enumerate(AXES):
            x, y = dx * GRID, dy * GRID
            self.step("sample", x, y)
            for _ in range(4):
                start = self.t
                for j in range(30):
                    args = {}
                    if j == 29:
                        args["window"] = dict(
                            ids=["beacon-a", "beacon-b"],
                            start_ms=start,
                            end_ms=start + 1500,
                            clock_error_ms=0,
                            counts=[0 if levels[i] is None else 3, 4],
                            rssi_dbm=[levels[i], decoys[i]],
                        )
                    self.step(
                        "sample",
                        x + (0.10 if missing_index == i and j == 12 else 0),
                        y,
                        **args,
                    )


LEFT = [((0, 0), (0, 1), "clear")]


class Inputs(unittest.TestCase):
    def test_unknown_heading_decoy_invariance_and_turn(self):
        for decoys in ([-48, -85, -88, -51], [-88, -40, -54, -98]):
            trace = Trace(self, LEFT)
            trace.dwells([-69, -60, -69, -78], decoys)
            turn = trace.step("arm")
            self.assertEqual(turn["action"], "left")
            self.assertGreater(turn["duration_ms"], 0)
            self.assertLessEqual(turn["duration_ms"], 100)
            # Elapsed time alone does not finish the turn or step.
            self.assertEqual(trace.step("tick")["action"], "left")
            self.assertEqual(trace.step("tick", angle=math.pi / 2)["action"], "stop")
            self.assertEqual(trace.step("tick", angle=math.pi / 2)["action"], "forward")
            result = trace.step("tick", y=GRID, angle=math.pi / 2)
            self.assertEqual(
                (result["phase"], result["action"]), ("reached_step", "stop")
            )

    def test_indirect_clear_route_around_blocked_straight(self):
        trace = Trace(
            self,
            [
                ((0, 0), (1, 0), "blocked"),
                *LEFT,
                ((0, 1), (1, 1), "clear"),
                ((1, 1), (1, 0), "clear"),
            ],
        )
        trace.dwells([-55, -69, -82, -69], [-40] * 4)
        self.assertEqual(trace.step("arm")["action"], "left")
        for x, y, angle, nx, ny in [
            (0, 0, math.pi / 2, 0, GRID),
            (0, GRID, 0, GRID, GRID),
            (GRID, GRID, -math.pi / 2, GRID, 0),
        ]:
            self.assertEqual(trace.step("tick", x, y, angle)["action"], "stop")
            self.assertEqual(trace.step("tick", x, y, angle)["action"], "forward")
            self.assertEqual(trace.step("tick", nx, ny, angle)["action"], "stop")
            if ny != 0:
                self.assertEqual(trace.step("tick", nx, ny, angle)["action"], "right")
        self.assertEqual(trace.s.phase, "reached_step")
        self.assertAlmostEqual(trace.s.travel, 1.05)

    def test_stop_instead_of_guess(self):
        for levels in ([-60] * 4, [None] * 4):
            trace = Trace(self, LEFT)
            trace.dwells(levels, [-90, -40, -90, -50])
            outcome = trace.step("arm")
            self.assertEqual(
                (outcome["action"], outcome["reason"]),
                ("stop", "no directional confidence"),
            )

    def test_delayed_window_joins_earlier_measured_pose(self):
        trace = Trace(self, LEFT)
        trace.step("sample", 0, GRID)
        first = trace.t
        for _ in range(32):
            trace.step("sample", 0, GRID)
        for _ in range(18):
            trace.step("sample", 0, 0)
        row = dict(
            ids=["beacon-a", "beacon-b"],
            start_ms=first + 50,
            end_ms=first + 1550,
            clock_error_ms=25,
            counts=[5, 8],
            rssi_dbm=[-63, -44],
        )
        trace.step("sample", window=row)
        self.assertEqual(trace.s.rows[1], [(first + 1550, (-63, -44))])
        self.assertEqual(trace.s.rows[0], [])

    def test_unverified_dwell_cannot_select(self):
        trace = Trace(self, LEFT)
        trace.dwells([-69, -60, -69, -78], [-60] * 4, 1)
        self.assertEqual(
            trace.step("arm")["reason"], "insufficient spatially verified windows"
        )

    def test_obstacle_and_fail_closed_inputs(self):
        for problem in (
            "blocked",
            "stale",
            "new_frame",
            "invalid_pose",
            "lost_coverage",
            "wrong_guard_direction",
        ):
            trace = Trace(self, LEFT)
            trace.dwells([-69, -60, -69, -78], [-40] * 4)
            self.assertEqual(trace.step("arm")["action"], "left")
            opts = {}
            if problem == "blocked":
                trace.edges = [((0, 0), (0, 1), "blocked")]
            if problem == "stale":
                opts["compass_ms"] = trace.t - 200
            if problem == "new_frame":
                opts["frame_id"] = "new"
            if problem == "invalid_pose":
                opts["pose_valid"] = False
            if problem == "lost_coverage":
                trace.t += 150
            if problem == "wrong_guard_direction":
                trace.step("tick", angle=math.pi / 2)
                opts["guard"] = dict(
                    at_ms=trace.t + 50,
                    path="clear",
                    operator_enabled=True,
                    target_live=True,
                    link_live=True,
                    power_posture_ok=True,
                    clear_edges=[[[0, 0], [1, 0]]],
                )
            result = trace.step("tick", angle=math.pi / 2, **opts)
            self.assertEqual(
                (result["phase"], result["action"]), ("halted", "stop"), problem
            )
            self.assertEqual(trace.step("tick")["action"], "stop")


if __name__ == "__main__":
    unittest.main()
