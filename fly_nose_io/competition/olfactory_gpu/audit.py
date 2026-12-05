"""Recount the compact GPU predictions on CPU, with exploratory grouped intervals."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import numpy as np


def audit(directory):
    with np.load(directory / "predictions.npz", allow_pickle=False) as f:
        p = f["gallery_index"]
        truth = f["query_gallery_index"]
        gallery = f["gallery_odor_indices"]
        names = f["methods"].tolist()
        transforms = f["transforms"].tolist()
        grid = f["grid"]
        if (
            p.shape != (12, 3, 6, 2, 100, 12)
            or (p >= 12).any()
            or not np.array_equal(f["episode_seeds"], np.arange(618100, 618200))
            or f["network_seeds"].tolist() != [61083, 61084, 61085]
            or len(f["dev_odor_keys"]) != 55
        ):
            raise ValueError("unexpected panel or seed")
        for i in range(len(truth)):
            if len(set(gallery[i])) != 12 or sorted(truth[i]) != list(range(12)):
                raise ValueError("duplicate class or misaligned query")
        if gallery.min() < 0 or gallery.max() >= 55:
            raise ValueError("outside DEV gallery")
    score = p == truth
    if not np.array_equal(p[:, 0, [0, 4, 5]], p[:, 1, [0, 4, 5]]) or not np.array_equal(
        p[:, 1, [0, 4, 5]], p[:, 2, [0, 4, 5]]
    ):
        raise ValueError("unseeded baselines changed across network seeds")
    with (directory / "all_cells.csv").open() as f:
        cells = list(csv.DictReader(f))
    expected = {}
    for ci, c in enumerate(grid):
        for j, name in enumerate(names):
            for t, tf in enumerate(transforms):
                expected[(*c, name, tf)] = score[ci, :, j, t].sum()
    if len(cells) != len(expected):
        raise ValueError("incorrect grid size")
    for r in cells:
        key = (
            *(float(r[x]) for x in ("retained_fraction", "individual_sd", "shared_log_sd")),
            r["method"],
            r["readout"],
        )
        if expected.pop(key) != int(r["correct"]) or int(r["queries"]) != 3600:
            raise ValueError("grid tally disagrees")
    # Grid points share measurements and are averaged as repeated conditions. The
    # bootstrap resamples network, episode and chemical identifiers, never each grid trial.
    means = score.mean(0).transpose(0, 3, 4, 1, 2)
    odor = np.take_along_axis(gallery, truth, axis=1)
    delta = means[:, :, :, 0:1, :] - means
    rng = np.random.default_rng(618199)
    boots = []
    for _ in range(2000):

        def weights(n):
            return np.bincount(rng.integers(n, size=n), minlength=n)

        w = weights(3)[:, None, None] * weights(100)[None, :, None] * weights(55)[odor][None, :, :]
        boots.append(np.einsum("neq,neqmt->mt", w, delta) / w.sum())
    ci = np.percentile(100 * np.array(boots), [2.5, 97.5], axis=0)
    pooled = 100 * means.mean(axis=(0, 1, 2))
    summaries = {}
    for j, name in enumerate(names):
        summaries[name] = {
            tf: dict(
                accuracy_pc=float(pooled[j, t]),
                native_minus_pp=float(pooled[0, t] - pooled[j, t]),
                paired_exploratory_interval_pp=ci[:, j, t].tolist(),
            )
            for t, tf in enumerate(transforms)
        }
    return dict(
        unique_episodes=100,
        shared_trials_per_grid=1200,
        network_seeds=3,
        grid_cells_recounted=len(cells),
        rows_recounted=int(score.size),
        prediction_array_sha256=hashlib.sha256(p.tobytes()).hexdigest(),
        dev_descriptive=summaries,
    )


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("directory", type=Path)
    result = audit(a.parse_args().directory)
    print(json.dumps(result, indent=2, allow_nan=False))
