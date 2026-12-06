"""Replay external measurements and output time-limited intents. No hardware interfaces."""

import argparse
from collections import deque
import json
import math
import sys
from ....direction_trials.policy import select_target_direction
from .native import Supervisor

AXES = ((1, 0), (0, 1), (-1, 0), (0, -1))
GRID = 0.35
TOL = 0.035
YAW_TOL = math.pi / 18
LEASE = 100
WINDOW = 1500
MAX_PROBE_AGE = 120_000
ROUTE_MS = 30_000
MAP_AGE = 2500


def wrap(x):
    return math.remainder(x, 2 * math.pi)


def stamp(x):
    return type(x) is int and 0 <= x < 2**63


def finite(x):
    return type(x) in (float, int) and math.isfinite(x)


def key(a, b):
    return tuple(sorted((a, b)))


class Search:
    def __init__(self, target_id, decoy_id):
        if not target_id or not decoy_id or target_id == decoy_id:
            raise ValueError("two distinct enrolled IDs required")
        self.ids = (target_id, decoy_id)
        self.motion = Supervisor()
        self.phase = "await_center"
        self.seq = self.issued = 0
        self.now = -1
        self.rows = [[] for _ in AXES]
        self.last_end = -1
        self.mark = None
        self.spans = deque(maxlen=512)
        self.last_pose_ms = self.last_compass_ms = self.last_guard_ms = -1
        self.map = {}
        self.center = (0, 0)
        self.travel = 0.0
        self.steps = deque()
        self.reason = ""

    def close(self):
        self.motion.close()

    def result(self, move="stop", until=0):
        self.issued += 1
        return dict(
            phase=self.phase,
            action=move,
            seq=self.issued,
            valid_until_ms=until,
            duration_ms=max(0, until - self.now),
            reason=self.reason,
        )

    def halt(self, reason):
        self.phase = "halted"
        self.reason = reason
        return self.result()

    def pose(self, f):
        now = self.now
        if f["pose_valid"] is not True or f["compass_valid"] is not True:
            raise ValueError("invalid pose source")
        frame = f["frame_id"]
        if (
            not isinstance(frame, str)
            or not frame
            or (self.phase != "await_center" and frame != self.frame)
        ):
            raise ValueError("calibrated frame changed")
        self.frame = frame
        t, ct = f["pose_ms"], f["compass_ms"]
        x, y, a, b = (f[k] for k in ("x_m", "y_m", "yaw_rad", "compass_rad"))
        if (
            not all(finite(v) for v in (x, y, a, b))
            or abs(a) > math.pi
            or abs(b) > math.pi
            or abs(wrap(a - b)) > YAW_TOL
            or not all(stamp(v) and 0 <= now - v < LEASE for v in (t, ct))
            or t < self.last_pose_ms
            or ct < self.last_compass_ms
        ):
            raise ValueError(
                "missing, stale, regressing or inconsistent calibrated pose"
            )
        if self.phase == "await_center":
            self.origin = (x, y, a)
        ox, oy, angle = self.origin
        dx, dy = x - ox, y - oy
        return (
            math.cos(angle) * dx + math.sin(angle) * dy,
            -math.sin(angle) * dx + math.cos(angle) * dy,
            wrap(a - angle),
            wrap(b - angle),
        )

    def collect(self, f, p, gap):
        mark = next(
            (
                i
                for i, (x, y) in enumerate(AXES)
                if math.hypot(p[0] - GRID * x, p[1] - GRID * y) <= TOL
            ),
            None,
        )
        if max(abs(p[2]), abs(p[3])) > YAW_TOL:
            mark = None
        if mark != self.mark or gap:
            self.mark = mark
            if mark is not None:
                # Record the intersection of continuously covered optical and yaw timelines.
                self.spans.append([mark, max(f["pose_ms"], f["compass_ms"]), -1])
        if mark is not None:
            self.spans[-1][2] = min(f["pose_ms"], f["compass_ms"])
        w = f.get("window")
        if w is None:
            return
        if tuple(w["ids"]) != self.ids:
            raise ValueError("unmatched enrollment")
        start, end = w["start_ms"], w["end_ms"]
        if (
            not stamp(start)
            or not stamp(end)
            or end - start != WINDOW
            or end <= self.last_end
        ):
            raise ValueError("duplicate or invalid observation window")
        if start < self.last_end:
            raise ValueError("overlapping observation windows")
        self.last_end = end
        err = w["clock_error_ms"]
        if not stamp(err) or err > 25 or end + err > self.now:
            raise ValueError("unmapped or future sensor clock")
        # A real model result can arrive after the dog has left its dwell. Join
        # the full acquisition interval to retained pose evidence, not delivery time.
        mark = next(
            (
                i
                for i, first, last in reversed(self.spans)
                if first <= start - err and end + err <= last
            ),
            None,
        )
        if mark is None or self.now - end > 8000:
            return
        values = w["rssi_dbm"]
        counts = w["counts"]
        if len(values) != 2 or len(counts) != 2:
            raise ValueError("incorrect role count")
        for count, v in zip(counts, values):
            if (
                type(count) is not int
                or count < 0
                or ((count == 0) != (v is None))
                or (v is not None and (not finite(v) or not -126 <= v < 0))
            ):
                raise ValueError("invalid RSSI/count")
        self.rows[mark].append((end, (values[0], values[1])))
        self.rows[mark] = self.rows[mark][-12:]

    def update_edges(self, f):
        for edge in f.get("edge_updates", []):
            a, b = (tuple(edge[k]) for k in ("a", "b"))
            if (
                len(a) != 2
                or len(b) != 2
                or not all(type(i) is int and abs(i) <= 3 for i in (*a, *b))
                or abs(a[0] - b[0]) + abs(a[1] - b[1]) != 1
            ):
                raise ValueError("invalid measured grid edge")
            at, clear = edge["at_ms"], edge["status"]
            if (
                clear not in ("clear", "blocked", "unknown")
                or not stamp(at)
                or not 0 <= self.now - at < MAP_AGE
            ):
                raise ValueError("invalid clearance report")
            k = key(a, b)
            if k in self.map and at < self.map[k][0]:
                raise ValueError("regressing clearance report")
            self.map[k] = (at, clear)

    def edge(self, a, b):
        at, status = self.map.get(key(a, b), (-MAP_AGE, "unknown"))
        return status if self.now - at < MAP_AGE else "unknown"

    def route(self, goal):
        # Explore physically observed clear adjacent edges. Detours require a known obstruction.
        if self.edge(self.center, goal) == "unknown":
            return None
        queue = deque([(self.center, [])])
        seen = {self.center}
        while queue:
            c, path = queue.popleft()
            if c == goal:
                return path
            if len(path) == 3:
                continue
            for i, (dx, dy) in enumerate(AXES):
                nxt = (c[0] + dx, c[1] + dy)
                if nxt not in seen and self.edge(c, nxt) == "clear":
                    seen.add(nxt)
                    queue.append((nxt, path + [(c, nxt, i)]))
        return None

    def step(self, f):
        if self.phase in ("halted", "reached_step"):
            return self.result()
        try:
            return self._step(f)
        except (ValueError, KeyError, TypeError, IndexError, OverflowError) as exc:
            return self.halt(str(exc))

    def _step(self, f):
        now = f["now_ms"]
        if not stamp(now) or now <= self.now:
            return self.halt("invalid or repeated receiver time")
        self.now = now
        event = f["event"]
        if event == "stop":
            return self.halt("operator stop")
        if (
            event not in ("center", "sample", "arm", "tick")
            or (self.phase == "await_center" and event != "center")
            or (self.phase == "sampling" and event not in ("sample", "arm"))
            or (self.phase == "active" and event != "tick")
        ):
            return self.halt("unexpected event")
        p = self.pose(f)
        # A later delivery cannot bridge an uncovered old lease. Require both measured streams.
        gap = now - min(self.last_pose_ms, self.last_compass_ms) >= LEASE
        self.last_pose_ms, self.last_compass_ms = f["pose_ms"], f["compass_ms"]
        self.update_edges(f)
        if event == "center":
            self.phase = "sampling"
            return self.result()
        if event == "sample":
            self.collect(f, p, gap)
            return self.result()
        guard = f["guard"]
        gt = guard["at_ms"]
        if (
            not stamp(gt)
            or not 0 <= now - gt < LEASE
            or gt < self.last_guard_ms
            or guard["path"] != "clear"
            or any(
                guard[k] is not True
                for k in (
                    "power_posture_ok",
                    "target_live",
                    "link_live",
                    "operator_enabled",
                )
            )
        ):
            return self.halt("live clearance or local interlock")
        if self.phase == "active" and (gap or now - self.last_guard_ms >= LEASE):
            return self.halt("uncovered physical feedback")
        self.last_guard_ms = gt
        if event == "arm":
            if math.hypot(p[0], p[1]) > TOL or max(abs(p[2]), abs(p[3])) > YAW_TOL:
                return self.halt("not centered at reference yaw")
            rows = [
                [v for t, v in batch if now - t <= MAX_PROBE_AGE] for batch in self.rows
            ]
            if min(map(len, rows)) < 4:
                return self.halt("insufficient spatially verified windows")
            choice = select_target_direction(rows)
            if choice is None:
                return self.halt("no directional confidence")
            goal = AXES[choice]
            route = self.route(goal)
            if not route:
                return self.halt("no measured clear route")
            for a, b, d in route:
                for op in (0, 1):
                    self.steps.append((a, b, d, op))
            self.phase = "active"
            self.start = now
            self.last_xy = p[:2]
            self.starting = True
        if now - self.start >= ROUTE_MS:
            return self.halt("route timeout")
        self.travel += math.dist(self.last_xy, p[:2])
        self.last_xy = p[:2]
        if self.travel > 1.25:
            return self.halt("measured travel budget")
        a, b, d, op = self.steps[0]
        if self.edge(a, b) != "clear":
            return self.halt("next edge blocked, unknown or expired")
        xy = (p[0] - a[0] * GRID, p[1] - a[1] * GRID, p[2], p[3])
        if op == 0 and guard["rotation_clear"] is not True:
            return self.halt("pivot sweep unavailable")
        if op == 1 and [list(a), list(b)] not in guard["clear_edges"]:
            return self.halt("current directed sweep unavailable")
        if self.starting and math.hypot(*xy[:2]) > TOL:
            return self.halt("waypoint continuity lost")
        if self.starting:
            self.seq += 1
        move, until, state = self.motion.step(
            self.seq if self.starting else 0,
            op,
            d,
            now,
            (f["pose_ms"], f["compass_ms"], gt),
            xy,
        )
        self.starting = False
        if state == "halted":
            return self.halt("motion supervisor halted")
        if state == "reached":
            self.steps.popleft()
            self.starting = True
            if op == 1:
                self.center = b
            if not self.steps:
                self.phase = "reached_step"
                self.reason = "measured waypoint reached"
        return self.result(
            move,
            min(until, self.start + ROUTE_MS, self.map[key(a, b)][0] + MAP_AGE)
            if until
            else 0,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-id", required=True)
    parser.add_argument("--decoy-id", required=True)
    args = parser.parse_args()
    search = Search(args.target_id, args.decoy_id)
    try:
        for line in sys.stdin:
            try:
                row = json.loads(line)
            except ValueError:
                print(json.dumps(search.halt("invalid JSON")), flush=True)
                break
            print(json.dumps(search.step(row)), flush=True)
    finally:
        search.close()


if __name__ == "__main__":
    main()
