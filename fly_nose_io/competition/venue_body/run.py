"""Run two predeclared closed-loop Bittle approaches in the captured OpenPlan room."""

import argparse
import gzip
import hashlib
import io
import json
import math
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from zipfile import ZipFile

import mujoco
from fly_nose.model import FlyNose, load_variant

from fly_nose_io.actuator.mock import MockActuator
from fly_nose_io.competition.embodied.run import PIN, Body, load_source, strength
from fly_nose_io.competition.navigation.policies import Probe
from fly_nose_io.integration.circuit import CircuitPolicy
from fly_nose_io.replay import windows
from fly_nose_io.simulation.openplan import Box, obstacles
from fly_nose_io.simulation.room import DECOY, TARGET

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parents[1] / "rooms/50x10kh6/openplan3d-project.zip"
DIGEST = "39470a19fb278872989d1e1610e43b60c34d971011261e48b7e6f074c78b2db7"
MARGIN = 0.16
SCENES = {
    "clear": ((0.0, 7.0), (0.24, 7.0), (-0.16, 6.95)),
    "wall": ((4.75, 7.0), (5.20, 7.0), (4.59, 6.95)),
}
WALL = "DC8E173A-7C70-4F85-BF78-CFCF1F6666B1"


@dataclass(frozen=True)
class Solid:
    identifier: str
    kind: str
    box: Box
    height: float


def load_solids():
    if hashlib.sha256(PACKAGE.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("different floor capture")
    with ZipFile(PACKAGE) as archive:
        plan = json.loads(archive.read("plan.json"))
    # This archive has closed doors/windows only; no permanently open wall cuts.
    if any(op["kind"] not in ("door", "window") for op in plan["openings"]):
        raise ValueError(
            "wall-to-source attribution requires uncut walls in this experiment"
        )
    records = plan["walls"] + plan["furniture"]
    return [
        Solid(record["id"], record.get("category", "wall"), box, record["height"])
        for box, record in zip(obstacles(plan), records, strict=True)
    ]


def closest(x, y, z, solids):
    """Omnidirectional clearance of a horizontal slice at the measured torso height."""
    return min(
        (obj.box.clearance(x, y), obj.identifier)
        for obj in solids
        if 0 <= z <= obj.height
    )


def room_body(root, base, start, solids):
    # Keep robot's upstream coordinates and transform the entire captured map into them.
    # Rigid registration maps the settled torso centre to the specified scan start (+x).
    origin = Body(*base).initial
    cos, sin = math.cos(origin[2]), math.sin(origin[2])
    spec = mujoco.MjSpec.from_file(str(root / "bittle.xml"))
    for solid in solids:
        box = solid.box
        dx, dy = box.cx - start[0], box.cy - start[1]
        angle = origin[2] + box.angle_rad
        spec.worldbody.add_geom(
            name=solid.identifier,
            type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=[
                origin[0] + cos * dx - sin * dy,
                origin[1] + sin * dx + cos * dy,
                solid.height / 2,
            ],
            quat=[math.cos(angle / 2), 0.0, 0.0, math.sin(angle / 2)],
            size=[box.width / 2, box.depth / 2, solid.height / 2],
            contype=1,
            conaffinity=1,
        )
    model = spec.compile()
    body = Body(model, *base[1:], resume_phase=True)
    if math.dist(body.initial, origin) > 1e-8:
        raise ValueError(
            "scanned solids altered starting stance; registration is invalid"
        )
    return body


def room_pose(body, start):
    x, y, yaw = body.relative(body.pose())
    return [start[0] + x, start[1] + y, float(body.data.qpos[2]), yaw]


def trial(root, base, solids, scene, policy):
    start, target, decoy = SCENES[scene]
    body = room_body(root, base, start, solids)
    receiver = MockActuator()
    raw = [{"type": "tick", "timestamp_ms": 0}]
    ticks, decisions, qpos, post = [], [], [], []
    solid_ids = {body.model.geom(obj.identifier).id for obj in solids}
    contact_count = 0
    signal = False
    started = time.perf_counter()
    initial_distance = None
    for now in range(0, 12001, 2):
        x, y, z, yaw = room_pose(body, start)
        distance, nearest = closest(x, y, z, solids)
        blocked = distance <= MARGIN
        if initial_distance is None:
            initial_distance = distance
        reached = math.dist((x, y), target) <= 0.07
        observation = None
        if now and now % 500 == 0:
            raw.append({"type": "tick", "timestamp_ms": now})
            observation = list(windows(raw, TARGET, [TARGET, DECOY]))[-1]
            signal = bool(observation["packet_count"])
            observation.update(
                heading_rad=yaw, heading_valid=True, obstacle=blocked, stop=reached
            )
        before = receiver.motion
        state = receiver.update_safety(
            now, obstacle=blocked, stop=reached, signal_ok=signal
        )
        cause = (
            "obstacle"
            if blocked
            else "arrival"
            if reached
            else "timeout"
            if now == 12000
            else None
        )
        if observation:
            request = policy(observation.copy()) if cause is None else None
            if request:
                if (
                    request["action"] != "stop"
                    and request["action"] not in body.controls
                ):
                    cause = "unsupported_" + request["action"]
                    state = receiver.update_safety(
                        now, obstacle=blocked, stop=True, signal_ok=signal
                    )
                else:
                    receiver.arm(now)
                    state = receiver.command(now, {**request, "seq": len(decisions)})
            decisions.append(
                {"observation": observation, "request": request, "receiver": state}
            )
        if cause and state["motion"] != "stop":
            state = receiver.update_safety(
                now, obstacle=blocked, stop=True, signal_ok=signal
            )
        ticks.append(
            [now, x, y, z, yaw, distance, nearest, state["motion"], state["reason"]]
        )
        if now % 20 == 0 or cause:
            qpos.append([now, *body.data.qpos.tolist()])
        contact_count += sum(
            int(g1) in solid_ids or int(g2) in solid_ids
            for g1, g2 in body.data.contact.geom
        )
        if cause:
            if raw[-1]["timestamp_ms"] < now:
                raw.append({"type": "tick", "timestamp_ms": now})
            cutoff_xy = (x, y)
            tail_path = body.path
            for t in range(now, now + 1000, 2):
                body.advance(t, "stop")
                px, py, pz, pa = room_pose(body, start)
                cl, identifier = closest(px, py, pz, solids)
                post.append([t + 2, px, py, pz, pa, cl, identifier])
                contact_count += sum(
                    int(g1) in solid_ids or int(g2) in solid_ids
                    for g1, g2 in body.data.contact.geom
                )
            summary = {
                "cause": cause,
                "end_ms": now,
                "receiver_reason": state["reason"],
                "motion_before": before,
                "motion_at_cutoff": state["motion"],
                "nearest_id": nearest,
                "initial_clearance_m": initial_distance,
                "cutoff_clearance_m": distance,
                "cutoff_pose_xyzyaw": [x, y, z, yaw],
                "target_distance_m": math.dist((x, y), target),
                "first_observed_target": decisions[0]["observation"],
                "last_observed_target": decisions[-1]["observation"],
                "tail_min_clearance_m": min(v[5] for v in post),
                "tail_max_excursion_m": max(math.dist(v[1:3], cutoff_xy) for v in post),
                "tail_path_m": body.path - tail_path,
                "path_at_cutoff_m": tail_path,
                "scan_geometry_contact_point_samples": contact_count,
                "target_preselected": True,
                "wall_seconds_excluding_scene_build_and_initial_settle": time.perf_counter()
                - started,
            }
            return summary, {
                "safety_ticks": ticks,
                "decisions": decisions,
                "radio": raw,
                "qpos": qpos,
                "standing_tail": post,
            }
        if now % 100 == 50:
            for sid, tx, reference in ((TARGET, target, -60), (DECOY, decoy, -42)):
                raw.append(
                    {
                        "type": "packet",
                        "timestamp_ms": now,
                        "session_id": sid,
                        "rssi_dbm": strength((x, y), tx, reference),
                    }
                )
        body.advance(now, state["motion"])
    raise AssertionError("unterminated trial")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model_dir", type=Path)
    parser.add_argument("--out", type=Path, default=HERE / "results")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    base = load_source(args.model_dir)
    solids = load_solids()
    neural = FlyNose(load_variant("connectome"), seed=0)
    report = {
        "model_commit": PIN,
        "mujoco": mujoco.__version__,
        "package_sha256": DIGEST,
        "safety_threshold_m": MARGIN,
        "scenes": SCENES,
        "solids": [asdict(s) for s in solids],
        "results": {},
    }
    with (
        gzip.GzipFile(
            filename=str(args.out / "traces.jsonl.gz"), mode="wb", mtime=0
        ) as gz,
        io.TextIOWrapper(gz) as stream,
    ):
        for scene in SCENES:
            report["results"][scene] = {}
            for method, policy in (
                ("fly", CircuitPolicy(neural, TARGET)),
                ("probe", Probe(0)),
            ):
                summary, record = trial(args.model_dir, base, solids, scene, policy)
                report["results"][scene][method] = summary
                stream.write(
                    json.dumps(
                        {"scene": scene, "method": method, **record},
                        separators=(",", ":"),
                    )
                    + "\n"
                )
                print(
                    scene,
                    method,
                    summary["cause"],
                    summary["end_ms"],
                    summary["motion_before"],
                    summary["cutoff_clearance_m"],
                    flush=True,
                )
    (args.out / "summary.json").write_text(json.dumps(report, indent=1) + "\n")


if __name__ == "__main__":
    main()
