"""One-shot 12-odor identification across disjoint samples of individual ORNs."""

import argparse
import csv
import gzip
import hashlib
import json
import multiprocessing as mp
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

import numpy as np
from fly_nose.model import FlyNose, load_variant

HERE = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Panel:
    pool: str
    seeds: tuple[int, ...]
    episodes: range
    bootstrap_seed: int


DEV = Panel("dev", (61080, 61081, 61082), range(618000, 618100), 618099)
CONFIRM = Panel("reserved", tuple(range(63080, 63090)), range(638000, 638100), 638099)
PANELS = {"dev": DEV, "confirm": CONFIRM}
VARIANTS = ("connectome", "rewired", "random")
BASES = (
    "raw_orn",
    "class_mean",
    "direct_sparse_projection",
    "class_gaussian_projection",
)
K = 12


def source(panel=DEV):
    with (HERE / "data/hallem_responses.csv").open() as f:
        reader = csv.DictReader(f)
        channels = reader.fieldnames[3:]
        rows = [r for r in reader if r["pool"] == panel.pool]
    sfr = json.loads((HERE / "data/source.json").read_text())[
        "spontaneous_spikes_per_s"
    ]
    rates = np.maximum(
        0, np.array([[float(r[g]) + sfr[g] for g in channels] for r in rows])
    )
    if len(rows) != 55 or np.any(rates.max(axis=1) <= 0):
        raise ValueError("incomplete odor panel")
    return (
        channels,
        [r["inchikey"] for r in rows],
        rates / rates.max(axis=1, keepdims=True),
    )


def input_index(pack, channels):
    roles = np.asarray(pack.metadata["role"])
    gloms = np.asarray(pack.metadata["glomerulus"])[roles == "ORN"]
    groups = [np.flatnonzero(gloms == g) for g in channels]
    if any(len(x) < 2 for x in groups):
        raise ValueError("cannot split receptor class")
    return groups, len(gloms)


def episode(seed, source_rates, groups, norn):
    # No network seed, weight, readout, carried mask or output label influences draws.
    rng = np.random.default_rng(seed)
    odor_indices = rng.choice(len(source_rates), K, replace=False)
    gate = [[], []]
    which = [[], []]
    for i, indices in enumerate(groups):
        shuffled = rng.permutation(indices)
        half = len(indices) // 2
        for view, slice_ in enumerate((shuffled[:half], shuffled[half : 2 * half])):
            gate[view].extend(slice_)
            which[view].extend([i] * half)
    if set(gate[0]) & set(gate[1]):
        raise ValueError("presentation neuron masks overlap")
    data = np.zeros((2 * K, norn), dtype=np.float32)
    for v in (0, 1):
        mean = source_rates[odor_indices][:, which[v]]
        activity = np.maximum(
            0.0,
            mean * rng.lognormal(-0.5 * 0.5**2, 0.5, size=mean.shape)
            + rng.normal(0, 0.12, size=mean.shape),
        )
        total = activity.sum(axis=1, keepdims=True)
        if np.any(total <= 0):
            raise ValueError("no active drive")
        data[v * K : (v + 1) * K, gate[v]] = 4 * activity / total
    order = rng.permutation(K)
    data[K:] = data[K + order].copy()
    tie = np.array([rng.permutation(K) for _ in range(K)])
    return data, odor_indices, order, tie


def classify(features, order, tie):
    # Rows come from the representation only, with the same unlabeled query order for every method.
    vectors = np.asarray(features, dtype=np.float64)
    norm = np.linalg.norm(vectors, axis=1, keepdims=True)
    vectors = np.divide(vectors, norm, out=np.zeros_like(vectors), where=norm > 0)
    scores = vectors[K:] @ vectors[:K].T
    rankings = np.take_along_axis(scores, tie, axis=1)
    choices = tie[np.arange(K), rankings.argmax(axis=1)]
    ties = (scores == scores.max(axis=1, keepdims=True)).sum(axis=1)
    return choices, (choices == order).astype(int), ties


def projectors(pack, seed, norn, ngroups):
    role = np.asarray(pack.metadata["role"])
    pn = np.flatnonzero(role == "PN")
    orn = np.flatnonzero(role == "ORN")
    counts = pack.counts[np.ix_(pn, orn)]
    rng = np.random.default_rng(np.random.SeedSequence([seed, 28131]))
    projection = np.zeros((len(pn), norn), dtype=np.float32)
    for j, c in enumerate((counts != 0).sum(axis=1)):
        if c:
            indices = rng.choice(norn, size=c, replace=False)
            projection[j, indices] = rng.choice([-1.0, 1.0], size=c) / np.sqrt(c)
    gaussian = rng.normal(0, 1 / np.sqrt(ngroups), size=(len(pn), ngroups)).astype(
        np.float32
    )
    return projection, gaussian


def evaluate(args):
    variant, seed, panel = args
    channels, ids, rates = source(panel)
    pack = load_variant(variant, seed)
    groups, norn = input_index(pack, channels)
    model = FlyNose(pack, seed)
    if variant == "connectome":
        direct, gaussian = projectors(pack, seed, norn, len(groups))
    rows = []
    digests = []
    for ep in panel.episodes:
        x, odor, order, tie = episode(ep, rates, groups, norn)
        digests.append(
            hashlib.sha256(
                x.tobytes() + odor.tobytes() + order.tobytes() + tie.tobytes()
            ).hexdigest()
        )
        # Same unchanged dynamics and terminal projection-neuron readout for every wiring.
        response, _ = model._run(x.T)
        features = {variant: response[model.idx["PN"]].T}
        if variant == "connectome":
            pooled = np.column_stack([x[:, g].mean(axis=1) for g in groups])
            features.update(
                raw_orn=x,
                class_mean=pooled,
                direct_sparse_projection=x @ direct.T,
                class_gaussian_projection=pooled @ gaussian.T,
            )
        for name, vectors in features.items():
            picked, correct, tied = classify(vectors, order, tie)
            rows.extend(
                (
                    name,
                    seed,
                    ep,
                    i,
                    ids[odor[truth]],
                    ids[odor[pred]],
                    int(ok),
                    int(n_tie),
                )
                for i, (truth, pred, ok, n_tie) in enumerate(
                    zip(order, picked, correct, tied, strict=True)
                )
            )
    return rows, digests


def summarize(rows, panel):
    import pandas as pd

    df = pd.DataFrame(rows, columns=COLUMNS)
    table = df.pivot(
        index=["network_seed", "episode", "odor"],
        columns="representation",
        values="correct",
    ).sort_index()
    if (
        len(table) != len(panel.seeds) * len(panel.episodes) * K
        or table.isna().any().any()
    ):
        raise ValueError("unpaired design")
    nets, episodes, odors = map(np.unique, zip(*table.index, strict=True))
    ns = nets.searchsorted(table.index.get_level_values(0))
    es = episodes.searchsorted(table.index.get_level_values(1))
    os_ = odors.searchsorted(table.index.get_level_values(2))
    methods = list(table.columns)
    y = table.to_numpy()
    rng = np.random.default_rng(panel.bootstrap_seed)
    boots = []
    for _ in range(2500):

        def draws(size):
            return np.bincount(rng.integers(size, size=size), minlength=size)

        w = draws(len(nets))[ns] * draws(len(episodes))[es] * draws(len(odors))[os_]
        boots.append((w @ y) / w.sum())
    b = np.asarray(boots)
    real = methods.index("connectome")
    result = {}
    for j, name in enumerate(methods):
        ci = np.percentile(100 * b[:, j], [2.5, 97.5])
        diff = np.percentile(100 * (b[:, real] - b[:, j]), [2.5, 97.5])
        acc = float(y[:, j].mean())
        result[name] = dict(
            correct=int(y[:, j].sum()),
            trials=len(y),
            accuracy_pc=100 * acc,
            ci95_pc=ci.tolist(),
            above_chance_pp=100 * (acc - 1 / K),
            real_minus_pp=100 * float((y[:, real] - y[:, j]).mean()),
            paired_ci95_pp=diff.tolist(),
            by_network={
                str(seed): int(y[ns == i, j].sum()) for i, seed in enumerate(nets)
            },
        )
    return result


COLUMNS = (
    "representation",
    "network_seed",
    "episode",
    "query",
    "odor",
    "predicted",
    "correct",
    "tied_at_max",
)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--panel", choices=PANELS, default="dev")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    panel = PANELS[a.panel]
    if a.out is None:
        a.out = HERE / a.panel
    if a.panel == "confirm" and any(
        (a.out / f).exists()
        for f in ("predictions.csv.gz", "inputs.sha256", "summary.json")
    ):
        raise FileExistsError(
            f"preserving confirmation artifacts already present in {a.out}"
        )
    start = perf_counter()
    jobs = [(v, s, panel) for v in VARIANTS for s in panel.seeds]
    with mp.get_context("fork").Pool(a.workers) as pool:
        batches = pool.map(evaluate, jobs)
    if len({tuple(d) for _, d in batches}) != 1:
        raise ValueError("input draws differ across methods")
    rows = sorted(row for group, _ in batches for row in group)
    a.out.mkdir(parents=True, exist_ok=True)
    # Deterministic gzip product, independent of local time, temp path and worker count.
    import io

    with (
        (a.out / "predictions.csv.gz").open("wb") as file,
        gzip.GzipFile(fileobj=file, mode="wb", filename="", mtime=0) as blob,
        io.TextIOWrapper(blob, encoding="utf8", newline="") as stream,
    ):
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(COLUMNS)
        w.writerows(rows)
    (a.out / "inputs.sha256").write_text(
        "".join(
            f"{digest}  episode-{ep}\n"
            for ep, digest in zip(panel.episodes, batches[0][1], strict=True)
        )
    )
    result = summarize(rows, panel)
    (a.out / "summary.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
    print(json.dumps({k: round(v["accuracy_pc"], 3) for k, v in result.items()}))
    print(f"{perf_counter() - start:.2f} seconds")


if __name__ == "__main__":
    main()
