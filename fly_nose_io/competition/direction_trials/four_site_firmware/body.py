"""Articulated robot surveys four waypoints using optical pose feedback, then asks the C++ nose for a heading."""

import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import random
import re
from statistics import median
import subprocess
import shlex
from contextlib import contextmanager

import mujoco
import numpy as np

from .recognition import Recognition

ASSET_PIN = "e00a6ab1495c421c0ed522cdf4eb1d3fc436c249"
GAIT_SHA = "bc016f3f7194d719b25b7147f1dd597b85084a1d7f758215b25c6f02d2afaea9"


def wrap(angle):
    return math.remainder(angle, math.tau)


DIRECTION = ("forward", "left", "back", "right")


def unit(angle):
    return np.array([math.cos(angle), math.sin(angle)])


def load(root, header):
    pin = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    if pin != ASSET_PIN or hashlib.sha256(header.read_bytes()).hexdigest() != GAIT_SHA:
        raise ValueError(
            "Bittle assets or gait table differ from the qualified version"
        )
    if mujoco.__version__ != "3.3.7":
        raise ValueError("expected MuJoCo 3.3.7")
    spec = importlib.util.spec_from_file_location("bittle_gaits", root / "gaits.py")
    gaits = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gaits)
    model = mujoco.MjModel.from_xml_path(str(root / "bittle.xml"))
    if abs(model.opt.timestep - 0.002) > 1e-10:
        raise ValueError("physics timestep must be 2 ms")
    tables = {}
    source = header.read_text()
    for action, name in (
        ("forward", "wkF"),
        ("back", "bkF"),
        ("left", "vtL"),
        ("right", "vtL"),
    ):
        body = re.search(r"const int8_t " + name + r"\[\][^{]*\{([^}]+)", source)[1]
        values = list(map(int, re.findall(r"-?\d+", body)))
        frames = np.array(values[4:]).reshape(values[0], 8)
        if action == "right":
            frames = frames[:, [1, 0, 3, 2, 5, 4, 7, 6]]
        tables[action] = np.array([gaits._convert_frame(frame) for frame in frames])
    return model, tables, gaits.STAND_CTRL


class Dog:
    def __init__(self, assets, initial_heading):
        self.model, self.tables, self.stand = assets
        self.data = mujoco.MjData(self.model)
        mujoco.mj_resetDataKeyframe(self.model, self.data, self.model.key("stand").id)
        self.data.qpos[3:7] = [
            math.cos(initial_heading / 2),
            0,
            0,
            math.sin(initial_heading / 2),
        ]
        self.data.ctrl[:] = self.stand
        mujoco.mj_step(self.model, self.data, nstep=500)
        self.start = self.xy.copy()
        self.initial_yaw = self.yaw
        self.frames = {key: 0 for key in self.tables}
        self.last_action = "stand"
        self.radio = None
        self.command_ticks = 0
        self.ticks = 0
        self.travel = 0.0
        self.pose_log = []
        self.max_tilt_deg = 0.0

    @property
    def xy(self):
        return self.data.qpos[:2]

    @property
    def yaw(self):
        w, x, y, z = self.data.qpos[3:7]
        return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))

    def step(self, action):
        if self.ticks >= 30000:
            raise RuntimeError("600 s simulated trial limit")
        if self.last_action != action:
            if self.last_action != "stand" and action != "stand":
                for _ in range(22):
                    self.step("stand")
            if action != "stand":
                self.frames[action] = 0
            self.last_action = action
        if self.radio is not None and action != "stand":
            if not self.radio.eligible(self.ticks):
                raise RuntimeError("target or decoy recognition/freshness lost")
            self.command_ticks += 1
        before = self.xy.copy()
        if action == "stand":
            goal = self.stand
        else:
            table = self.tables[action]
            goal = self.stand + 0.65 * (
                table[self.frames[action] % len(table)] - self.stand
            )
            self.frames[action] += 1
        self.data.ctrl[:] += np.clip(
            goal - self.data.ctrl, -math.radians(3), math.radians(3)
        )
        mujoco.mj_step(self.model, self.data, nstep=10)
        self.ticks += 1
        if self.radio is not None:
            self.radio.observe(self.ticks, self.xy)
        self.travel += float(np.linalg.norm(self.xy - before))
        w, x, y, z = self.data.qpos[3:7]
        tip = math.degrees(math.acos(max(-1.0, min(1.0, 1 - 2 * (x * x + y * y)))))
        self.max_tilt_deg = max(self.max_tilt_deg, tip)
        if tip > 30 or not np.isfinite(self.data.qpos).all():
            raise RuntimeError("body lost balance")
        if self.ticks % 25 == 0:
            self.pose_log.append(
                [
                    round(self.ticks * 0.02, 2),
                    *np.round(self.xy, 4),
                    round(self.yaw, 4),
                    action,
                ]
            )

    def face(self, goal_yaw):
        for _ in range(4000):
            error = wrap(goal_yaw - self.yaw)
            if abs(error) < math.radians(4):
                return
            self.step("left" if error > 0 else "right")
        raise RuntimeError("turn timed out")

    def go(self, waypoint, tolerance=0.026, limit=8500):
        # Optical localization in the simulation supplies robot pose only.
        # Reversing for waypoints behind the dog shortens unnecessary pivots.
        initial = waypoint - self.xy
        reverse = abs(
            wrap(math.atan2(initial[1], initial[0]) - self.yaw)
        ) > math.radians(105)
        end_tick = self.ticks + limit
        while self.ticks < end_tick:
            delta = waypoint - self.xy
            if np.linalg.norm(delta) <= tolerance:
                return
            desired = math.atan2(delta[1], delta[0]) + (math.pi if reverse else 0.0)
            if abs(wrap(desired - self.yaw)) > math.radians(32):
                self.face(desired)
                continue
            # Keep phase through small within-stride yaw oscillations.
            for _ in range(12):
                self.step("back" if reverse else "forward")
                if np.linalg.norm(waypoint - self.xy) <= tolerance:
                    return
        raise RuntimeError("survey waypoint timed out")

    def park(self, point, yaw):
        for _ in range(4):
            self.go(point)
            self.face(yaw)
            for _ in range(40):
                self.step("stand")
            if np.linalg.norm(point - self.xy) <= 0.052 and abs(
                wrap(yaw - self.yaw)
            ) <= math.radians(9):
                return
        raise RuntimeError("failed to establish a stable sampling pose")


class Radio:
    def __init__(self, target, decoy, condition, seed):
        self.emitters = (target, decoy)
        self.rng = random.Random(seed)
        self.condition = condition
        self.model = Recognition()
        self.last_seen = [-1000, -1000]
        self.samples = [[], []]
        self.latest = None
        self.pending = None

        self.wins = 0
        self.counts = {}

    def eligible(self, tick):
        return (
            self.wins >= 2
            and tick - min(self.last_seen) <= 37
            and self.latest is not None
            and tick - self.latest[0] < 150
        )

    def observe(self, tick, xy):
        # Each tick is 20 ms. Evaluate separately enrolled packet windows on the
        # deployed model and deliver its decision after 900 simulated ms.
        if tick % 75 == 0:
            pair = [
                round(2 * median(samples)) if samples else -32768
                for samples in self.samples
            ]
            choice, _, _ = self.model.evaluate(*pair)
            self.pending = (tick + 45, tick, pair, choice)
            self.samples = [[], []]
        if self.pending is not None and tick == self.pending[0]:
            _, end, pair, choice = self.pending
            self.pending = None
            self.latest = (end, pair, choice)
            self.wins = min(2, self.wins + 1) if choice == "target" else 0
            self.counts[choice] = self.counts.get(choice, 0) + 1
        if tick % 5 == 0:
            for role, level in enumerate(self.read(xy)):
                if level != -32768:
                    self.samples[role].append(round(level / 2))
                    self.last_seen[role] = tick

    def read(self, xy):
        # Synthetic 1.5 s medians, with separate enrolled role labels.
        result = []
        for role, point in enumerate(self.emitters):
            dbm = (-54 if role == 0 else -47) - 22 * math.log10(
                max(0.09, math.dist(xy, point))
            )
            if self.condition == "flat" and role == 0:
                dbm = -55.0
            if self.condition == "noisy":
                dbm += 3 * math.sin(
                    5 * xy[0] + 3 * xy[1] + 1.3 * role
                ) + self.rng.gauss(0, 1.7)
            missing = self.condition == "silent" and role == 0
            if self.condition == "noisy" and self.rng.random() < 0.1:
                missing = True
            result.append(-32768 if missing else round(2 * dbm))
        return result


@contextmanager
def decision_service(command):
    # The production bridge is a persistent ESP32 guest. Each line is one full
    # survey; only enrolled half-dBm readings traverse the boundary.
    with subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    ) as proc:

        def decide(matrix):
            proc.stdin.write(json.dumps(matrix) + "\n")
            proc.stdin.flush()
            line = proc.stdout.readline()
            if not line:
                raise RuntimeError("ESP32 decision bridge closed")
            value = int(line)
            if value not in (-1, 0, 1, 2, 3):
                raise RuntimeError("invalid ESP32 direction")
            return value

        try:
            yield decide
        finally:
            proc.stdin.close()
            proc.wait(timeout=15)
            if proc.returncode:
                raise RuntimeError("ESP32 decision bridge failed")


def survey(dog, radio, decide, centre, heading, radius):
    readings = []
    poses = []
    for side in range(4):
        waypoint = centre + radius * unit(heading + side * math.pi / 2)
        dog.park(waypoint, heading)
        parked = dog.ticks
        row = []
        while len(row) < 12:
            dog.step("stand")
            if np.linalg.norm(dog.xy - waypoint) > 0.055 or abs(
                wrap(heading - dog.yaw)
            ) > math.radians(10):
                raise RuntimeError("measured dwell outside pose tolerance")
            if (
                radio.latest
                and dog.ticks == radio.latest[0] + 45
                and radio.latest[0] - 75 >= parked
            ):
                _, pair, selection = radio.latest
                row.append([pair[0] if selection == "target" else -32768, pair[1]])
        readings.append(row)
        poses.append([*dog.xy, dog.yaw])
    dog.park(centre, heading)
    choice = decide([[pair[0] for pair in row] for row in readings])
    return choice, readings, poses


def trial(assets, decide, seed, bearing_deg, condition):
    rng = random.Random(seed)
    dog = Dog(assets, rng.uniform(-math.pi, math.pi))
    heading = dog.initial_yaw
    direction = heading + math.radians(bearing_deg)
    target = dog.start + 0.55 * unit(direction)
    decoy = dog.start + 0.42 * unit(direction + math.pi + 0.25)
    radio = Radio(target, decoy, condition, seed + 1)
    record = dict(
        seed=seed,
        condition=condition,
        bearing_deg=bearing_deg,
        initial_heading=heading,
        target=target.tolist(),
        decoy=decoy.tolist(),
        rounds=[],
    )
    dog.radio = radio
    try:
        for _ in range(75 * 3 + 45):
            dog.step("stand")
        if not radio.eligible(dog.ticks):
            raise RuntimeError("target or decoy absent at initial recognition gate")
        for radius, step in ((0.31, 0.32), (0.20, 0.20)):
            centre = dog.xy.copy()
            choice, windows, poses = survey(dog, radio, decide, centre, heading, radius)
            result = dict(
                centre=centre.tolist(),
                reference_yaw=heading,
                choice=choice,
                raw_enrolled_windows=windows,
                measured_poses=poses,
            )
            record["rounds"].append(result)
            if choice == -1:
                record["outcome"] = "abstained"
                break
            desired = heading + choice * math.pi / 2
            dog.face(desired)
            result["achieved_yaw_error_deg"] = math.degrees(wrap(desired - dog.yaw))
            # The hidden target enters neither the pose navigator nor its waypoint.
            waypoint = centre + step * unit(desired)
            dog.go(waypoint)
            for _ in range(35):
                dog.step("stand")
            result["post_step_target_range_m"] = math.dist(dog.xy, target)
            heading = dog.yaw
        else:
            record["outcome"] = "two_chosen_steps"
    except RuntimeError as exc:
        record["outcome"] = str(exc)
    finally:
        dog.radio = None
        radio.model.close()
    record["model_decisions"] = radio.counts
    record["moving_ticks"] = dog.command_ticks
    record.update(
        final_target_m=math.dist(dog.xy, target),
        final_decoy_m=math.dist(dog.xy, decoy),
        final_xy=dog.xy.tolist(),
        max_body_tilt_deg=dog.max_tilt_deg,
        simulated_s=dog.ticks * 0.02,
        path_m=dog.travel,
        trace=dog.pose_log,
    )
    return record


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("gait_header", type=Path)
    p.add_argument(
        "--decision-command",
        required=True,
        help="Persistent JSON-line ESP32 or test bridge command",
    )
    p.add_argument("output", type=Path)
    p.add_argument(
        "--angles", type=float, nargs="+", default=[0, 90, 180, -90, 35, 125, -145, -55]
    )
    p.add_argument(
        "--conditions",
        nargs="+",
        choices=["clear", "noisy", "flat", "silent"],
        default=["clear", "noisy", "flat", "silent"],
    )
    args = p.parse_args()
    assets = load(args.model, args.gait_header)
    with (
        decision_service(shlex.split(args.decision_command)) as decide,
        args.output.open("x") as out,
    ):
        for cond in args.conditions:
            for i, angle in enumerate(args.angles):
                record = trial(assets, decide, 92100 + i, angle, cond)
                out.write(json.dumps(record, separators=(",", ":")) + "\n")
                out.flush()
                print(
                    cond,
                    angle,
                    record["outcome"],
                    [r["choice"] for r in record["rounds"]],
                    round(record["final_target_m"], 3),
                    round(record["simulated_s"], 1),
                    flush=True,
                )
