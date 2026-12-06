"""Development-only ORN→PN GPU assay. Run from the repository root (see README)."""

import argparse
import csv
from collections import defaultdict
import hashlib
import itertools
import json
from pathlib import Path
import time

import numpy as np
import torch
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE.parent / "olfactory_reliability/data"
PACK = ROOT / "flybrain/demos/fly-nose/src/fly_nose/packs/olfactory.npz"
METHODS = ("native", "degree_shuffle", "glomerular_shuffle", "random", "class_mean", "positive_mean")
TRANSFORMS = ("linear", "saturating")
GRID = tuple(itertools.product((1.0, 0.5, 0.25), (0.05, 0.2), (0.1, 0.55)))
SEEDS = (61083, 61084, 61085)
EPISODES = np.arange(618100, 618200)
K = 12


def inputs():
    with (DATA / "hallem_responses.csv").open() as f:
        reader = csv.DictReader(f)
        channels = reader.fieldnames[3:]
        rows = [r for r in reader if r["pool"] == "dev"]
    keys = [r["inchikey"] for r in rows]
    assert len(keys) == 55 and keys == sorted(keys, key=lambda k: hashlib.sha256(k.encode()).digest())
    sfr = json.loads((DATA / "source.json").read_text())["spontaneous_spikes_per_s"]
    rates = np.maximum(0, [[float(r[g]) + sfr[g] for g in channels] for r in rows])
    rates = (rates / rates.max(1, keepdims=True)).astype("f4")
    assert rates.shape == (55, 23)
    with np.load(PACK) as p:
        meta = json.loads(str(p["metadata"]))
        role, glom = np.array(meta["role"]), np.array(meta["glomerulus"])
        orn, pn = np.flatnonzero(role == "ORN"), np.flatnonzero(role == "PN")
        mask = (role[p["pre"]] == "ORN") & (role[p["post"]] == "PN")
        post = np.searchsorted(pn, p["post"][mask])
        pre = np.searchsorted(orn, p["pre"][mask])
        weights = p["count"][mask].astype("f4") * p["sign"][p["pre"][mask]]
        signs = p["sign"][orn]
    labels = np.array([channels.index(g) if g in channels else -1 for g in glom[orn]])
    return keys, rates, labels, glom[orn], glom[pn], pre, post, weights, signs


def swaps(pres, posts, blocks, rng):
    out = posts.copy()
    accepted = 0
    for edges in blocks.values():
        pairs = {(pres[e], out[e]) for e in edges}
        if len({a for a, b in pairs}) < 2 or len({b for a, b in pairs}) < 2:
            continue
        edges = np.asarray(edges)
        for i, j in rng.choice(edges, (20 * len(edges), 2)):
            a, b, c, d = pres[i], out[i], pres[j], out[j]
            if a == c or b == d or (a, d) in pairs or (c, b) in pairs:
                continue
            pairs.remove((a, b))
            pairs.remove((c, d))
            pairs.add((a, d))
            pairs.add((c, b))
            out[i], out[j] = d, b
            accepted += 1
    return out, accepted


def weights_for(seed, og, pg, pre, post, w, signs):
    groups = defaultdict(list)
    for i, (a, b) in enumerate(zip(pre, post, strict=True)):
        groups[(og[a], pg[b])].append(i)
    matrices, specs = [], []
    for name in METHODS[:4]:
        rng = np.random.default_rng(seed)
        a, b = pre, post
        swaps_accepted = 0
        if name.endswith("shuffle"):
            b, swaps_accepted = swaps(
                pre, post, groups if name == "glomerular_shuffle" else {0: range(len(pre))}, rng
            )
            assert np.array_equal(np.bincount(post), np.bincount(b))
            if name == "glomerular_shuffle":
                assert np.array_equal(pg[b], pg[post])
        if name == "random":
            a, b = np.empty_like(pre), np.empty_like(post)
            for sign in np.unique(signs[pre]):
                subset = signs[pre] == sign
                cols = np.flatnonzero(signs == sign)
                flat = rng.choice(len(pg) * len(cols), size=int(subset.sum()), replace=False)
                b[subset], a[subset] = flat // len(cols), cols[flat % len(cols)]
        assert len(set(zip(a, b))) == len(w)
        M = np.zeros((len(pg), len(og)), dtype="f4")
        M[b, a] = w
        denom = np.abs(M).sum(1, keepdims=True)
        M /= np.maximum(denom, 1.0)
        matrices.append(M)
        specs.append(
            dict(
                seed=seed,
                method=name,
                swaps=swaps_accepted,
                edges=len(w),
                negative_edges=int((w < 0).sum()),
                changed_endpoints=int(((a != pre) | (b != post)).sum()),
                unused_outputs=int((denom == 0).sum()),
            )
        )
    return matrices, specs


def one(seed, rates, labels):
    rng = np.random.default_rng(seed)
    ids = rng.choice(len(rates), K, replace=False)
    query = rng.permutation(K)
    mask = rng.random((2, 1, len(labels)), dtype=np.float32)
    common = rng.standard_normal((2, K, rates.shape[1]), dtype=np.float32)
    independent = rng.standard_normal((2, K, len(labels)), dtype=np.float32)
    return ids, query, mask, common, independent


def score_np(v, order):
    v = v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
    similarity = v[:, 1] @ np.swapaxes(v[:, 0], 1, 2)
    return np.take_along_axis(similarity, order[:, :, None], axis=1)


def score_gpu(v, order):
    v = F.normalize(v, dim=-1, eps=1e-12)
    sim = v[:, 1] @ v[:, 0].transpose(1, 2)
    return torch.gather(sim, 1, order[:, :, None].expand(-1, -1, K))


def transform(v):
    signal = v.pow(1.5)
    return signal / (signal + 0.15**1.5 + v.mean(-1, keepdim=True).pow(1.5))


def run(out):
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable")
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    torch.backends.cuda.matmul.allow_tf32 = False
    device = torch.device("cuda")
    free, total = torch.cuda.mem_get_info()
    if free < 160 * 2**20:
        raise RuntimeError("less than 160 MiB available on GPU")
    chunk = 8 if free >= 320 * 2**20 else 2
    keys, rates, labels, og, pg, pre, post, w, signs = inputs()
    group = (labels[:, None] == np.arange(rates.shape[1])).astype("f4")
    mean = group / np.maximum(group.sum(0), 1)
    dev = lambda a: torch.as_tensor(a, device=device)
    group_gpu, mean_gpu = dev(group), dev(mean)
    matrices = []
    specs = []
    for seed in SEEDS:
        m, s = weights_for(seed, og, pg, pre, post, w, signs)
        matrices.append(m)
        specs.extend(s)
    device_matrices = [[dev(v.T.copy()) for v in m] for m in matrices]
    draws = [one(int(seed), rates, labels) for seed in EPISODES]
    ids, order, mask, common, noise = map(np.stack, zip(*draws))
    amps = rates[ids][:, :, np.maximum(labels, 0)]
    labels_safe = np.maximum(labels, 0)
    gold = order.copy()
    shape = (len(GRID), len(SEEDS), len(METHODS), len(TRANSFORMS), len(EPISODES), K)
    picks = np.empty(shape, dtype=np.uint8)
    kernel_events = []
    parity = []
    parity_samples = []
    started = time.perf_counter()
    for begin in range(0, len(EPISODES), chunk):
        sl = slice(begin, min(begin + chunk, len(EPISODES)))
        o = dev(order[sl])
        g = dev(amps[sl])
        ma = dev(mask[sl])
        co = dev(common[sl])
        ne = dev(noise[sl])
        lab = dev(labels_safe)
        valid = dev(labels >= 0)
        for ci, (keep, individual, shared) in enumerate(GRID):
            first, last = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
            first.record()
            x = torch.clamp(
                g[:, None] * torch.exp(shared * co[:, :, :, lab] - 0.5 * shared**2) + individual * ne, min=0
            )
            x = x * (ma < keep) * valid
            pooled = x @ mean_gpu
            positive = (x @ group_gpu) / torch.clamp((x > 0).float() @ group_gpu, min=1)
            wins = []
            for n, models in enumerate(device_matrices):
                methods = []
                for j in range(len(METHODS)):
                    v = torch.clamp(x @ models[j], min=0) if j < 4 else pooled if j == 4 else positive
                    rep = []
                    for t, feat in enumerate((v, transform(v))):
                        similarity = score_gpu(feat, o)
                        rep.append(similarity.argmax(-1).to(torch.uint8))
                        # Independent CPU reference exercises both axes, score/ties and each arm.
                        if begin == 0 and ci == len(GRID) - 1 and n == 0:
                            parity_samples.append((j, t, similarity[:1].clone()))
                    methods.append(torch.stack(rep))
                wins.append(torch.stack(methods))
            result = torch.stack(wins)
            last.record()
            kernel_events.append((first, last))
            picks[ci, :, :, :, sl] = result.cpu().numpy()
    torch.cuda.synchronize()
    wall = time.perf_counter() - started
    gpu_ms = sum(a.elapsed_time(b) for a, b in kernel_events)
    keep, individual, shared = GRID[-1]
    for j, t, sample in parity_samples:
        baseline = cpu_check(
            amps[:1],
            mask[:1],
            common[:1],
            noise[:1],
            labels,
            keep,
            individual,
            shared,
            group,
            mean,
            matrices[0],
            j,
            t,
            order[:1],
        )
        actual = sample.cpu().numpy()
        error = float(np.abs(baseline - actual).max())
        delta = baseline.max(-1) - np.take_along_axis(baseline, actual.argmax(-1)[..., None], -1)[..., 0]
        if error > 2e-5 or np.any(delta > 2e-5):
            raise ValueError(f"CPU discrepancy {METHODS[j]}/{t} {error}")
        parity.append(
            dict(
                method=METHODS[j],
                transform=TRANSFORMS[t],
                scores=int(baseline.size),
                max_abs_error=error,
                top1_identical=int((baseline.argmax(-1) == actual.argmax(-1)).sum()),
            )
        )
    out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        out / "predictions.npz",
        gallery_index=picks,
        query_gallery_index=gold,
        gallery_odor_indices=ids,
        dev_odor_keys=np.array(keys),
        episode_seeds=EPISODES,
        grid=np.array(GRID),
        network_seeds=np.array(SEEDS),
        methods=np.array(METHODS),
        transforms=np.array(TRANSFORMS),
    )
    with (out / "all_cells.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "retained_fraction",
                "individual_sd",
                "shared_log_sd",
                "method",
                "readout",
                "correct",
                "queries",
                "accuracy",
                "native_minus_pp",
            ]
        )
        correct = picks == gold
        for ci, settings in enumerate(GRID):
            for j, name in enumerate(METHODS):
                for t, transform_name in enumerate(TRANSFORMS):
                    c = correct[ci, :, j, t]
                    native = correct[ci, :, 0, t]
                    writer.writerow(
                        [
                            *settings,
                            name,
                            transform_name,
                            int(c.sum()),
                            c.size,
                            float(c.mean()),
                            100 * (native.mean() - c.mean()),
                        ]
                    )
    result = dict(
        device=torch.cuda.get_device_name(),
        torch=torch.__version__,
        cuda=torch.version.cuda,
        max_allocated_bytes=torch.cuda.max_memory_allocated(),
        max_reserved_bytes=torch.cuda.max_memory_reserved(),
        driver_reported_free_at_start=int(free),
        batch_episodes=chunk,
        gpu_event_ms=gpu_ms,
        scoring_loop_wall_s=wall,
        decision_rows=picks.size,
        prediction_array_sha256=hashlib.sha256(picks.tobytes()).hexdigest(),
        raw_noise_input_sha256=hashlib.sha256(
            b"".join(a.tobytes() for a in (ids, order, mask, common, noise))
        ).hexdigest(),
        similarity_scores=picks.size * K,
        unique_stimulus_views=len(GRID) * len(EPISODES) * 2 * K,
        projection_parameters=dict(orns=len(og), pns=len(pg), measured_orns=int((labels >= 0).sum())),
        pack_sha256=hashlib.sha256(PACK.read_bytes()).hexdigest(),
        measured_table_sha256=hashlib.sha256((DATA / "hallem_responses.csv").read_bytes()).hexdigest(),
        cpu_parity=parity,
        weight_controls=specs,
    )
    (out / "run.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                k: result[k]
                for k in (
                    "device",
                    "max_allocated_bytes",
                    "gpu_event_ms",
                    "scoring_loop_wall_s",
                    "decision_rows",
                )
            }
        )
    )


def cpu_check(
    amps, mask, common, noise, labels, keep, individual, shared, group, mean, matrices, j, t, order
):
    lab = np.maximum(labels, 0)
    x = np.maximum(
        0,
        amps[:, None].astype("f8") * np.exp(shared * common[:, :, :, lab].astype("f8") - 0.5 * shared**2)
        + individual * noise,
    )
    x = x * (mask < keep) * (labels >= 0)
    if j < 4:
        v = np.maximum(x @ matrices[j].astype("f8").T, 0)
    elif j == 4:
        v = x @ mean
    else:
        v = (x @ group) / np.maximum((x > 0).astype("f4") @ group, 1)
    if t:
        v = v**1.5 / (v**1.5 + 0.15**1.5 + v.mean(-1, keepdims=True) ** 1.5)
    return score_np(v, order)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=HERE / "dev")
    run(p.parse_args().out)
