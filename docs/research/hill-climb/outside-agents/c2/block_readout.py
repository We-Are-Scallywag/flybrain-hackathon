"""Paired DEV-only Fly Nose block replacements and binary-KC readout comparisons.

One invocation writes JSON lines to stdout for one network. Network 610xx uses
selftest stream 61xx00 and the next 32 seeds for independent recognition trials.
"""

import argparse
import dataclasses
import json
import signal
import sys
import time
from functools import partial
from pathlib import Path

# Leave margin below the 90-second limit, including time spent importing SciPy.
signal.alarm(80)
if sys.flags.no_site:
    # Avoid running unrelated editable-package startup hooks in the shared venv.
    version = f"python{sys.version_info.major}.{sys.version_info.minor}"
    sys.path.append(str(Path(sys.executable).parent.parent / "lib" / version / "site-packages"))
    root = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(root / "flybrain/packages/flybrain-data/src"))
import numpy as np
from fly_nose import recognition, selftest
from fly_nose.encoder import Advert
from fly_nose.model import FlyNose, load_variant


BLOCKS = ("ORN-PN", "PN-KC", "LN", "KC-MBON", "APL", "other")
LN_BLOCKS = ("ORN-LN", "PN-LN", "LN-LN", "LN-PN")
FULL = ("connectome", "rewired", "random")


class EqualGlomerulusDrive(FlyNose):
    def _drive(self, adverts_batch):
        drive = super()._drive(adverts_batch)
        valid = self.orn_glom >= 0
        g = self.orn_glom[valid]
        counts = np.bincount(g, minlength=len(self.glomeruli))
        drive[valid] *= (counts.mean() / counts[g])[:, None]
        return drive


def group(pre, post):
    if "APL" in (pre, post):
        return "APL"
    if "LN" in (pre, post):
        return "LN"
    pair = f"{pre}-{post}"
    return pair if pair in BLOCKS else "other"


def block_control(real, shuffled, block):
    """Use the exact corresponding cells from this seed's fully shuffled copy."""
    role = np.array(real.metadata["role"])
    counts = real.counts.copy()
    assert real.by_neuropil is None
    for source, dest in (k.split("->") for k in real.metadata["blocks_after_threshold"]):
        if group(source, dest) == block or f"{source}-{dest}" == block:
            ij = np.ix_(role == dest, role == source)
            counts[ij] = shuffled.counts[ij]
    return dataclasses.replace(real, counts=counts, variant=block)


def scores(nose, mask):
    """Score both readouts on precisely the same learned and test KC masks."""
    pattern = nose.pattern
    shared = np.count_nonzero(mask & pattern[:, None], axis=0)
    norm = np.sqrt(mask.sum(axis=0) * pattern.sum())
    plain = np.divide(shared, norm, out=np.zeros(len(norm)), where=norm > 0)
    return {"weighted": nose._approach(mask), "plain": plain}


def selftest_rows(nose, stream):
    """Mirror selftest.py's target order, per-target ratios and sparseness mix."""
    rng = np.random.default_rng(stream)
    dbm = selftest.LEARN_RSSI
    decoys = [selftest._device(rng) for _ in range(selftest.N_DECOYS)]
    dec, _ = nose._sniff_batch([[Advert(d, dbm)] for d in decoys])
    rows = {"weighted": [], "plain": []}
    for _ in range(selftest.N_TARGETS):
        target = selftest._device(rng, "mfr:004c")
        nose.learn([Advert(target, dbm)])
        same = nose.pattern[:, None]
        sweep, _ = nose._sniff_batch([[Advert(target, r)] for r in selftest.RSSI_SWEEP])
        sparse = np.concatenate([same, sweep, dec], axis=1).mean()
        target_scores, sweep_scores, decoy_scores = (
            scores(nose, x) for x in (same, sweep, dec)
        )
        for readout, out in rows.items():
            hit = float(target_scores[readout][0])
            distractor = float(decoy_scores[readout].mean(dtype=np.float64))
            a = sweep_scores[readout]
            out.append(dict(
                ratio=hit / distractor if distractor > 0 else float("inf"),
                decoy=distractor, active=float(sparse),
                inv=float(a.min() / a.max()) if a.max() else 0.0,
            ))
        # The stock selftest draws 20 additional same-maker decoys per target.
        for _ in range(20):
            selftest._device(rng, "mfr:004c")
    return rows


def recognition_picks(nose, first, n):
    correct = {"weighted": [], "plain": []}
    dbm = recognition.LEARN_RSSI
    for seed in range(first, first + n):
        trial = recognition.make_trial(seed)
        nose.learn([Advert(recognition.tokens(trial["learn"]), dbm)])
        cands = trial["cands"]
        mask, _ = nose._sniff_batch([[Advert(recognition.tokens(a), dbm)] for a, _, _ in cands])
        for readout, values in scores(nose, mask).items():
            chosen = recognition.pick(values, trial["tie_rng_seed"])
            correct[readout].append(int(cands[chosen][2] == "target"))
    return correct


def measure(pack, network, stream, n, model_type):
    nose = model_type(pack, network)
    rows = selftest_rows(nose, stream)
    picks = recognition_picks(nose, stream + 1, n)
    data = {}
    for name, targets in rows.items():
        summary = {key: float(np.mean([t[key] for t in targets])) for key in targets[0]}
        summary["correct"] = sum(picks[name])
        data[name] = dict(summary=summary, targets=targets, correct=picks[name])
    return data, nose.kc_weight.copy()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("network", type=int, choices=range(61000, 61100), metavar="DEV_NETWORK")
    ap.add_argument("--trials", type=int, default=32, choices=range(1, 100), metavar="N")
    stage = ap.add_mutually_exclusive_group()
    stage.add_argument("--followup", action="store_true", help="LN sub-blocks and two separate fixes")
    stage.add_argument("--reciprocal", action="store_true", help="swap ORN→PN and LN in each direction")
    args = ap.parse_args()
    network = args.network
    stream = 610000 + (network - 61000) * 100
    print(f"Network {network}, stream {stream}, loading controls", file=sys.stderr, flush=True)
    start = time.monotonic()
    real = load_variant("connectome", network)
    shuffled = load_variant("rewired", network)
    reference_weights = None
    blocks = LN_BLOCKS if args.followup else BLOCKS
    if args.reciprocal:
        blocks = ("ORN-PN", "LN", "restore-ORN-PN", "restore-LN")
    for variant in (*FULL, *blocks):
        if variant == "connectome":
            pack = real
        elif variant == "rewired":
            pack = shuffled
        elif variant == "random":
            pack = load_variant("random", network)
        elif variant.startswith("restore-"):
            pack = block_control(shuffled, real, variant.removeprefix("restore-"))
        else:
            pack = block_control(real, shuffled, variant)
        changed = int(np.count_nonzero(pack.counts != real.counts))
        modes = {"stock": FlyNose}
        if args.followup and variant in FULL:
            modes["equal-ORN"] = EqualGlomerulusDrive
            modes["PN-only"] = partial(FlyNose, normalize_pn_only=True)
        for mode, model_type in modes.items():
            data, weight = measure(pack, network, stream, args.trials, model_type)
            if reference_weights is None:
                reference_weights = weight
            record = dict(network=network, selftest_seed=stream, first_trial=stream + 1,
                          n=args.trials, variant=variant, changed_count_entries=changed,
                          changed_kc_weights=int(np.count_nonzero(weight != reference_weights)),
                          data=data)
            if args.followup:
                record["mode"] = mode
            print(json.dumps(record, separators=(",", ":"), allow_nan=False), flush=True)
            print(f"{variant}/{mode}: {time.monotonic() - start:.1f}s", file=sys.stderr, flush=True)
        del pack


if __name__ == "__main__":
    main()
