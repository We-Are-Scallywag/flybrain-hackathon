"""One-shot, two-candidate recognition on the predefined synthetic feature regimes."""
import argparse
import csv
import itertools
import json
import random
import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from fly_nose.encoder import Advert, glomerulus_drive
from fly_nose.model import FlyNose, load_variant

SPLITS = {"dev": (701,), "holdout": (1701, 1702, 1703, 1704)}
REGIMES = {
    "uuid_only": (0,),
    "full_features": (0, 1, 2),
    "name_omitted": (0, 1),
    "session_omitted": (1, 2),
    "shared_only": (1,),
}
NETWORK_SEEDS = (0, 1, 2)
EPS = 1e-7
SHARED_SERVICE = "uuid:0000180a-0000-1000-8000-00805f9b34fb"
VARIANTS = ("connectome", "rewired", "random")


@dataclass(frozen=True)
class Pair:
    seed: int
    family: int
    regime: str
    session: str
    teach: Advert
    candidates: tuple[Advert, Advert]
    target_index: int


def synthetic_pairs(seed):
    rng = random.Random(seed)
    for family in range(16):
        profiles = []
        for _ in range(2):
            session = f"uuid:{uuid.UUID(int=rng.getrandbits(128), version=4)}"
            local_name = f"name:fly-{rng.getrandbits(32):08x}"
            profiles.append((session, SHARED_SERVICE, local_name))
        for regime, fields in REGIMES.items():
            weak = rng.randint(-85, -65)
            strong = rng.randint(-59, -45)
            strengths = [weak, weak if regime == "shared_only" else strong]
            rng.shuffle(strengths)
            query = [
                Advert(tuple(profile[i] for i in fields), level)
                for profile, level in zip(profiles, strengths, strict=True)
            ]
            target_index = rng.randrange(2)
            if target_index:
                query.reverse()
            template = profiles[0][:1] if regime == "uuid_only" else profiles[0]
            yield Pair(seed, family, regime, profiles[0][0], Advert(template, -60),
                       tuple(query), target_index)


def conventional(pair, glomeruli):
    template = set(pair.teach.tokens)
    teach_drive = glomerulus_drive([pair.teach], glomeruli)
    exact, jaccard, cosine = [], [], []
    for candidate in pair.candidates:
        fields = set(candidate.tokens)
        exact.append(float(pair.session in fields))
        jaccard.append(len(template & fields) / len(template | fields))
        drive = glomerulus_drive([candidate], glomeruli)
        denom = np.linalg.norm(teach_drive) * np.linalg.norm(drive)
        cosine.append(float(np.dot(teach_drive, drive) / denom) if denom else 0.0)
    return {"exact_uuid": exact, "template_jaccard": jaccard, "encoder_cosine": cosine}


def score_circuit(model, pairs):
    for _, group in itertools.groupby(pairs, key=lambda p: p.teach):
        group = list(group)
        model.learn([group[0].teach])
        probes = [[adv] for pair in group for adv in pair.candidates]
        scores = iter(smell.approach for smell in model.sniff_many(probes))
        for pair in group:
            yield pair, [next(scores), next(scores)]


def append_result(rows, pair, method, network_seed, scores):
    target, decoy = scores[pair.target_index], scores[1-pair.target_index]
    delta = target - decoy
    outcome = "tie" if abs(delta) <= EPS else ("correct" if delta > 0 else "wrong")
    rows.append(dict(data_seed=pair.seed, family=pair.family, regime=pair.regime, method=method,
                     network_seed=network_seed, target_rssi=pair.candidates[pair.target_index].rssi_dbm,
                     decoy_rssi=pair.candidates[1-pair.target_index].rssi_dbm,
                     target_score=format(target, ".9g"), decoy_score=format(decoy, ".9g"),
                     outcome=outcome))


def summarize(rows):
    counts = defaultdict(Counter)
    for row in rows:
        counts[row["regime"], row["method"]][row["outcome"]] += 1
    return {
        regime: {method: {"correct": c["correct"], "ties": c["tie"], "wrong": c["wrong"],
                          "half_tie_accuracy": (c["correct"] + 0.5 * c["tie"]) / c.total()}
                 for (condition, method), c in counts.items() if condition == regime}
        for regime in REGIMES
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=SPLITS)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    pairs = [p for s in SPLITS[args.split] for p in synthetic_pairs(s)]
    meta = load_variant("connectome").metadata
    num_glomeruli = len({g for role, g in zip(meta["role"], meta["glomerulus"], strict=True)
                         if role == "ORN" and g})
    rows = []
    for pair in pairs:
        for method, scores in conventional(pair, num_glomeruli).items():
            append_result(rows, pair, method, "", scores)
    for variant in VARIANTS:
        for seed in NETWORK_SEEDS:
            model = FlyNose(load_variant(variant, seed), seed)
            for pair, scores in score_circuit(model, pairs):
                append_result(rows, pair, variant, seed, scores)
            print(f"{args.split}: {variant} calibration {seed} complete", flush=True)

    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / f"{args.split}.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    totals = summarize(rows)
    with (args.output / f"{args.split}.json").open("w") as f:
        json.dump(totals, f, indent=2)
        f.write("\n")
    if any(block["wrong"] or block["correct"] for block in totals["shared_only"].values()):
        raise RuntimeError("Identical candidate windows must tie for every method")


if __name__ == "__main__":
    main()
