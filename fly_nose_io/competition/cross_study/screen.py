"""Enumerate complete rectangular overlaps in primary electrophysiological DoOR columns."""

import argparse
import csv
import itertools
import json
import re
from collections import defaultdict
from pathlib import Path
import numpy as np

from fly_nose_io.competition.olfactory_reliability.extract import records

HERE = Path(__file__).resolve().parent
PACK = HERE.parents[2] / "flybrain/demos/fly-nose/src/fly_nose/packs/olfactory.npz"


def sources(checkout):
    root = checkout / "data"
    labels = defaultdict(set)
    for row in records(root / "door_mappings.csv"):
        if row["adult"] == "TRUE":
            labels[row["receptor"]].add(row["glomerulus"])
    with np.load(PACK) as archive:
        pack = json.loads(str(archive["metadata"]))
    annotated = {
        g
        for g, r in zip(pack["glomerulus"], pack["role"], strict=True)
        if r == "ORN" and g
    }
    sources = {r["dataset"]: r for r in records(root / "door_dataset_info.csv")}
    source_data = defaultdict(dict)
    sfr = defaultdict(dict)
    for receptor, targets in sorted(labels.items()):
        file = root / (receptor + ".csv")
        if (
            not file.is_file()
            or not re.fullmatch("Or[0-9]+[a-z]", receptor)
            or len(targets) != 1
            or not targets <= annotated
        ):
            continue
        (glom,) = targets
        rows = records(file)
        for name in sorted(set(rows[0]) & set(sources)):
            if sources[name]["technique"] != "electrophysiology" or not name.endswith(
                (".WT", ".EN")
            ):
                continue
            values = {
                r["InChIKey"]: float(r[name])
                for r in rows
                if re.fullmatch("[A-Z]{14}-[A-Z]{10}-[A-Z]", r["InChIKey"])
                and r[name] not in ("", "NA")
            }
            if not values:
                continue
            source_data[name][(receptor, glom)] = values
            sfr[name][(receptor, glom)] = next(
                (
                    float(r[name])
                    for r in rows
                    if r["InChIKey"] == "SFR" and r[name] not in ("NA", "")
                ),
                None,
            )
    return sources, source_data, sfr


def complete(left, right):
    channels = sorted(left.keys() & right.keys())
    ids = {c: set(left[c]) & set(right[c]) for c in channels}
    union = set().union(*ids.values())
    # All pairwise intersections of support sets suffice to enumerate maximal all-observed rectangles.
    intersections = {frozenset(union)}
    for shared in ids.values():
        intersections.update([old & shared for old in intersections if old & shared])
    rectangles = []
    for chemicals in intersections:
        if not chemicals:
            continue
        supported = [c for c in channels if chemicals <= ids[c]]
        # One receptor per anatomical channel, deterministic tie by receptor name.
        unique = {g: r for r, g in reversed(supported)}
        good = sorted((r, g) for g, r in unique.items())
        if len(good) >= 5:
            rectangles.append(
                (len(good) * len(chemicals), len(chemicals), good, sorted(chemicals))
            )
    eligible = [r for r in rectangles if r[1] >= 8]
    best = max(eligible or rectangles, default=(0, 0, [], []))
    return channels, union, sum(map(len, ids.values())), best


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("checkout", type=Path)
    ap.add_argument("--out", type=Path, default=HERE)
    a = ap.parse_args()
    info, db, sfr = sources(a.checkout)
    results = []
    for left, right in itertools.combinations(sorted(db), 2):
        if (
            left.split(".")[-1] != right.split(".")[-1]
            or info[left]["study"] == info[right]["study"]
        ):
            continue
        common, all_ids, valid, (cells, n, selected, ids) = complete(
            db[left], db[right]
        )
        if cells or len(common) >= 5:
            results.append(
                dict(
                    left=left,
                    right=right,
                    shared_channels=len(common),
                    shared_odor_union=len(all_ids),
                    joint_cells=valid,
                    complete_odor_count=n,
                    complete_channel_count=len(selected),
                    meets_size=n >= 8 and len(selected) >= 5,
                    complete_cells=cells,
                    channels=[g + ":" + r for r, g in selected],
                    keys=ids,
                )
            )
    results.sort(
        key=lambda r: (
            -int(r["meets_size"]),
            -r["complete_cells"],
            -r["complete_odor_count"],
            r["left"],
            r["right"],
        )
    )
    (a.out / "overlap.json").write_text(json.dumps(results, indent=2) + "\n")
    with (a.out / "overlap.csv").open("w") as f:
        keys = list(results[0])[:-2]
        w = csv.DictWriter(f, keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(results)
    for r in results:
        print(
            r["left"],
            r["right"],
            r["complete_odor_count"],
            r["complete_channel_count"],
            r["joint_cells"],
        )


if __name__ == "__main__":
    main()
