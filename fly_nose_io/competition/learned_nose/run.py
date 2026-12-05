"""Learned nose DEV run: episodic metric-learning ANN vs. FlyNose on novel chemicals.

Run from the repository root with
PYTHONPATH=.:flybrain/demos/fly-nose/src:flybrain/packages/flybrain-data/src
See PROTOCOL.md (frozen before scoring).
"""

import argparse
import csv
import gzip
import hashlib
import io
import json
import os
import platform
from pathlib import Path
from time import perf_counter

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

import numpy as np
import torch
import torch.nn.functional as F
from fly_nose.model import FlyNose, load_variant

from fly_nose_io.competition.olfactory_reliability import experiment as E

HERE = Path(__file__).resolve().parent
K = E.K
SEEDS = (61090, 61091, 61092)
TRAIN_STREAM = range(619000, 619256)
TEST_STREAM = range(619400, 619500)
CHECKPOINTS = (0, 1, 4, 16, 64, 256, 1024, 4096)
PRIMARY = 256
HIDDEN = 344
LR = 1e-3
TAU = 0.1
CAP = 512 * 2**20
FLYNOSE = ("connectome", "rewired", "random")
COLUMNS = ("representation", "network_seed", "episode", "query", "odor", "predicted", "correct", "tied_at_max")


def split(ids):
    order = sorted(range(len(ids)), key=lambda i: hashlib.sha256(f"learned_nose/split/v1:{ids[i]}".encode()).digest())
    train, novel = sorted(order[:35]), sorted(order[35:])
    assert len(novel) == 20 and not set(train) & set(novel)
    return np.array(train), np.array(novel)


def digest(*arrays):
    return hashlib.sha256(b"".join(np.ascontiguousarray(a).tobytes() for a in arrays)).hexdigest()


def episodes(stream, rates, groups, norn):
    out = []
    for ep in stream:
        x, odor, order, tie = E.episode(ep, rates, groups, norn)
        out.append((ep, x, odor, order, tie, digest(x, odor, order, tie)))
    return out


def gpu_classify(features, tie):
    """Same rule as experiment.classify, on device. features (B, 2K, d), tie (B, K, K)."""
    norm = features.norm(dim=2, keepdim=True)
    v = torch.where(norm > 0, features / norm.clamp_min(1e-30), torch.zeros_like(features))
    scores = v[:, K:] @ v[:, :K].transpose(1, 2)
    ranked = torch.take_along_dim(scores, tie, dim=2)
    choice = torch.take_along_dim(tie, ranked.argmax(dim=2, keepdim=True), dim=2).squeeze(2)
    ties = (scores == scores.amax(dim=2, keepdim=True)).sum(dim=2)
    return choice, ties, scores


def train(seed, train_eps, dev, permuted):
    gen = torch.Generator().manual_seed(seed)
    layer = torch.nn.Linear(train_eps[0][1].shape[1], HIDDEN, bias=False)
    with torch.no_grad():
        bound = 1 / np.sqrt(layer.in_features)  # PyTorch default kaiming_uniform(a=sqrt(5)) bound
        layer.weight.copy_(torch.empty_like(layer.weight).uniform_(-bound, bound, generator=gen))
    layer = layer.to(dev)
    opt = torch.optim.Adam(layer.parameters(), lr=LR)
    xs = torch.from_numpy(np.stack([e[1] for e in train_eps])).to(dev)
    targets = []
    for ep, _, _, order, _, _ in train_eps:
        if permuted:
            t = np.random.default_rng(np.random.SeedSequence([seed, ep, 7171])).permutation(K)
        else:
            t = order
        targets.append(t)
    tq = torch.from_numpy(np.stack(targets)).long().to(dev)
    tr = torch.argsort(tq, dim=1)
    snaps, losses = {0: layer.weight.detach().cpu().clone()}, []
    step = 0
    while step < CHECKPOINTS[-1]:
        i = step % len(train_eps)
        h = F.normalize(F.relu(layer(xs[i])), dim=1)
        logits = h[K:] @ h[:K].T / TAU
        loss = 0.5 * (F.cross_entropy(logits, tq[i]) + F.cross_entropy(logits.T, tr[i]))
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        losses.append(float(loss.detach()))
        step += 1
        if step in CHECKPOINTS:
            snaps[step] = layer.weight.detach().cpu().clone()
    return snaps, losses


def flynose_rows(variant, seed, test_eps, channels, novel_ids):
    pack = load_variant(variant, seed)
    groups, _ = E.input_index(pack, channels)
    model = FlyNose(pack, seed)
    rows = []
    for ep, x, odor, order, tie, _ in test_eps:
        response, _ = model._run(x.T)
        rows += score_rows(f"flynose_{variant}", seed, ep, *E.classify(response[model.idx["PN"]].T, order, tie), order, odor, novel_ids)
    return rows, groups


def score_rows(name, seed, ep, picked, correct, tied, order, odor, ids):
    return [
        (name, seed, ep, i, ids[odor[t]], ids[odor[p]], int(ok), int(n))
        for i, (t, p, ok, n) in enumerate(zip(order, picked, correct, tied, strict=True))
    ]


def bootstrap(rows, arms, contrasts, novel_ids):
    by = {a: {} for a in arms}
    for r in rows:
        by[r[0]][(r[1], r[2], r[3])] = (r[6], r[4])
    keys = sorted(by[arms[0]])
    assert all(sorted(by[a]) == keys for a in arms), "unpaired design"
    y = np.array([[by[a][k][0] for a in arms] for k in keys], dtype=float)
    chem = [by[arms[0]][k][1] for k in keys]
    nets, eps_, chems = (np.unique(v, return_inverse=True)[1] for v in ([k[0] for k in keys], [k[1] for k in keys], chem))
    rng = np.random.default_rng(np.random.SeedSequence([619400, 2500]))
    boots = []
    for _ in range(2500):
        def draws(idx):
            n = idx.max() + 1
            return np.bincount(rng.integers(n, size=n), minlength=n)[idx]
        w = draws(nets) * draws(eps_) * draws(chems)
        boots.append(w @ y / w.sum())
    b = 100 * np.array(boots)
    col = {a: j for j, a in enumerate(arms)}
    out = {"arms": {}, "contrasts": {}}
    for a, j in col.items():
        out["arms"][a] = dict(
            correct=int(y[:, j].sum()), trials=len(y), accuracy_pc=100 * float(y[:, j].mean()),
            ci95_pc=np.percentile(b[:, j], [2.5, 97.5]).tolist(),
            by_network={str(s): int(y[np.array([k[0] for k in keys]) == s, j].sum()) for s in SEEDS},
            minus_flynose_connectome_pp=100 * float((y[:, j] - y[:, col["flynose_connectome"]]).mean()),
            minus_flynose_connectome_ci95_pp=np.percentile(b[:, j] - b[:, col["flynose_connectome"]], [2.5, 97.5]).tolist(),
        )
    for a, c in contrasts:
        out["contrasts"][f"{a} - {c}"] = dict(
            diff_pp=100 * float((y[:, col[a]] - y[:, col[c]]).mean()),
            paired_ci95_pp=np.percentile(b[:, col[a]] - b[:, col[c]], [2.5, 97.5]).tolist(),
        )
    return out


def write_gz(path, rows):
    with path.open("wb") as file, gzip.GzipFile(fileobj=file, mode="wb", filename="", mtime=0) as blob, io.TextIOWrapper(blob, encoding="utf8", newline="") as s:
        w = csv.writer(s, lineterminator="\n")
        w.writerow(COLUMNS)
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=HERE / "dev")
    a = ap.parse_args()
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.use_deterministic_algorithms(True)
    dev = torch.device("cuda", 0)
    total = torch.cuda.get_device_properties(dev).total_memory
    torch.cuda.set_per_process_memory_fraction(CAP / total, dev)
    torch.cuda.reset_peak_memory_stats(dev)

    channels, ids, rates = E.source(E.DEV)
    train_idx, novel_idx = split(ids)
    train_ids, novel_ids = [ids[i] for i in train_idx], [ids[i] for i in novel_idx]
    pack = load_variant("connectome", SEEDS[0])
    groups, norn = E.input_index(pack, channels)

    # 1. Training data and training only. Test episodes do not exist yet.
    t0 = perf_counter()
    train_eps = episodes(TRAIN_STREAM, rates[train_idx], groups, norn)
    gen_train_s = perf_counter() - t0
    start, end = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
    models, losses, train_ms = {}, {}, {}
    for seed in SEEDS:
        for cond in ("paired", "permuted"):
            torch.cuda.synchronize()
            start.record()
            snaps, loss = train(seed, train_eps, dev, cond == "permuted")
            end.record()
            torch.cuda.synchronize()
            train_ms[f"{cond}/{seed}"] = start.elapsed_time(end)
            models[(cond, seed)], losses[f"{cond}/{seed}"] = snaps, loss
    weight_hashes = {f"mlp_{c}@{k}/{s}": hashlib.sha256(w.numpy().tobytes()).hexdigest() for (c, s), snaps in models.items() for k, w in snaps.items()}
    assert all(weight_hashes[f"mlp_paired@0/{s}"] == weight_hashes[f"mlp_permuted@0/{s}"] for s in SEEDS)

    # 2. Test episodes, novel chemicals only.
    test_eps = episodes(TEST_STREAM, rates[novel_idx], groups, norn)
    assert not {e[5] for e in test_eps} & {e[5] for e in train_eps}, "test input reused in training"
    assert not set(train_ids) & set(novel_ids)

    rows = []
    t0 = perf_counter()
    for e in test_eps:
        ep, x, odor, order, tie, _ = e
        pooled = np.column_stack([x[:, g].mean(axis=1) for g in groups])
        for name, f in (("raw_orn", x), ("class_mean", pooled)):
            res = E.classify(f, order, tie)
            # label-blindness: choices must not change when the scoring labels change
            assert np.array_equal(res[0], E.classify(f, np.roll(order, 1), tie)[0])
            for seed in SEEDS:
                rows += score_rows(name, seed, ep, *res, order, odor, novel_ids)
    flynose_s = {}
    for v in FLYNOSE:
        for seed in SEEDS:
            t1 = perf_counter()
            r, g = flynose_rows(v, seed, test_eps, channels, novel_ids)
            flynose_s[f"{v}/{seed}"] = perf_counter() - t1
            rows += r
    cpu_baselines_s = perf_counter() - t0

    X = torch.from_numpy(np.stack([e[1] for e in test_eps])).to(dev)
    TIE = torch.from_numpy(np.stack([e[4] for e in test_eps])).long().to(dev)
    infer_ms, parity = {}, {"mismatched_predictions": 0, "max_abs_cosine_diff": 0.0, "compared": 0}
    for (cond, seed), snaps in models.items():
        for k, w in snaps.items():
            name = f"mlp_{cond}@{k}"
            W = w.to(dev)
            torch.cuda.synchronize()
            start.record()
            feats = F.relu(X @ W.T)
            choice, ties, scores = gpu_classify(feats, TIE)
            end.record()
            torch.cuda.synchronize()
            infer_ms[f"{name}/{seed}"] = start.elapsed_time(end)
            choice, ties, scores = choice.cpu().numpy(), ties.cpu().numpy(), scores.cpu().numpy()
            w64 = w.double().numpy()
            for b, (ep, x, odor, order, tie, _) in enumerate(test_eps):
                f64 = np.maximum(0.0, x.astype(np.float64) @ w64.T)
                cpu_choice, _, _ = E.classify(f64, order, tie)
                v = f64 / np.where((n := np.linalg.norm(f64, axis=1, keepdims=True)) > 0, n, 1)
                parity["max_abs_cosine_diff"] = max(parity["max_abs_cosine_diff"], float(np.abs(v[K:] @ v[:K].T - scores[b]).max()))
                parity["mismatched_predictions"] += int((cpu_choice != choice[b]).sum())
                parity["compared"] += K
                rows += score_rows(name, seed, ep, choice[b], (choice[b] == order).astype(int), ties[b], order, odor, novel_ids)
    peak_alloc = torch.cuda.max_memory_allocated(dev)
    peak_res = torch.cuda.max_memory_reserved(dev)
    assert peak_alloc < CAP, f"peak allocation {peak_alloc} over cap"

    rows.sort()
    arms = sorted({r[0] for r in rows})
    contrasts = [
        (f"mlp_paired@{PRIMARY}", "flynose_connectome"),
        (f"mlp_paired@{PRIMARY}", "mlp_paired@0"),
        (f"mlp_paired@{PRIMARY}", f"mlp_permuted@{PRIMARY}"),
        ("flynose_connectome", "flynose_rewired"),
        ("flynose_connectome", "flynose_random"),
        ("class_mean", f"mlp_paired@{PRIMARY}"),
    ] + [(f"mlp_paired@{k}", "flynose_connectome") for k in CHECKPOINTS if k != PRIMARY] + [
        (f"mlp_paired@{k}", f"mlp_permuted@{k}") for k in CHECKPOINTS if k
    ]
    summary = bootstrap(rows, arms, contrasts, novel_ids)
    p = summary["contrasts"][f"mlp_paired@{PRIMARY} - flynose_connectome"]
    lo, hi = p["paired_ci95_pp"]
    summary["primary_verdict"] = "trained ANN (mlp_paired@256)" if lo > 0 else "FlyNose connectome" if hi < 0 else "unresolved"

    a.out.mkdir(parents=True, exist_ok=True)
    write_gz(a.out / "predictions.csv.gz", rows)
    (a.out / "test_inputs.sha256").write_text("".join(f"{e[5]}  episode-{e[0]}\n" for e in test_eps))
    (a.out / "train_inputs.sha256").write_text("".join(f"{e[5]}  episode-{e[0]}\n" for e in train_eps))
    (a.out / "checkpoints.sha256").write_text("".join(f"{h}  {k}\n" for k, h in sorted(weight_hashes.items())))
    (a.out / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    run = dict(
        split=dict(train=train_ids, novel=novel_ids),
        streams=dict(train=[TRAIN_STREAM.start, TRAIN_STREAM.stop - 1], test=[TEST_STREAM.start, TEST_STREAM.stop - 1]),
        hyper=dict(hidden=HIDDEN, lr=LR, tau=TAU, bias=False, optimizer="Adam", checkpoints=CHECKPOINTS, primary=PRIMARY,
                   gradient_steps_per_model=CHECKPOINTS[-1], distinct_training_episodes=len(TRAIN_STREAM),
                   labeled_pairs_seen_at_primary=PRIMARY * K),
        train_loss={k: {str(c): float(np.mean(v[max(0, c - 16):c])) for c in CHECKPOINTS if c} for k, v in losses.items()},
        cuda=dict(device=torch.cuda.get_device_name(dev), torch=torch.__version__, cuda=torch.version.cuda, tf32=False,
                  train_ms=train_ms, infer_ms=infer_ms, train_ms_total=sum(train_ms.values()), infer_ms_total=sum(infer_ms.values()),
                  peak_allocated_mib=peak_alloc / 2**20, peak_reserved_mib=peak_res / 2**20, cap_mib=CAP / 2**20),
        cpu=dict(python=platform.python_version(), numpy=np.__version__, generate_train_s=gen_train_s,
                 baselines_and_flynose_s=cpu_baselines_s, flynose_s=flynose_s),
        parity=parity,
    )
    (a.out / "run.json").write_text(json.dumps(run, indent=2, allow_nan=False) + "\n")
    files = ("predictions.csv.gz", "test_inputs.sha256", "train_inputs.sha256", "checkpoints.sha256", "summary.json")
    (a.out / "SHA256SUMS").write_text("".join(f"{hashlib.sha256((a.out / f).read_bytes()).hexdigest()}  {f}\n" for f in files))
    print(json.dumps({k: round(v["accuracy_pc"], 2) for k, v in summary["arms"].items()}, indent=1))
    print(json.dumps(summary["contrasts"], indent=1))
    print("verdict:", summary["primary_verdict"], "parity:", parity, "peak MiB:", peak_alloc / 2**20)


if __name__ == "__main__":
    main()
