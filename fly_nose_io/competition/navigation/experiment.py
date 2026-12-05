"""Run the preregistered paired search comparison, on virtual time only."""

import argparse
import gzip
import io
import json
import math
import time
from collections import Counter
from pathlib import Path
from statistics import mean, median

import numpy as np

from fly_nose_io.actuator.mock import MockActuator
from fly_nose_io.integration.circuit import CircuitPolicy
from fly_nose_io.replay import windows
from fly_nose_io.simulation.room import DECOY, TARGET

from .field import HORIZON, WINDOW_MS, Arena, Field
from .policies import ActiveProbe, CachedFly, Probe

HERE = Path(__file__).parent


def observation(packets, now, last_packet, heading):
    start = now - WINDOW_MS
    local = [{"type": "tick", "timestamp_ms": 0}]
    local.extend({**p, "timestamp_ms": p["timestamp_ms"] - start} for p in packets)
    local.append({"type": "tick", "timestamp_ms": WINDOW_MS})
    (obs,) = windows(local, TARGET, [TARGET, DECOY], WINDOW_MS)
    if obs["packet_count"]:
        last_packet = now - obs["last_packet_age_ms"]
    obs.update(
        timestamp_ms=now,
        last_packet_age_ms=None if last_packet is None else now - last_packet,
        heading_rad=heading,
        heading_valid=True,
        obstacle=False,
        stop=False,
    )
    return obs, last_packet


def trial(arena, f, policy):
    actor = MockActuator()
    state = actor.tick(0)
    x, y = f.start
    heading = f.heading
    path = 0.0
    closest = math.dist(f.start, f.target)
    last_packet = None
    packets, raw, rows, interventions = [], [], [], []
    reason = "timeout"
    has_signal = False
    previous = "startup"
    for now in range(0, HORIZON + 1, 50):
        if state["motion"] != "stop":
            dt = (
                min(now, state["deadline_ms"], state["safe_until_ms"]) - (now - 50)
            ) / 1000
            if state["motion"] == "forward":
                distance = f.forward_speed * dt
                x += distance * math.cos(heading)
                y += distance * math.sin(heading)
                path += distance
            else:
                heading = math.remainder(
                    heading + (1 if state["motion"] == "left" else -1) * math.pi * dt,
                    math.tau,
                )
        closest = min(closest, math.dist((x, y), f.target))
        reached = closest <= 0.07
        blocked = arena.clearance((x, y)) <= 0.12
        obs = None
        if now and now % WINDOW_MS == 0:
            obs, last_packet = observation(packets, now, last_packet, heading)
            packets.clear()
            has_signal = bool(obs["packet_count"])
            obs.update(obstacle=blocked, stop=reached)
        state = actor.update_safety(
            now, obstacle=blocked, stop=reached, signal_ok=has_signal
        )
        override = state["reason"] if state["safe_until_ms"] is None else None
        if override and override != previous and now:
            interventions.append([now, override])
        previous = override
        if reached or blocked:
            reason = "arrival" if reached else "obstacle"
            break
        if obs is not None:
            action = policy(obs.copy())
            if action is not None:
                actor.arm(now)
                state = actor.command(now, {**action, "seq": len(rows)})
            rows.append([obs, action, state["motion"], state["reason"], [x, y]])
        if now % 100 == 50:
            new = list(f.packets(now, (x, y)))
            packets.extend(new)
            raw.extend(new)
    summary = {
        "outcome": reason,
        "end_ms": now,
        "path_m": round(path, 6),
        "closest_m": round(closest, 6),
        "interventions": interventions,
        "missing_windows": sum(not r[0]["packet_count"] for r in rows),
    }
    return summary, {
        "windows": rows,
        "packets": raw,
        "end_xy": [x, y],
        "end_heading": heading,
    }


def stats(rows):
    return {
        "arrivals": sum(r["outcome"] == "arrival" for r in rows),
        "n": len(rows),
        "outcomes": dict(Counter(r["outcome"] for r in rows)),
        "mean_closest_m": mean(r["closest_m"] for r in rows),
        "median_path_m": median(r["path_m"] for r in rows),
        "mean_capped_seconds": mean(
            r["end_ms"] / 1000 if r["outcome"] == "arrival" else HORIZON / 1000
            for r in rows
        ),
    }


def paired(rows, a, b):
    diff = np.array(
        [
            int(case[a]["outcome"] == "arrival") - int(case[b]["outcome"] == "arrival")
            for case in rows
        ]
    )
    wins, losses = int(sum(diff > 0)), int(sum(diff < 0))
    n = wins + losses
    p = min(1.0, 2 * sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n)
    # Resample field seeds, preserving both outcomes within each pair.
    rng = np.random.default_rng(4172)
    ci = np.quantile(
        rng.choice(diff, (10000, len(diff)), replace=True).mean(1), [0.025, 0.975]
    )
    return {
        "contrast": [a, b],
        "wins": wins,
        "losses": losses,
        "ties": len(rows) - n,
        "arrival_rate_difference": float(np.mean(diff)),
        "paired_bootstrap_95pct": ci.tolist(),
        "exact_sign_p_two_sided": p,
    }


def run(split, out):
    out.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    arena, neural = Arena(), CachedFly()
    if split == "dev":
        seeds = range(100, 112)
        margins, lengths, gates = (0, 1), (1, 2), (0.2, 0.6)
    else:
        params = json.loads((HERE / "selected.json").read_text())
        seeds = range(1000, 1048)
        margins, lengths, gates = (
            [params["margin"]],
            [params["length"]],
            [params["gate"]],
        )
    records = []
    trace_path = out / f"{split}-traces.jsonl.gz"
    with (
        gzip.GzipFile(
            filename=str(trace_path), mode="wb", mtime=0, compresslevel=6
        ) as gz,
        io.TextIOWrapper(gz) as trace,
    ):
        for seed in seeds:
            f = Field(arena, seed)
            variants = {f"probe_m{m}": Probe(m) for m in margins}
            variants["stock_fly"] = CircuitPolicy(neural, TARGET)
            for length in lengths:
                variants[f"fit_l{length}"] = ActiveProbe(length)
                for g in gates:
                    variants[f"flyfit_l{length}_g{g}"] = ActiveProbe(length, neural, g)
            case = {
                "seed": seed,
                "start": f.start,
                "target": f.target,
                "start_heading": f.heading,
                "decoy": f.decoy,
                "actual_forward_m_s": f.forward_speed,
                "path_exponent": f.exponent,
                "policies": {},
            }
            for name, policy in variants.items():
                summary, log = trial(arena, f, policy)
                case["policies"][name] = summary
                trace.write(
                    json.dumps(
                        {"seed": seed, "policy": name, **log}, separators=(",", ":")
                    )
                    + "\n"
                )
            records.append(case)
    summaries = {key: stats([r["policies"][key] for r in records]) for key in variants}
    pairs = []
    if split == "heldout":
        simple, stock, fit, hybrid = list(variants)
        pairs = [
            paired([r["policies"] for r in records], a, b)
            for a, b in (
                (fit, simple),
                (hybrid, fit),
                (stock, simple),
                (hybrid, simple),
            )
        ]
    report = {
        "split": split,
        "summary": summaries,
        "comparisons": pairs,
        "cases": records,
    }
    (out / f"{split}.json").write_text(json.dumps(report, indent=1) + "\n")
    print(
        json.dumps(
            {
                "summary": summaries,
                "comparisons": pairs,
                "wall_seconds": time.perf_counter() - start,
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("split", choices=("dev", "heldout"))
    p.add_argument("--out", type=Path, default=HERE / "results")
    args = p.parse_args()
    run(args.split, args.out)
