"""Run counterbalanced virtual contact-nose trials through the free Bittle body."""

import argparse
import gzip
import io
import json
import math
import multiprocessing
from collections import Counter
from pathlib import Path
from time import perf_counter

import mujoco
import numpy as np

from fly_nose.model import load_variant
from fly_nose_io.actuator.mock import MockActuator
from fly_nose_io.competition.embodied.run import Body, PIN, load_source
from fly_nose_io.competition.olfactory_reliability.experiment import (
    DEV,
    K,
    episode,
    input_index,
    source,
)
from fly_nose_io.competition.venue_body.run import (
    DIGEST,
    MARGIN,
    closest,
    load_solids,
    room_body,
    room_pose,
)
from .recognition import METHODS, NETWORK_SEED, Recognizer, digest

HERE = Path(__file__).resolve().parent
START = (0.0, 7.0)
EPISODES = range(618200, 618224)
RADIUS = 0.025
ARRIVAL_RADIUS = 0.05
DEADLINE = 9500


def world(ep, chemistry, groups, n_orn):
    _, ids, rates = chemistry
    inputs, identities, order, tie = episode(ep, rates, groups, n_orn)
    rng = np.random.default_rng([ep, 93872])
    target, decoy = map(int, rng.choice(K, 2, replace=False))
    station_centers = (
        np.array([[0.10, 7.0], [0.25, 7.0]]) + rng.uniform(-0.006, 0.006, size=(2, 2))
    ).tolist()
    # Only the virtual environment needs to know which vector an anonymous station emits.
    by_slot = {int(truth): (inputs[K + j], tie[j]) for j, truth in enumerate(order)}
    gallery = inputs[:K]
    private = {
        "target_slot": target,
        "decoy_slot": decoy,
        "centers": station_centers,
        "gallery_odor_ids": [ids[i] for i in identities],
        "gallery_sha256": digest(gallery),
        "query_sha256_by_slot": {
            str(slot): digest(pair[0]) for slot, pair in by_slot.items()
        },
    }
    return private, gallery, by_slot


def label_result(cause, xy, centers, target_station):
    if cause != "recognizer":
        return {
            "deadline": "timeout",
            "obstacle": "obstacle",
            "health_loss": "sensor_offline",
        }[cause]
    target_distance = math.dist(xy, centers[target_station])
    if target_distance <= ARRIVAL_RADIUS:
        return "correct_target_stop"
    if math.dist(xy, centers[1 - target_station]) <= ARRIVAL_RADIUS:
        return "wrong_decoy_stop"
    return "off_station_stop"


def run_trial(
    body_source,
    solids,
    recognizer,
    ep,
    target_station,
    condition,
    scene,
    by_slot,
    keep_poses,
):
    model, controls, stand = body_source
    body = Body(model, controls, stand, resume_phase=True)
    receiver = MockActuator()
    solid_ids = {model.geom(item.identifier).id for item in solids}
    centers = scene["centers"]
    slot_at_station = [scene["decoy_slot"]] * 2
    slot_at_station[target_station] = scene["target_slot"]
    visited = set()
    sensor = []
    events = []
    commands = []
    poses = []
    contacts = 0
    start_ref = body.initial

    def pose(t):
        return [t, *map(float, room_pose(body, START)), *body.data.qpos.tolist()]

    def command(t, action):
        duration = 250 if action == "forward" else 0
        msg = {"action": action, "duration_ms": duration, "seq": len(commands)}
        reply = receiver.command(t, msg)
        commands.append(
            {
                "t": t,
                "request": msg,
                "accepted_motion": reply["motion"],
                "reason": reply["reason"],
                "deadline_ms": reply["deadline_ms"],
            }
        )
        return reply

    for t in range(0, DEADLINE + 1, 2):
        state = receiver.tick(t)
        cause = None
        if t % 20 == 0:
            x, y, z, yaw = room_pose(body, START)
            distance, _ = closest(x, y, z, solids)
            sensor.append([t, x, y, z, yaw, distance])
            is_healthy = condition != "offline"
            state = receiver.update_safety(
                t, obstacle=distance <= MARGIN, stop=False, signal_ok=is_healthy
            )
            if not is_healthy:
                cause = "health_loss"
            elif distance <= MARGIN:
                cause = "obstacle"
            if cause is None:
                for station, center in enumerate(centers):
                    if station in visited or math.dist((x, y), center) > RADIUS:
                        continue
                    visited.add(station)
                    item = {
                        "t": t,
                        "entry_station": station,
                        "torso_xy": [x, y],
                        "emitted": condition == "nominal",
                    }
                    if item["emitted"]:
                        # No source ID, location, simulator truth, or station index reaches this call.
                        response = recognizer.sniff(*by_slot[slot_at_station[station]])
                        item.update(response)
                        if response["request"] == "stop":
                            cause = "recognizer"
                    events.append(item)
            if keep_poses:
                poses.append(pose(t))
        if t == DEADLINE and cause is None:
            cause = "deadline"
        contacts += sum(
            int(g1) in solid_ids or int(g2) in solid_ids
            for g1, g2 in body.data.contact.geom
        )
        if cause:
            before = state["motion"]
            if cause == "recognizer":
                state = command(t, "stop")
            else:
                state = receiver.update_safety(
                    t,
                    obstacle=cause == "obstacle",
                    stop=cause == "deadline",
                    signal_ok=cause != "health_loss",
                )
            if state["motion"] != "stop":
                raise RuntimeError("receiver failed to halt")
            cut_pose = room_pose(body, START)
            cut_qpos = body.data.qpos.tolist()
            cutoff_path = body.path
            for tail_ms in range(t, t + 1000, 2):
                receiver.tick(tail_ms)
                body.advance(tail_ms, "stop")
                contacts += sum(
                    int(g1) in solid_ids or int(g2) in solid_ids
                    for g1, g2 in body.data.contact.geom
                )
                if keep_poses and (tail_ms + 2) % 20 == 0:
                    poses.append(pose(tail_ms + 2))
            final_pose = room_pose(body, START)
            return {
                "episode": ep,
                "target_station": target_station,
                "condition": condition,
                "cause": cause,
                "outcome": label_result(cause, final_pose[:2], centers, target_station),
                "cutoff_ms": t,
                "motion_before_cutoff": before,
                "receiver_at_cutoff": state["reason"],
                "cutoff_pose": cut_pose,
                "cutoff_qpos": cut_qpos,
                "final_pose": final_pose,
                "final_qpos": body.data.qpos.tolist(),
                "path_at_cutoff_m": cutoff_path,
                "path_with_standing_m": body.path,
                "target_distance_after_standing_m": math.dist(
                    final_pose[:2], centers[target_station]
                ),
                "decoy_distance_after_standing_m": math.dist(
                    final_pose[:2], centers[1 - target_station]
                ),
                "solid_contact_samples": contacts,
                "visited_stations": sorted(visited),
                "map_registration": {
                    "map_start": START,
                    "native_settled_xyyaw": start_ref,
                },
                "events": events,
                "commands": commands,
                "sensor_ticks_20ms": sensor,
                "qpos_trace": poses,
            }
        if t % 250 == 0:
            receiver.arm(t)
            state = command(t, "forward")
            if state["motion"] != "forward":
                raise RuntimeError("forward lease rejected")
        body.advance(t, state["motion"])
    raise AssertionError("unterminated trial")


def evaluate(args):
    return evaluate_panel(*args, EPISODES, NETWORK_SEED, DEV)


def evaluate_panel(method, model_root, out, episodes, network_seed, chemistry_panel):
    chemistry = source(chemistry_panel)
    pack = load_variant("connectome", network_seed)
    groups, norn = input_index(pack, chemistry[0])
    recognizer = Recognizer(method, chemistry[0], network_seed)
    solids = load_solids()
    base = load_source(model_root)
    compiled = room_body(model_root, base, START, solids).model
    if (
        compiled.nq != 16
        or compiled.nu != 8
        or compiled.jnt_type[0] != mujoco.mjtJoint.mjJNT_FREE
    ):
        raise RuntimeError("incorrect Bittle model")
    desc = []
    scores = []
    start = perf_counter()
    with (
        (out / (method + ".jsonl.gz")).open("wb") as f,
        gzip.GzipFile(fileobj=f, mode="wb", mtime=0, filename="") as compressed,
        io.TextIOWrapper(compressed, encoding="utf8") as stream,
    ):
        for ep in episodes:
            scene, gallery, by_slot = world(ep, chemistry, groups, norn)
            desc.append(scene)
            recognizer.enroll(gallery, scene["target_slot"])
            orders = [(0, "nominal"), (1, "nominal")]
            if ep == episodes.start:
                orders.extend([(1, "no_emission"), (1, "offline")])
            for position, condition in orders:
                record = run_trial(
                    (compiled, base[1], base[2]),
                    solids,
                    recognizer,
                    ep,
                    position,
                    condition,
                    scene,
                    by_slot,
                    ep == episodes.start,
                )
                record["method"] = method
                stream.write(
                    json.dumps(record, separators=(",", ":"), allow_nan=False) + "\n"
                )
                scores.append([ep, position, condition, record["outcome"]])
    return method, desc, scores, perf_counter() - start


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("model_dir", type=Path)
    ap.add_argument("--out", type=Path, default=HERE / "results")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    started = perf_counter()
    with multiprocessing.get_context("fork").Pool(len(METHODS)) as pool:
        batches = pool.map(
            evaluate, [(method, a.model_dir, a.out) for method in METHODS]
        )
    worlds = batches[0][1]
    if any(scenes != worlds for _, scenes, _, _ in batches):
        raise ValueError("unequal stimuli across arms")
    (a.out / "worlds.json").write_text(
        json.dumps(dict(zip(EPISODES, worlds, strict=True)), indent=1) + "\n"
    )
    support = {}
    summary = {
        "worlds": 48,
        "episodes": 24,
        "capture_sha256": DIGEST,
        "model_pin": PIN,
        "network_seed": NETWORK_SEED,
        "physics": mujoco.__version__,
        "sensor_radius_m": RADIUS,
        "arrival_radius_m": ARRIVAL_RADIUS,
        "results": {},
    }
    for method, _, records, seconds in batches:
        nominal = [r for r in records if r[2] == "nominal"]
        support[method] = (
            np.array([r[3] == "correct_target_stop" for r in nominal])
            .reshape(len(EPISODES), 2)
            .mean(axis=1)
        )
        summary["results"][method] = {
            "counts": dict(Counter(r[3] for r in nominal)),
            "negative_cases": {r[2]: r[3] for r in records if r[2] != "nominal"},
            "worker_seconds": seconds,
        }
    bootstrap = np.random.default_rng(618223).integers(
        0, len(EPISODES), size=(2500, len(EPISODES))
    )
    for method, fractions in support.items():
        delta = 100 * (support["connectome"] - fractions)
        summary["results"][method].update(
            real_minus_pp=delta.mean(),
            paired_ci95_pp=np.percentile(
                delta[bootstrap].mean(axis=1), [2.5, 97.5]
            ).tolist(),
        )
    summary["wall_seconds"] = perf_counter() - started
    (a.out / "summary.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
