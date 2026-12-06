"""Match an anonymous odor presentation to a motor choice and score the actual torso."""

import argparse
import gzip
import json
import math
import multiprocessing as mp
from collections import Counter
from pathlib import Path

import numpy as np
from fly_nose.model import load_variant

from fly_nose_io.competition.odor_dog.recognition import METHODS, Recognizer, digest
from fly_nose_io.competition.olfactory_reliability.experiment import (
    DEV,
    K,
    episode,
    input_index,
    source,
)

from .motor import ACTIONS, advance, setup

HERE = Path(__file__).resolve().parent
EPS = range(618700, 618732)
SEED = 61054
GOALS = {"A": (0.196477, 7.010561), "B": (0.186150, 7.119382)}
RADIUS = 0.035
OTHER = {"A": "B", "B": "A"}
ARMS = (*METHODS, "always_A", "always_other")


def design():
    combinations = [
        (present, match_route) for present in (True, False) for match_route in ACTIONS
    ] * 8
    return [
        combinations[i]
        for i in np.random.default_rng(618699).permutation(len(combinations))
    ]


def reached(record):
    if record["hazard"] or record["scan_contacts"]:
        return "motor_failure"
    goals = [k for k, p in GOALS.items() if math.dist(p, record["final"][:2]) <= RADIUS]
    assert len(goals) <= 1
    return goals[0] if goals else "neither"


def choose_route(recognizer, drive, tie, match_route):
    # This is the only interface from sensory features to the motor controller.
    answer = recognizer.sniff(drive, tie)
    match = answer["selected_slot"] == answer["target_slot"]
    return (match_route if match else OTHER[match_route]), answer


def worker(task):
    method, root = task
    body_src, solids = setup(root)
    channels, ids, rates = source(DEV)
    groups, n = input_index(load_variant(), channels)
    recognizer = (
        Recognizer(method, channels, network_seed=SEED) if method in METHODS else None
    )
    rows = []
    traces = {}
    for ep, (present, match_route) in zip(EPS, design(), strict=True):
        data, odor, order, tie = episode(ep, rates, groups, n)
        rng = np.random.default_rng([ep, 792])
        target, decoy = map(int, rng.choice(K, 2, replace=False))
        phase = tuple(map(int, rng.choice([0, 20], 2)))
        truth = target if present else decoy
        q = int(np.flatnonzero(order == truth)[0])
        drive = data[K + q]
        if recognizer is not None:
            recognizer.enroll(data[:K], target)
        answers = []

        def sniff(
            drive=drive, tie_order=tie[q], match_route=match_route, answers=answers
        ):
            if recognizer is None:
                return "A" if method == "always_A" else OTHER[match_route]
            route, answer = choose_route(recognizer, drive, tie_order, match_route)
            answers.append(answer)
            return route

        def key(route, phase=phase):
            return f"{route}_{phase[0]}_{phase[1]}"

        record = advance(
            body_src,
            solids,
            sniff,
            phase,
            capture=lambda route: key(route) not in traces,
        )
        poses = record.pop("poses")
        trajectory_key = key(record["issued_route"])
        if poses:
            traces[trajectory_key] = poses
        # Every run used fresh MjData; check the final state before sharing the path record.
        assert record["qpos"] == traces[trajectory_key][-1][5:]
        result = reached(record)
        desired = match_route if present else OTHER[match_route]
        rows.append(
            {
                "episode": ep,
                "method": method,
                "target_present": present,
                "match_route": match_route,
                "gallery_ids": [ids[j] for j in odor],
                "target_slot": target,
                "decoy_slot": decoy,
                "query_truth": truth,
                "gallery_hash": digest(data[:K]),
                "drive_hash": digest(drive),
                "tie_order": tie[q].tolist(),
                "gait_offsets_ms": phase,
                "response": answers[0] if answers else None,
                "desired_goal": desired,
                "actual_goal": result,
                "correct": result == desired,
                "trajectory": trajectory_key,
                **record,
            }
        )
    return method, rows, traces


def summarize(rows):
    present = [r for r in rows if r["target_present"]]
    absent = [r for r in rows if not r["target_present"]]
    good = lambda rs: sum(r["correct"] for r in rs)
    calls = [r["issued_route"] == r["match_route"] for r in rows]
    return {
        "n": len(rows),
        "correct": good(rows),
        "present_correct": good(present),
        "absent_correct": good(absent),
        "sensitivity": good(present) / len(present),
        "specificity": good(absent) / len(absent),
        "match_choices": sum(calls),
        "false_match_choices": sum(
            r["issued_route"] == r["match_route"] for r in absent
        ),
        "missed_match_choices": sum(
            r["issued_route"] != r["match_route"] for r in present
        ),
        "issued": dict(Counter(r["issued_route"] for r in rows)),
        "actual": dict(Counter(r["actual_goal"] for r in rows)),
        "leg_execution_misses": sum(
            r["actual_goal"] != r["issued_route"] for r in rows
        ),
        "min_clearance_m": min(r["clearance_m"] for r in rows),
        "scan_contact_samples": sum(r["scan_contacts"] for r in rows),
    }


def write_gz(path, obj):
    path.write_bytes(
        gzip.compress(
            (json.dumps(obj, separators=(",", ":"), allow_nan=False) + "\n").encode(),
            compresslevel=8,
            mtime=0,
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model_root", type=Path)
    parser.add_argument("--out", type=Path, default=HERE / "results")
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with mp.get_context("fork").Pool(args.workers) as pool:
        outputs = pool.map(worker, [(m, args.model_root) for m in ARMS])
    records = {}
    traces = {}
    summaries = {}
    reference = None
    for method, rows, paths in outputs:
        signatures = [
            (
                r["episode"],
                r["target_slot"],
                r["gallery_hash"],
                r["drive_hash"],
                r["tie_order"],
                r["desired_goal"],
                r["target_present"],
                r["gait_offsets_ms"],
            )
            for r in rows
        ]
        if reference is None:
            reference = signatures
        assert signatures == reference
        for k, v in paths.items():
            if k in traces:
                assert traces[k] == v
            else:
                traces[k] = v
        records[method] = rows
        summaries[method] = summarize(rows)
    write_gz(args.out / "trials.json.gz", records)
    write_gz(args.out / "trajectories.json.gz", traces)
    (args.out / "summary.json").write_text(
        json.dumps(summaries, indent=2, allow_nan=False) + "\n"
    )
    print(json.dumps(summaries, indent=2))
    print("Trajectories", len(traces))


if __name__ == "__main__":
    main()
