"""fly-nose-trials: tune on train fields, evaluate on held-out fields, write every trial.

Protocol: each policy instance (policy x variant x seed) tries its 6-setting grid on the train
fields (families open / partial / office, seeds 100+), the best setting by (success rate, then
mean time) is frozen, then it runs once on every held-out field (new seeds 5000+, plus a
fourth layout family, two_walls, never seen in tuning). Every trial of both splits goes to
trials.csv; summary.md reports the held-out split only.
"""

from __future__ import annotations

import argparse
import csv
import math
import multiprocessing as mp
import os
import sys
import time
from pathlib import Path

import numpy as np

from .policies import POLICIES, make_policy
from .sim import Sim, make_field

TRAIN_LAYOUTS = ("open", "partial", "office")
HELD_LAYOUTS = ("open", "partial", "office", "two_walls", "venue")  # two_walls, venue: never tuned on
NOSE_SEEDS = (0, 1, 2)
COLUMNS = [
    "policy", "variant", "seed", "layout", "field_id", "split", "hold", "gain", "selected",
    "success", "time_s", "distance_m", "wrong_target", "decoy_touched", "collisions",
    "stop_ticks", "interventions", "final_dist_target", "final_dist_decoy", "start_dist_target",
]


def run_trial(task: tuple) -> dict:
    policy, seed, layout, field_seed, split, hold, gain, code = task
    sim = Sim(make_field(layout, field_seed))
    p = make_policy(policy, hold, gain, seed, code)
    p.reset(sim.learning_adverts())
    obs = sim.reset()
    while not sim.done:
        obs = sim.step(p.act(obs))
    r = sim.result()
    return dict(
        policy=policy, variant=getattr(p, "variant", "") or ("none" if policy.startswith("rssi") else ""),
        seed=seed, layout=layout, field_id=sim.f.field_id, split=split, hold=hold, gain=gain,
        selected=0, **r,
    )


def instances(quick: bool, code: str = "intensity") -> list[tuple[str, int]]:
    seeds = (0,) if quick else NOSE_SEEDS
    out = []
    for name in POLICIES:
        if code == "pop" and name.endswith("_blind"):
            continue
        sd = seeds[:2] if name.endswith("_blind") else seeds  # blind: 2 net seeds, budget
        out += [(name, 0)] if name.startswith("rssi") else [(name, s) for s in sd]
    return out


def fields(layouts, base: int, n: int) -> list[tuple[str, int]]:
    return [(lay, base + i) for lay in layouts for i in range(n)]


def _pool_map(pool, tasks, label):
    rows, t0 = [], time.time()
    for i, r in enumerate(pool.imap_unordered(run_trial, tasks, chunksize=2), 1):
        rows.append(r)
        if i % 200 == 0 or i == len(tasks):
            print(f"  {label}: {i}/{len(tasks)} trials, {time.time() - t0:.0f}s", flush=True)
    return rows


def run_all(quick: bool, workers: int, code: str = "intensity") -> list[dict]:
    from .policies import make_policy as mk

    n_train, n_held = (2, 3) if quick else (6, 15)
    train = fields(TRAIN_LAYOUTS, 100, n_train)
    held = fields(HELD_LAYOUTS, 5000, n_held)
    insts = instances(quick, code)
    # sort so a worker's consecutive tasks reuse its cached noses
    with mp.Pool(workers) as pool:
        tasks = [
            (pol, sd, lay, fs, "train", a, g, code)
            for pol, sd in insts
            for a, g in mk(pol, 3, 1.0, sd).grid
            for lay, fs in train
        ]
        print(f"tuning: {len(tasks)} trials on {len(train)} train fields", flush=True)
        train_rows = _pool_map(pool, tasks, "train")
        best: dict[tuple[str, int], tuple[float, float]] = {}
        for (pol, sd) in insts:
            by: dict[tuple[float, float], list[dict]] = {}
            for r in train_rows:
                if r["policy"] == pol and r["seed"] == sd:
                    by.setdefault((r["hold"], r["gain"]), []).append(r)
            score = lambda k: (np.mean([x["success"] for x in by[k]]), -np.mean([x["time_s"] for x in by[k]]))
            best[(pol, sd)] = max(by, key=score)
        for r in train_rows:
            r["selected"] = int((r["hold"], r["gain"]) == best[(r["policy"], r["seed"])])
        htasks = [
            (pol, sd, lay, fs, "heldout", *best[(pol, sd)], code) for pol, sd in insts for lay, fs in held
        ]
        print(f"held-out: {len(htasks)} trials on {len(held)} fields", flush=True)
        held_rows = _pool_map(pool, htasks, "heldout")
        for r in held_rows:
            r["selected"] = 1
    print("selected settings (hold, gain):")
    for k, v in best.items():
        print(f"  {k[0]:<16} seed {k[1]}: {v}")
    return train_rows + held_rows


# ---- summary ------------------------------------------------------------------------------
def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def _group(rows, key):
    out: dict = {}
    for r in rows:
        out.setdefault(key(r), []).append(r)
    return out


def _label(r):
    return r["policy"]


def table(rows, key=_label) -> list[str]:
    lines = [
        "| group | trials | success (95% CI) | median time s (all) | median time s (successes) | median distance m | failed, ended nearer decoy | collisions/trial |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for k, rs in _group(rows, key).items():
        n = len(rs)
        s = sum(int(r["success"]) for r in rs)
        lo, hi = wilson(s, n)
        ts = [r["time_s"] for r in rs if r["success"]]
        lines.append(
            f"| {k} | {n} | {100 * s / n:.1f}% ({100 * lo:.1f}-{100 * hi:.1f}) "
            f"| {np.median([r['time_s'] for r in rs]):.1f} | {np.median(ts) if ts else float('nan'):.1f} "
            f"| {np.median([r['distance_m'] for r in rs]):.2f} "
            f"| {100 * np.mean([r['wrong_target'] for r in rs]):.1f}% "
            f"| {np.mean([r['collisions'] for r in rs]):.1f} |"
        )
    return lines


def paired(rows, a: str, b: str, rng) -> str:
    """Success(a) - success(b), averaged per field, cluster bootstrap over fields."""
    fa, fb = {}, {}
    for r in rows:
        (fa if r["policy"] == a else fb if r["policy"] == b else {}).setdefault(r["field_id"], []).append(float(r["success"]))
    ids = sorted(set(fa) & set(fb))
    if not ids:
        return f"| {a} - {b} | 0 | not run | |"
    d = np.array([np.mean(fa[i]) - np.mean(fb[i]) for i in ids])
    boots = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(2000)]
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return f"| {a} - {b} | {len(d)} | {100 * d.mean():+.1f} pp | {100 * lo:+.1f} to {100 * hi:+.1f} |"


def write_outputs(rows: list[dict], out: Path, quick: bool, elapsed: float, code: str = "intensity") -> None:
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "trials.csv", "w", newline="") as f:
        w = csv.DictWriter(f, COLUMNS)
        w.writeheader()
        for r in sorted(rows, key=lambda r: (r["split"], r["policy"], r["seed"], r["field_id"], r["hold"], r["gain"])):
            w.writerow({c: (int(r[c]) if isinstance(r[c], (bool, np.bool_)) else r[c]) for c in COLUMNS})
    held = [r for r in rows if r["split"] == "heldout"]
    train = [r for r in rows if r["split"] == "train"]
    rng = np.random.default_rng(0)
    L = [
        "# fly-nose results" + ("  (QUICK smoke run, not the real numbers)" if quick else ""),
        "",
        *([f"**Nose signal: {code} code** (see policies.py). Baselines are rerun unchanged.", ""] if code != "intensity" else []),
        f"Held-out: {len(held)} trials on {len({r['field_id'] for r in held})} fields "
        f"(new seeds, plus the unseen two_walls layout); tuning: {len(train)} trials on "
        f"{len({r['field_id'] for r in train})} train fields. Run took {elapsed:.0f}s. "
        "Every trial is in trials.csv (split column). 180 s limit; success = within 0.5 m.",
        "**What is being compared.** Primary rows (nose_connectome/rewired/random/nolearn, "
        "rssi_filtered) get exactly Interface v1: the target's median RSSI per window, identity "
        "given by the session id. Target selection is therefore already solved for them, and any "
        "nose-vs-rssi_filtered difference is steering-signal quality under noise and missing "
        "windows, not identity. The *_blind rows and rssi_naive get no identity (all devices heard) "
        "and are the only place identity is tested.",
        "",
        "Failures count as 180 s in 'median time (all)'. Wilson CIs treat trials as independent; "
        "trials of the same field are not (see the paired table, which resamples fields).",
        "",
        "## Held-out, per policy (nose rows pool 3 net seeds)",
        "",
        *table(held),
        "",
        "## Held-out, per policy and seed",
        "",
        *table(held, lambda r: f"{r['policy']} s{r['seed']}"),
        "",
        "## Venue (RoomPlan scan of the hackathon room), held-out only, own rows",
        "",
        *table([r for r in held if r["layout"] == "venue"]),
        "",
        "## Held-out, per layout",
        "",
        *table(held, lambda r: f"{r['layout']} / {r['policy']}"),
        "",
        "## Paired difference in success rate (per-field, cluster bootstrap 95% CI over fields)",
        "",
        "| comparison | fields | diff | 95% CI |",
        "|---|---|---|---|",
    ]
    for a, b in [
        ("nose_connectome", "nose_rewired"), ("nose_connectome", "nose_random"),
        ("nose_connectome", "nose_nolearn"), ("nose_connectome", "rssi_filtered"),
        ("nose_connectome", "rssi_naive"), ("rssi_filtered", "rssi_naive"),
        ("nose_rewired", "nose_random"), ("nose_connectome_blind", "nose_rewired_blind"),
        ("nose_connectome_blind", "rssi_naive"), ("nose_connectome", "nose_connectome_blind"),
    ]:
        L.append(paired(held, a, b, rng))
    L += ["", "Same comparisons on the venue fields only:", "",
          "| comparison | fields | diff | 95% CI |", "|---|---|---|---|"]
    venue = [r for r in held if r["layout"] == "venue"]
    for a, b in [("nose_connectome", "nose_rewired"), ("nose_connectome", "nose_random"),
                 ("nose_connectome", "rssi_filtered"), ("rssi_filtered", "rssi_naive")]:
        L.append(paired(venue, a, b, rng))
    L += ["", "## Train split (tuning grid, selected settings only)", "", *table([r for r in train if r["selected"]]), ""]
    (out / "summary.md").write_text("\n".join(L))
    print("\n".join(L))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="fly-nose-trials", description=__doc__)
    ap.add_argument("--quick", action="store_true", help="~2 minute smoke run")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--code", choices=("intensity", "pop"), default="intensity", help="nose signal (policies.py)")
    ap.add_argument("--out", type=Path, default=None, help="default results/, or results/pop/ for --code pop")
    a = ap.parse_args(argv)
    out = a.out or Path(__file__).resolve().parents[2] / "results" / ("" if a.code == "intensity" else a.code)
    t0 = time.time()
    rows = run_all(a.quick, a.workers, a.code)
    write_outputs(rows, out, a.quick, time.time() - t0, a.code)
    return 0


if __name__ == "__main__":
    sys.exit(main())
