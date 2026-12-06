"""Audit saved dual trials from raw packet logs, physical poses and the original model."""

import argparse
import gzip
import json
import math
import time
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

import numpy as np
from fly_nose.encoder import Advert
from fly_nose.model import FlyNose, load_variant
from scipy.sparse import csr_matrix

from ..field import Arena

HERE = Path(__file__).parent


def require(condition, reason):
    if not condition:
        raise AssertionError(reason)


def rederive_medians(trace):
    """Rebuild each completed window directly from its time-stamped reports."""
    packet_windows = defaultdict(lambda: defaultdict(list))
    previous = -1
    for packet in trace["packets"]:
        t = packet["timestamp_ms"]
        require(t >= previous, "raw reports out of time order")
        previous = t
        end = (t // 500 + 1) * 500
        packet_windows[end][packet["session_id"]].append(packet["rssi_dbm"])
    output = {}
    for row in trace["decisions"]:
        end = row[0]
        levels = {s: median(values) for s, values in packet_windows[end].items()}
        require(levels == row[4], "reported medians differ from raw data")
        output[end] = levels
    return output


def verify_trajectory(case, trace, arena):
    """Independent kinematics using accepted command, exact expiration and end adjudication."""
    name = trace["policy"]
    summary = case["outcomes"][name]
    x, y = case["start"]
    heading = case["start_heading"]
    path = 0.0
    active = None
    decisions = iter(trace["decisions"])
    current = next(decisions, None)
    intervals = 0
    for now in range(0, 45_001, 50):
        if active:
            sent, operation, duration = active
            # Integrate only the portion of the preceding slice covered by the lease.
            dt = max(0, min(now, sent + duration) - max(now - 50, sent)) / 1000
            if operation == "forward":
                step = dt * case["speed_m_s"]
                x += step * math.cos(heading)
                y += step * math.sin(heading)
                path += step
            elif operation in ("left", "right"):
                sign = 1 if operation == "left" else -1
                heading = math.remainder(heading + sign * math.pi * dt, math.tau)
        outcome = None
        if math.dist((x, y), case["target"]) <= 0.07:
            outcome = "target"
        elif math.dist((x, y), case["decoy"]) <= 0.07:
            outcome = "decoy"
        elif arena.clearance((x, y)) <= 0.12:
            outcome = "obstacle"
        if outcome:
            require(
                summary["end_ms"] == now and summary["outcome"] == outcome,
                "geometric outcome",
            )
            require(math.dist(trace["end_xy"], (x, y)) < 1e-9, "final position")
            require(
                abs(math.remainder(heading - trace["end_heading"], math.tau)) < 1e-9,
                "end heading",
            )
            require(abs(path - summary["path_m"]) < 5.1e-7, "traveled path")
            if outcome != "timeout":
                require(current is None, "actions continue after stop")
            return intervals
        if now and now % 500 == 0:
            require(current is not None and current[0] == now, "missing decision")
            _, rx, ry, rh, levels, chosen, action, motion, reason = current
            require(math.dist((rx, ry), (x, y)) < 1e-9, "decision position")
            require(
                abs(math.remainder(rh - heading, math.tau)) < 1e-9, "decision heading"
            )
            if action is not None:
                duration = action["duration_ms"]
                require(type(duration) is int, "noninteger lease")
                if action["action"] == "stop":
                    require(duration == 0, "stop lease")
                else:
                    require(1 <= duration <= 250, "motion lease bounds")
            if motion != "stop":
                require(
                    chosen in levels and case["target_id"] in levels,
                    "unsafe motion with missing source",
                )
                require(
                    action["action"] == motion and reason == "started",
                    "unrequested motion",
                )
                active = (now, motion, action["duration_ms"])
                intervals += 1
            else:
                active = None
            current = next(decisions, None)
        if now == 45_000:
            require(
                summary["end_ms"] == now and summary["outcome"] == "timeout",
                "timeout adjudication",
            )
            require(
                current is None and math.dist(trace["end_xy"], (x, y)) < 1e-9,
                "timeout final pose",
            )
            require(
                abs(math.remainder(heading - trace["end_heading"], math.tau)) < 1e-9,
                "timeout heading",
            )
            require(abs(path - summary["path_m"]) < 5.1e-7, "timeout path")
            return intervals
    raise AssertionError("trial lacked terminal outcome")


def score_table(model, teacher, levels):
    """Compute scores from KC masks and KC->MBON weighting, independent of published thresholds."""
    teach = model.sniff([Advert((f"uuid:{teacher}",), -65.0)]).kc_active
    mass = model.kc_weight[teach].sum()
    table = {}
    for session, values in levels.items():
        batch = [[Advert((f"uuid:{session}",), level)] for level in sorted(values)]
        for level, smell in zip(sorted(values), model.sniff_many(batch), strict=True):
            total = model.kc_weight[smell.kc_active].sum()
            both = model.kc_weight[teach & smell.kc_active].sum()
            table[session, level] = (
                float(both / np.sqrt(total * mass)) if total and mass else 0.0
            )
    return table


def verify_selector(name, trace, medians, case, table, stats):
    target = case["target_id"]
    selections = Counter()
    for row in trace["decisions"]:
        now, _, _, _, _, actual, _, motion, _ = row
        levels = medians[now]
        require(
            all(s in (target, case["decoy_id"]) for s in levels), "unenrolled packet"
        )
        ranked = {}
        if name == "exact_uuid":
            expected = target if target in levels else None
        else:
            ranked = (
                levels if table is None else {s: table[s, v] for s, v in levels.items()}
            )
            if ranked:
                expected = min(ranked, key=lambda s: (-ranked[s], s))
                if table is not None and ranked[expected] < 0.5:
                    expected = None
            else:
                expected = None
        require(expected == actual, f"selector mismatch {case['seed']} at {now} {name}")
        selections["windows"] += 1
        if len(levels) == 2:
            selections["both_visible"] += 1
            if ranked:
                a, b = ranked.values()
                if a == b:
                    stats["simultaneous_equal_score"] += 1
                if table is not None:
                    if min(a, b) >= 0.5:
                        stats["simultaneous_both_above_threshold"] += 1
                    decoy = case["decoy_id"]
                    if ranked[decoy] >= 0.5:
                        stats["simultaneous_decoy_above_threshold"] += 1
                    if abs(a - b) <= 1e-6:
                        stats["simultaneous_score_tie_1e-6"] += 1
                if actual is not None and actual != target:
                    stats["simultaneous_wrong_choice"] += 1
        if actual is not None:
            selections["selected"] += 1
            if actual != target:
                selections["wrong"] += 1
                selections[
                    "wrong_with_target_visible"
                    if target in levels
                    else "wrong_while_target_absent"
                ] += 1
                if motion != "stop":
                    selections["wrong_motion"] += 1
        elif target in levels:
            selections["missed_visible"] += 1
    require(
        dict(selections) == case["outcomes"][name]["selections"], "wrong-source count"
    )
    stats["windows"] += len(trace["decisions"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--results", type=Path, default=HERE / "results")
    args = p.parse_args()
    start = time.perf_counter()
    report = json.loads((args.results / "heldout.json").read_text())
    cases = {r["seed"]: r for r in report["cases"]}
    require(set(cases) == set(range(4000, 4048)), "missing seeds")
    arena = Arena()
    models = {}
    for name in ("connectome", "rewired"):
        model = FlyNose(load_variant(name, seed=0), seed=0)
        # The audit explicitly selects the matrix used for each independent check.
        model.use_sparse = False
        dense = model.pack.W
        model.W = csr_matrix(dense)
        models[name] = (model, dense)
    stats = defaultdict(Counter)
    seen = set()
    dense_error = 0.0
    with gzip.open(args.results / "heldout-traces.jsonl.gz", "rt") as stream:
        for line in stream:
            record = json.loads(line)
            name, seed = record["policy"], record["seed"]
            case = cases[seed]
            require((seed, name) not in seen, "duplicate trial")
            seen.add((seed, name))
            medians = rederive_medians(record)
            levels = defaultdict(set)
            for row in medians.values():
                for s, v in row.items():
                    levels[s].add(v)
            table = None
            if name in models:
                model, dense = models[name]
                table = score_table(model, case["target_id"], levels)
                # Dense original readout cross-check on target and decoy at their first observed
                # level on every seed, independently of the batched sparse implementation.
                sparse = model.W
                model.W = dense
                model.learn([Advert((f"uuid:{case['target_id']}",), -65.0)])
                for s, values in levels.items():
                    first = min(values)
                    score = model.sniff([Advert((f"uuid:{s}",), first)]).approach
                    dense_error = max(dense_error, abs(score - table[s, first]))
                model.W = sparse
            counters = stats[name]
            verify_selector(name, record, medians, case, table, counters)
            counters["accepted_motion_requests"] += verify_trajectory(
                case, record, arena
            )
            counters["trials"] += 1
    require(
        len(seen) == 192 and dense_error <= 1e-5, "incomplete coverage or dense drift"
    )
    print(
        json.dumps(
            {
                "source_trials": len(seen),
                "max_sampled_dense_score_error": dense_error,
                "counts": stats,
            },
            indent=2,
        )
    )
    print("audit wall seconds", round(time.perf_counter() - start, 2))


if __name__ == "__main__":
    main()
