"""Score the single preregistered held-out two-station experiment."""

import argparse
import gzip
import hashlib
import json
import math
import multiprocessing
from collections import Counter
from pathlib import Path
from time import perf_counter

import numpy as np

from fly_nose_io.competition.olfactory_reliability.experiment import CONFIRM
from .recognition import METHODS
from .run import HERE, evaluate_panel

NETWORKS = range(63093, 63099)
EPISODES = range(639300, 639340)


def worker(args):
    method, seed, root, out = args
    folder = out / str(seed)
    folder.mkdir(exist_ok=True)
    return seed, evaluate_panel(method, root, folder, EPISODES, seed, CONFIRM)


def walk_time(record):
    cut = record["cutoff_ms"]
    return sum(
        max(0, min(cut, c["deadline_ms"]) - c["t"])
        for c in record["commands"]
        if c["accepted_motion"] == "forward"
    )


def stats(values):
    return {
        "sum": float(sum(values)),
        "min": float(min(values)),
        "median": float(np.median(values)),
        "max": float(max(values)),
    }


def read_results(out, worlds):
    n = len(NETWORKS)
    e = len(EPISODES)
    results = {}
    success = {}
    recount = 0
    negatives = 0
    for method in METHODS:
        cells = np.zeros((n, e, 2), dtype=np.int8)
        counts = Counter()
        walking = []
        contacts = 0
        durations = []
        neg = Counter()
        negative_motion = []
        position_rows = []
        for i, seed in enumerate(NETWORKS):
            file = out / str(seed) / (method + ".jsonl.gz")
            with gzip.open(file, "rt") as stream:
                for r in map(json.loads, stream):
                    ep = r["episode"]
                    target = r["target_station"]
                    duration = walk_time(r)
                    if r["condition"] != "nominal":
                        negatives += 1
                        neg[(r["condition"], r["outcome"])] += 1
                        negative_motion.append(
                            {
                                "network_seed": seed,
                                "condition": r["condition"],
                                "visited": r["visited_stations"],
                                "active_walk_ms": duration,
                                "accepted_forward": sum(
                                    c["accepted_motion"] == "forward"
                                    for c in r["commands"]
                                ),
                            }
                        )
                        continue
                    recount += 1
                    counts[r["outcome"]] += 1
                    walking.append(duration)
                    durations.append(r["cutoff_ms"])
                    contacts += r["solid_contact_samples"]
                    cells[i, ep - EPISODES.start, target] = int(
                        r["outcome"] == "correct_target_stop"
                    )
                    raw_xy = r["final_pose"][:2]
                    position_rows.append(
                        math.dist(
                            raw_xy, worlds[ep - EPISODES.start]["centers"][target]
                        )
                    )
        success[method] = cells.mean(axis=2)
        results[method] = {
            "correct": int(cells.sum()),
            "n": cells.size,
            "counts": dict(counts),
            "accepted_forward_ms": stats(walking),
            "cutoff_ms": stats(durations),
            "target_distance_at_rest_m": stats(position_rows),
            "scan_contact_samples": contacts,
            "correct_by_network": [int(x.sum()) for x in cells],
            "negative_counts": {" ".join(k): v for k, v in sorted(neg.items())},
            "negative_trials": negative_motion,
        }
    if recount != 1920 or negatives != 48:
        raise ValueError("missing trajectories")
    differences = {method: [] for method in METHODS}
    rng = np.random.default_rng(639339)
    for _ in range(2500):
        nets = rng.integers(n, size=n)
        eps = rng.integers(e, size=e)
        ix = np.ix_(nets, eps)
        real = success["connectome"][ix].mean()
        for method in METHODS:
            differences[method].append(100 * (real - success[method][ix].mean()))
    for method in METHODS:
        results[method].update(
            real_minus_pp=100 * float((success["connectome"] - success[method]).mean()),
            paired_ci95_pp=np.percentile(differences[method], [2.5, 97.5]).tolist(),
        )
    return results


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("model_dir", type=Path)
    ap.add_argument("--out", type=Path, default=HERE / "confirm")
    ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args()
    a.out.mkdir(exist_ok=True, parents=True)
    if any(a.out.iterdir()):
        raise ValueError("use an empty output directory to preserve existing records")
    start = perf_counter()
    jobs = [
        (method, seed, a.model_dir, a.out) for seed in NETWORKS for method in METHODS
    ]
    with multiprocessing.get_context("fork").Pool(a.workers) as pool:
        batches = pool.map(worker, jobs, chunksize=1)
    worlds = batches[0][1][1]
    if any(scenes != worlds for _, (_, scenes, _, _) in batches):
        raise ValueError("different sensory stimuli or placements across arms")
    (a.out / "worlds.json").write_text(
        json.dumps(dict(zip(EPISODES, worlds, strict=True)), indent=1) + "\n"
    )
    results = read_results(a.out, worlds)
    report = {
        "nominal_trajectories": 1920,
        "negative_trajectories": 48,
        "networks": list(NETWORKS),
        "episode_count": len(EPISODES),
        "host_seconds": perf_counter() - start,
        "workers": a.workers,
        "methods": results,
    }
    (a.out / "summary.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    files = sorted(p for p in a.out.rglob("*") if p.is_file())
    (a.out / "SHA256SUMS").write_text(
        "".join(
            f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.relative_to(a.out)}\n"
            for f in files
        )
    )
    print(
        {
            method: (r["correct"], r["n"], r["paired_ci95_pp"])
            for method, r in results.items()
        },
        report["host_seconds"],
    )


if __name__ == "__main__":
    main()
