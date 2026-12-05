"""Couple the bounded mock receiver to a headless third-party Bittle X model."""
import argparse
import importlib.util
import json
from pathlib import Path

import mujoco
import numpy as np

from fly_nose_io.actuator.mock import MockActuator


def run(model_dir, case):
    gait_spec = importlib.util.spec_from_file_location("bittle_gaits", model_dir / "gaits.py")
    gaits = importlib.util.module_from_spec(gait_spec)
    gait_spec.loader.exec_module(gaits)
    walk = gaits.convert_gait("wkF")
    model = mujoco.MjModel.from_xml_path(str(model_dir / "bittle.xml"))
    if model.opt.timestep != 0.002:
        raise ValueError("this timing fixture requires the pinned 2 ms model")
    data = mujoco.MjData(model)
    mujoco.mj_resetDataKeyframe(model, data, 0)
    data.ctrl[:] = gaits.STAND_CTRL
    mujoco.mj_step(model, data, nstep=500)  # One second of standing to settle contacts.

    receiver = MockActuator()
    receiver.update_safety(0, obstacle=False, stop=False, signal_ok=True)
    receiver.arm(0)
    if case != "standing":
        receiver.command(0, {"seq": 0, "action": "forward", "duration_ms": 500})
    cutoff = {"lease": 500, "obstacle": 250, "standing": 0}[case]
    reason = {"lease": "lease_expired", "obstacle": "obstacle", "standing": "armed"}[case]
    xy = [data.qpos[:2].copy()]
    for t in range(0, cutoff + 1000, 2):
        if case == "obstacle" and t == 250:
            state = receiver.update_safety(t, obstacle=True, stop=False, signal_ok=True)
        else:
            state = receiver.tick(t)
        if state["motion"] != ("forward" if t < cutoff else "stop"):
            raise AssertionError(f"unexpected receiver motion at {t} ms: {state}")
        if t == cutoff and state["reason"] != reason:
            raise AssertionError(f"unexpected receiver stop reason: {state}")
        if state["motion"] == "forward":
            data.ctrl[:] = walk[(t // 20) % len(walk)]
        else:
            data.ctrl[:] = gaits.STAND_CTRL
        mujoco.mj_step(model, data)
        xy.append(data.qpos[:2].copy())
    xy = np.asarray(xy)
    if not np.isfinite(xy).all():
        raise ValueError("non-finite simulated position")
    split = cutoff // 2
    steps_mm = np.linalg.norm(np.diff(xy, axis=0), axis=1) * 1000
    peak_mm = np.linalg.norm(xy[split:] - xy[split], axis=1).max() * 1000
    return {
        "case": case, "physics": "MuJoCo " + mujoco.__version__, "cutoff_ms": cutoff,
        "reason_at_cutoff": reason, "post_cutoff_observation_ms": 1000,
        "pre_cutoff_path_mm": round(float(steps_mm[:split].sum()), 3),
        "post_cutoff_path_mm": round(float(steps_mm[split:].sum()), 3),
        "post_cutoff_max_excursion_mm": round(float(peak_mm), 3),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model_dir", type=Path, help="checkout of MarcHesse/bittle-mujoco at e00a6ab")
    args = parser.parse_args()
    for case in ("standing", "lease", "obstacle"):
        print(json.dumps(run(args.model_dir, case)))
