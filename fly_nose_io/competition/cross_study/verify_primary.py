"""Reconcile the complete 110 × 23 Hallem source matrix with primary Table S1."""

import argparse
import csv
import hashlib
import json
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
COLUMNS = "2a 7a 9a 10a 19a 22a 23a 33b 35a 43a 43b 47a 47b 49b 59b 65a 67a 67c 82a 85a 85b 85f 88a 98a".split()
ALIASES = {
    "propanoic acid": "propionic acid",
    "4-ethylguaiacol": "4-ethyl guaiacol",
    "3-methyl-butanol": "3-methylbutanol",
    "3-carene": "(1s)-(+)-3-carene",
}


def paper_name(name):
    name = name.lower()
    for word, letter in (("alpha", "a"), ("beta", "b"), ("gamma", "g"), ("delta", "d")):
        name = name.replace(word + "-", letter + "-")
    return ALIASES.get(name, name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("hallem_supplement_pdf", type=Path)
    ap.add_argument("--out", type=Path, default=HERE / "primary_reconciliation.json")
    a = ap.parse_args()
    text = subprocess.check_output(
        [
            "pdftotext",
            "-f",
            "4",
            "-l",
            "4",
            "-layout",
            str(a.hallem_supplement_pdf),
            "-",
        ],
        text=True,
    )
    published = {}
    for line in text.splitlines():
        fields = line.split()
        if len(fields) > 24 and all(re.fullmatch(r"-?\d+", x) for x in fields[-24:]):
            label = " ".join(fields[:-24]).lower().replace(" -", "-")
            if label in published:
                raise ValueError("duplicate source name")
            published[label] = list(map(int, fields[-24:]))
    baseline = published.pop("spontaneous firing rate")
    source_dir = HERE.parent / "olfactory_reliability/data"
    info = json.loads((source_dir / "source.json").read_text())
    with (source_dir / "hallem_responses.csv").open() as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 110 or set(published) != {paper_name(r["odor"]) for r in rows}:
        raise ValueError("molecule mapping mismatch")
    totals = {
        "all": 0,
        "negative_published": 0,
        "negative_door": 0,
        "equal_after_subtracting_sfr": 0,
        "negative_equal_after_subtracting_sfr": 0,
    }
    for row in rows:
        for g, meta in info["source_files"].items():
            column = COLUMNS.index(meta["receptor"][2:])
            change = published[paper_name(row["odor"])][column]
            sfr = info["spontaneous_spikes_per_s"][g]
            door = float(row[g])
            if sfr != baseline[column]:
                raise ValueError("baseline mismatch")
            equal = change == door - sfr
            totals["all"] += 1
            totals["negative_published"] += int(change < 0)
            totals["negative_door"] += int(door < 0)
            totals["equal_after_subtracting_sfr"] += equal
            totals["negative_equal_after_subtracting_sfr"] += int(equal and change < 0)
    out = {
        "pdf_sha256": hashlib.sha256(a.hallem_supplement_pdf.read_bytes()).hexdigest(),
        "table": "S1, supplement p4",
        "n_chemicals": 110,
        "n_receptors": 23,
        "n_matched_spontaneous_rates": 23,
        "counts": totals,
    }
    print(json.dumps(out, indent=2))
    a.out.write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    main()
