"""Score a single step after simulated scans at four points.

The dog starts at the origin, target at (+d,0), decoy at (-d,0). Its heading is
unknown to the policy. Each probe assumes exact displacement and return with
unchanged heading. From center the four round trips would travel 2.8 m, which
is excluded from the 0.2 m scored step. These are synthetic paired window
medians and missing values. No actual robot motion or RF capture is modeled.
"""
import argparse
from dataclasses import asdict, dataclass
import json
import math
import random

from .policy import select_direction

PROBE_RADIUS_M = 0.35
STEP_M = 0.20
SAMPLES = 12
# (label, path loss exponent, fixed per-location shadow SD dB, window residual SD dB, loss probability)
CONDITIONS = (
    ("smooth", 2.0, 0.0, 0.0, 0.0),
    ("mild", 2.4, 1.0, 2.0, 0.1),
    ("noisy", 1.6, 3.0, 5.0, 0.35),
    ("range_independent", 0.0, 4.0, 1.0, 0.1),
)


@dataclass(frozen=True)
class World:
    target_m: float
    decoy_m: float
    heading_rad: float

    def position(self, direction, radius):
        theta = self.heading_rad + direction * math.pi / 2
        return radius * math.cos(theta), radius * math.sin(theta)

    def gain_m(self, choice):
        if choice is None:
            return 0.0
        if type(choice) is not int or not 0 <= choice < 4:
            raise ValueError(f"invalid direction {choice!r}")
        x, y = self.position(choice, STEP_M)
        return self.target_m - math.hypot(x - self.target_m, y)


def make_world(seed):
    rng = random.Random(f"geometry:{seed}")
    return World(rng.uniform(1.1, 2.4), -rng.uniform(1.1, 2.4), rng.uniform(0, math.tau))


def scans(world, seed, condition):
    _, exponent, shadow_sd, window_sd, loss = condition
    rng = random.Random(f"radio:{seed}")
    views = []
    for direction in range(4):
        x, y = world.position(direction, PROBE_RADIUS_M)
        # Fixed per-device, per-location multipath surrogate shared by all reports in a view.
        means = [power - 10 * exponent * math.log10(math.hypot(x - source, y)) + rng.gauss(0, shadow_sd)
                 for power, source in ((-52, world.target_m), (-46, world.decoy_m))]
        view = []
        for _ in range(SAMPLES):
            pair = []
            for mean in means:
                rssi = round(mean + rng.gauss(0, window_sd))
                pair.append(None if rng.random() < loss else rssi)
            view.append(tuple(pair))
        views.append(view)
    return views


def negative_cases():
    # The decoy carries a strong spatial gradient in the target-absent case.
    return {
        "dropout": [[(None, None)] * SAMPLES for _ in range(4)],
        "equal": [[(-55, -43)] * SAMPLES for _ in range(4)],
        "decoy_only": [[(None, -35 - 5 * direction)] * SAMPLES for direction in range(4)],
    }


def trials(first_seed, count, condition):
    for seed in range(first_seed, first_seed + count):
        world = make_world(seed)
        observations = scans(world, seed, condition)
        # No pose, seed, beacon coordinates or post-step scores cross the decision boundary.
        choices = {"policy": select_direction(observations), "forward": 0,
                   "random": random.Random(f"baseline:{seed}").randrange(4)}
        yield {"seed": seed, "world": asdict(world), "choices": choices,
               "gain_m": {key: world.gain_m(choice) for key, choice in choices.items()}}


def summarize(records):
    result = {}
    for name in ("policy", "forward", "random"):
        gains = [r["gain_m"][name] for r in records]
        result[name] = {
            "n": len(records),
            "abstained": sum(r["choices"][name] is None for r in records),
            "closer": sum(gain > 0 for gain in gains),
            "mean_target_distance_reduction_m": round(sum(gains) / len(gains), 5),
        }
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--trials", type=int, default=400)
    p.add_argument("--first-seed", type=int, default=1000)
    p.add_argument("--per-trial", action="store_true", help="print all paired decisions as JSONL")
    args = p.parse_args()
    if args.trials < 1:
        p.error("positive --trials required")
    for condition in CONDITIONS:
        records = list(trials(args.first_seed, args.trials, condition))
        if args.per_trial:
            for row in records:
                print(json.dumps({"source": "simulation", "condition": condition[0], **row}))
        print(json.dumps({"source": "simulation", "condition": condition[0],
                          "path_loss_exponent": condition[1], "location_shadow_sd_db": condition[2],
                          "window_noise_sd_db": condition[3], "window_missing_probability": condition[4],
                          "outcomes": summarize(records)}))
    print(json.dumps({"source": "simulation", "negative_choices": {
        key: select_direction(views) for key, views in negative_cases().items()}}))


if __name__ == "__main__":
    main()
