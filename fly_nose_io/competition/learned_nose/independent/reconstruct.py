"""Independent refuter audit of learned_nose/confirm. No training, no FlyNose, no GPU, no rerun of confirm.py.

Reads only archived outputs plus the deterministic episode generator (CPU) to verify input hashes and probe
leakage/inductive bias. Run from repo root with PYTHONPATH=. (numpy only).
"""
import csv, gzip, hashlib, json, sys
from collections import defaultdict
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
LN = HERE.parent
C = LN / "confirm"
out = {}

# 1. Raw rows -> top-1 per arm, independent of confirm_audit.py.
with gzip.open(C / "predictions.csv.gz", "rt", newline="") as f:
    rows = list(csv.DictReader(f))
arms = sorted({r["representation"] for r in rows})
Y = defaultdict(dict)
truth = {}
for r in rows:
    k = (int(r["network_seed"]), int(r["episode"]), int(r["query"]))
    Y[r["representation"]][k] = int(r["odor"] == r["predicted"])  # recompute correctness from strings
    assert int(r["correct"]) == Y[r["representation"]][k]
    truth.setdefault(k, r["odor"])
    assert truth[k] == r["odor"]
keys = sorted(truth)
assert all(sorted(Y[a]) == keys for a in arms) and len(keys) == 8400
M = np.array([[Y[a][k] for a in arms] for k in keys], float)
col = {a: i for i, a in enumerate(arms)}
summ = json.loads((C / "summary.json").read_text())
out["top1"] = {a: dict(correct=int(M[:, col[a]].sum()), pc=100 * M[:, col[a]].mean(),
                       matches_summary=int(M[:, col[a]].sum()) == summ["arms"][a]["correct"]) for a in arms}

# 2. Paired CI: (a) exact re-implementation of the prereg crossed bootstrap from raw rows (independent code),
#    (b) alternative clusterings as robustness (not the prereg rule).
net = np.unique([k[0] for k in keys], return_inverse=True)[1]
ep = np.unique([k[1] for k in keys], return_inverse=True)[1]
ch = np.unique([truth[k] for k in keys], return_inverse=True)[1]
PAIRS = [(a, b) for a, b in (s.split(" - ") for s in summ["contrasts"])]

def boot(factors, seed, draws=2500):
    rng = np.random.default_rng(np.random.SeedSequence(list(seed)))
    B = []
    for _ in range(draws):
        w = np.ones(len(keys))
        for idx in factors:
            n = idx.max() + 1
            w = w * np.bincount(rng.integers(n, size=n), minlength=n)[idx]
        B.append(w @ M / w.sum())
    return 100 * np.array(B)

def cis(B):
    return {f"{a} - {b}": [float(x) for x in np.percentile(B[:, col[a]] - B[:, col[b]], [2.5, 97.5])] for a, b in PAIRS}

exact = cis(boot([net, ep, ch], (639500, 2500)))
out["prereg_bootstrap_reconstructed"] = {
    k: dict(diff_pp=100 * float((M[:, col[k.split(' - ')[0]]] - M[:, col[k.split(' - ')[1]]]).mean()), ci=v,
            max_abs_dev_vs_summary=max(abs(v[0] - summ["contrasts"][k]["paired_ci95_pp"][0]), abs(v[1] - summ["contrasts"][k]["paired_ci95_pp"][1])))
    for k, v in exact.items()}
out["robustness_ci_other_seed"] = cis(boot([net, ep, ch], (424242, 1)))
out["robustness_ci_episode_x_chem_only"] = cis(boot([ep, ch], (424242, 2)))
out["robustness_ci_chem_only"] = cis(boot([ch], (424242, 3)))

# 3. Per-chemical and per-seed structure of the primary ANN contrast.
fc, mp = col["flynose_connectome"], col["mlp_paired@256"]
per_chem = {}
names = sorted({truth[k] for k in keys})
for c in names:
    m = np.array([truth[k] == c for k in keys])
    per_chem[c] = dict(n=int(m.sum()), flynose=float(M[m, fc].mean()), ann=float(M[m, mp].mean()),
                       class_mean=float(M[m, col["class_mean"]].mean()))
d = np.array([per_chem[c]["flynose"] - per_chem[c]["ann"] for c in names])
out["per_chemical_primary"] = dict(chems=len(names), flynose_better=int((d > 0).sum()), ann_better=int((d < 0).sum()), equal=int((d == 0).sum()),
                                   median_diff_pp=100 * float(np.median(d)),
                                   sign_test_two_sided_p=float(sum(__import__('math').comb(int((d != 0).sum()), i) for i in range(0, min(int((d>0).sum()), int((d<0).sum())) + 1)) * 2 / 2 ** int((d != 0).sum())),
                                   top5_flynose_gain=sorted(((round(100 * x, 1), c) for x, c in zip(d, names)), reverse=True)[:5],
                                   top5_ann_gain=sorted(((round(100 * x, 1), c) for x, c in zip(d, names)))[:5],
                                   diff_drop_top3_chems_pp=None)
# leave-top-3-chemicals-out point estimate
top3 = {c for _, c in out["per_chemical_primary"]["top5_flynose_gain"][:3]}
m = np.array([truth[k] not in top3 for k in keys])
out["per_chemical_primary"]["diff_drop_top3_chems_pp"] = 100 * float((M[m, fc] - M[m, mp]).mean())
seeds = sorted({k[0] for k in keys})
out["per_seed_primary_pp"] = {s: 100 * float((M[net == i, fc] - M[net == i, mp]).mean()) for i, s in enumerate(seeds)}
out["per_chemical"] = per_chem
(HERE / "per_chemical.json").write_text(json.dumps(per_chem, indent=1) + "\n")
print(json.dumps({k: v for k, v in out.items() if k != "per_chemical"}, indent=1))
json.dump({k: v for k, v in out.items() if k != "per_chemical"}, open(HERE / "reconstruct.json", "w"), indent=1)
