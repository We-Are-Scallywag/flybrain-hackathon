"""Steering policies. Each callable sees only the observation and its own request history."""

import math
from functools import lru_cache

import numpy as np
from fly_nose.encoder import Advert
from fly_nose.model import FlyNose, Smell, load_variant

from fly_nose_io.simulation.room import TARGET


def request(action, duration=250):
    return {"action": action, "duration_ms": 0 if action == "stop" else duration}


class CachedFly:
    """Cache input-dependent neural activity; use Brian's calibrated readout for each teach."""

    def __init__(self):
        self.model = model = FlyNose(load_variant("connectome"), seed=0)

        @lru_cache(maxsize=512)
        def activity(adverts):
            return model._sniff_batch([list(adverts)])

        self.activity = activity

    def learn(self, adverts):
        kc, _ = self.activity(tuple(adverts))
        self.model.pattern = kc[:, 0].copy()

    def sniff(self, adverts):
        kc, intensity = self.activity(tuple(adverts))
        return Smell(kc[:, 0], float(intensity[0]), float(self.model._approach(kc)[0]))


class Probe:
    def __init__(self, margin):
        self.margin = margin
        self.previous = None
        self.last_action = None

    def __call__(self, observation):
        level = observation["median_rssi_dbm"]
        if level is None:
            self.last_action = "stop"
            return request("stop")
        previous, self.previous = self.previous, level
        if previous is None:
            return None
        falling = self.last_action == "forward" and level < previous - self.margin
        self.last_action = "left" if falling else "forward"
        return request(self.last_action)


class Fit:
    """Profile out unknown transmit power for each candidate emitter position."""

    def __init__(self):
        axis = np.arange(-30, 31) * 0.08
        self.x, self.y = np.meshgrid(axis, axis)
        self.total = np.zeros_like(self.x)
        self.square = np.zeros_like(self.x)
        self.count = 0
        self.visits = set()

    def add(self, x, y, level):
        cell = (round(x / 0.06), round(y / 0.06))
        if cell in self.visits:
            return
        self.visits.add(cell)
        # A common unknown reference power adds a constant to all samples.
        # RSSI = P0 - 20 log10(distance); use a 0.12 m regularization near the origin.
        power = level + 10 * np.log10((self.x - x) ** 2 + (self.y - y) ** 2 + 0.12**2)
        self.total += power
        self.square += power**2
        self.count += 1

    def estimate(self):
        index = np.argmin(self.square - self.total**2 / self.count)
        return float(self.x.flat[index]), float(self.y.flat[index])


class ActiveProbe:
    def __init__(self, length, model=None, gate=0.0):
        self.fit = Fit()
        self.model = model
        self.gate = gate
        self.pos = [0.0, 0.0]
        self.taught = False
        self.last = None
        self.survey = ["forward"] * length + ["left"] * 2 + ["forward"] * length
        self.probes = 0

    def __call__(self, obs):
        # Integrate the previous request from nominal gait calibration and observed heading.
        if self.last is not None:
            heading, distance = self.last
            self.pos[0] += distance * math.cos(heading)
            self.pos[1] += distance * math.sin(heading)
            self.last = None
        level = obs["median_rssi_dbm"]
        if level is None or not obs["heading_valid"]:
            return request("stop")
        adverts = [Advert((f"uuid:{TARGET}",), level)]
        if self.model and not self.taught:
            self.model.learn(adverts)
        if self.model is None or self.model.sniff(adverts).approach >= self.gate:
            self.fit.add(*self.pos, level)
        if not self.taught:
            self.taught = True
            return None
        heading = obs["heading_rad"]
        duration = 250
        if self.survey:
            action = self.survey.pop(0)
        else:
            tx, ty = self.fit.estimate() if self.fit.count else self.pos
            dx, dy = tx - self.pos[0], ty - self.pos[1]
            angle = math.remainder(math.atan2(dy, dx) - heading, math.tau)
            # At an estimated emitter position the receiver may still be outside the true goal.
            # Use alternating triangular displacement probes to acquire fresh spatial samples.
            if math.hypot(dx, dy) < 0.09 or self.fit.count < 3:
                self.probes += 1
                self.survey = ["forward", "forward"]
                action = "left" if self.probes % 2 else "right"
            elif abs(angle) > 0.09:
                action = "left" if angle > 0 else "right"
                duration = max(1, min(250, round(abs(angle) * 1000 / math.pi)))
            else:
                action = "forward"
                duration = max(1, min(250, round(math.hypot(dx, dy) * 1000 / 0.6)))
        if action == "forward":
            self.last = (heading, 0.6 * duration / 1000)
        return request(action, duration)
