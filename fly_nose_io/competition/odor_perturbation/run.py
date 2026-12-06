"""Run the fixed two-template odor perturbation assay from the repository root."""
import argparse
import csv
import gzip
import io
import itertools
import json
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from fly_nose.model import FlyNose, load_variant
from fly_nose_io.competition.olfactory_reliability import experiment as prior

HERE = Path(__file__).resolve().parent
LEVELS = np.array([0, .025, .05, .10, .20, .30, .50, .75, 1])
SEED = 61090
METHODS = ("connectome", "rewired", "random", "class_mean", "mlp")
FIELDS = ("method", "base", "donor", "rep", "fraction", "truth", "choice", "margin")


def panel():
    split = json.loads((HERE.parent / "learned_nose/dev/run.json").read_text())["split"]
    with (prior.HERE / "data/hallem_responses.csv").open() as handle:
        reader = csv.DictReader(handle)
        channels = reader.fieldnames[3:]
        rows = [r for r in reader if r["pool"] == "dev" and r["inchikey"] in split["novel"]]
    ids = [r["inchikey"] for r in rows]
    assert len(set(ids)) == 20 and not set(ids).intersection(split["train"])
    rates = np.maximum(0, np.array([[float(r[g]) for g in channels] for r in rows]))
    return ids, channels, rates / rates.max(axis=1, keepdims=True)


def draws(a, b, rep, rates, groups, norn):
    rng = np.random.default_rng([830017, a, b, rep])
    patterns = (1 - LEVELS[:, None]) * rates[a] + LEVELS[:, None] * rates[b]
    splits = [np.array_split(rng.permutation(g)[:2*(len(g)//2)], 2) for g in groups]
    x = np.zeros((len(LEVELS), 4, norn), np.float32)
    for view in range(2):
        mask = np.concatenate([pair[view] for pair in splits])
        group = np.repeat(np.arange(len(groups)), [len(pair[view]) for pair in splits])
        for label in range(2):
            gain = rng.lognormal(-.5 * .5**2, .5, len(mask))
            background = rng.normal(0, .12, len(mask))
            pattern = patterns if label else rates[a][None, :]
            drive = np.maximum(0, pattern[:, group] * gain + background)
            view_data = x[:, 2*view + label, :]
            view_data[:, mask] = 4 * drive / drive.sum(axis=1, keepdims=True)
    return x, rng.integers(2, size=2)


def evaluate(method):
    ids, channels, rates = panel()
    pack = load_variant(method if method in METHODS[:3] else "connectome", SEED)
    groups, norn = prior.input_index(pack, channels)
    if method == "mlp":
        from .ann import make_encoder
        encode = make_encoder()
    elif method == "class_mean":
        def encode(x):
            return np.column_stack([x[:, g].mean(axis=1) for g in groups])
    else:
        model = FlyNose(pack, SEED)

        def encode(x):
            response, _ = model._run(x.T)
            return response[model.idx["PN"]].T

    tasks = [(a, b, rep) for a, b in itertools.permutations(range(len(ids)), 2)
             for rep in range(4)]
    choices, margins, endpoint_choices, endpoint_margins = [], [], [], []
    for i in range(0, len(tasks), 4):
        batch = [draws(*task, rates, groups, norn) for task in tasks[i:i+4]]
        x = np.stack([item[0] for item in batch])
        tie = np.stack([item[1] for item in batch])[:, None, :]
        features = encode(x.reshape(-1, norn)).reshape(*x.shape[:3], -1).astype(float)
        unit = features / np.maximum(np.linalg.norm(features, axis=-1, keepdims=True), 1e-30)
        scores = unit[:, :, 2:] @ unit[:, :, :2].swapaxes(-1, -2)
        diff = scores[..., 1] - scores[..., 0]
        choices.append(np.where(diff == 0, tie, diff > 0))
        margins.append(diff * [-1, 1])
        query = unit[:, :, 3]
        toward_donor = np.einsum("bld,bd->bl", query, unit[:, -1, 1] - unit[:, 0, 0])
        endpoint_choices.append(np.where(toward_donor == 0, tie[:, :, 1], toward_donor > 0))
        endpoint_margins.append(toward_donor)
    return method, *(np.concatenate(v) for v in (choices, margins, endpoint_choices, endpoint_margins))


def save(out, results):
    out.mkdir(parents=True, exist_ok=True)
    ids, _, rates = panel()
    pairs = list(itertools.permutations(range(len(ids)), 2))
    angles = []
    for a, b in pairs:
        c = (1 - LEVELS[:, None]) * rates[a] + LEVELS[:, None] * rates[b]
        cos = (c @ rates[a]) / (np.linalg.norm(rates[a]) * np.linalg.norm(c, axis=1))
        angles.append(np.rad2deg(np.arccos(np.clip(cos, -1, 1))))
    angle = np.mean(angles, axis=0)
    rng = np.random.default_rng(830099)
    # 2,000 matched bootstrap draws per pair, each resampling its four noisy trials.
    weights = rng.multinomial(4, [.25]*4, size=(2000, len(pairs))).reshape(2000,-1)
    summary = []
    endpoint_summary = []
    with (out/"predictions.csv.gz").open("wb") as raw, gzip.GzipFile(
        filename="", fileobj=raw, mode="wb", mtime=0
    ) as blob, io.TextIOWrapper(blob, newline="") as stream:
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(FIELDS)
        for method, choices, margins, donor_choices, donor_margins in results:
            with (out/f"generalization-{method}.csv.gz").open("wb") as e_raw, gzip.GzipFile(
                filename="", fileobj=e_raw, mode="wb", mtime=0
            ) as e_blob, io.TextIOWrapper(e_blob, newline="") as e_stream:
                ew = csv.writer(e_stream, lineterminator="\n")
                ew.writerow(("base", "donor", "rep", "fraction", "chose_donor", "donor_minus_base_cosine"))
                for i, ((a,b), rep) in enumerate(itertools.product(pairs, range(4))):
                    for j, f in enumerate(LEVELS):
                        ew.writerow((ids[a],ids[b],rep,f,donor_choices[i,j],format(donor_margins[i,j], ".10g")))
            for j,f in enumerate(LEVELS):
                endpoint_summary.append((method,f,100*(1-donor_choices[:,j].mean())))
            errors = choices != np.arange(2)
            error = errors.mean(axis=(0,2)) * 100
            bounds = np.percentile((weights @ errors.mean(axis=2)) * (100/len(choices)), [2.5,97.5], axis=0)
            for j, f in enumerate(LEVELS):
                summary.append([f, method, error[j], errors[:,j,0].mean()*100,
                                errors[:,j,1].mean()*100, angle[j], *bounds[:,j]])
            for i, ((a,b), rep) in enumerate(itertools.product(pairs, range(4))):
                for j,f in enumerate(LEVELS):
                    for truth in range(2):
                        w.writerow((method, ids[a], ids[b], rep, f, truth,
                                    choices[i,j,truth], format(margins[i,j,truth], ".10g")))
    with (out/"generalization.csv").open("w", newline="") as stream:
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(("method","fraction","recognized_original_pct"))
        w.writerows(endpoint_summary)
    with (out/"summary.csv").open("w", newline="") as stream:
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(("fraction","method","error_pct","false_alarm_pct","miss_pct","angle_deg","lo_pct","hi_pct"))
        w.writerows(summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    with ProcessPoolExecutor(args.workers, mp_context=multiprocessing.get_context("spawn")) as pool:
        save(args.out, pool.map(evaluate, METHODS))
