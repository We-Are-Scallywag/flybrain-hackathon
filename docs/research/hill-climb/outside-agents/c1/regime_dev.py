"""Paired DEV recognition sweep. Run one (network, variant) shard at a time, then report."""

from __future__ import annotations

import argparse
import csv
import gzip
from itertools import product
from pathlib import Path

import numpy as np

from .encoder import Advert
from .model import FlyNose, load_variant
from .recognition import LEARN_RSSI, VARIANTS, device

NETWORKS = range(61081, 61089)
FIRST_TRIAL, N_TRIALS, BOOT_SEED = 618100, 24, 618999
GAPS, DROPS, CHANGES = (10, 0, -5, -10, -20), (0, 10, 30), (0, 10, 20)
SIMILARITY = ("random", "maker", "maker+prefix")
CELLS = list(product(GAPS, DROPS, CHANGES, SIMILARITY))
FOCUS = CELLS.index((0, 10, 10, "maker"))
DECOY_RSSI = -65
DEFAULT_RAW = Path(__file__).resolve().parents[2] / "results/regime-dev-trials.csv.gz"
HEADER = ("net", "trial", "variant", "gap", "drop", "change", "decoys", "correct", "margin")


def phone(rng):
    fields = device(rng)
    return (f"mfr:{fields['mfr']}", f"uuid:{fields['svc']}",
            f"name:Phone{rng.integers(16):02d}-{fields['name']}")


def observed(rng, identities):
    """One observation's latent noise, coupled across all drop/change/similarity levels."""
    uniforms = [100 * rng.random(3)]
    while max(uniforms[-1]) < max(DROPS):
        uniforms.append(100 * rng.random(3))
    change_draw = 100 * rng.random(3)
    proposals = [phone(rng)]
    while any(all(p[i] == identity[i] for p in proposals)
              for identity in identities for i in range(3)):
        proposals.append(phone(rng))
    result = {}
    for drop in DROPS:
        keep = next(u >= drop for u in uniforms if max(u) >= drop)
        for change in CHANGES:
            for k, identity in enumerate(identities):
                result[drop, change, k] = tuple(
                    next(p[i] for p in proposals if p[i] != identity[i])
                    if change_draw[i] < change else identity[i]
                    for i in range(3) if keep[i]
                )
    return result


def make_room(seed):
    if not FIRST_TRIAL <= seed < FIRST_TRIAL + len(NETWORKS) * N_TRIALS:
        raise ValueError(f"trial {seed} is outside the allocated DEV rooms")
    rng = np.random.default_rng(seed)
    target = phone(rng)
    learn, test = observed(rng, [target]), observed(rng, [target])
    decoys = []
    for _ in range(9):
        maker, uuid, name = phone(rng)
        shared_name = target[2].rsplit("-", 1)[0] + "-" + name.rsplit("-", 1)[1]
        decoys.append(observed(rng, [(maker, uuid, name), (target[0], uuid, name),
                                     (target[0], uuid, shared_name)]))
    order = rng.permutation(10)
    rooms = []
    for gap, drop, change, similarity in CELLS:
        level = SIMILARITY.index(similarity)
        candidates = [Advert(test[drop, change, 0], DECOY_RSSI + gap)]
        candidates.extend(Advert(d[drop, change, level], DECOY_RSSI) for d in decoys)
        rooms.append((Advert(learn[drop, change, 0], LEARN_RSSI), candidates))
    # With candidate 0 the target, a shared uniform priority permutation breaks exact ties.
    return rooms, order


def evaluate(nose, rooms, order, check):
    """Cache repeated adverts' KC responses within a room. Score with FlyNose's own readout."""
    adverts = list(dict.fromkeys(a for _, candidates in rooms for a in candidates))
    index = {a: i for i, a in enumerate(adverts)}
    batches = np.array_split(np.arange(len(adverts)), (len(adverts) + 31) // 32)
    activity = np.concatenate([
        nose._sniff_batch([[adverts[i]] for i in batch])[0] for batch in batches
    ], axis=1)
    scores_by_teach = {}
    for teach in dict.fromkeys(teach for teach, _ in rooms):
        nose.learn([teach])
        scores_by_teach[teach] = nose._approach(activity)
    results = []
    for j, (teach, candidates) in enumerate(rooms):
        scores = scores_by_teach[teach][[index[a] for a in candidates]]
        if check and j == FOCUS:
            nose.learn([teach])
            direct = np.array([s.approach for s in nose.sniff_many([[a] for a in candidates])])
            np.testing.assert_allclose(scores, direct, rtol=1e-5, atol=1e-6)
            assert order[np.argmax(scores[order])] == order[np.argmax(direct[order])]
        correct = int(order[np.argmax(scores[order])] == 0)
        results.append((correct, float(scores[0]) - float(scores[1:].max())))
    return results


def run(seed, variant, raw):
    # Each invocation appends only one complete shard to one file.
    first = FIRST_TRIAL + NETWORKS.index(seed) * N_TRIALS
    if raw.exists():
        with gzip.open(raw, "rt", newline="") as f:
            if any(int(r["net"]) == seed and r["variant"] == variant for r in csv.DictReader(f)):
                raise ValueError(f"{seed} {variant} already present in {raw}")
    nose = FlyNose(load_variant(variant, seed), seed)
    rows = []
    for t in range(first, first + N_TRIALS):
        rooms, order = make_room(t)
        outcomes = evaluate(nose, rooms, order, check=t == first)
        rows.extend((seed, t, variant, *cell, correct, margin)
                    for cell, (correct, margin) in zip(CELLS, outcomes, strict=True))
    new = not raw.exists()
    with gzip.open(raw, "at", newline="") as f:
        writer = csv.writer(f)
        if new:
            writer.writerow(HEADER)
        writer.writerows(rows)
    print(f"{seed} {variant}: {len(rows)} rows", flush=True)


def read_trials(raw):
    arr = np.full((len(NETWORKS), N_TRIALS, len(CELLS), len(VARIANTS), 2), np.nan)
    cell_index = {cell: j for j, cell in enumerate(CELLS)}
    with gzip.open(raw, "rt", newline="") as f:
        for r in csv.DictReader(f):
            n = NETWORKS.index(int(r["net"]))
            t = int(r["trial"]) - FIRST_TRIAL - n * N_TRIALS
            if not 0 <= t < N_TRIALS:
                raise ValueError(f"mispaired trial {r}")
            j = cell_index[int(r["gap"]), int(r["drop"]), int(r["change"]), r["decoys"]]
            v = VARIANTS.index(r["variant"])
            if np.isfinite(arr[n, t, j, v, 0]):
                raise ValueError(f"duplicate trial {r}")
            arr[n, t, j, v] = int(r["correct"]), float(r["margin"])
    if not np.isfinite(arr).all():
        raise ValueError("incomplete or nonfinite paired grid")
    if not (np.isin(arr[..., 0], [0, 1]).all() and (np.abs(arr[..., 1]) <= 1.00001).all()):
        raise ValueError("score outside its range")
    correct, margin = arr[..., 0], arr[..., 1]
    if ((correct == 0) & (margin > 0)).any() or ((correct == 1) & (margin < 0)).any():
        raise ValueError("winner disagrees with target-minus-best-decoy margin")
    return arr


def report(raw):
    # Resample integer success counts before converting to percentages, so a tie stays zero.
    totals = read_trials(raw).sum(axis=1)
    scales = np.array([100.0, 1.0]) / N_TRIALS
    means = totals.mean(axis=0) * scales
    diffs = totals[:, :, :1, :] - totals[:, :, 1:, :]
    delta = diffs.mean(axis=0) * scales
    # Each network seed has its own rooms. Keep all cells, variants and rooms paired as a block.
    rng = np.random.default_rng(BOOT_SEED)
    picks = rng.integers(len(NETWORKS), size=(5000, len(NETWORKS)))
    weights = np.stack([(picks == i).mean(axis=1) for i in range(len(NETWORKS))], axis=1)
    boots = (weights @ diffs.reshape(len(NETWORKS), -1)).reshape((-1, *delta.shape)) * scales
    lo, hi = np.percentile(boots, [2.5, 97.5], axis=0)
    critical = np.percentile(np.abs(boots[..., 0] - delta[..., 0]).max(axis=(1, 2)), 95)
    leads = (delta[..., 0] > 0).all(axis=1)
    pointwise = (lo[..., 0] > 0).all(axis=1)
    simultaneous = (delta[..., 0] > critical).all(axis=1)
    candidate = None
    if pointwise.any():
        candidate = FOCUS if pointwise[FOCUS] else int(np.argmax(lo[..., 0].min(axis=1)))

    print("# Paired DEV phone recognition, full grid\n")
    print("Eight calibration/control seeds 61081–61088 on one real connectome, 24 distinct "
          "rooms each, trial seeds 618100–618291. "
          "Every cell contains 192 paired trials per variant and nine decoys. "
          "R/S/X = real / shuffled (rewired) / random. Deltas are R minus the named control.")
    print("\nTeach −60 dBm, decoys −65 dBm, target −65 + gap. The three fields are maker, "
          "service UUID and whole name. Change is conditional on retention. "
          "Margin is target minus best-decoy approach. Larger is better for both metrics.")
    print("\n95% intervals resample eight independent network/room clusters jointly 5,000 times "
          "(seed 618999). Table intervals are pointwise. The simultaneous accuracy screen "
          f"across 270 comparisons uses a common half-width of {critical:.2f} pp.")
    print(f"\nTop-1 leads both by point estimate in {leads.sum()}/135 cells, by both positive "
          f"pointwise lower bounds in {pointwise.sum()}/135, and by simultaneous bounds in "
          f"{simultaneous.sum()}/135. Against shuffled alone, real wins / ties / loses in "
          f"{(delta[:, 0, 0] > 0).sum()} / {(delta[:, 0, 0] == 0).sum()} / "
          f"{(delta[:, 0, 0] < 0).sum()} cells. Margin exceeds both by point estimate in "
          f"{(delta[..., 1] > 0).all(axis=1).sum()}/135 and by both positive pointwise "
          f"lower bounds in {(lo[..., 1] > 0).all(axis=1).sum()}/135.")
    print(f"\nPractical cell (gap, drop, change, similarity): {CELLS[FOCUS]}. "
          f"DEV candidate per the protocol: {CELLS[candidate] if candidate is not None else 'none'}.")
    print("\nEqually weighted full-grid mean top-1 R/S/X (%): " +
          " / ".join(f"{v:.2f}" for v in means[..., 0].mean(axis=0)) + ". Mean margins: " +
          " / ".join(f"{v:+.4f}" for v in means[..., 1].mean(axis=0)) + ".")
    print("\n| Gap dB | Drop % | Change % | Decoys | Top-1 % R/S/X | ΔS pp [95% CI] | "
          "ΔX pp [95% CI] | Margin R/S/X | ΔS margin [95% CI] | ΔX margin [95% CI] |")
    print("|---:|---:|---:|---|---|---|---|---|---|---|")
    for j, cell in enumerate(CELLS):
        columns = list(map(str, cell))
        for metric, digits in ((0, 2), (1, 4)):
            columns.append(" / ".join(f"{v:.{digits}f}" for v in means[j, :, metric]))
            for v in range(2):
                k = (j, v, metric)
                columns.append(f"{delta[k]:+.{digits}f} [{lo[k]:+.{digits}f}, {hi[k]:+.{digits}f}]")
        print("| " + " | ".join(columns) + " |")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="action", required=True)
    shard = sub.add_parser("run")
    shard.add_argument("net", type=int, choices=NETWORKS)
    shard.add_argument("variant", choices=VARIANTS)
    for parser in (shard, sub.add_parser("report")):
        parser.add_argument("--raw", type=Path, default=DEFAULT_RAW)
    args = ap.parse_args()
    if args.action == "run":
        run(args.net, args.variant, args.raw)
    else:
        report(args.raw)


if __name__ == "__main__":
    main()
