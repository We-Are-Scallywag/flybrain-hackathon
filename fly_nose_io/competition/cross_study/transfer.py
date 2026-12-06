"""Descriptive between-study identity test with original baseline-corrected response units."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from fly_nose.model import FlyNose, load_variant
from fly_nose_io.competition.olfactory_reliability.experiment import input_index
from fly_nose_io.competition.odor_dog.recognition import normalize
from .screen import HERE, sources

STUDIES = ("Hallem.2006.EN", "Kreher.2008.EN")
METHODS = ("connectome", "rewired", "random", "class_mean")
SEED = 61087
RECEPTORS = ("Or2a", "Or7a", "Or35a", "Or47a", "Or82a")
# Selected columns transcribed from Kreher et al. supplement p3 Table S1A; input cross-check only.
CHECK = {
    "propanoic acid": (-6, -43, -19, -19, 5),
    "geranyl acetate": (2, 6, -1, -4, 88),
    "E2-hexenal": (6, 177, 147, 10, 7),
    "2,3-butanedione": (7, 20, -3, 30, 2),
    "2-heptanone": (28, 12, 61, 133, 18),
    "methyl salicylate": (2, 6, -16, -6, -4),
    "benzaldehyde": (-2, 175, 39, 7, -10),
    "acetophenone": (2, 19, -15, 29, -6),
    "2-methylphenol": (-5, -11, -4, -7, -9),
    "1-butanol": (4, 105, 138, 23, 20),
    "1-hexanol": (12, 64, 165, 27, 33),
    "1-octen-3-ol": (17, 27, 73, 59, 36),
    "ethyl acetate": (7, 22, -3, 89, 4),
    "ethyl butyrate": (4, 18, 53, 51, 14),
    "propyl acetate": (8, 24, 68, 145, 8),
    "pentyl acetate": (28, 20, 107, 189, 15),
    "isopentyl acetate": (38, -5, 5, 111, 14),
}


def extract(root, out):
    _, db, sfr = sources(root)
    overlap = next(
        r
        for r in json.loads((HERE / "overlap.json").read_text())
        if (r["left"], r["right"]) == STUDIES
    )
    with (HERE.parent / "olfactory_reliability/data/hallem_responses.csv").open() as f:
        names = {r["inchikey"]: r["odor"] for r in csv.DictReader(f)}
    order = {r: g for g, r in (x.split(":") for x in overlap["channels"])}
    if set(order) != set(RECEPTORS) or {names[k] for k in overlap["keys"]} != set(
        CHECK
    ):
        raise ValueError("different panel")
    rows = []
    for k in overlap["keys"]:
        for study in STUDIES:
            vals = [
                db[study][r, order[r]][k] - sfr[study][r, order[r]] for r in RECEPTORS
            ]
            if study == STUDIES[1] and tuple(vals) != CHECK[names[k]]:
                raise ValueError(
                    f"Kreher primary discrepancy {names[k]}: {vals} vs {CHECK[names[k]]}"
                )
            rows.append([study, k, names[k], *vals])
    with (out / "measured.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["study", "inchikey", "odor", *(order[r] for r in RECEPTORS)])
        w.writerows(rows)


def run(out):
    with (out / "measured.csv").open() as f:
        reader = csv.DictReader(f)
        channels = reader.fieldnames[3:]
        rows = list(reader)
    ids = sorted({r["inchikey"] for r in rows})
    n = len(ids)
    pack = load_variant("connectome", SEED)
    groups, norn = input_index(pack, channels)
    drives = {}
    empty = {}
    for study in STUDIES:
        selected = {r["inchikey"]: r for r in rows if r["study"] == study}
        values = np.maximum(0, [[float(selected[i][g]) for g in channels] for i in ids])
        x = np.zeros((n, norn), dtype=np.float32)
        for i, g in enumerate(groups):
            x[:, g] = values[:, i, None] / len(g)
        total = x.sum(axis=1, keepdims=True)
        empty[study] = [key for key, s in zip(ids, total[:, 0], strict=True) if s == 0]
        drives[study] = np.divide(4 * x, total, out=np.zeros_like(x), where=total > 0)
    choices = []
    results = {}
    for m in METHODS:
        neural = None if m == "class_mean" else FlyNose(load_variant(m, SEED), SEED)
        reps = {}
        for s, x in drives.items():
            if neural is None:
                features = np.column_stack([x[:, g].mean(axis=1) for g in groups])
            else:
                features = neural._run(x.T)[0][neural.idx["PN"]].T
            reps[s] = normalize(features)
        stats = []
        for d, (a, b) in enumerate((STUDIES, STUDIES[::-1])):
            rng = np.random.default_rng([SEED, d])
            refs = rng.permutation(n)
            queries = rng.permutation(n)
            scores = reps[b][queries] @ reps[a][refs].T
            for query, row in zip(queries, scores, strict=True):
                tie = rng.permutation(n)
                p = refs[tie[np.argmax(row[tie])]]
                choices.append(
                    [
                        m,
                        a,
                        b,
                        ids[query],
                        ids[p],
                        int(query == p),
                        int((row == row.max()).sum()),
                    ]
                )
                stats.append(int(query == p))
        results[m] = {
            "hallem_to_kreher": sum(stats[:n]),
            "kreher_to_hallem": sum(stats[n:]),
            "both": sum(stats),
            "total": 2 * n,
        }
    with (out / "predictions.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "method",
                "reference_study",
                "query_study",
                "true",
                "predicted",
                "correct",
                "max_ties",
            ]
        )
        w.writerows(choices)
    record = {
        "n_chemical_clusters": n,
        "n_cross_study_directions": 2,
        "empty_profiles_after_rectification": empty,
        "results": results,
    }
    (out / "results.json").write_text(json.dumps(record, indent=2) + "\n")
    print(record)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path)
    p.add_argument("--out", type=Path, default=HERE)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if a.source:
        extract(a.source, a.out)
    run(a.out)
