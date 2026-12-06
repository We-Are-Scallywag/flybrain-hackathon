"""Extract one pinned DoOR primary experiment. No imputation or neural scoring."""

import argparse
import csv
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = "db323a496577c4b4a72b5c2fcd1859e07521ffb5"
PANEL = "Hallem.2006.EN"


def records(path):
    with path.open(newline="") as f:
        data = csv.reader(f, delimiter=";")
        h = next(data)
        return [
            dict(zip(h, row[1:], strict=True)) for row in data
        ]  # R exports row names


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("checkout", type=Path)
    ap.add_argument("--out", type=Path, default=HERE / "data")
    a = ap.parse_args()
    directory = a.checkout / "data"
    targets = defaultdict(set)
    for r in records(directory / "door_mappings.csv"):
        targets[r["receptor"]].add(r["glomerulus"])
    pack = HERE.parents[2] / "flybrain/demos/fly-nose/src/fly_nose/packs/olfactory.npz"
    meta = json.loads(str(np.load(pack)["metadata"]))
    classes = {g for g, r in zip(meta["glomerulus"], meta["role"]) if r == "ORN" and g}
    columns = {}
    spontaneous = {}
    sources = {}
    names = {}
    for receptor, labels in sorted(targets.items()):
        path = directory / (receptor + ".csv")
        if not path.exists() or len(labels) != 1 or not labels <= classes:
            continue
        rs = records(path)
        if PANEL not in rs[0]:
            continue
        (glom,) = labels
        if glom in columns:
            raise ValueError("multiple assayed receptors at the same glomerulus")
        valid = [
            r
            for r in rs
            if re.fullmatch("[A-Z]{14}-[A-Z]{10}-[A-Z]", r["InChIKey"])
            and r[PANEL] not in ("", "NA")
        ]
        columns[glom] = {r["InChIKey"]: float(r[PANEL]) for r in valid}
        if len(valid) != len(columns[glom]):
            raise ValueError("duplicate molecule")
        names.update({r["InChIKey"]: r["Name"] for r in valid})
        spontaneous[glom] = next(float(r[PANEL]) for r in rs if r["InChIKey"] == "SFR")
        sources[glom] = dict(
            receptor=receptor, sha256=hashlib.sha256(path.read_bytes()).hexdigest()
        )
    complete = set.intersection(*(set(c) for c in columns.values()))
    channels = sorted(columns)
    if len(complete) != 110 or len(columns) != 23:
        raise ValueError("unexpected primary panel coverage")
    ids = sorted(complete, key=lambda k: hashlib.sha256(k.encode()).hexdigest())
    a.out.mkdir(parents=True, exist_ok=True)
    with (a.out / "hallem_responses.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["inchikey", "odor", "pool", *channels])
        for i, k in enumerate(ids):
            w.writerow(
                [
                    k,
                    names[k],
                    "dev" if i < 55 else "reserved",
                    *(columns[g][k] for g in channels),
                ]
            )
    (a.out / "source.json").write_text(
        json.dumps(
            dict(
                revision=SOURCE,
                study=PANEL,
                license="CC BY-SA 4.0",
                source="https://github.com/ropensci/DoOR.data",
                spontaneous_spikes_per_s=spontaneous,
                mapping_sha256=hashlib.sha256(
                    (directory / "door_mappings.csv").read_bytes()
                ).hexdigest(),
                source_files=sources,
            ),
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
