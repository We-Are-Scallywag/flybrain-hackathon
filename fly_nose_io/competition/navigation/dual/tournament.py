"""Two-source closed-loop test. Physical target/decoy labels never enter the selector."""

import argparse
import gzip
import io
import json
import math
import random
import time
from collections import Counter
from pathlib import Path
from statistics import median
from uuid import UUID

import numpy as np
from fly_nose.encoder import Advert
from fly_nose.model import FlyNose, load_variant
from scipy.sparse import csr_matrix

from fly_nose_io.actuator.mock import MockActuator
from fly_nose_io.simulation.room import DECOY, TARGET

from ..experiment import paired
from ..field import HORIZON, WINDOW_MS, Arena, Field
from ..policies import ActiveProbe

HERE = Path(__file__).parent
LEVELS = np.arange(-127.0, 20.5, 0.5)


class Scenario(Field):
    def __init__(self, arena, seed):
        super().__init__(arena, seed)
        rng = random.Random(29_000_919 + seed)
        a = self.target
        while True:
            b = arena.pose(rng)
            if math.dist(a, b) <= 1.2 or not 0.9 <= math.dist(self.start, b) <= 1.8:
                continue
            if all(
                arena.clearance(
                    tuple(s + k / 40 * (t - s) for s, t in zip(self.start, b))
                )
                > 0.32
                for k in range(41)
            ):
                break
        self.target, self.decoy = (a, b) if rng.randrange(2) else (b, a)
        self.ids = {
            s: str(UUID(int=rng.getrandbits(128), version=4)) for s in (TARGET, DECOY)
        }
        self.power[DECOY] = self.power[TARGET] + (8 if seed % 2 else 0)

    def reports(self, t, pos):
        for pkt in self.packets(t, pos):
            yield {**pkt, "session_id": self.ids[pkt["session_id"]]}


class Exact:
    def __init__(self, exemplar):
        self.enrolled = exemplar

    def __call__(self, medians):
        return self.enrolled if self.enrolled in medians else None


def strongest(medians):
    return min(medians, key=lambda key: (-medians[key], key), default=None)


class Neural:
    """Learn once and precompute exact inputs from the two enrolled candidate alphabets."""

    def __init__(self, model, exemplar, enrolled):
        model.learn([Advert((f"uuid:{exemplar}",), -65.0)])
        self.table = {}
        for session in sorted(enrolled):
            batch = [[Advert((f"uuid:{session}",), v)] for v in LEVELS]
            scores = model.sniff_many(batch)
            self.table[session] = np.array([s.approach for s in scores])

    def __call__(self, medians):
        scores = {
            s: self.table[s][round((level + 127) * 2)] for s, level in medians.items()
        }
        selected = strongest(scores)
        return selected if selected is not None and scores[selected] >= 0.50 else None


def trial(arena, f, selector):
    fitter = ActiveProbe(1)
    actor = MockActuator()
    state = actor.tick(0)
    x, y = f.start
    heading = f.heading
    target_id = f.ids[TARGET]
    path = 0.0
    outcome = "timeout"
    packets, raw, decisions = [], [], []
    signal_ok = False
    counts = Counter()
    for now in range(0, HORIZON + 1, 50):
        if state["motion"] != "stop":
            dt = (
                min(now, state["deadline_ms"], state["safe_until_ms"]) - (now - 50)
            ) / 1000
            if state["motion"] == "forward":
                d = f.forward_speed * dt
                x += d * math.cos(heading)
                y += d * math.sin(heading)
                path += d
            else:
                heading = math.remainder(
                    heading + (1 if state["motion"] == "left" else -1) * math.pi * dt,
                    math.tau,
                )
        at_target = math.dist((x, y), f.target) <= 0.07
        at_decoy = math.dist((x, y), f.decoy) <= 0.07
        blocked = arena.clearance((x, y)) <= 0.12
        medians = None
        if now and now % WINDOW_MS == 0:
            grouped = {}
            for pkt in packets:
                grouped.setdefault(pkt["session_id"], []).append(pkt["rssi_dbm"])
            medians = {s: median(grouped[s]) for s in sorted(grouped)}
            signal_ok = target_id in medians
            packets.clear()
        state = actor.update_safety(
            now, obstacle=blocked, stop=at_target or at_decoy, signal_ok=signal_ok
        )
        if blocked or at_target or at_decoy:
            outcome = "target" if at_target else "decoy" if at_decoy else "obstacle"
            break
        if medians is not None:
            choice = selector(medians)
            # Only the selected median and the robot heading are used by the shared fitter.
            request = fitter(
                {
                    "median_rssi_dbm": medians.get(choice),
                    "heading_valid": True,
                    "heading_rad": heading,
                }
            )
            if request is not None:
                actor.arm(now)
                state = actor.command(now, {**request, "seq": len(decisions)})
                if state["motion"] != "forward":
                    fitter.last = None
            counts["windows"] += 1
            if len(medians) == 2:
                counts["both_visible"] += 1
            if choice is not None:
                counts["selected"] += 1
                if choice != target_id:
                    counts["wrong"] += 1
                    if signal_ok:
                        counts["wrong_with_target_visible"] += 1
                    else:
                        counts["wrong_while_target_absent"] += 1
                    if state["motion"] != "stop":
                        counts["wrong_motion"] += 1
            elif signal_ok:
                counts["missed_visible"] += 1
            decisions.append(
                [
                    now,
                    x,
                    y,
                    heading,
                    medians,
                    choice,
                    request,
                    state["motion"],
                    state["reason"],
                ]
            )
        if now % 100 == 50:
            emitted = list(f.reports(now, (x, y)))
            packets.extend(emitted)
            raw.extend(emitted)
    return {
        "outcome": outcome,
        "end_ms": now,
        "path_m": round(path, 6),
        "selections": counts,
    }, {
        "end_xy": [x, y],
        "end_heading": heading,
        "decisions": decisions,
        "packets": raw,
    }


def run(split, out):
    start = time.perf_counter()
    out.mkdir(parents=True, exist_ok=True)
    arena = Arena()
    models = {}
    for name in ("connectome", "rewired"):
        model = FlyNose(load_variant(name, seed=0), seed=0)
        if not getattr(model, "use_sparse", False):
            model.W = csr_matrix(model.pack.W)
        models[name] = model
    cases = []
    with (
        gzip.GzipFile(
            filename=str(out / f"{split}-traces.jsonl.gz"),
            mode="wb",
            mtime=0,
            compresslevel=6,
        ) as gz,
        io.TextIOWrapper(gz) as stream,
    ):
        for seed in range(3000, 3006) if split == "dev" else range(4000, 4048):
            scene = Scenario(arena, seed)
            teacher = scene.ids[TARGET]
            methods = {"exact_uuid": Exact(teacher), "strongest_rssi": strongest}
            for name, model in models.items():
                methods[name] = Neural(model, teacher, scene.ids.values())
            case = {
                "seed": seed,
                "start": scene.start,
                "start_heading": scene.heading,
                "target": scene.target,
                "decoy": scene.decoy,
                "target_id": teacher,
                "decoy_id": scene.ids[DECOY],
                "decoy_power_advantage_db": 8 * (seed % 2),
                "speed_m_s": scene.forward_speed,
                "outcomes": {},
            }
            for name, method in methods.items():
                result, log = trial(arena, scene, method)
                case["outcomes"][name] = result
                stream.write(
                    json.dumps(
                        {"seed": seed, "policy": name, **log}, separators=(",", ":")
                    )
                    + "\n"
                )
            cases.append(case)
    summaries = {}
    for name in methods:
        rows = [r["outcomes"][name] for r in cases]
        counts = sum((Counter(x["selections"]) for x in rows), Counter())
        summaries[name] = {
            "outcomes": dict(Counter(x["outcome"] for x in rows)),
            "selections": dict(counts),
            "target_by_advantage_db": {
                db: sum(
                    case["outcomes"][name]["outcome"] == "target"
                    for case in cases
                    if case["decoy_power_advantage_db"] == db
                )
                for db in (0, 8)
            },
        }
    rows = [
        {
            n: {"outcome": "arrival" if r["outcome"] == "target" else "other"}
            for n, r in c["outcomes"].items()
        }
        for c in cases
    ]
    comparisons = [
        paired(rows, "connectome", r)
        for r in ("strongest_rssi", "rewired", "exact_uuid")
    ]
    payload = {
        "split": split,
        "summary": summaries,
        "comparisons": comparisons,
        "cases": cases,
    }
    (out / f"{split}.json").write_text(json.dumps(payload, indent=1) + "\n")
    print(
        json.dumps(
            {
                "summary": summaries,
                "comparisons": comparisons,
                "wall_seconds": time.perf_counter() - start,
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=("dev", "heldout"))
    parser.add_argument("--out", type=Path, default=HERE / "results")
    args = parser.parse_args()
    run(args.split, args.out)
