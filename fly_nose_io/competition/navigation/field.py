"""Independent seeded room and radio conditions shared across navigation methods."""

import json
import math
import random
from pathlib import Path
from zipfile import ZipFile

from fly_nose_io.simulation.openplan import obstacles
from fly_nose_io.simulation.room import DECOY, TARGET

ROOT = Path(__file__).resolve().parents[3]
ZIP = ROOT / "fly_nose_io/rooms/50x10kh6/openplan3d-project.zip"
ARENA = (-1.39, 3.61, 5.02, 9.60)
WINDOW_MS = 500
HORIZON = 45_000


class Arena:
    def __init__(self):
        with ZipFile(ZIP) as z:
            boxes = obstacles(json.loads(z.read("plan.json")), doors_open=False)
        lx, ly, hx, hy = ARENA
        # A bounding circle includes every corner of each oriented rectangle.
        self.boxes = [
            b
            for b in boxes
            if lx - math.hypot(b.width, b.depth) / 2
            <= b.cx
            <= hx + math.hypot(b.width, b.depth) / 2
            and ly - math.hypot(b.width, b.depth) / 2
            <= b.cy
            <= hy + math.hypot(b.width, b.depth) / 2
        ]

    def clearance(self, pos):
        x, y = pos
        lx, ly, hx, hy = ARENA
        return min(
            x - lx, hx - x, y - ly, hy - y, *(b.clearance(x, y) for b in self.boxes)
        )

    def pose(self, rng):
        lx, ly, hx, hy = ARENA
        while True:
            xy = (rng.uniform(lx, hx), rng.uniform(ly, hy))
            if self.clearance(xy) > 0.32:
                return xy


class Field:
    def __init__(self, arena, seed):
        rng = random.Random(seed)
        while True:
            self.start, self.target = arena.pose(rng), arena.pose(rng)
            if not 0.9 <= math.dist(self.start, self.target) <= 1.8:
                continue
            ray = [
                tuple(a + k / 40 * (b - a) for a, b in zip(self.start, self.target))
                for k in range(41)
            ]
            if all(arena.clearance(p) > 0.32 for p in ray):
                break
        self.decoy = arena.pose(rng)
        self.heading = rng.uniform(-math.pi, math.pi)
        self.forward_speed = rng.uniform(0.56, 0.64)
        self.exponent = rng.uniform(1.7, 2.5)
        self.power = {TARGET: rng.uniform(-66, -57), DECOY: rng.uniform(-56, -49)}
        self.phase = {
            s: [rng.uniform(0, math.tau) for _ in range(2)] for s in self.power
        }
        self.events = {}
        for session in (TARGET, DECOY):
            burst = False
            for start in range(0, HORIZON, WINDOW_MS):
                burst = rng.random() < (0.4 if burst else 0.025)
                for i in range(5):
                    t = start + 50 + i * 100
                    received = rng.random() > 0.08
                    noise = rng.gauss(0, 1.2)
                    if received and not burst:
                        self.events[t, session] = noise

    def packets(self, now, pos):
        for session, source in ((TARGET, self.target), (DECOY, self.decoy)):
            noise = self.events.get((now, session))
            if noise is None:
                continue
            a, b = self.phase[session]
            shadow = 1.5 * math.sin(1.7 * pos[0] + 0.8 * pos[1] + a) + math.sin(
                0.6 * pos[0] - 2.1 * pos[1] + b
            )
            distance = math.hypot(math.dist(pos, source), 0.15)
            level = (
                self.power[session]
                - 10 * self.exponent * math.log10(distance)
                + shadow
                + noise
            )
            yield {
                "type": "packet",
                "timestamp_ms": now,
                "session_id": session,
                "rssi_dbm": round(level),
            }
