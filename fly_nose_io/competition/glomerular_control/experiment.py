"""Native vs within-glomerulus partner-swapped ORN->PN wiring in the full recurrent FlyNose circuit.

Reuses the olfactory_reliability source, episode generator, classifier and bootstrap layout
unchanged. DEV chemistry only; the reserved chemical pool is never loaded.
"""

import argparse
import csv
import gzip
import hashlib
import io
import json
import multiprocessing as mp
from pathlib import Path
from time import perf_counter

import numpy as np
from fly_nose.model import FlyNose, load_variant

from fly_nose_io.competition.olfactory_reliability.experiment import (
    DEV,
    K,
    Panel,
    classify,
    episode,
    input_index,
    source,
)

from .controls import diff, eligibility, invariants, pairing_swap

HERE = Path(__file__).resolve().parent
PANEL = Panel("dev", (61087, 61088, 61089), range(618300, 618400), 618399)
assert PANEL.pool == DEV.pool == "dev"
RANDOMIZATIONS = 5
STREAM = 61830  # control randomization stream tag
SWAP_FAMILIES = ("pairing", "pairing_exact")
COLUMNS = ("representation", "network_seed", "episode", "query", "odor", "predicted", "correct")
CONTRASTS = (  # (minuend, subtrahend); frozen before scoring
    ("connectome", "pairing"),  # primary
    ("connectome", "pairing_exact"),
    ("pairing", "rewired"),
    ("pairing", "random"),
    ("connectome", "rewired"),
    ("connectome", "random"),
    ("class_mean", "connectome"),
    ("class_mean", "pairing"),
)
EQUIVALENCE_PP = 2.0


def build(variant, seed):
    native = load_variant("connectome", seed)
    if variant in ("connectome", "rewired", "random"):
        return native, load_variant(variant, seed), None
    family, r = variant.rsplit("_r", 1)
    exact = family == "pairing_exact"
    ss = np.random.SeedSequence([seed, STREAM, int(r), int(exact)])
    ctrl = pairing_swap(native, ss, exact_count=exact)
    invariants(native, ctrl, exact_count=exact)
    return native, ctrl, exact


def evaluate(args):
    variant, seed = args
    channels, ids, rates = source(PANEL)
    native, pack, exact = build(variant, seed)
    groups, norn = input_index(pack, channels)
    model = FlyNose(pack, seed)  # identical calibration routine and seed for every arm
    info = dict(variant=variant, network_seed=seed, calibration=model.calibration)
    if exact is not None:
        info.update(
            diff=diff(native, pack, channels),
            swaps_accepted=pack.metadata["control_swaps_accepted"],
            swaps_attempted=pack.metadata["control_swaps_attempted"],
            invariants="passed",
        )
    rows, digests = [], []
    for ep in PANEL.episodes:
        x, odor, order, tie = episode(ep, rates, groups, norn)
        digests.append(
            hashlib.sha256(x.tobytes() + odor.tobytes() + order.tobytes() + tie.tobytes()).hexdigest()
        )
        response, _ = model._run(x.T)
        features = {variant: response[model.idx["PN"]].T}
        if variant == "connectome":
            features["class_mean"] = np.column_stack([x[:, g].mean(axis=1) for g in groups])
        for name, vectors in features.items():
            picked, correct, _ = classify(vectors, order, tie)
            rows.extend(
                (name, seed, ep, i, ids[odor[t]], ids[odor[p]], int(ok))
                for i, (t, p, ok) in enumerate(zip(order, picked, correct, strict=True))
            )
    return rows, digests, info


def table(rows):
    import pandas as pd

    df = pd.DataFrame(rows, columns=COLUMNS)
    t = df.pivot(index=["network_seed", "episode", "odor"], columns="representation", values="correct")
    t = t.sort_index().astype(float)
    for fam in SWAP_FAMILIES:
        cols = [f"{fam}_r{r}" for r in range(RANDOMIZATIONS)]
        t[fam] = t[cols].mean(axis=1)  # average of matched randomizations, same row
    return t


def summarize(rows):
    t = table(rows)
    if len(t) != len(PANEL.seeds) * len(PANEL.episodes) * K or t.isna().any().any():
        raise ValueError("unpaired design")
    nets, eps, odors = (np.unique(t.index.get_level_values(i)) for i in range(3))
    ns = nets.searchsorted(t.index.get_level_values(0))
    es = eps.searchsorted(t.index.get_level_values(1))
    os_ = odors.searchsorted(t.index.get_level_values(2))
    methods = list(t.columns)
    y = t.to_numpy()
    rng = np.random.default_rng(PANEL.bootstrap_seed)
    boots = []
    for _ in range(2500):

        def draws(size):
            return np.bincount(rng.integers(size, size=size), minlength=size)

        w = draws(len(nets))[ns] * draws(len(eps))[es] * draws(len(odors))[os_]
        boots.append((w @ y) / w.sum())
    b = 100 * np.asarray(boots)
    col = {m: j for j, m in enumerate(methods)}
    arms = {
        m: dict(
            correct=float(y[:, j].sum()),
            trials=len(y),
            accuracy_pc=100 * float(y[:, j].mean()),
            ci95_pc=np.percentile(b[:, j], [2.5, 97.5]).tolist(),
            by_network={str(s): float(y[ns == i, j].sum()) for i, s in enumerate(nets)},
        )
        for m, j in col.items()
    }

    def contrast(a, c):
        d = y[:, col[a]] - y[:, col[c]]
        lo, hi = np.percentile(b[:, col[a]] - b[:, col[c]], [2.5, 97.5])
        return dict(
            diff_pp=100 * float(d.mean()),
            paired_ci95_pp=[float(lo), float(hi)],
            discordant_rows=int(np.sum(d != 0)),
            by_network_pp={str(s): 100 * float(d[ns == i].mean()) for i, s in enumerate(nets)},
            within_equivalence_margin=bool(-EQUIVALENCE_PP < lo and hi < EQUIVALENCE_PP),
            excludes_zero=bool(lo > 0 or hi < 0),
        )

    contrasts = {f"{a} - {c}": contrast(a, c) for a, c in CONTRASTS}
    per_rand = {
        f"connectome - {fam}_r{r}": contrast("connectome", f"{fam}_r{r}")
        for fam in SWAP_FAMILIES
        for r in range(RANDOMIZATIONS)
    }
    return dict(
        rows_per_arm=len(y),
        clusters=dict(network=len(nets), episode=len(eps), chemical=len(odors)),
        equivalence_margin_pp=EQUIVALENCE_PP,
        arms=arms,
        contrasts=contrasts,
        per_randomization=per_rand,
    )


def jobs():
    variants = ["connectome", "rewired", "random"] + [
        f"{fam}_r{r}" for fam in SWAP_FAMILIES for r in range(RANDOMIZATIONS)
    ]
    return [(v, s) for v in variants for s in PANEL.seeds]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=HERE / "dev")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    start = perf_counter()
    with mp.get_context("fork").Pool(a.workers) as pool:
        batches = pool.map(evaluate, jobs())
    if len({tuple(d) for _, d, _ in batches}) != 1:
        raise ValueError("input draws differ across arms")
    rows = sorted(r for g, _, _ in batches for r in g)
    a.out.mkdir(parents=True, exist_ok=True)
    with (
        (a.out / "predictions.csv.gz").open("wb") as f,
        gzip.GzipFile(fileobj=f, mode="wb", filename="", mtime=0) as blob,
        io.TextIOWrapper(blob, encoding="utf8", newline="") as stream,
    ):
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(COLUMNS)
        w.writerows(rows)
    (a.out / "inputs.sha256").write_text(
        "".join(f"{d}  episode-{ep}\n" for ep, d in zip(PANEL.episodes, batches[0][1], strict=True))
    )
    channels, _, _ = source(PANEL)
    native = load_variant("connectome", PANEL.seeds[0])
    controls = dict(
        eligibility={
            fam: eligibility(native, fam == "pairing_exact", channels) for fam in SWAP_FAMILIES
        },
        jobs=[info for _, _, info in batches],
    )
    (a.out / "controls.json").write_text(json.dumps(controls, indent=1, sort_keys=True) + "\n")
    result = summarize(rows)
    (a.out / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: round(v["accuracy_pc"], 3) for k, v in result["arms"].items()}))
    print(json.dumps({k: [round(v["diff_pp"], 2), [round(x, 2) for x in v["paired_ci95_pp"]]]
                      for k, v in result["contrasts"].items()}))
    print(f"{perf_counter() - start:.2f} seconds")


if __name__ == "__main__":
    main()
