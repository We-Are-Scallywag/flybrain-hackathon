"""Zoom in on the 30–50% interval with the original model and paired noise draws."""
import csv

import numpy as np

from . import run


def main():
    # The two endpoints still provide the original and donor reference patterns.
    run.LEVELS = np.array([0., .2, .25, .3, .35, .4, .45, .5, .55, 1.])
    _, choices, _, donor, _ = run.evaluate("connectome")
    errors = choices != np.arange(2)
    error_pct = errors.mean(axis=(0, 2)) * 100
    original_pct = (1 - donor.mean(axis=0)) * 100
    for name, field, values in (("summary.csv", "error_pct", error_pct),
                                ("generalization.csv", "recognized_original_pct", original_pct)):
        with (run.HERE / name).open() as stream:
            for row in csv.DictReader(stream):
                i = np.flatnonzero(run.LEVELS == float(row["fraction"]))
                if row["method"] == "connectome" and i.size:
                    np.testing.assert_allclose(values[i[0]], float(row[field]), atol=1e-10)
    with (run.HERE / "midpoints.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("fraction", "discrimination_errors_of_3040", "discrimination_error_pct",
                         "recognized_original_of_1520", "recognized_original_pct"))
        for i, f in enumerate(run.LEVELS):
            writer.writerow((f, errors[:, i].sum(), error_pct[i],
                             (donor[:, i] == 0).sum(), original_pct[i]))


if __name__ == "__main__":
    main()
