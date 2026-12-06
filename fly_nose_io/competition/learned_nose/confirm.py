"""Learned nose CONFIRM run: FlyNose vs. the frozen 256-step episodic ANN on the 55 reserved chemicals.

See CONFIRM_PREREG.md (committed before this runner may touch the reserved pool) and CONFIRM_LOCK.json.
Run from the repository root with
PYTHONPATH=.:flybrain/demos/fly-nose/src:flybrain/packages/flybrain-data/src

Modes:
  --selftest OUT   DEV data only. Proves the 256-step trainer reproduces the DEV checkpoint hashes and that the
                   evaluation pipeline reproduces DEV predictions. Never reads the reserved pool.
  (default)        The single CONFIRM run. Refuses unless the prereg lock verifies and the output directory is new.
"""

import argparse
import csv
import gzip
import hashlib
import json
import os
import platform
import subprocess
from pathlib import Path
from time import perf_counter

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

import numpy as np
import torch
import torch.nn.functional as F
from fly_nose.model import FlyNose, load_variant

from fly_nose_io.competition.learned_nose import run as R
from fly_nose_io.competition.olfactory_reliability import experiment as E

HERE = R.HERE
REPO = HERE.parents[2]
K = E.K
SEEDS = tuple(range(63070, 63077))
TEST_STREAM = range(639500, 639600)
TRAIN_STREAM = R.TRAIN_STREAM  # the exact DEV training episodes 619000-619255, TRAIN chemicals only
STEPS = R.PRIMARY  # 256
BOOT_DRAWS = 2500
BOOT_SEED = (639500, 2500)
ARMS = (
    "flynose_connectome",
    "flynose_rewired",
    "flynose_random",
    "class_mean",
    "mlp_paired@0",
    f"mlp_paired@{STEPS}",
    f"mlp_permuted@{STEPS}",
)
PRIMARY = (  # all three paired 95% intervals must exclude zero in FlyNose connectome's favour
    ("flynose_connectome", f"mlp_paired@{STEPS}"),
    ("flynose_connectome", "flynose_rewired"),
    ("flynose_connectome", "flynose_random"),
)
VALIDITY = (  # ANN-arm self-audit: training must have worked on CONFIRM for the comparison to mean anything
    (f"mlp_paired@{STEPS}", "mlp_paired@0"),
    (f"mlp_paired@{STEPS}", f"mlp_permuted@{STEPS}"),
)
DESCRIPTIVE = (
    ("class_mean", "flynose_connectome"),
    ("class_mean", f"mlp_paired@{STEPS}"),
    (f"mlp_permuted@{STEPS}", "mlp_paired@0"),
)
LOCKED = ("CONFIRM_PREREG.md", "confirm.py", "confirm_audit.py", "run.py")
COLUMNS = R.COLUMNS + ("rank_of_truth",)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git(*args):
    return subprocess.run(["git", "-C", str(REPO), *args], check=True, capture_output=True, text=True).stdout.strip()


def verify_lock():
    """Stage-2 verification: prereg committed earlier, lock committed, locked files unchanged and clean."""
    lock_path = HERE / "CONFIRM_LOCK.json"
    lock = json.loads(lock_path.read_text())
    rel = lambda f: str((HERE / f).relative_to(REPO))
    prereg = lock["prereg_commit"]
    subprocess.run(["git", "-C", str(REPO), "merge-base", "--is-ancestor", prereg, "HEAD"], check=True)
    dirty = git("status", "--porcelain", "--", *(rel(f) for f in (*LOCKED, "CONFIRM_LOCK.json")))
    assert not dirty, f"locked files not clean:\n{dirty}"
    assert git("ls-files", "--error-unmatch", rel("CONFIRM_LOCK.json")), "lock not committed"
    for f in LOCKED:
        assert sha256(HERE / f) == lock["sha256"][f], f"{f} changed since lock"
    committed = git("show", f"{prereg}:{rel('CONFIRM_PREREG.md')}")
    assert hashlib.sha256((committed + "\n").encode()).hexdigest() == lock["sha256"]["CONFIRM_PREREG.md"], "prereg differs from prereg commit"
    assert not git("ls-tree", "-r", "--name-only", prereg, "--", rel("confirm")), "confirm outputs predate prereg"
    return dict(lock=lock, lock_sha256=sha256(lock_path), head=git("rev-parse", "HEAD"))


def init_layer(seed, d):
    gen = torch.Generator().manual_seed(seed)
    layer = torch.nn.Linear(d, R.HIDDEN, bias=False)
    with torch.no_grad():
        bound = 1 / np.sqrt(layer.in_features)
        layer.weight.copy_(torch.empty_like(layer.weight).uniform_(-bound, bound, generator=gen))
    return layer


def train(seed, train_eps, dev, permuted):
    """run.train, stopped at the primary checkpoint. Identical op sequence, so step-256 weights match."""
    layer = init_layer(seed, train_eps[0][1].shape[1]).to(dev)
    opt = torch.optim.Adam(layer.parameters(), lr=R.LR)
    xs = torch.from_numpy(np.stack([e[1] for e in train_eps])).to(dev)
    targets = [
        np.random.default_rng(np.random.SeedSequence([seed, ep, 7171])).permutation(K) if permuted else order
        for ep, _, _, order, _, _ in train_eps
    ]
    tq = torch.from_numpy(np.stack(targets)).long().to(dev)
    tr = torch.argsort(tq, dim=1)
    snaps, losses = {0: layer.weight.detach().cpu().clone()}, []
    for step in range(STEPS):
        i = step % len(train_eps)
        h = F.normalize(F.relu(layer(xs[i])), dim=1)
        logits = h[K:] @ h[:K].T / R.TAU
        loss = 0.5 * (F.cross_entropy(logits, tq[i]) + F.cross_entropy(logits.T, tr[i]))
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        losses.append(float(loss.detach()))
    snaps[STEPS] = layer.weight.detach().cpu().clone()
    return snaps, losses


def ranking(scores, tie):
    """Full reference ranking per query under the classify tie rule (higher score, then earlier in tie order)."""
    pos = np.argsort(tie, axis=1)
    return np.stack([np.lexsort((pos[i], -scores[i])) for i in range(K)])


def rows_for(name, seed, ep, choice, ties, scores, order, tie, odor, ids):
    rank = ranking(scores, tie)
    rot = [int(np.flatnonzero(rank[i] == order[i])[0]) + 1 for i in range(K)]
    return [
        (name, seed, ep, i, ids[odor[t]], ids[odor[p]], int(p == t), int(n), r)
        for i, (t, p, n, r) in enumerate(zip(order, choice, ties, rot, strict=True))
    ]


def cpu_scores(f):
    v = np.asarray(f, dtype=np.float64)
    n = np.linalg.norm(v, axis=1, keepdims=True)
    v = np.divide(v, n, out=np.zeros_like(v), where=n > 0)
    return v[K:] @ v[:K].T


def label_blind(features, order, tie):
    """Choices from features only: identical under any relabelling of the truth."""
    c, _, n = E.classify(features, order, tie)
    for shift in (1, 5):
        assert np.array_equal(c, E.classify(features, np.roll(order, shift), tie)[0]), "classifier saw labels"
    return c, n


def evaluate(train_eps, test_eps, ids, groups, channels, seeds, dev, models):
    rows, wiring, timing = [], {}, {"flynose_s": {}, "infer_ms": {}}
    for ep, x, odor, order, tie, _ in test_eps:
        pooled = np.column_stack([x[:, g].mean(axis=1) for g in groups])
        c, n = label_blind(pooled, order, tie)
        for seed in seeds:
            rows += rows_for("class_mean", seed, ep, c, n, cpu_scores(pooled), order, tie, odor, ids)
    for v in R.FLYNOSE:
        for seed in seeds:
            t0 = perf_counter()
            pack = load_variant(v, seed)
            g2, _ = E.input_index(pack, channels)
            assert all(np.array_equal(a, b) for a, b in zip(g2, groups, strict=True)), "ORN index differs by variant"
            wiring[f"{v}/{seed}"] = dict(sha256=hashlib.sha256(np.ascontiguousarray(pack.counts).tobytes()).hexdigest(),
                                         edges=int(np.count_nonzero(pack.counts)), synapses=int(pack.counts.sum()))
            model = FlyNose(pack, seed)
            for ep, x, odor, order, tie, _ in test_eps:
                pn = model._run(x.T)[0][model.idx["PN"]].T
                c, n = label_blind(pn, order, tie)
                rows += rows_for(f"flynose_{v}", seed, ep, c, n, cpu_scores(pn), order, tie, odor, ids)
            timing["flynose_s"][f"{v}/{seed}"] = perf_counter() - t0

    X = torch.from_numpy(np.stack([e[1] for e in test_eps])).to(dev)
    TIE = torch.from_numpy(np.stack([e[4] for e in test_eps])).long().to(dev)
    start, end = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
    parity = dict(compared=0, top1_mismatches=0, rank_mismatched_queries=0, truth_rank_mismatches=0, max_abs_cosine_diff=0.0)
    for name, seed, w in models:
        W = w.to(dev)
        torch.cuda.synchronize()
        start.record()
        choice, ties, scores = R.gpu_classify(F.relu(X @ W.T), TIE)
        end.record()
        torch.cuda.synchronize()
        timing["infer_ms"][f"{name}/{seed}"] = start.elapsed_time(end)
        choice, ties, scores = choice.cpu().numpy(), ties.cpu().numpy(), scores.cpu().numpy().astype(np.float64)
        w64 = w.double().numpy()
        for b, (ep, x, odor, order, tie, _) in enumerate(test_eps):
            f64 = np.maximum(0.0, x.astype(np.float64) @ w64.T)
            c64, n64 = label_blind(f64, order, tie)
            s64 = cpu_scores(f64)
            r_gpu, r_cpu = ranking(scores[b], tie), ranking(s64, tie)
            parity["compared"] += K
            parity["top1_mismatches"] += int((c64 != choice[b]).sum())
            parity["rank_mismatched_queries"] += int((r_gpu != r_cpu).any(axis=1).sum())
            parity["truth_rank_mismatches"] += int(sum((r_gpu[i] == order[i]).argmax() != (r_cpu[i] == order[i]).argmax() for i in range(K)))
            parity["max_abs_cosine_diff"] = max(parity["max_abs_cosine_diff"], float(np.abs(s64 - scores[b]).max()))
            rows += rows_for(name, seed, ep, choice[b], ties[b], scores[b], order, tie, odor, ids)
    rows.sort()
    return rows, wiring, timing, parity


def bootstrap(rows, arms, contrasts, seeds):
    by = {a: {} for a in arms}
    for r in rows:
        by[r[0]][(r[1], r[2], r[3])] = (r[6], r[4])
    keys = sorted(by[arms[0]])
    assert all(sorted(by[a]) == keys for a in arms), "unpaired design"
    assert all(by[a][k][1] == by[arms[0]][k][1] for a in arms for k in keys), "truth differs across arms"
    y = np.array([[by[a][k][0] for a in arms] for k in keys], dtype=float)
    chem = [by[arms[0]][k][1] for k in keys]
    nets, eps_, chems = (np.unique(v, return_inverse=True)[1] for v in ([k[0] for k in keys], [k[1] for k in keys], chem))
    rng = np.random.default_rng(np.random.SeedSequence(list(BOOT_SEED)))
    boots = []
    for _ in range(BOOT_DRAWS):
        def draws(idx):
            n = idx.max() + 1
            return np.bincount(rng.integers(n, size=n), minlength=n)[idx]
        w = draws(nets) * draws(eps_) * draws(chems)
        boots.append(w @ y / w.sum())
    b = 100 * np.array(boots)
    col = {a: j for j, a in enumerate(arms)}
    net_of = np.array([k[0] for k in keys])
    out = {"arms": {}, "contrasts": {}}
    for a, j in col.items():
        out["arms"][a] = dict(correct=int(y[:, j].sum()), trials=len(y), accuracy_pc=100 * float(y[:, j].mean()),
                              ci95_pc=np.percentile(b[:, j], [2.5, 97.5]).tolist(),
                              by_network={str(s): int(y[net_of == s, j].sum()) for s in seeds})
    for a, c in contrasts:
        lo, hi = np.percentile(b[:, col[a]] - b[:, col[c]], [2.5, 97.5]).tolist()
        out["contrasts"][f"{a} - {c}"] = dict(diff_pp=100 * float((y[:, col[a]] - y[:, col[c]]).mean()),
                                              paired_ci95_pp=[lo, hi], excludes_zero_positive=lo > 0, excludes_zero_negative=hi < 0)
    return out


def verdict(summary):
    c = summary["contrasts"]
    primary = {f"{a} - {b}": c[f"{a} - {b}"]["excludes_zero_positive"] for a, b in PRIMARY}
    validity = {f"{a} - {b}": c[f"{a} - {b}"]["excludes_zero_positive"] for a, b in VALIDITY}
    ann_higher = c[f"flynose_connectome - mlp_paired@{STEPS}"]["excludes_zero_negative"]
    if not all(validity.values()):
        label = "INCONCLUSIVE: ANN validity control failed"
    elif all(primary.values()):
        label = "CONFIRMED: FlyNose connectome > 256-step ANN, > degree-rewired, > random"
    elif ann_higher:
        label = "REVERSED: 256-step ANN > FlyNose connectome"
    else:
        label = "NOT CONFIRMED"
    return dict(label=label, primary=primary, validity=validity)


def write_gz(path, rows):
    import io
    with path.open("xb") as file, gzip.GzipFile(fileobj=file, mode="wb", filename="", mtime=0) as blob, io.TextIOWrapper(blob, encoding="utf8", newline="") as s:
        w = csv.writer(s, lineterminator="\n")
        w.writerow(COLUMNS)
        w.writerows(rows)


def setup_cuda():
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.use_deterministic_algorithms(True)
    dev = torch.device("cuda", 0)
    torch.cuda.set_per_process_memory_fraction(R.CAP / torch.cuda.get_device_properties(dev).total_memory, dev)
    torch.cuda.reset_peak_memory_stats(dev)
    return dev


def train_all(seeds, train_eps, dev):
    models, losses, hashes, train_ms = [], {}, {}, {}
    start, end = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
    for seed in seeds:
        for cond in ("paired", "permuted"):
            torch.cuda.synchronize()
            start.record()
            snaps, loss = train(seed, train_eps, dev, cond == "permuted")
            end.record()
            torch.cuda.synchronize()
            train_ms[f"{cond}/{seed}"], losses[f"{cond}/{seed}"] = start.elapsed_time(end), loss
            for k, w in snaps.items():
                hashes[f"mlp_{cond}@{k}/{seed}"] = hashlib.sha256(w.numpy().tobytes()).hexdigest()
            if cond == "paired":
                models.append(("mlp_paired@0", seed, snaps[0]))
            models.append((f"mlp_{cond}@{STEPS}", seed, snaps[STEPS]))
        assert hashes[f"mlp_paired@0/{seed}"] == hashes[f"mlp_permuted@0/{seed}"]
    return models, losses, hashes, train_ms


def selftest(out):
    """DEV-only equivalence: trainer hashes and pipeline predictions must match the committed DEV release."""
    dev = setup_cuda()
    channels, ids, rates = E.source(E.DEV)
    train_idx, novel_idx = R.split(ids)
    groups, norn = E.input_index(load_variant("connectome", R.SEEDS[0]), channels)
    train_eps = R.episodes(TRAIN_STREAM, rates[train_idx], groups, norn)
    assert [e[5] for e in train_eps] == [l.split()[0] for l in (HERE / "dev/train_inputs.sha256").read_text().splitlines()]
    seed = R.SEEDS[0]
    models, _, hashes, _ = train_all((seed,), train_eps, dev)
    ref = dict(reversed(l.split()) for l in (HERE / "dev/checkpoints.sha256").read_text().splitlines())
    for k in (f"mlp_paired@0/{seed}", f"mlp_paired@{STEPS}/{seed}", f"mlp_permuted@{STEPS}/{seed}"):
        assert hashes[k] == ref[k], f"trainer drift at {k}"
    test_eps = R.episodes(range(619400, 619410), rates[novel_idx], groups, norn)
    novel_ids = [ids[i] for i in novel_idx]
    rows, wiring, _, parity = evaluate(train_eps, test_eps, novel_ids, groups, channels, (seed,), dev, models)
    with gzip.open(HERE / "dev/predictions.csv.gz", "rt", newline="") as f:
        dev_rows = {(r["representation"], r["network_seed"], r["episode"], r["query"]): (r["odor"], r["predicted"], r["correct"], r["tied_at_max"])
                    for r in csv.DictReader(f) if int(r["network_seed"]) == seed and int(r["episode"]) < 619410}
    checked = 0
    for r in rows:
        k = (r[0], str(r[1]), str(r[2]), str(r[3]))
        assert dev_rows[k] == tuple(str(v) for v in r[4:8]), f"pipeline drift {k}"
        checked += 1
    out.mkdir(parents=True, exist_ok=True)
    report = dict(ok=True, trainer_hashes_match=3, dev_rows_matched=checked, arms=sorted({r[0] for r in rows}), parity=parity, wiring=wiring)
    (out / "selftest.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", type=Path)
    ap.add_argument("--out", type=Path, default=HERE / "confirm")
    a = ap.parse_args()
    if a.selftest:
        return selftest(a.selftest)

    # Stage 2: verify the committed prereg lock BEFORE the reserved pool is read or any CONFIRM training starts.
    provenance = verify_lock()
    os.mkdir(a.out)  # exclusive: a second run, or a run over existing outputs, fails here
    (a.out / "STARTED").open("x").write(json.dumps(dict(head=provenance["head"], lock_sha256=provenance["lock_sha256"])) + "\n")
    t_all = perf_counter()
    dev = setup_cuda()

    dev_channels, dev_ids, dev_rates = E.source(E.DEV)
    train_idx, _ = R.split(dev_ids)
    train_ids = [dev_ids[i] for i in train_idx]
    groups, norn = E.input_index(load_variant("connectome", SEEDS[0]), dev_channels)
    train_eps = R.episodes(TRAIN_STREAM, dev_rates[train_idx], groups, norn)
    dev_train_hashes = [l.split()[0] for l in (HERE / "dev/train_inputs.sha256").read_text().splitlines()]
    assert [e[5] for e in train_eps] == dev_train_hashes, "training episodes differ from DEV"
    models, losses, hashes, train_ms = train_all(SEEDS, train_eps, dev)

    # Reserved pool is read only now, after all weights are frozen.
    channels, ids, rates = E.source(E.CONFIRM)
    assert channels == dev_channels and len(ids) == 55 and not set(ids) & set(dev_ids), "reserved pool overlaps DEV"
    test_eps = R.episodes(TEST_STREAM, rates, groups, norn)
    assert not {e[5] for e in test_eps} & set(dev_train_hashes), "test input reused in training"
    rows, wiring, timing, parity = evaluate(train_eps, test_eps, ids, groups, channels, SEEDS, dev, models)
    peak_alloc, peak_res = torch.cuda.max_memory_allocated(dev), torch.cuda.max_memory_reserved(dev)
    assert peak_alloc < R.CAP

    # Topology control self-audit: the controls must actually be different wiring.
    for s in SEEDS:
        assert wiring[f"rewired/{s}"]["sha256"] != wiring[f"connectome/{s}"]["sha256"]
        assert wiring[f"random/{s}"]["sha256"] != wiring[f"connectome/{s}"]["sha256"]
    assert sorted({r[0] for r in rows}) == sorted(ARMS)
    summary = bootstrap(rows, list(ARMS), PRIMARY + VALIDITY + DESCRIPTIVE, SEEDS)
    summary["verdict"] = verdict(summary)

    write_gz(a.out / "predictions.csv.gz", rows)
    (a.out / "test_inputs.sha256").open("x").write("".join(f"{e[5]}  episode-{e[0]}\n" for e in test_eps))
    (a.out / "checkpoints.sha256").open("x").write("".join(f"{h}  {k}\n" for k, h in sorted(hashes.items())))
    (a.out / "summary.json").open("x").write(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    run = dict(
        provenance=provenance,
        pools=dict(train=train_ids, test_reserved=ids, train_stream=[TRAIN_STREAM.start, TRAIN_STREAM.stop - 1],
                   test_stream=[TEST_STREAM.start, TEST_STREAM.stop - 1], network_seeds=SEEDS),
        hyper=dict(hidden=R.HIDDEN, lr=R.LR, tau=R.TAU, bias=False, optimizer="Adam", steps=STEPS, distinct_training_episodes=len(TRAIN_STREAM)),
        train_loss={k: dict(first16=float(np.mean(v[:16])), last16=float(np.mean(v[-16:]))) for k, v in losses.items()},
        wiring=wiring, parity=parity,
        cuda=dict(device=torch.cuda.get_device_name(dev), torch=torch.__version__, cuda=torch.version.cuda, tf32=False,
                  train_ms=train_ms, infer_ms=timing["infer_ms"], peak_allocated_mib=peak_alloc / 2**20, peak_reserved_mib=peak_res / 2**20),
        cpu=dict(python=platform.python_version(), numpy=np.__version__, flynose_s=timing["flynose_s"]),
        wall_s=perf_counter() - t_all,
    )
    (a.out / "run.json").open("x").write(json.dumps(run, indent=2, allow_nan=False) + "\n")
    files = ("predictions.csv.gz", "test_inputs.sha256", "checkpoints.sha256", "summary.json", "run.json", "STARTED")
    (a.out / "SHA256SUMS").open("x").write("".join(f"{sha256(a.out / f)}  {f}\n" for f in files))
    print(json.dumps({k: round(v["accuracy_pc"], 2) for k, v in summary["arms"].items()}, indent=1))
    print(json.dumps(summary["contrasts"], indent=1))
    print("verdict:", summary["verdict"], "parity:", parity)


if __name__ == "__main__":
    main()
