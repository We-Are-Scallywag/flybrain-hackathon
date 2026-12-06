"""Second preregistered panel: isolate BLE concentration in one-shot recognition."""
import argparse
import csv
import json
from dataclasses import replace
from pathlib import Path

from fly_nose.model import FlyNose, load_variant
from .compare import (NETWORK_SEEDS, VARIANTS, synthetic_pairs, score_circuit,
                      append_result, conventional, summarize)

FRESH_SEEDS = (2701, 2702)


def normalized_pair(pair):
    return replace(pair, candidates=tuple(replace(adv, rssi_dbm=pair.teach.rssi_dbm)
                                          for adv in pair.candidates))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    root = parser.parse_args().output
    raw = [pair for seed in FRESH_SEEDS for pair in synthetic_pairs(seed)]
    normalized = [normalized_pair(pair) for pair in raw]
    modes = (("raw", raw), ("normalized", normalized))
    meta = load_variant("connectome").metadata
    n_glom = len({g for role, g in zip(meta["role"], meta["glomerulus"], strict=True)
                  if role == "ORN" and g})
    rows = []
    for mode, panel in modes:
        for original, case in zip(raw, panel, strict=True):
            for method, scores in conventional(case, n_glom).items():
                append_result(rows, original, method + "/" + mode, "", scores)
    for variant in VARIANTS:
        for seed in NETWORK_SEEDS:
            model = FlyNose(load_variant(variant, seed), seed)
            for mode, panel in modes:
                for original, (_, scores) in zip(raw, score_circuit(model, panel), strict=True):
                    append_result(rows, original, variant + "/" + mode, seed, scores)
            print(f"{variant} calibration {seed} complete", flush=True)
    root.mkdir(parents=True, exist_ok=True)
    with (root/"iteration2.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (root/"iteration2.json").write_text(json.dumps(summarize(rows), indent=2) + "\n")


if __name__ == "__main__":
    main()
