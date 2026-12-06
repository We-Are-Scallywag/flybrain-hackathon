"""Synthetic point robot with four out-and-back radio probes before each decision.

The center and probe poses are reached exactly. Translations cost horizontal path
length, turns and stationary sampling cost zero distance. The test ends at first
geometric target contact, even mid-probe (an oracle termination rule)."""
import argparse
import json
import math
import random
from statistics import mean

from . import policy
from .sim import CONDITIONS, PROBE_RADIUS_M, SAMPLES, STEP_M, make_world

RADIUS_M = 0.20
BUDGET_M = 54.0
CASES = (*CONDITIONS, ("target_missing", 2.4, 1.0, 2.0, 0.1))
CONTROLLERS = ("target_policy", "forward", "random", "oracle", "forward_no_probe", "random_no_probe")


class Field:
    """Each beacon has an independent, persistent spatial shadow."""
    def __init__(self, seed, profile):
        self.world = make_world(seed)
        self.profile = profile
        rng = random.Random(f"shadow:{seed}")
        self.waves = []
        for _ in range(2):
            waves = []
            for _ in range(4):
                angle = rng.uniform(0, math.tau)
                k = math.tau / rng.uniform(0.4, 1.4)
                waves.append((k * math.cos(angle), k * math.sin(angle), rng.uniform(0, math.tau)))
            self.waves.append(waves)

    def strengths(self, x, y):
        _, exponent, shadow_sd, _, _ = self.profile
        sources = ((-52, self.world.target_m), (-46, self.world.decoy_m))
        strengths = []
        for (power, sx), waves in zip(sources, self.waves):
            shadow = sum(math.sin(kx * x + ky * y + phase) for kx, ky, phase in waves)
            shadow *= shadow_sd * math.sqrt(2 / len(waves))
            distance = max(0.10, math.hypot(x - sx, y))
            strengths.append(power - 10 * exponent * math.log10(distance) + shadow)
        return strengths

    def view(self, x, y, rng):
        means = self.strengths(x, y)
        samples = []
        for _ in range(SAMPLES):
            pair = []
            for role, level in enumerate(means):
                received = rng.random() >= self.profile[4]
                strength = round(level + rng.gauss(0, self.profile[3]))
                off = self.profile[0] == "target_missing" and role == 0
                pair.append(strength if received and not off else None)
            samples.append(tuple(pair))
        return samples


def first_contact(start, end, beacon_x):
    """First fractional arclength entering the scoring circle along this segment."""
    x, y = start[0] - beacon_x, start[1]
    dx, dy = end[0] - start[0], end[1] - start[1]
    c = x * x + y * y - RADIUS_M**2
    if c <= 0:
        return 0.0
    a = dx * dx + dy * dy
    if a == 0:
        return None
    b = x * dx + y * dy
    disc = b * b - a * c
    if disc >= 0:
        t = (-b - math.sqrt(disc)) / a
        if 0 <= t <= 1:
            return t
    return None


class Path:
    def __init__(self, world, budget):
        self.world, self.budget = world, budget
        self.xy = (0.0, 0.0)
        self.distance = self.probe_distance = 0.0
        self.arrival = None
        self.decoy_near = False

    def move(self, destination, phase):
        start = self.xy
        step = math.dist(start, destination)
        usable = min(step, max(0.0, self.budget - self.distance))
        if step == 0:
            return
        dx, dy = (d - s for s, d in zip(start, destination))
        end = (start[0] + dx * usable / step, start[1] + dy * usable / step)
        hit = first_contact(start, end, self.world.target_m)
        if hit is not None:
            self.arrival = phase
            end = tuple(s + hit * (e - s) for s, e in zip(start, end))
        if first_contact(start, end, self.world.decoy_m) is not None:
            self.decoy_near = True
        travel = math.dist(start, end)
        self.xy = end
        self.distance += travel
        if phase == "probe":
            self.probe_distance += travel

    def done(self):
        return self.arrival is not None or self.distance >= self.budget - 1e-9


def run(seed, profile, controller, budget=BUDGET_M):
    if controller not in CONTROLLERS or not math.isfinite(budget) or budget <= 0:
        raise ValueError("unknown controller or invalid budget")
    field = Field(seed, profile)
    world = field.world
    path = Path(world, budget)
    axes = [world.position(i, 1.0) for i in range(4)]
    random_choices = random.Random(f"directions:{seed}")
    rounds = abstained = 0
    loss_stop = False
    while not path.done():
        rounds += 1
        center = path.xy
        # All six methods receive the same role-specific presence gate.
        if not any(t is not None for t, _ in field.view(*center, random.Random(f"center:{seed}:{rounds}"))):
            loss_stop = True
            break
        probes = []
        if not controller.endswith("_no_probe"):
            for i, (dx, dy) in enumerate(axes):
                path.move((center[0] + dx * PROBE_RADIUS_M, center[1] + dy * PROBE_RADIUS_M), "probe")
                if path.done():
                    break
                # Identical seeds generate paired measurement errors for matching round/view.
                probes.append(field.view(*path.xy, random.Random(f"view:{seed}:{rounds}:{i}")))
                path.move(center, "probe")
                if path.done():
                    break
            if path.done():
                break
        candidates = [(center[0] + dx * STEP_M, center[1] + dy * STEP_M) for dx, dy in axes]
        if controller == "target_policy":
            choice = policy.select_target_direction(probes)
        elif controller.startswith("forward"):
            choice = 0
        elif controller.startswith("random"):
            choice = random_choices.randrange(4)
        else:
            choice = min(range(4), key=lambda i: math.dist(candidates[i], (world.target_m, 0)))
        if choice is None:
            abstained += 1
        else:
            path.move(candidates[choice], "step")
    outcome = "arrival" if path.arrival else ("target_missing" if loss_stop else "budget_timeout")
    return dict(seed=seed, controller=controller, condition=profile[0], outcome=outcome,
                arrival_phase=path.arrival, decoy_near=path.decoy_near,
                travel_m=path.distance, probe_travel_m=path.probe_distance,
                rounds=rounds, abstentions=abstained)


def summarize(records):
    return {
        "n": len(records), "probe_arrivals": sum(r["arrival_phase"] == "probe" for r in records),
        "step_arrivals": sum(r["arrival_phase"] == "step" for r in records),
        "decoy_near": sum(r["decoy_near"] for r in records),
        "budget_timeouts": sum(r["outcome"] == "budget_timeout" for r in records),
        "no_target_stops": sum(r["outcome"] == "target_missing" for r in records),
        "mean_travel_m": round(mean(r["travel_m"] for r in records), 3),
        "mean_probe_travel_m": round(mean(r["probe_travel_m"] for r in records), 3),
        "abstained_decisions": sum(r["abstentions"] for r in records),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--trials", type=int, default=100)
    p.add_argument("--first-seed", type=int, default=2000)
    p.add_argument("--per-trial", action="store_true")
    args = p.parse_args()
    if args.trials < 1:
        p.error("positive --trials required")
    for profile in CASES:
        for controller in CONTROLLERS:
            records = [run(seed, profile, controller)
                       for seed in range(args.first_seed, args.first_seed + args.trials)]
            if args.per_trial:
                for row in records:
                    print(json.dumps({"source": "simulation", **row}))
            print(json.dumps({"source": "simulation", "condition": profile[0],
                              "controller": controller, **summarize(records)}))


if __name__ == "__main__":
    main()
