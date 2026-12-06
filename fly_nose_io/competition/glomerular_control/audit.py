"""Re-derive every score and paired interval from raw predictions, without running any model.

Uses only csv and NumPy (no pandas, no import of experiment.py). Usage: python audit.py [dir]
"""

import csv
import gzip
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SEEDS, EPISODES, K, R = (61087, 61088, 61089), range(618300, 618400), 12, 5
FAMILIES = ("pairing", "pairing_exact")
ARMS = {"connectome", "class_mean", "rewired", "random"} | {
    f"{f}_r{r}" for f in FAMILIES for r in range(R)
}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def main(folder):
    with (HERE.parent / "olfactory_reliability/data/hallem_responses.csv").open() as s:
        keys = sorted({r["inchikey"] for r in csv.DictReader(s)},
                      key=lambda k: hashlib.sha256(k.encode()).digest())
    dev = set(keys[:55])
    cell = {}
    with gzip.open(folder / "predictions.csv.gz", "rt", newline="") as s:
        for r in csv.DictReader(s):
            require(r["representation"] in ARMS, "unknown arm")
            require({r["odor"], r["predicted"]} <= dev, "non-DEV chemical")
            require(int(r["correct"]) == (r["odor"] == r["predicted"]), "label/outcome mismatch")
            key = (int(r["network_seed"]), int(r["episode"]), r["odor"])
            require(key[0] in SEEDS and key[1] in EPISODES, "seed outside panel")
            require((r["representation"],) + key not in cell, "duplicate row")
            cell[(r["representation"],) + key] = int(r["correct"])
    rows = sorted({k[1:] for k in cell})
    require(len(rows) == len(SEEDS) * len(EPISODES) * K, "row count")
    require(len(cell) == len(rows) * len(ARMS), "unpaired arm")
    truth_by_episode = {}
    for n, e, o in rows:
        truth_by_episode.setdefault((n, e), set()).add(o)
    require(all(len(v) == K for v in truth_by_episode.values()), "12 distinct odors per episode")
    require(len({frozenset(truth_by_episode[(n, e)]) for n in SEEDS for e in EPISODES}) ==
            len(EPISODES), "episode odor sets differ across network seeds")
    arms = sorted(ARMS)
    y = np.array([[cell[(a,) + k] for a in arms] for k in rows], float)
    col = {a: j for j, a in enumerate(arms)}
    for f in FAMILIES:
        col[f] = y.shape[1]
        y = np.column_stack([y, y[:, [col[f"{f}_r{r}"] for r in range(R)]].mean(1)])
    summary = json.loads((folder / "summary.json").read_text())
    for a, j in col.items():
        require(abs(summary["arms"][a]["accuracy_pc"] - 100 * y[:, j].mean()) < 1e-9, f"acc {a}")
    nets, eps, ods = (np.unique([k[i] for k in rows], return_inverse=True) for i in range(3))
    rng = np.random.default_rng(618399)
    boots = []
    for _ in range(2500):
        w = np.ones(len(rows))
        for uniq, inv in (nets, eps, ods):
            w = w * np.bincount(rng.integers(len(uniq), size=len(uniq)), minlength=len(uniq))[inv]
        boots.append(w @ y / w.sum())
    b = 100 * np.array(boots)
    for name, c in summary["contrasts"].items():
        a1, a2 = name.split(" - ")
        require(abs(c["diff_pp"] - 100 * (y[:, col[a1]] - y[:, col[a2]]).mean()) < 1e-9, name)
        ci = np.percentile(b[:, col[a1]] - b[:, col[a2]], [2.5, 97.5])
        require(np.allclose(ci, c["paired_ci95_pp"], atol=1e-9), f"interval {name}")
    controls = json.loads((folder / "controls.json").read_text())
    swapped = [j for j in controls["jobs"] if "diff" in j]
    require(len(swapped) == 2 * R * len(SEEDS) and all(j["invariants"] == "passed" for j in swapped),
            "control invariants")
    for f in FAMILIES:
        ch = [j["diff"]["edges_changed_driven"] for j in swapped if j["variant"].startswith(f + "_r")
              and (f == "pairing_exact") == j["variant"].startswith("pairing_exact")]
        print(f"{f}: assayed-class edges changed per network {min(ch)}-{max(ch)}")
    print(f"audit ok: {len(rows)} paired rows x {len(ARMS)} arms; "
          f"primary connectome - pairing = {summary['contrasts']['connectome - pairing']['diff_pp']:.3f} pp")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "dev")
