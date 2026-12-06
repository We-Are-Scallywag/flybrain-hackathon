"""Closed loop with actual native firmware sources and a free-body MuJoCo Bittle."""

import argparse
import ctypes as C
import importlib.util
import json
import math
from pathlib import Path
import shutil
import random
import subprocess
import tempfile
import mujoco
import numpy as np

HERE = Path(__file__).resolve().parent
PIN = "e00a6ab1495c421c0ed522cdf4eb1d3fc436c249"
STEP = ("idle", "dwell", "forward", "left", "right", "restore", "done", "failed")
OUTCOME = (
    "none",
    "local",
    "imu",
    "rail",
    "heartbeat",
    "session_timeout",
    "stand_timeout",
    "lease_complete",
    "stopped",
    "radio",
)
REASON = ("none", "ambiguous", "missing", "excess", "deadline", "budget", "invalid")
ABSENT = -999
AUTH = {"left": 3, "right": 4, "forward": 2}
GOAL = 0.08


def compile_native(src, out, soft_probe=False):
    inc = []
    if "bool searchEligible(int64_t now)" in (src / "module/gate.h").read_text():
        inc.append("-DFR_SEARCH_LEASE")
    if soft_probe:
        alt = out.parent / "one-degree"
        alt.mkdir()
        shutil.copyfile(src / "hooks.h", alt / "hooks.h")
        gait = (src / "gait.inc").read_text()
        anchor = "goal-currentAng[joint],-2,2"
        if gait.count(anchor) != 1:
            raise ValueError("unsupported staged gait")
        (alt / "gait.inc").write_text(
            gait.replace(anchor, "goal-currentAng[joint],-1,1")
        )
        inc.extend(["-I", str(alt)])
    subprocess.run(
        [
            "c++",
            "-std=c++11",
            "-O2",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-fPIC",
            "-shared",
            "-ffp-contract=off",
            "-DFLYNOSE_DOG_WINDOW_MS=1500",
            *inc,
            "-I",
            str(HERE.parents[1] / "biboard/ble_motion/v2/tests"),
            "-I",
            str(src),
            "-I",
            str(src / "competition/edge/src"),
            str(HERE / "firmware.cpp"),
            "-o",
            str(out),
        ],
        check=True,
    )


def orientation(q):
    w, x, y, z = q
    return np.array(
        [
            math.degrees(math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))),
            math.degrees(math.asin(max(-1, min(1, 2 * (w * y - z * x))))),
            math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)),
        ]
    )


def one(
    xml,
    gaits,
    so,
    folder,
    name,
    yaw,
    decoy_angle=math.pi,
    *,
    profile="room",
    authority=None,
    ideal_imu=False,
    latency_ms=1000,
    trace=None,
    noise_seed=None,
    soft_probe=False,
    imu_offset=0,
):
    # A new dlopen inode gives the trial its own firmware's one-use session, servo state and clock.
    libfile = folder / (name + ".so")
    shutil.copyfile(so, libfile)
    lib = C.CDLL(str(libfile))
    lib.room_tick.argtypes = [
        C.c_uint,
        C.c_int,
        C.c_int,
        C.c_int,
        C.c_double,
        C.c_double,
        C.c_double,
        C.c_int,
        C.POINTER(C.c_int),
    ]
    if lib.room_init(latency_ms, imu_offset) != 0:
        raise ValueError("receiver self-test/qualification failed")
    m = mujoco.MjModel.from_xml_path(str(xml))
    data = mujoco.MjData(m)
    if m.opt.timestep != 0.002:
        raise ValueError("unexpected physics clock")
    mujoco.mj_resetDataKeyframe(m, data, 0)
    data.qpos[3:7] = [math.cos(yaw / 2), 0, 0, math.sin(yaw / 2)]
    data.ctrl[:] = gaits.convert_pose("up")
    mujoco.mj_forward(m, data)
    mujoco.mj_step(m, data, nstep=500)
    start = data.qpos[:2].copy()
    close = profile == "near-gradient"
    td = 0.18 if close else 0.55
    target = np.array([td, 0.0])
    decoy = np.array([math.cos(decoy_angle), math.sin(decoy_angle)]) * 1.7
    ref = td if close else 1.0
    ref_db = -66 if close else -70
    rng = random.Random(noise_seed)
    biases = [rng.uniform(-math.pi, math.pi) for _ in range(2)]

    def rssi(pos, source, role):
        noise = (
            0.0
            if noise_seed is None
            else 1.5 * math.sin(13 * pos[0] - 9 * pos[1] + biases[role])
            + rng.gauss(0, 1.0)
        )
        return int(
            np.clip(
                np.rint(
                    noise
                    + ref_db
                    - 25 * math.log10(max(0.03, np.linalg.norm(source - pos)) / ref)
                ),
                -126,
                -1,
            )
        )

    out = (C.c_int * 24)()
    last_step = 0
    last_writes = 0
    last_power = True
    commands = np.full(8, 30)
    moves = []
    changes = []
    episode = None
    gaitAt = None
    terminal = None
    travel = 0.0
    prior_xy = start.copy()
    closest = 1e9
    wrong_closest = 1e9
    peak_a = 0.0
    peak_rp = 0.0
    arrival = None
    yaw_start = orientation(data.qpos[3:7])[2]
    cut_xy = None
    cut_yaw = 0.0
    for t in range(0, 21001, 2):
        xy = data.qpos[:2].copy()
        roll, pitch, ang = orientation(data.qpos[3:7])
        if terminal is None:
            dist = float(np.linalg.norm(xy - target))
            dd = float(np.linalg.norm(xy - decoy))
            closest = min(closest, dist)
            wrong_closest = min(wrong_closest, dd)
            if arrival is None and dist <= GOAL:
                arrival = t
            travel += float(np.linalg.norm(xy - prior_xy))
            prior_xy = xy
            r0 = r1 = ABSENT
            if t % 40 == 0:
                r0, r1 = rssi(xy, target, 0), rssi(xy, decoy, 1)
                if profile == "flat" or authority:
                    r0, r1 = -65, -80
                if profile == "inverted":
                    r0, r1 = r1, r0
                if profile == "silence" and gaitAt is not None:
                    r0 = ABSENT
            accel = float(
                np.dot(data.sensor("imu_accel").data, data.sensor("imu_accel").data)
            )
            peak_a = max(peak_a, math.sqrt(accel))
            peak_rp = max(peak_rp, abs(roll), abs(pitch))
            if ideal_imu:
                roll = pitch = 0.0
                accel = 9.81**2
            heartbeat = int(profile != "host-silence" or gaitAt is None)
            lib.room_tick(
                t, r0, r1, heartbeat, pitch, roll, accel, AUTH.get(authority, 0), out
            )
            phase, outcome, step, reason, nmoves, power, writes, decisions, choice = (
                out[:9]
            )
            if step != last_step:
                changes.append([t, STEP[step]])
                if episode is not None and step != episode["code"]:
                    dx = xy - episode.pop("origin")
                    raw_yaw = episode.pop("yaw")
                    episode.update(
                        dx_mm=round(float(dx[0]) * 1000, 3),
                        dy_mm=round(float(dx[1]) * 1000, 3),
                        body_forward_mm=round(
                            1000
                            * float(
                                dx @ np.array([math.cos(raw_yaw), math.sin(raw_yaw)])
                            ),
                            3,
                        ),
                        yaw_delta_deg=round(
                            math.degrees(math.remainder(ang - raw_yaw, 2 * math.pi)), 3
                        ),
                    )
                    moves.append(episode)
                    episode = None
                if step in (2, 3, 4):
                    if gaitAt is None:
                        gaitAt = t
                    episode = dict(
                        code=step,
                        move=STEP[step],
                        origin=xy.copy(),
                        yaw=ang,
                        start_ms=t,
                    )
            if trace is not None:
                trace.write(
                    json.dumps(
                        dict(
                            ms=t,
                            role_reports=[
                                [i, r] for i, r in enumerate((r0, r1)) if r != ABSENT
                            ],
                            search_start=(step == 1 and last_step == 0),
                            stand_restored=(last_step == 5 and step == 1),
                            step=step,
                            reason=reason,
                            moves=nmoves,
                            x_m=float(xy[0]),
                            y_m=float(xy[1]),
                            yaw_rad=ang,
                            targets_deg=list(out[9:17]),
                            terminal=(phase in (9, 10)),
                        )
                    )
                    + "\n"
                )
            last_step = step
            if writes != last_writes:
                commands = np.array(out[9:17])
                data.ctrl[:] = gaits._convert_frame(commands)
                last_writes = writes
            if phase in (9, 10):
                # Enter the production loop once more for the physical release branch.
                lib.room_tick(t, ABSENT, ABSENT, 0, pitch, roll, accel, 0, out)
                power = out[5]
                if power:
                    raise AssertionError("firmware remained powered on terminal replay")
                terminal = (t, outcome, reason, nmoves, decisions, choice)
                cut_xy = xy
                cut_yaw = ang
            if bool(power) != last_power:
                m.opt.disableactuator = 0 if power else 1
                last_power = bool(power)
        elif t - terminal[0] >= 250:
            break
        mujoco.mj_step(m, data)
    if terminal is None:
        raise RuntimeError("missing terminal state")
    if episode is not None:
        dx = cut_xy - episode.pop("origin")
        raw_yaw = episode.pop("yaw")
        episode.update(
            interrupted=True,
            body_forward_mm=round(
                1000 * float(dx @ np.array([math.cos(raw_yaw), math.sin(raw_yaw)])), 3
            ),
            yaw_delta_deg=round(
                math.degrees(math.remainder(cut_yaw - raw_yaw, 2 * math.pi)), 3
            ),
        )
        moves.append(episode)

    def point(x):
        return [round(float(v), 5) for v in x]

    trip = (
        None
        if terminal[1] != 2
        else dict(
            flags=out[17],
            accel_m_s2=out[18] / 1000,
            pitch_deg=out[19] / 100,
            roll_deg=out[20] / 100,
        )
    )
    return dict(
        name=name,
        imu_sample_phase_ms=imu_offset,
        imu_trip=trip,
        noise_seed=noise_seed,
        slew_deg=1 if soft_probe else 2,
        latency_ms=latency_ms,
        field=profile,
        authority_override=authority,
        ideal_imu=ideal_imu,
        initial_yaw_deg=round(math.degrees(yaw_start), 3),
        start_xy_m=point(start),
        cutoff_xy_m=point(cut_xy),
        cutoff_yaw_deg=round(math.degrees(cut_yaw), 3),
        target_xy_m=point(target),
        decoy_xy_m=point(decoy),
        range_start_m=round(float(np.linalg.norm(start - target)), 5),
        range_end_m=round(float(np.linalg.norm(cut_xy - target)), 5),
        minimum_target_range_m=round(closest, 5),
        minimum_decoy_range_m=round(wrong_closest, 5),
        arrival_ms=arrival,
        path_m=round(travel, 5),
        changes=changes,
        motion=moves,
        leg_writes=last_writes,
        release_settling_mm=round(
            1000 * float(np.linalg.norm(data.qpos[:2] - cut_xy)), 3
        ),
        max_imu_accel_m_s2=round(peak_a, 3),
        max_tilt_deg=round(peak_rp, 3),
        end_ms=terminal[0],
        outcome=OUTCOME[terminal[1]],
        reason=REASON[terminal[2]],
        moves=terminal[3],
        circuit_windows=terminal[4],
        last_selection=terminal[5],
        search_tumbles=out[23],
        last_split_delta_db=[out[21] / 2, out[22] / 2],
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("stage", type=Path)
    p.add_argument("--trace-case", default="normal-forward")
    p.add_argument("--trace", type=Path)
    p.add_argument("--quick", action="store_true")
    args = p.parse_args()
    if (
        subprocess.check_output(
            ["git", "-C", args.model, "rev-parse", "HEAD"], text=True
        ).strip()
        != PIN
    ):
        raise ValueError("unexpected MJCF revision")
    spec = importlib.util.spec_from_file_location(
        "bittle_gaits", args.model / "gaits.py"
    )
    gaits = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gaits)
    cases = [
        dict(name="normal-forward", yaw=0.0),
        dict(name="fast-latency", yaw=0.0, latency_ms=350),
        dict(name="normal-away", yaw=math.pi, decoy_angle=-1.0),
        dict(name="normal-cross", yaw=math.pi / 2, decoy_angle=1.6),
        dict(name="flat", yaw=0.6, profile="flat"),
        dict(name="inversion", yaw=0.4, profile="inverted"),
        dict(name="target-silence", yaw=-0.7, profile="silence"),
        dict(name="heartbeat-loss", yaw=-0.7, profile="host-silence"),
    ]
    for a in AUTH:
        cases.append(dict(name="authority-" + a, yaw=0.0, authority=a, ideal_imu=True))
    for i, a in enumerate((0, 1.3, 2.9)):
        cases.append(dict(name=f"near-{i}", yaw=a, profile="near-gradient"))
    for profile in ("room", "flat", "silence", "host-silence"):
        cases.append(
            dict(name="isolate-" + profile, yaw=0.42, profile=profile, ideal_imu=True)
        )
    cases.append(dict(name="gentler-probe", yaw=0.0, soft_probe=True))
    for off in (2, 4, 6):
        cases.append(dict(name="imu-phase-%s" % off, yaw=0.82, imu_offset=off))
    for seed in range(8):
        r = random.Random(seed)
        cases.append(
            dict(
                name="noisy-%s" % seed,
                yaw=r.uniform(-math.pi, math.pi),
                decoy_angle=r.uniform(-math.pi, math.pi),
                noise_seed=seed,
                ideal_imu=True,
            )
        )
    if args.quick:
        cases = cases[:1]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        so = folder / "firmware.so"
        compile_native(args.stage / "src", so)
        so_soft = folder / "soft.so"
        compile_native(args.stage / "src", so_soft, soft_probe=True)
        for i, c in enumerate(cases):
            f = (
                args.trace.open("w")
                if c["name"] == args.trace_case and args.trace
                else None
            )
            try:
                result = one(
                    args.model / "bittle.xml",
                    gaits,
                    so_soft if c.get("soft_probe") else so,
                    folder,
                    **c,
                    trace=f,
                )
            finally:
                if f:
                    f.close()
            print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
