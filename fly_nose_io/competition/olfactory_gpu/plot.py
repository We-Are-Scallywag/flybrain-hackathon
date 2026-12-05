"""Render all DEV cells from the published tabulation."""

import csv
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np

here = Path(__file__).resolve().parent
with (here / "dev/all_cells.csv").open() as f:
    rows = list(csv.DictReader(f))
names = list(dict.fromkeys(r["method"] for r in rows))
settings = list(
    dict.fromkeys((r["retained_fraction"], r["individual_sd"], r["shared_log_sd"]) for r in rows)
)
ticks = ["Native", "Degree\nshuffle", "Glomerular\nshuffle", "Random", "Class\nmean", "Positive\nmean"]
fig, axes = plt.subplots(1, 2, figsize=(12, 6.9), sharey=True)
fig.subplots_adjust(left=0.155, right=0.962, top=0.81, bottom=0.19, wspace=0.10)
fig.text(0.04, 0.955, "Does specific fly wiring improve odor identification?", size=19, weight="bold")
fig.text(
    0.04,
    0.905,
    "One ORN→PN projection · 55 measured odors · paired synthetic presentations · development data",
    size=11,
)
for ax, transform, title in zip(
    axes, ("linear", "saturating"), ("Linear readout", "Saturating readout"), strict=True
):
    selected = [r for r in rows if r["readout"] == transform]
    data = np.array([float(r["accuracy"]) * 100 for r in selected]).reshape(len(settings), len(names))
    ax.imshow(data, cmap="cividis", vmin=0, vmax=100, aspect="auto")
    ax.set_xticks(range(6), ticks, fontsize=9)
    ax.set_title(title, loc="left", fontweight="bold", fontsize=12, pad=10)
    ax.set_yticks(
        range(len(settings)), [" / ".join(f"{float(v):g}" for v in s) for s in settings], fontsize=9
    )
    ax.tick_params(axis="both", length=0, pad=6)
    for (i, j), v in np.ndenumerate(data):
        ax.text(j, i, f"{v:.1f}", ha="center", va="center", size=9, color="white" if v < 56 else "black")
    for y in [3.5, 7.5]:
        ax.axhline(y, color="white", linewidth=1.1)
    for spine in ax.spines.values():
        spine.set_visible(False)
axes[0].set_ylabel("ORN fraction / individual SD / shared log SD", fontsize=10)
fig.text(
    0.04,
    0.07,
    "Top-1 accuracy (%) among 12 odors. Each cell uses 100 shared episodes × 12 queries × 3 wiring seeds. Chance 8.3%.",
    size=10,
)
fig.text(
    0.04,
    0.038,
    "The anatomical shuffle preserves pre- and postsynaptic glomerulus labels. Positive mean pools only positive observed drives.",
    size=9,
    color="#444444",
)
fig.savefig(here / "dev/sensitivity.png", dpi=145, facecolor="white")
