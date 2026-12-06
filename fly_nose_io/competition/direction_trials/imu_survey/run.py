"""Timed Bittle gait survey with onboard simulated gyro and radio, no XY feedback."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import numpy as np
from ..four_site_firmware import body


class ImuController:
    """Its only external inputs are one gait tick, radio status and the local IMU."""

    def __init__(self, step, sensors):
        self.tick_robot = step
        self.sensors = sensors
        self.yaw = 0.0
        self.ticks = 0
        self.last = "stand"
        self.peak_accel = 0.0
        self.roll = self.pitch = 0.0
        self.bias = 0.0

    def tick(self, cmd):
        if self.ticks >= 30000:
            raise RuntimeError("600 s supervisor timeout")
        if self.last != "stand" and cmd != self.last and cmd != "stand":
            for _ in range(22):
                self.tick("stand")
        self.tick_robot(cmd)
        self.last = cmd
        self.ticks += 1
        gyro, accel = self.sensors()
        gx, gy, gz = gyro
        gz += self.bias
        ax, ay, az = accel
        # Complementary tilt estimate plus body-to-horizontal yaw rate.
        ar = math.atan2(ay, az)
        ap = math.atan2(-ax, math.hypot(ay, az))
        r, p = self.roll, self.pitch
        self.roll = (
            0.97
            * (r + 0.02 * (gx + math.tan(p) * (gy * math.sin(r) + gz * math.cos(r))))
            + 0.03 * ar
        )
        self.pitch = (
            0.97 * (p + 0.02 * (gy * math.cos(r) - gz * math.sin(r))) + 0.03 * ap
        )
        self.yaw = math.remainder(
            self.yaw + 0.02 * (gy * math.sin(r) + gz * math.cos(r)) / math.cos(p),
            math.tau,
        )
        self.peak_accel = max(self.peak_accel, math.sqrt(ax * ax + ay * ay + az * az))

    def face(self, goal):
        for _ in range(3800):
            err = math.remainder(goal - self.yaw, math.tau)
            if abs(err) < math.radians(4):
                return
            self.tick("left" if err > 0 else "right")
        raise RuntimeError("turn timed out")

    def leg(self, heading, gait, frames):
        self.face(heading)
        for i in range(frames):
            if i % 25 == 0 and abs(
                math.remainder(self.yaw - heading, math.tau)
            ) > math.radians(14):
                self.face(heading)
            self.tick(gait)
        for _ in range(25):
            self.tick("stand")


def setup(model, header, yaw):
    dog = body.Dog(body.load(model, header), yaw)

    def sensors():
        return dog.data.sensor("imu_gyro").data, dog.data.sensor("imu_accel").data

    return dog, ImuController(dog.step, sensors)


def calibrate(model, header):
    # Prior model-only speed calibration; field trials have no access to these poses.
    values = {}
    for gait, sign in (("forward", 1), ("back", -1)):
        dog, c = setup(model, header, 0.47)
        c.leg(0.0, gait, 500)
        delta = dog.xy - dog.start
        projected = sign * float(delta @ body.unit(dog.initial_yaw))
        if projected <= 0:
            raise RuntimeError("gait lacks requested longitudinal authority")
        ticks = int(round(0.31 * 500 / projected))
        values[gait] = dict(
            projected_m=projected,
            lateral_m=float(delta @ body.unit(dog.initial_yaw + math.pi / 2)),
            requested_ticks=ticks,
            physical_seconds=c.ticks * 0.02,
        )
    return values


def run_case(args):
    (
        model,
        header,
        decider,
        cal,
        seed,
        bearing,
        condition,
        bias,
        return_scale,
        qemu,
        guest,
    ) = args
    dog, c = setup(model, header, random.Random(seed).uniform(-math.pi, math.pi))
    c.bias = math.radians(bias)
    initial = dog.initial_yaw
    start = dog.start.copy()
    target = start + 0.55 * body.unit(initial + math.radians(bearing))
    decoy = start + 0.42 * body.unit(initial + math.radians(bearing) + math.pi + 0.25)
    radio = body.Radio(target, decoy, condition, seed + 1)
    dog.radio = radio
    row = dict(
        seed=seed,
        bearing_deg=bearing,
        gyro_bias_deg_s=bias,
        return_timing_scale=return_scale,
        condition=condition,
        true_start_yaw=initial,
        choice=None,
        reached=False,
        dwell_xy=[],
        dwell_error_m=[],
        yaw_error_deg=[],
        outcome="timeout",
    )
    try:
        while c.ticks < 300 and not radio.eligible(dog.ticks):
            c.tick("stand")
        if not radio.eligible(dog.ticks):
            raise RuntimeError("recognition unavailable")
        matrix = []
        for side in range(4):
            axis = (side % 2) * math.pi / 2
            outward = "forward" if side < 2 else "back"
            inward = "back" if outward == "forward" else "forward"
            c.leg(axis, outward, cal[outward]["requested_ticks"])
            c.face(0)
            # Independent scorer reads XY and true yaw here. The controller does not.
            row["dwell_xy"].append(dog.xy.tolist())
            row["dwell_error_m"].append(
                float(
                    np.linalg.norm(
                        dog.xy
                        - (start + 0.31 * body.unit(initial + side * math.pi / 2))
                    )
                )
            )
            row["yaw_error_deg"].append(
                math.degrees(math.remainder(dog.yaw - initial - c.yaw, math.tau))
            )
            entry = dog.ticks
            previous = -1
            signals = []
            while len(signals) < 12:
                c.tick("stand")
                if radio.latest is None:
                    continue
                t, pair, selection = radio.latest
                if t - 75 >= entry and t != previous:
                    signals.append(pair[0] if selection == "target" else -32768)
                    previous = t
            matrix.append(signals)
            c.leg(axis, inward, round(return_scale * cal[inward]["requested_ticks"]))
            c.face(0)
        row["return_error_m"] = float(np.linalg.norm(dog.xy - start))
        payload = " ".join(str(v) for line in matrix for v in line)
        native = int(
            subprocess.check_output([decider], input=(payload + "\n").encode())
        )
        bridge = Path(body.__file__).resolve().parents[1] / "xtensa_emulator/bridge.py"
        with tempfile.TemporaryDirectory() as tmp:
            receipt = Path(tmp) / "receipt"
            reply = subprocess.check_output(
                [
                    sys.executable,
                    str(bridge),
                    "--qemu",
                    str(qemu),
                    "--build",
                    str(guest),
                    "--audit",
                    str(receipt),
                ],
                input=(json.dumps(matrix) + "\n").encode(),
                timeout=25,
            )
            choice = int(reply)
            row["guest"] = json.loads(receipt.read_text())
            row["matrix_half_dbm"] = matrix
        if native != choice:
            raise RuntimeError("native and Xtensa decisions disagree")
        row["choice"] = choice
        row["correct"] = choice == int(round(bearing / 90.0)) % 4
        if choice >= 0:
            dist0 = float(np.linalg.norm(dog.xy - target))
            c.leg(
                choice * math.pi / 2,
                "forward",
                round(0.20 / 0.31 * cal["forward"]["requested_ticks"]),
            )
            dist1 = float(np.linalg.norm(dog.xy - target))
            row["chosen_step_progress_m"] = dist0 - dist1
            row["reached"] = dist1 < 0.10
        row["outcome"] = "choice" if choice >= 0 else "abstained"
    except RuntimeError as e:
        row["outcome"] = str(e)
    finally:
        radio.model.close()
    row["truth"] = dict(
        initial_xy_m=start.tolist(),
        final_xy_m=dog.xy.tolist(),
        target_xy_m=target.tolist(),
        decoy_xy_m=decoy.tolist(),
        final_target_m=math.dist(dog.xy, target),
        final_decoy_m=math.dist(dog.xy, decoy),
        commanded_ticks=dog.command_ticks,
        peak_tilt_deg=dog.max_tilt_deg,
    )
    row["elapsed_s"] = round(0.02 * c.ticks, 3)
    row["peak_accel_m_s2"] = round(c.peak_accel, 3)
    return row


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("header", type=Path)
    p.add_argument("--jobs", type=int, default=6)
    p.add_argument("--qemu", type=Path, required=True)
    p.add_argument("--guest", type=Path, required=True)
    a = p.parse_args()
    cal = calibrate(a.model, a.header)
    print(json.dumps({"calibration": cal}), flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        picker = Path(tmp) / "choose"
        subprocess.run(
            [
                "c++",
                "-std=c++11",
                "-O2",
                str(Path(body.__file__).with_name("driver.cpp")),
                "-o",
                picker,
            ],
            check=True,
        )
        cases = [
            (92100, 12, "clear"),
            (92101, 81, "clear"),
            (92102, 170, "clear"),
            (92103, -77, "clear"),
            (92100, 12, "noisy"),
            (92100, 12, "flat"),
            (92100, 12, "silent"),
        ]
        cases = [(*t, 0.0, 1.0) for t in cases] + [
            (92104, 35, "clear", 0.0, 1.0),
            (92105, 125, "clear", 0.0, 1.0),
            (92106, -145, "clear", 0.0, 1.0),
            (92107, -55, "clear", 0.0, 1.0),
            (92104, 35, "clear", 0.25, 1.0),
            (92104, 35, "clear", 0.0, 1.2),
        ]
        with ProcessPoolExecutor(max_workers=a.jobs) as pool:
            for r in pool.map(
                run_case,
                [(a.model, a.header, picker, cal, *t, a.qemu, a.guest) for t in cases],
            ):
                print(json.dumps(r), flush=True)


if __name__ == "__main__":
    main()
