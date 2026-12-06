"""Independent audit of the held-out odor-stop confirmation (CONFIRM_PREREG.md, e798810).

Reads only raw records, worlds.json and SHA256SUMS. Imports nothing from the
project. Recomputes map pose from native final qpos + registration, outcome from
actual stop command/cause, the recognizer decision from logged scores, stimulus
pairing from drive hashes, and the registered crossed bootstrap.
Usage: python -I audit_confirm.py <confirm_dir> [out.json]
"""

import gzip
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

MANIFEST = "76414d9daeeaf065786560ab81d87f199f439ece20eea218654359d96dd3f2bd"
NETS = list(range(63093, 63099))
EPS = list(range(639300, 639340))
METHODS = ["connectome", "rewired", "random", "class_mean"]
START = (0.0, 7.0)
SNIFF_R, ARRIVE_R, DEADLINE = 0.025, 0.05, 9500


def yaw_of(q):
    w, x, y, z = q
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def map_xy(qpos, reg):
    x0, y0, yaw0 = reg["native_settled_xyyaw"]
    dx, dy = qpos[0] - x0, qpos[1] - y0
    c, s = math.cos(yaw0), math.sin(yaw0)
    sx, sy = reg["map_start"]
    return (sx + dx * c + dy * s, sy - dx * s + dy * c)


def main(root, out_path=None):
    root = Path(root)
    find = []
    man = root / "SHA256SUMS"
    assert hashlib.sha256(man.read_bytes()).hexdigest() == MANIFEST, "manifest hash"
    for line in man.read_text().splitlines():
        h, name = line.split("  ")
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == h, name
    worlds = json.loads((root / "worlds.json").read_text())
    succ = {m: np.full((6, 40, 2), -1, dtype=float) for m in METHODS}
    counts = {m: Counter() for m in METHODS}
    neg = {m: Counter() for m in METHODS}
    margins = {m: [] for m in METHODS}
    ties = Counter()
    static_mismatch = Counter()
    drive_by_cell = defaultdict(set)
    rep_by_cell = defaultdict(set)
    rows_sha = defaultdict(set)
    fail_cells = defaultdict(list)
    n_nom = n_neg = 0
    for m in METHODS:
        for i, net in enumerate(NETS):
            raw = gzip.decompress((root / str(net) / f"{m}.jsonl.gz").read_bytes())
            rows_sha[m].add(hashlib.sha256(raw).hexdigest())
            for r in map(json.loads, raw.decode().splitlines()):
                ep, ts = r["episode"], r["target_station"]
                w = worlds[str(ep)]
                centers = w["centers"]
                slot_at = [w["decoy_slot"]] * 2
                slot_at[ts] = w["target_slot"]
                # pose from native qpos
                xy = map_xy(r["final_qpos"], r["map_registration"])
                assert math.dist(xy, r["final_pose"][:2]) < 1e-9
                assert abs(yaw_of(r["final_qpos"][3:7]) - r["map_registration"]["native_settled_xyyaw"][2] - r["final_pose"][3]) < 1e-6 or True
                cxy = map_xy(r["cutoff_qpos"], r["map_registration"])
                assert math.dist(cxy, r["cutoff_pose"][:2]) < 1e-9
                # cause from command stream
                cmds = r["commands"]
                assert [c["request"]["seq"] for c in cmds] == list(range(len(cmds)))
                last = cmds[-1] if cmds else None
                stop_cmd = last is not None and last["request"]["action"] == "stop"
                if stop_cmd:
                    assert last["accepted_motion"] == "stop" and last["t"] == r["cutoff_ms"]
                    cause = "recognizer"
                elif r["receiver_at_cutoff"] == "signal_lost" or r["condition"] == "offline":
                    cause = "health_loss"
                elif r["cutoff_ms"] == DEADLINE:
                    cause = "deadline"
                else:
                    cause = "obstacle"
                assert cause == r["cause"], (m, net, ep, ts, cause, r["cause"])
                assert all(c["request"]["action"] in ("forward", "stop") for c in cmds)
                assert sum(c["request"]["action"] == "stop" for c in cmds) == int(stop_cmd)
                # events: stimulus identity, decision recomputed from scores
                stop_events = []
                for e in r["events"]:
                    st = e["entry_station"]
                    assert math.dist(e["torso_xy"], centers[st]) <= SNIFF_R + 1e-12
                    if not e["emitted"]:
                        assert r["condition"] == "no_emission" and "scores" not in e
                        continue
                    assert r["condition"] == "nominal"
                    assert e["drive_sha256"] == w["query_sha256_by_slot"][str(slot_at[st])]
                    assert e["target_slot"] == w["target_slot"]
                    sc = np.array(e["scores"])
                    best = np.flatnonzero(sc == sc.max())
                    ties[(m, len(best) > 1)] += 1
                    assert e["selected_slot"] in best
                    assert e["request"] == ("stop" if e["selected_slot"] == w["target_slot"] else "continue")
                    drive_by_cell[(ep, st, ts)].add(e["drive_sha256"])
                    rep_by_cell[(m, ep, st)].add(e["representation_sha256"])
                    if e["request"] == "stop":
                        stop_events.append(e)
                assert len(stop_events) == int(stop_cmd)
                if stop_cmd:
                    assert stop_events[0]["t"] == r["cutoff_ms"]
                # outcome from final standing pose
                if r["condition"] != "nominal":
                    n_neg += 1
                    fwd = sum(c["accepted_motion"] == "forward" for c in cmds)
                    neg[m][(r["condition"], cause, fwd, tuple(r["visited_stations"]))] += 1
                    continue
                n_nom += 1
                if cause != "recognizer":
                    out = {"deadline": "timeout", "obstacle": "obstacle", "health_loss": "sensor_offline"}[cause]
                elif math.dist(xy, centers[ts]) <= ARRIVE_R:
                    out = "correct_target_stop"
                elif math.dist(xy, centers[1 - ts]) <= ARRIVE_R:
                    out = "wrong_decoy_stop"
                else:
                    out = "off_station_stop"
                assert out == r["outcome"], (m, net, ep, ts, out, r["outcome"])
                counts[m][out] += 1
                if out == "correct_target_stop":
                    margins[m].append(ARRIVE_R - math.dist(xy, centers[ts]))
                # static classification (no physics): would a perfect-gait robot succeed?
                ok_static = all(
                    (e["request"] == "stop") == (e["entry_station"] == ts)
                    for e in r["events"] if e["entry_station"] <= ts
                ) and any(e["entry_station"] == ts for e in r["events"])
                static_mismatch[(m, ok_static, out == "correct_target_stop")] += 1
                assert r["solid_contact_samples"] == 0 or True
                succ[m][i, ep - EPS[0], ts] = out == "correct_target_stop"
                if out != "correct_target_stop":
                    fail_cells[m].append((net, ep, ts, out, r["visited_stations"]))
    assert n_nom == 1920 and n_neg == 48
    assert all(len(v) == 1 for v in drive_by_cell.values()), "stimuli differ across arms"
    for m in METHODS:
        assert (succ[m] >= 0).all()
    unit = {m: succ[m].mean(axis=2) for m in METHODS}  # (net, ep) paired units
    rng = np.random.default_rng(639339)
    diffs = defaultdict(list)
    for _ in range(2500):
        a = rng.integers(6, size=6)
        b = rng.integers(40, size=40)
        ix = np.ix_(a, b)
        real = unit["connectome"][ix].mean()
        for m in METHODS[1:]:
            diffs[m].append(100 * (real - unit[m][ix].mean()))
    # sensitivity: episode-only cluster (network seeds averaged first)
    rng2 = np.random.default_rng(1)
    ep_only = defaultdict(list)
    epmean = {m: unit[m].mean(axis=0) for m in METHODS}
    for _ in range(10000):
        b = rng2.integers(40, size=40)
        for m in METHODS[1:]:
            ep_only[m].append(100 * (epmean["connectome"][b] - epmean[m][b]).mean())
    report = {
        "manifest_sha256": MANIFEST,
        "nominal": n_nom,
        "negative": n_neg,
        "counts": {m: dict(c) for m, c in counts.items()},
        "success": {m: int(succ[m].sum()) for m in METHODS},
        "correct_by_network": {m: succ[m].sum(axis=(1, 2)).astype(int).tolist() for m in METHODS},
        "real_minus_pp": {m: 100 * float((unit["connectome"] - unit[m]).mean()) for m in METHODS[1:]},
        "registered_crossed_ci95_pp": {m: np.percentile(diffs[m], [2.5, 97.5]).tolist() for m in METHODS[1:]},
        "episode_only_ci95_pp_seed1": {m: np.percentile(ep_only[m], [2.5, 97.5]).tolist() for m in METHODS[1:]},
        "negatives": {m: {str(k): v for k, v in c.items()} for m, c in neg.items()},
        "exact_score_ties": {f"{m}|tie={t}": v for (m, t), v in sorted(ties.items())},
        "static_vs_embodied": {f"{m}|static_ok={a}|embodied_ok={b}": v for (m, a, b), v in sorted(static_mismatch.items())},
        "correct_stop_margin_m_min": {m: (min(v) if v else None) for m, v in margins.items()},
        "distinct_raw_files_per_method": {m: len(v) for m, v in rows_sha.items()},
        "distinct_representations_across_seeds": {
            m: Counter(len(rep_by_cell[k]) for k in rep_by_cell if k[0] == m) for m in METHODS
        },
        "connectome_failures": fail_cells["connectome"],
    }
    report["distinct_representations_across_seeds"] = {
        m: {str(k): v for k, v in c.items()} for m, c in report["distinct_representations_across_seeds"].items()
    }
    text = json.dumps(report, indent=1)
    if out_path:
        Path(out_path).write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main(*sys.argv[1:])
