"""Close the radio/decision/motion loop on the free-body, eight-actuator V1 MJCF."""

import argparse
import gzip
import importlib.util
import io
import json
import math
import subprocess
import time
from pathlib import Path

import mujoco
import numpy as np
from fly_nose.model import FlyNose, load_variant

from fly_nose_io.actuator.mock import MockActuator
from fly_nose_io.competition.navigation.policies import Probe
from fly_nose_io.integration.circuit import CircuitPolicy
from fly_nose_io.replay import windows
from fly_nose_io.simulation.room import DECOY, TARGET

HERE = Path(__file__).parent
PIN = "e00a6ab1495c421c0ed522cdf4eb1d3fc436c249"
GAITS = {"forward": "wkF", "left": "vtL", "right": "vtR"}
CASES = {
    "aligned": (0.24, 0.0),
    "lateral": (0.0, 0.24),
    "obstacle": (0.8, 0.0),
    "loss": (0.8, 0.0),
}


def load_source(root):
    rev = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    if rev != PIN or mujoco.__version__ != "3.3.7":
        raise ValueError("pin MuJoCo and MJCF to the documented versions")
    loader = importlib.util.spec_from_file_location(
        "upstream_bittle_gaits", root / "gaits.py"
    )
    gaits = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(gaits)
    controls = {
        k: gaits.convert_gait(v) for k, v in GAITS.items() if v in gaits.list_gaits()
    }
    model = mujoco.MjModel.from_xml_path(str(root / "bittle.xml"))
    if model.opt.timestep != 0.002:
        raise ValueError("fixture needs 2 ms simulation steps")
    return model, controls, gaits.STAND_CTRL


class Body:
    def __init__(self, model, controls, stand, *, resume_phase=False):
        self.model = model
        self.data = mujoco.MjData(model)
        self.controls = controls
        self.stand = stand
        mujoco.mj_resetDataKeyframe(model, self.data, model.key("stand").id)
        self.data.ctrl[:] = stand
        mujoco.mj_step(model, self.data, nstep=500)
        self.last_motion = "stop"
        self.phase_start = 0
        self.resume_phase = resume_phase
        self.active_ms = {action: 0 for action in controls}
        self.path = 0.0
        self.initial = self.pose()

    def pose(self):
        x, y = self.data.qpos[:2]
        w, qx, qy, qz = self.data.qpos[3:7]
        yaw = math.atan2(2 * (w * qz + qx * qy), 1 - 2 * (qy * qy + qz * qz))
        return [float(x), float(y), yaw]

    def advance(self, now, motion):
        if self.last_motion != motion:
            self.phase_start = now
        self.last_motion = motion
        if motion == "stop":
            self.data.ctrl[:] = self.stand
        else:
            frames = self.controls[motion]
            elapsed = (
                self.active_ms[motion] if self.resume_phase else now - self.phase_start
            )
            self.data.ctrl[:] = frames[(elapsed // 20) % len(frames)]
            self.active_ms[motion] += 2
        before = self.data.qpos[:2].copy()
        mujoco.mj_step(self.model, self.data)
        self.path += math.dist(before, self.data.qpos[:2])

    def relative(self, pose):
        x, y = np.asarray(pose[:2]) - self.initial[:2]
        yaw0 = self.initial[2]
        return [
            x * math.cos(yaw0) + y * math.sin(yaw0),
            -x * math.sin(yaw0) + y * math.cos(yaw0),
            math.remainder(pose[2] - yaw0, math.tau),
        ]


def tail(body, now):
    base = body.pose()
    length = body.path
    peak = 0.0
    for t in range(now, now + 1000, 2):
        body.advance(t, "stop")
        peak = max(peak, math.dist(body.pose()[:2], base[:2]))
    return {
        "after_1s_path_mm": (body.path - length) * 1000,
        "after_1s_max_excursion_mm": peak * 1000,
        "tail_final_pose": body.pose(),
    }


def primitives(source):
    results = []
    for action in ("forward", "left"):
        for dur in (250, 500, 5000):
            body = Body(*source)
            actor = MockActuator()
            start = time.perf_counter()
            for t in range(0, dur, 2):
                state = actor.update_safety(
                    t, obstacle=False, stop=False, signal_ok=True
                )
                period = dur if dur <= 500 else 250
                if t % period == 0:
                    actor.arm(t)
                    state = actor.command(
                        t, {"action": action, "duration_ms": period, "seq": t // period}
                    )
                if state["motion"] != action:
                    raise RuntimeError(state)
                body.advance(t, action)
            state = actor.tick(dur)
            if state["motion"] != "stop" or state["reason"] != "lease_expired":
                raise AssertionError(state)
            relative = body.relative(body.pose())
            record = {
                "command": action,
                "gait": GAITS[action],
                "on_ms": dur,
                "dx_m": relative[0],
                "dy_m": relative[1],
                "yaw_deg": math.degrees(relative[2]),
                "path_m": body.path,
                "forward_speed_m_s": relative[0] * 1000 / dur,
                "mean_yaw_rad_s_wrapped": relative[2] * 1000 / dur,
                "command_stop_delay_ms": 0,
            }
            record.update(tail(body, dur))
            record["wall_seconds_excluding_initial_settle"] = (
                time.perf_counter() - start
            )
            results.append(record)
    return results


def strength(antenna, source, reference_dbm):
    # Fixed, unmeasured single-antenna fixture. Reference strength at about 0.25 m.
    r = math.hypot(math.dist(antenna, source), 0.04)
    return round(reference_dbm - 20 * math.log10(r / 0.25))


def loop(source, name, policy, *, resume_phase=False):
    started = time.perf_counter()
    body = Body(*source, resume_phase=resume_phase)
    actor = MockActuator()
    raw = [{"type": "tick", "timestamp_ms": 0}]
    decisions, transitions, trace, joints = [], [], [], []
    last_motion = "stop"
    has_signal = False
    target = CASES[name]
    decoy = (-0.16, -0.05)
    closest = math.dist((0, 0), target)
    for now in range(0, 12001, 2):
        xy_yaw = body.relative(body.pose())
        xy = xy_yaw[:2]
        closest = min(closest, math.dist(xy, target))
        reached = closest <= 0.07
        blocked = name == "obstacle" and now >= 1120
        before = actor.motion
        obs = None
        if now and now % 500 == 0:
            raw.append({"type": "tick", "timestamp_ms": now})
            obs = list(windows(raw, TARGET, [TARGET, DECOY]))[-1]
            has_signal = bool(obs["packet_count"])
            obs.update(
                heading_rad=xy_yaw[2],
                heading_valid=True,
                stop=reached,
                obstacle=blocked,
            )
        state = actor.update_safety(
            now, obstacle=blocked, stop=reached, signal_ok=has_signal
        )
        cause = next(
            (
                c
                for condition, c in (
                    (reached, "arrival"),
                    (blocked, "obstacle"),
                    (
                        name == "loss"
                        and now >= 1500
                        and obs is not None
                        and not has_signal,
                        "signal_loss",
                    ),
                    (now == 12000, "timeout"),
                )
                if condition
            ),
            None,
        )
        if obs is not None:
            req = None if cause else policy(obs.copy())
            if req:
                if req["action"] != "stop" and req["action"] not in body.controls:
                    cause = "unsupported_" + req["action"]
                    state = actor.update_safety(
                        now, obstacle=False, stop=True, signal_ok=has_signal
                    )
                else:
                    actor.arm(now)
                    state = actor.command(now, {**req, "seq": len(decisions)})
            decisions.append(
                {
                    "observation": obs,
                    "request": req,
                    "receiver": state.copy(),
                    "pose": xy_yaw,
                }
            )
        if cause and state["motion"] != "stop":
            state = actor.update_safety(
                now, obstacle=blocked, stop=True, signal_ok=has_signal
            )
        if state["motion"] != last_motion:
            transitions.append([now, last_motion, state["motion"], state["reason"]])
        last_motion = state["motion"]
        if now % 20 == 0 or cause:
            trace.append([now, *xy_yaw, float(body.data.qpos[2]), state["motion"]])
            joints.append([now, *body.data.qpos.tolist()])
        if cause:
            if state["motion"] != "stop":
                raise AssertionError(state)
            # Per-trial raw streams can be replayed to the last complete window.
            if raw[-1]["timestamp_ms"] < now:
                raw.append({"type": "tick", "timestamp_ms": now})
            result = {
                "outcome": cause,
                "trial_end_ms": now,
                "command_before_cutoff": before,
                "command_at_cutoff": state["motion"],
                "receiver_reason": state["reason"],
                "source_xy_relative_m": target,
                "decoy_xy_relative_m": decoy,
                "path_to_end_m": body.path,
                "closest_m": closest,
                "end_relative_pose": xy_yaw,
                "receiver_cutoff_delay_after_event_ms": 0
                if cause in ("obstacle", "arrival", "signal_loss")
                else None,
                "transmitter_silence_to_detection_ms": now - 1100
                if cause == "signal_loss"
                else None,
            }
            result.update(tail(body, now))
            result["wall_seconds_including_settle_and_tail"] = (
                time.perf_counter() - started
            )
            result["simulated_ms_including_settle_and_tail"] = now + 2000
            return result, {
                "windows": decisions,
                "pose_20ms": trace,
                "qpos_20ms": joints,
                "radio": raw,
                "transitions": transitions,
            }
        if now % 100 == 50:
            if name != "loss" or now < 1100:
                raw.append(
                    {
                        "type": "packet",
                        "timestamp_ms": now,
                        "session_id": TARGET,
                        "rssi_dbm": strength(xy, target, -60),
                    }
                )
            raw.append(
                {
                    "type": "packet",
                    "timestamp_ms": now,
                    "session_id": DECOY,
                    "rssi_dbm": strength(xy, decoy, -42),
                }
            )
        body.advance(now, state["motion"])
    raise AssertionError("no termination")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("model_dir", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--resume-phase", action="store_true")
    args = ap.parse_args()
    if args.out is None:
        args.out = HERE / "results" / "phase" if args.resume_phase else HERE / "results"
    args.out.mkdir(exist_ok=True, parents=True)
    source = load_source(args.model_dir)
    baseline = primitives(source)
    print(
        "primitive:",
        [
            (x["command"], x["on_ms"], round(x["dx_m"], 4), round(x["yaw_deg"], 3))
            for x in baseline
        ],
        flush=True,
    )
    neural = FlyNose(load_variant("connectome"), seed=0)
    cases = {}
    with (
        gzip.GzipFile(
            filename=str(args.out / "traces.jsonl.gz"), mode="wb", mtime=0
        ) as gz,
        io.TextIOWrapper(gz) as stream,
    ):
        for name in CASES:
            cases[name] = {}
            for method, policy in (
                ("fly", CircuitPolicy(neural, TARGET)),
                ("probe", Probe(0)),
            ):
                result, trace = loop(
                    source, name, policy, resume_phase=args.resume_phase
                )
                cases[name][method] = result
                stream.write(
                    json.dumps(
                        {"case": name, "method": method, **trace}, separators=(",", ":")
                    )
                    + "\n"
                )
    report = {
        "phase_convention": "resume" if args.resume_phase else "restart",
        "physics": "MuJoCo " + mujoco.__version__,
        "model_revision": PIN,
        "physics_timestep_ms": 2,
        "gait_frame_ms": 20,
        "available_actions": list(source[1]),
        "primitives": baseline,
        "scenarios": cases,
    }
    (args.out / "measurements.json").write_text(json.dumps(report, indent=1) + "\n")
    print(
        {
            n: {m: (x["outcome"], x["trial_end_ms"]) for m, x in maps.items()}
            for n, maps in cases.items()
        }
    )


if __name__ == "__main__":
    main()
